"""Controlled post-layout capacitance, PSRR and transient diagnostics."""
import argparse
import json
from pathlib import Path

from characterize_ota_layout import CELL, PINS, family, short_resistors
from run_ota_post_layout_pvt import core, model_include, simulate

# Each group is selected by explicit terminal families in extracted SPICE.
OUT_GROUPS={"substrate":{"gnd"}, "supply_bias":{"vdd","ibias_500na"}, "body":{"vcm"},
            "output":{"vout"}, "miller":{"net1"}, "vin_p":{"vin_p"}, "vin_n":{"vin_n"},
            "mirror":{"vdiode_n"}}
SPECS={"E_baseline":("C",None,None,1)}
SPECS.update({"out_"+k:("C",{"out_s1"},v,0) for k,v in OUT_GROUPS.items()})
SPECS.update({"out_half":("C",{"out_s1"},None,.5),"out_all":("C",{"out_s1"},None,0),
              "vdd_out":("C",{"vdd"},{"vout"},0),"vdd_net1":("C",{"vdd"},{"net1"},0),
              "vdd_inputs":("C",{"vdd"},{"vin_p","vin_n"},0),
              "vdd_signal":("C",{"vdd"},None,0),"bias_all":("C",{"ibias_500na"},None,0),
              "net1_all":("C",{"net1"},None,0),"vout_all":("C",{"vout"},None,0),
              "supply_gnd":("C",{"vdd"},{"gnd"},0),"vcm_all":("C",{"vcm"},None,0),
              "ground_R":("R",{"gnd"},None,0),"supply_R":("R",{"vdd"},None,0),
              "both_R":("R",{"vdd","gnd"},None,0),"bias_R":("R",{"ibias_500na"},None,0),
              "all_layout_C":("C",{"*"},None,0),"half_layout_C":("C",{"*"},None,.5),
              "ground_all_C":("C",{"gnd"},None,0),
              "output_stage_C":("C",{"out_s1","vout","net1"},None,0),
              "bias_side_C":("C",{"vcm","vdiode_n","ibias_500na"},None,0),
              "signal_side_C":("C",{"out_s1","vout","net1","vcm","vdiode_n","ibias_500na","vin_p","vin_n"},None,0)})

SPECS.update({"bias_"+net:("C",{"ibias_500na"},{net},0)
              for net in ("vdd","vout","gnd","vcm","net1","vin_p","vin_n","vdiode_n")})
SPECS["bias_half"] = ("C",{"ibias_500na"},None,.5)
SPECS["bias_vdd_half"] = ("C",{"ibias_500na"},{"vdd"},.5)
SPECS["bias_vout_half"] = ("C",{"ibias_500na"},{"vout"},.5)


def perturb(lines,spec):
    kind,first,second,scale=spec
    changed=[]
    if kind=="R":
        changed=[line for line in lines if line.startswith("R")
                 and (w:=line.split()) and family(w[1])==family(w[2]) and family(w[1]) in first]
        return short_resistors(lines,first),changed
    result=[]
    for line in lines:
        if first and line.startswith("C"):
            name,a,b,value=line.split()
            a,b=family(a),family(b)
            if "*" in first or (a in first and (second is None or b in second)) or (b in first and (second is None or a in second)):
                changed.append(line)
                if scale==0:
                    continue
                suffix=value[-1] if value[-1].isalpha() else ""
                number=float(value[:-1] if suffix else value)
                line=f"{name} {line.split()[1]} {line.split()[2]} {number*scale:.12g}{suffix}"
        result.append(line)
    return result,changed


