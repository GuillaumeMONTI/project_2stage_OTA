"""Resumable AC-only post-layout PVT and scoped parasitic probes."""
import argparse
import fcntl
from itertools import product
import json
from pathlib import Path
import re
import subprocess

from characterize_ota_layout import (
    CELL, LIBRARY, PEX, PINS, ROOT, block, family,
    normalized_schematic, REF,
)
from pvt_config import PROCESS_CORNERS, TEMPERATURES_C, SUPPLIES_V
from run_ota_dual_reference_pvt import measures

RUN = Path("work/post-layout/ac-pvt-16s5hakz")
ARCHIVE = Path("work/ota-passive-evaluation/ac-pvt-dbd6hmvt/results.json")
MODEL_MAP = dict(PROCESS_CORNERS)
from spice_consistency import assert_consistent

CORE = {"B": REF/"revised/ota_2stage_transistor.spice",
        "C": PEX/"devices_only.spice", "D": PEX/"coupling_only.spice",
        "E": PEX/"distributed_rc.spice",
        "F": ROOT/"work/post-layout/review-16s5hakz/F.spice"}
NODES = {"out_s1","vdiode_n","vcm","net1","ibias_500na","vdd","gnd","vout","vin_p","vin_n"}


def model_include(model):
    """Use exact device files and shared parameters from this installed corner."""
    root = Path(LIBRARY).parent
    original = (root/"corners"/f"{model}.spice")
    active = [line.split('"')[1] for line in original.read_text().splitlines()
              if re.match(r'^\.include .*__(?:nfet|pfet)_01v8__',line)]
    if len(active) != 4:
        raise ValueError(f"Unqualified device include set in {original}")
    paths = [(original.parent/p).resolve() for p in active]
    paths += [root/name for name in ("all.spice","r+c/res_typical__cap_typical.spice",
                                     "r+c/res_typical__cap_typical__lin.spice")]
    if not all(p.is_file() for p in paths):
        raise ValueError("Incomplete installed SKY130 model set")
    return [".param mc_mm_switch=0", ".param mc_pr_switch=0", *(f'.include "{p}"' for p in paths)]


def core(view):
    return normalized_schematic(CORE[view]) if view=="B" else block(CORE[view])


def op_probes(view, rows):
    x = "x"+view.lower()
    result=[f"print v(o{view})",f"print -i(vd{view})",f"print v(b{view})"]
    seen = set()
    for line in rows:
        words=line.lower().split()
        if not words or not words[0].startswith("x"):
            continue
        model=next((m for m in words if "fet_01v8" in m),None)
        if not model or len(set(map(family,words[1:5])))==1:
            continue
        transistor=f"@m.{x}.{words[0]}.m{model}"
        result.append("print "+" ".join(f"{transistor}[{p}]" for p in
                    ("id","gm","gds","vgs","vds","vdsat","vth","cgg","cgd","cgs","cdd")))
        seen.update(n for n in words[1:5] if family(n) in NODES and n not in PINS.lower().split())
    result.extend(f"print v({x}.{n})" for n in sorted(seen))
    return result


def make_pvt(corner, temp, supply, views):
    lines=["OTA AC-only PVT",*model_include(MODEL_MAP[corner]),f".temp {temp}"]
    controls=["set wr_singlescale","set wr_vecnames","set numdgt=12","op"]
    if "F" in views:
        model=CORE["F"].read_text().split(f".subckt {CELL}")[0]
        lines.append(model)
    for view in views:
        rows=core(view)
        lines += [f".subckt core{view} {PINS}",*rows,f".ends core{view}",
                  f"X{view} vd{view} b{view} o{view} inplus_{view} inminus_{view} 0 core{view}",
                  f"Vd{view} vd{view} 0 {supply}",f"Ibias{view} b{view} 0 500n",
                  f"Vp{view} inplus_{view} 0 DC .6 AC 1",f"Lfb{view} inminus_{view} o{view} 1G",
                  f"Cfb{view} inminus_{view} 0 1",f"Cload{view} o{view} 0 2p"]
        controls.extend(op_probes(view,rows))
    for load in (2,4):
        for view in views:
            controls.append(f"alter Cload{view} {load}p")
        controls += ["ac dec 200 1 100Meg",*trace_controls(views,"ac",load)]
    for view in views:
        controls.append(f"alter Lfb{view} 1e15")
    controls += ["ac lin 3 .05 .15",*trace_controls(views,"dc",0)]
    text = "\n".join([*lines,".control",*controls,"quit",".endc",".end",""])
    for view in views:
        assert_consistent(CORE[view].read_text(), text, CELL, f"core{view}")
    return text


def trace_controls(views, kind, load):
    lines=[]
    for view in views:
        lines += [f"let av{view}=v(o{view})/(v(inplus_{view})-v(inminus_{view}))",
                  f"let mag{view}=db(av{view})", f"let ph{view}=180/pi*cph(av{view})",
                  f"wrdata {kind}_{view}_{load}.dat mag{view} ph{view}"]
    return lines


def read_trace(path):
    rows=[list(map(float,row.split())) for row in path.read_text().splitlines()[1:] if row.strip()]
    return rows


def results(directory, views, corner,temp,supply):
    rows=[]
    log=(directory/"ngspice.log").read_text()
    logged={key.lower():float(value) for key,value in re.findall(
            r"(?m)^(\S+)\s*=\s*([-+]?[\d.]+(?:e[-+]?\d+)?)\s*$",log,re.I)}
    for view in views:
        dc=read_trace(directory/f"dc_{view}_0.dat")
        name=view.lower()
        state={k:v for k,v in logged.items() if f".x{name}." in k or k.startswith(f"v(x{name}.")}
        op={k:logged[label] for k,label in (("current_A",f"-i(vd{name})"),
               ("vout_V",f"v(o{name})"),("bias_V",f"v(b{name})"))}
        if not any(k.startswith("@m.") and k.endswith("[gm]") for k in state):
            raise ValueError(f"Missing device operating-point probes for {view}")
        if len(dc)!=3 or max(row[1] for row in dc)-min(row[1] for row in dc)>.025:
            raise ValueError(f"No valid DC-limit plateau for {view}: {dc}")
        for load in (2,4):
            trace=read_trace(directory/f"ac_{view}_{load}.dat")
            if len(trace)!=1601 or abs(trace[-1][0]-1e8)>1:
                raise ValueError("Missing or incomplete AC trace")
            rows.append(dict(reference=view,corner=corner,temperature_C=temp,vdd_V=supply,
                       load_pF=load,dc_gain_dB=dc[0][1],**op,**measures(trace)))
        (directory/f"op_{view}.json").write_text(json.dumps({**op,**state},indent=2)+"\n")
    return rows


def run_case(root, stage, corner,temp,supply):
    views=("B","C","D","E") if stage=="matrix" else ("F",)
    base=root/stage/f"{corner}_{temp}_{supply:.2f}"
    base.mkdir(parents=True,exist_ok=True)
    with (base/"case.lock").open("a") as lock:
        fcntl.flock(lock,fcntl.LOCK_EX)
        checkpoint=base/"result.json"
        if checkpoint.is_file():
            print(f"Saved result reused: {checkpoint}",flush=True)
            return
        from tempfile import mkdtemp
        directory=Path(mkdtemp(prefix="attempt-",dir=base))
        (directory/"bench.spice").write_text(make_pvt(corner,temp,supply,views))
        simulate(directory)
        source=results(directory,views,corner,temp,supply)
        scratch=checkpoint.with_suffix(".tmp")
        scratch.write_text(json.dumps({"attempt":directory.name,"rows":source},indent=2)+"\n")
        scratch.replace(checkpoint)


def simulate(directory,timeout=180):
    log=directory/"ngspice.log"
    print(f"EDA tool ngspice | {log}",flush=True)
    with log.open("w") as stream:
        result=subprocess.run(["ngspice","-b","bench.spice"],cwd=directory,stdout=stream,
                              stderr=subprocess.STDOUT,timeout=timeout,check=False)
    if result.returncode or re.search(r"(?im)^\s*(?:fatal|error):",log.read_text()):
        raise RuntimeError(f"ngspice failed: {log}")


def prepare(root, stage, output):
    if stage=="matrix":
        cases=[(corner,t,v) for (corner,_),t,v in product(PROCESS_CORNERS,TEMPERATURES_C,SUPPLIES_V)]
    else:
        rows=[r for r in load_checkpoints(root,"matrix") if r["reference"]=="E"]
        if len(rows)!=90:
            raise ValueError("Require complete E matrix before selecting limiting conditions")
        metrics=("GM_min_dB","PM_min_deg","UGF_Hz","dc_gain_dB")
        critical=[min((r for r in rows if r["load_pF"]==l),key=lambda r:r[k] if r[k] is not None else float("inf"))
                  for l,k in product((2,4),metrics)]
        critical += [r for r in rows if r["temperature_C"]==-40 and r["corner"]=="SNFP"]
        cases=sorted({(r["corner"],r["temperature_C"],r["vdd_V"]) for r in critical})
    tasks=[]
    cached=[]
    for corner,t,v in cases:
        tag=f"{corner}_{t}_{v:.2f}"
        if (root/stage/tag/"result.json").exists():
            cached.append(tag)
            continue
        tasks.append(dict(stage=f"AC PVT {stage}",activity=tag,command=[
           "/home/guillaume/eda/bin/iic-run","python3","scripts/run_ota_post_layout_pvt.py","case",
           str(root),stage,corner,str(t),str(v)]))
    output.mkdir(parents=True,exist_ok=True)
    (output/"tasks.json").write_text(json.dumps(tasks,indent=2)+"\n")
    (output/"reused_checkpoints.json").write_text(json.dumps(cached,indent=2)+"\n")


def load_checkpoints(root, stage):
    return [r for path in sorted((root/stage).glob("*/result.json"))
            for r in json.loads(path.read_text())["rows"]]


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    sub=parser.add_subparsers(dest="action",required=True)
    prep=sub.add_parser("prepare")
    prep.add_argument("root",type=Path)
    prep.add_argument("stage",choices=("matrix","limits"))
    prep.add_argument("output",type=Path)
    call=sub.add_parser("case")
    call.add_argument("root",type=Path)
    call.add_argument("stage",choices=("matrix","limits"))
    call.add_argument("corner",choices=MODEL_MAP)
    call.add_argument("temp",type=int)
    call.add_argument("supply",type=float)
    args=parser.parse_args()
    if args.action=="prepare":
        prepare(args.root,args.stage,args.output)
    else:
        run_case(args.root,args.stage,args.corner,args.temp,args.supply)