def probe(root,name,temperature,model,vdd):
    out=root/f"{model}_{temperature}_{vdd:.2f}"/name
    out.mkdir(parents=True,exist_ok=True)
    spec=SPECS[name]
    rows,changed=perturb(core("E"),spec)
    if (out/"complete.json").exists():
        return
    (out/"changed_elements.json").write_text(json.dumps(changed,indent=2)+"\n")
    lines=[f"OTA diagnostic {name}",*model_include(model),f".temp {temperature}",
           f".subckt {CELL} {PINS}",*rows,f".ends {CELL}"]
    for prefix in ("ac","ps"):
        p=prefix
        n=f"inminus_{p}" if p=="ac" else f"out_{p}"
        lines += [f"X{p} vd_{p} bias_{p} out_{p} inplus_{p} {n} 0 {CELL}",
                  f"Vd{p} vd_{p} 0 DC {vdd} AC {int(p=='ps')}",f"I{p} bias_{p} 0 500n",
                  f"Vp{p} inplus_{p} 0 DC .6 AC {int(p=='ac')}",f"Cload{p} out_{p} 0 2p"]
    lines += ["Lfb inminus_ac out_ac 1G","Cfb inminus_ac 0 1",".control","set wr_singlescale",
              "set wr_vecnames","set numdgt=12"]
    for load in (2,4):
        lines += [f"alter Cloadac {load}p",f"alter Cloadps {load}p","ac dec 200 1 100Meg",
                  "let av=v(out_ac)/(v(inplus_ac)-v(inminus_ac))",
                  f"wrdata gain_{load}.dat db(av) (180/pi)*cph(av)",
                  f"wrdata psrr_{load}.dat -db(v(out_ps)/v(vd_ps))"]
    (out/"bench.spice").write_text("\n".join([*lines,"quit",".endc",".end",""]))
    simulate(out)
    for load in (2,4):
        for kind in ("gain","psrr"):
            assert len((out/f"{kind}_{load}.dat").read_text().splitlines())==1602
    (out/"complete.json").write_text(json.dumps({"changed":len(changed)},indent=2)+"\n")


def sense_output(rows):
    edited, groups = [], {"p":[],"n":[],"m":[]}
    for line in rows:
        words=line.split()
        if line.startswith("X") and "Vout" in words[1:4]:
            grouping="p" if "pfet_01v8" in line else "n" if "nfet_01v8" in line else "m"
            name="vslew"+words[0][1:]
            idx=words.index("Vout")
            words[idx]=name+"_terminal"
            edited.append(f"{name} Vout {words[idx]} 0")
            groups[grouping].append(f"i(v.x1.{name})")
            line=" ".join(words)
        edited.append(line)
    assert [len(groups[g]) for g in ("p","n","m")]==[6,2,1]
    return edited, groups


def psrr_phasors(out):
    out.mkdir(parents=True,exist_ok=True)
    if (out/"complete.json").exists():
        return
    rows=core("E")
    branches=[row.split() for row in rows if row.startswith("C") and
              ({family(n) for n in row.split()[1:3]} & {"ibias_500na","out_s1","vout"})]
    mapping={"vdd":"VDD","ibias_500na":"ibias_500nA","gnd":"0","vout":"Vout","vin_p":"Vin_P","vin_n":"Vout"}
    nets=sorted({n for _,a,b,_ in branches for n in (a,b)})
    nodes=[mapping.get(n.lower(),f"x1.{n}") for n in nets if n.lower()!="gnd"]
    observed=[n for n in nets if n.lower()!="gnd"]
    lines=["OTA PSRR complex edge drives",*model_include("tt"),".temp 27",
           f".subckt {CELL} {PINS}",*rows,f".ends {CELL}",
           f"X1 VDD ibias_500nA Vout Vin_P Vout 0 {CELL}",
           "Vdd VDD 0 dc 1.8 ac 1","IBIAS ibias_500nA 0 500n","CL Vout 0 4p",
           "Vin Vin_P 0 DC .6", ".control","set wr_singlescale","set wr_vecnames","set numdgt=12",
           "ac lin 2 1Meg 1.01Meg","wrdata phasors.dat "+" ".join(f"v({n})" for n in nodes),
           "quit",".endc",".end",""]
    (out/"bench.spice").write_text("\n".join(lines))
    (out/"mapping.json").write_text(json.dumps({"nodes":observed,"branches":branches},indent=2)+"\n")
    simulate(out)
    assert (out/"phasors.dat").is_file()
    (out/"complete.json").write_text("{}\n")



def dc_probe(root,name):
    out=root/name
    out.mkdir(parents=True,exist_ok=True)
    if (out/"complete.json").exists():
        return
    rows,_=perturb(core("E"),SPECS[name])
    lines=[f"OTA DC plateau {name}",*model_include("tt"),".temp 27",
           f".subckt {CELL} {PINS}",*rows,f".ends {CELL}",
           f"X1 VDD ibias_500nA Vout Vin_P Vin_N 0 {CELL}",
           "Vdd VDD 0 1.8","IBIAS ibias_500nA 0 500n","CL Vout 0 4p",
           "Vin Vin_P 0 DC .6 AC 1","LFB Vin_N Vout 1e15","CFB Vin_N 0 1",
           ".control","set wr_singlescale","set wr_vecnames","set numdgt=12",
           "op","print v(Vout)","print -i(Vdd)","print v(ibias_500nA)",
           "ac lin 3 .05 .15","let av=v(Vout)/(v(Vin_P)-v(Vin_N))",
           "wrdata dc.dat db(av) (180/pi)*cph(av)","quit",".endc",".end",""]
    (out/"bench.spice").write_text("\n".join(lines))
    simulate(out)
    assert len((out/"dc.dat").read_text().splitlines())==4
    (out/"complete.json").write_text("{}\n")



def transient(root,view,corner,temp,vdd,load):
    out=root/f"{corner}_{temp}_{vdd:.2f}_{load}p"/view
    out.mkdir(parents=True,exist_ok=True)
    if (out/"complete.json").exists():
        return
    instrument = corner=="tt" and temp==27 and view in {"C","D"}
    rows,groups = sense_output(core(view)) if instrument else (core(view),{})
    lines=[f"OTA timestep convergence {view}",*model_include(corner),f".temp {temp}",
           f".subckt {CELL} {PINS}",*rows,f".ends {CELL}",
           f"X1 VDD ibias_500nA Vout Vin_P Vout 0 {CELL}",
           f"Vdd VDD 0 {vdd}","IBIAS ibias_500nA 0 500n",f"CL Vout 0 {load}p",
           "Vin Vin_P 0 PULSE(.45 .75 5u 1n 1n 10u 20u)",
           ".control","set wr_singlescale","set wr_vecnames","set numdgt=12"]
    for step in (10,2):
        lines += [f"tran {step}n 20u",f"wrdata tran_{step}ns.dat v(Vin_P) v(Vout)"]
        if instrument:
            lines += [f"let into_{g}="+ "+".join(terms) for g,terms in groups.items()]
            lines.append(f"wrdata branch_{step}ns.dat into_p into_n into_m v(x1.out_s1) v(x1.net1)")
    (out/"bench.spice").write_text("\n".join([*lines,"quit",".endc",".end",""]))
    simulate(out,timeout=420)
    (out/"complete.json").write_text("{}\n")


def prepare(root,output):
    output.mkdir(parents=True,exist_ok=True)
    tasks=[]
    cases=[("tt",27,1.8,list(SPECS)),
           ("sf",-40,1.98,["E_baseline","out_all","out_half","out_miller","out_body","out_vin_p","out_substrate"])]
    for corner,temp,vdd,names in cases:
        for name in names:
            if (root/f"{corner}_{temp}_{vdd:.2f}"/name/"complete.json").exists():
                continue
            tasks.append(dict(stage="AC and PSRR diagnostics",activity=f"{corner} {temp} C {vdd} V {name}",command=[
               "/home/guillaume/eda/bin/iic-run","python3","scripts/probe_ota_post_layout.py","probe",
               str(root),name,str(temp),corner,str(vdd)]))
    (output/"tasks.json").write_text(json.dumps(tasks,indent=2)+"\n")


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    sub=p.add_subparsers(dest="action",required=True)
    prep=sub.add_parser("prepare")
    prep.add_argument("root",type=Path)
    prep.add_argument("output",type=Path)
    run=sub.add_parser("probe")
    run.add_argument("root",type=Path)
    run.add_argument("name",choices=SPECS)
    run.add_argument("temp",type=int)
    run.add_argument("corner")
    run.add_argument("vdd",type=float)
    dc=sub.add_parser("dc")
    dc.add_argument("root",type=Path)
    dc.add_argument("name",choices=("E_baseline","ground_R","supply_R","both_R"))
    phase=sub.add_parser("phasors")
    phase.add_argument("root",type=Path)
    tr=sub.add_parser("transient")
    tr.add_argument("root",type=Path)
    tr.add_argument("view",choices=("B","C","D","E"))
    tr.add_argument("corner")
    tr.add_argument("temp",type=int)
    tr.add_argument("vdd",type=float)
    tr.add_argument("load",type=int)
    a=p.parse_args()
    if a.action=="prepare":
        prepare(a.root,a.output)
    elif a.action=="probe":
        probe(a.root,a.name,a.temp,a.corner,a.vdd)
    elif a.action=="dc":
        dc_probe(a.root,a.name)
    elif a.action=="phasors":
        psrr_phasors(a.root)
    else:
        transient(a.root,a.view,a.corner,a.temp,a.vdd,a.load)
