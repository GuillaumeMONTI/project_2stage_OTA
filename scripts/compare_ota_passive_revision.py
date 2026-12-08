"""Paired schematic-only OTA comparison for the approved passive evaluation."""

import argparse
from concurrent.futures import ThreadPoolExecutor
import csv
from copy import deepcopy
from decimal import Decimal
from hashlib import sha256
from itertools import product
import json
from math import log10
import os
from pathlib import Path
import re
import sys
from tempfile import mkdtemp

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"layout/scripts"))
from eda_tools import run
from schematic_input import DESIGN, SCHEMATIC, export_ota, inventory
from xschem_matching import canonical_export, check_and_write

APPROVAL = ROOT/"work/layout/floorplan-exploration/cooptimized-npqji87a/proposal.json"
ANNOTATED = ROOT/"work/layout/matching/ota-vjq5tlvw/annotated"/SCHEMATIC.name
MATCHING = ROOT/"layout/constraints/ota_matching.json"
SIM = ROOT/"dfii/project_2stage_OTA_sim"
CORNERS = [("TT","tt",27,1.8), ("SS","ss",125,1.62),
           ("FNSP","fs",125,1.62), ("SNFP","sf",-40,1.98)]
EXACT_UPDATES = {"CMILLER":{"w":"21","l":"17.19"}, "RMILLER":{"l":"31.49"}}


def replace_once(text, expression, replacement):
    new, n = re.subn(expression,replacement,text,flags=re.MULTILINE)
    if n != 1:
        raise ValueError(f"Expected exactly one replacement for {expression!r}, found {n}")
    return new


def prepare_schematic(out):
    base = out/"baseline"
    revision = out/"revised"
    base.mkdir()
    revision.mkdir()
    approval = json.loads(APPROVAL.read_text())
    if sha256(SCHEMATIC.read_bytes()).hexdigest() != approval["frozen_schematic_sha256"]:
        raise ValueError("Frozen schematic hash mismatch")
    if approval["CMILLER"]["proposed_wl_um"] != [21,17.19] or approval["RMILLER"]["proposed_effective_wl_um"] != [.35,31.49]:
        raise ValueError("Passive proposal drift")
    source = ANNOTATED.read_text()
    source = replace_once(source,r"(name=CMILLER[^\n]*?\b)W=19 L=19\b",r"\g<1>W=21.00 L=17.19")
    source = replace_once(source,r"(name=RMILLER\s+L=)31\.5\b",r"\g<1>31.49")
    # The folded generator inputs are physical intent. The schematic uses
    # the effective length emitted by the qualified resistor coupon.
    source += ('T {RMILLER evaluation: native 2-leg fold, W=0.35 um, generator legs 15.08 um, '
               'effective extracted L=31.49 um} 715 -205 0 0 0.18 0.18 {}\n')
    schematic = revision/SCHEMATIC.name
    schematic.write_text(source)
    schematic.with_suffix(".sym").write_bytes(SCHEMATIC.with_suffix(".sym").read_bytes())
    ref = export_ota(base)
    rev = export_ota(revision,schematic)
    ports, devices = inventory(ref)
    new_ports,new_devices = inventory(rev)
    expected = deepcopy(devices)
    for dev,updates in EXACT_UPDATES.items():
        expected[dev]["parameters"].update(updates)
    normalized = deepcopy(new_devices)
    for dev,updates in EXACT_UPDATES.items():
        for key,value in updates.items():
            if Decimal(normalized[dev]["parameters"][key]) != Decimal(value):
                raise ValueError(f"Unexpected {dev} {key}")
            normalized[dev]["parameters"][key] = value
    if ports != new_ports or normalized != expected:
        raise ValueError("Export changed connectivity, ports, models or unapproved device properties")
    canonical = canonical_export(rev)
    canonical = replace_once(canonical,r"^(XCMILLER .*?\bW=)21(?:\.0+)? (L=)17\.19\b",r"\g<1>19 \g<2>19")
    canonical = replace_once(canonical,r"^(XRMILLER .*?\bL=)31\.49\b",r"\g<1>31.5")
    if canonical != canonical_export(ref):
        raise ValueError("Export differs beyond two approved passive records")
    check_and_write(schematic,rev,json.loads(MATCHING.read_text()),revision/"matching_manifest.json")
    (revision/"passive_realization.json").write_text(json.dumps({
        "scope":"schematic electrical evaluation only",
        "CMILLER":approval["CMILLER"],"RMILLER":approval["RMILLER"],
        "approved_netlist_delta":EXACT_UPDATES,"unchanged_active_instances":8,
        "ordered_ports":ports},indent=2)+"\n")
    return expected


def fresh_bench(out,name):
    directory = out/"testbenches"
    directory.mkdir(exist_ok=True)
    env = dict(os.environ,IP_PATH=str(ROOT),DESIGN_LIB=str(DESIGN),SIM_LIB=str(SIM))
    run(["xschem","-n","-q","-x","-s","--rcfile",ROOT/"scripts/xschemrc",
         "-o",directory,SIM/f"{name}.sch"],directory,f"{name}.log",env)
    fresh = directory/f"{name}.spice"
    published = ROOT/"work"/fresh.name
    def electrical_bench(path):
        return re.sub(r"(?m)^(\* expanding\s+symbol:\s+)\S*/([^/\s]+\.sym)(\s+# of pins=\d+)$",
                      r"\1\2\3",canonical_export(path))
    dut_pattern = r"(?ms)^\.subckt ota_2stage_transistor\b.*?^\.ends(?: ota_2stage_transistor)?[ \t]*$"
    fresh_text,old_text = electrical_bench(fresh),electrical_bench(published)
    if fresh_text != old_text:
        if not name.endswith("_dc") or re.sub(dut_pattern,"<DUT>",fresh_text)!=re.sub(dut_pattern,"<DUT>",old_text):
            raise ValueError(f"Fresh {name} differs from archived testbench")
        (directory/"dc_archive_note.txt").write_text(
            "Archived DC deck contains historical active and passive values. Fresh and archived "
            "bench circuitry and control statements match after separating the embedded DUT.\n")
    standalone = out/"baseline"/f"{SCHEMATIC.stem}.spice"
    ref = re.search(dut_pattern.replace(r"^\.subckt",r"^(?:\*\*)?\.subckt").replace(
        r"^\.ends",r"^(?:\*\*)?\.ends"),canonical_export(standalone))
    observed = re.search(dut_pattern,fresh_text)
    if ref is None or observed is None or ref[0].replace("**.subckt",".subckt").replace("**.ends",".ends").removesuffix(
            " "+SCHEMATIC.stem) != observed[0].removesuffix(" "+SCHEMATIC.stem):
        raise ValueError(f"{name} embedded DUT differs from fresh frozen standalone export")
    return fresh.read_text()


def case_deck(text,case,load,revised,ac):
    _,corner,temperature,vdd = case
    text = replace_once(text,r"^(\.lib\s+\S*sky130\.lib\.spice\s+)\S+",rf"\g<1>{corner}")
    text = replace_once(text,r"^V1\s+VDD\s+0\s+.*$",f"V1 VDD 0 {vdd:g}")
    text = replace_once(text,r"^(CL\s+Vout\s+0\s+)\S+",rf"\g<1>{load:g}p")
    text = replace_once(text,r"^\.end[ \t]*$",f".temp {temperature}\n.end")
    if revised:
        text = replace_once(text,r"^(XCMILLER .*?\bW=)19 (L=)19\b",r"\g<1>21.00 \g<2>17.19")
        text = replace_once(text,r"^(XRMILLER .*?\bL=)31\.5\b",r"\g<1>31.49")
    if ac:
        control = """.control
set numdgt=15
set wr_singlescale
set wr_vecnames
op
let pvt_iq = -i(V1)
let pvt_vout = v(Vout)
print pvt_iq pvt_vout
ac dec 200 1 100Meg
let vid = v(Vin_P)-v(Vin_N)
let aol = v(Vout)/vid
let gain_db = db(aol)
let phase_deg = 180/PI*cph(aol)
let rz_fraction = (v(x1.net1)-v(Vout))/(v(x1.out_s1)-v(Vout))
let rz_mag = mag(rz_fraction)
let rz_phase = 180/PI*cph(rz_fraction)
wrdata ac.dat gain_db phase_deg rz_mag rz_phase
quit
.endc"""
        return replace_once(text,r"(?s)^\.control\b.*?^\.endc\s*",control+"\n")
    return replace_once(
        replace_once(text,r"^\.control[ \t]*$",".control\nset numdgt=15"),
        r"^\.endc[ \t]*$","let pvt_iq = -i(V1)\nprint pvt_iq v(x1.net1)\nquit\n.endc")


def scalars(log):
    return {key.lower():float(value) for key,value in re.findall(
        r"(?m)^[ \t]*([A-Za-z][\w.()]+)\s*=\s*([-+\d.]+(?:e[-+]?\d+)?)[ \t]*$",
        log,re.IGNORECASE)}


def between(a,b,c,threshold):
    # Same crossing method as the PVT flow: interpolate on log frequency.
    fraction = (threshold-a[c])/(b[c]-a[c])
    return (10**(log10(a[0])+fraction*(log10(b[0])-log10(a[0]))),
            [u+fraction*(v-u) for u,v in zip(a[1:],b[1:])])


def ac_metrics(path):
    rows = [list(map(float,line.split())) for line in path.read_text().splitlines()[1:] if line.strip()]
    unity = [(a,b) for a,b in zip(rows,rows[1:]) if a[1]>=0>b[1]]
    phase180 = [(a,b) for a,b in zip(rows,rows[1:]) if a[2]>-180>=b[2]]
    if not unity or not phase180:
        raise ValueError(f"Missing unity or phase crossing in {path}")
    ugf,at_unity = between(*unity[0],1,0)
    f180,at_180 = between(*phase180[0],2,-180)
    a,b = next((a,b) for a,b in zip(rows,rows[1:]) if a[0]<=1e6<b[0])
    _,at_mhz = between([a[0],log10(a[0]),*a[1:]],
                       [b[0],log10(b[0]),*b[1:]],1,6)
    return {"gain_db":rows[0][1],"ugf_hz":ugf,"pm_deg":180+at_unity[1],
            "gm_db":-at_180[0],"f180_hz":f180,"rz_fraction_1mhz":at_mhz[3],
            "rz_phase_1mhz_deg":at_mhz[4],"unity_crossings":len(unity),"phase_crossings":len(phase180)}


def write_comparison(out,rows):
    fields = ("corner","temperature_C","vdd_V","load_pF","bench","metric",
              "baseline","revised","delta","delta_percent")
    with (out/"comparison.csv").open("w",newline="") as stream:
        writer=csv.DictWriter(stream,fieldnames=fields)
        writer.writeheader()
        for row in rows:
            for bench in ("ac","dc"):
                for key,base in row["baseline"][bench].items():
                    revised=row["revised"][bench][key]
                    writer.writerow(dict(corner=row["corner"],temperature_C=row["temperature_C"],
                                         vdd_V=row["vdd_V"],load_pF=row["load_pF"],bench=bench,metric=key,
                                         baseline=base,revised=revised,delta=revised-base,
                                         delta_percent=(100*(10**((revised-base)/20)-1) if key in {"gain_db","gm_db"}
                                                        else 100*(revised-base)/abs(base) if base else "")))


def measure_case(out,benches,case,load,version):
    name = case[0]
    case_dir=out/f"{name}-{load}pF"/version
    case_dir.mkdir(parents=True,exist_ok=True)
    data={}
    for bench,text in benches.items():
        deck=case_dir/f"{bench}.spice"
        log_path=case_dir/f"{bench}.log"
        rendered=case_deck(text,case,load,version=="revised",bench=="ac")
        if not (deck.exists() and deck.read_text()==rendered and log_path.exists()
                and re.search(r"ngspice-.* done",log_path.read_text())
                and (bench=="dc" or (case_dir/"ac.dat").exists())):
            deck.write_text(rendered)
            run(["ngspice","-b",deck.name],case_dir,f"{bench}.log")
        log=log_path.read_text()
        if re.search(r"(?im)^(?:Error|Fatal error):",log):
            raise RuntimeError(f"Simulator error in {log_path}")
        numbers=scalars(log)
        if bench=="ac":
            data[bench]=dict(ac_metrics(case_dir/"ac.dat"),iq_A=numbers["pvt_iq"],
                             op_vout_V=numbers["pvt_vout"])
        else:
            required=("v(vout)","v(x1.out_s1)","v(x1.vdiode_n)","v(x1.vcm)",
                      "v(ibias_500na)","v(x1.net1)","pvt_iq","gm_n2")
            if not set(required)<=numbers.keys():
                raise ValueError(f"Missing DC data {set(required)-numbers.keys()}: {case_dir}")
            data[bench]=numbers
    print(f"{name} {load} pF {version} complete",flush=True)
    return data


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--resume-reviewed-run",type=Path)
    args=parser.parse_args()
    root=ROOT/"work"/"ota-passive-evaluation"
    root.mkdir(exist_ok=True,parents=True)
    out=args.resume_reviewed_run.resolve() if args.resume_reviewed_run else Path(mkdtemp(prefix="run-",dir=root))
    print(out,flush=True)
    if args.resume_reviewed_run:
        # Resume only a run whose standalone exports and fresh bench comparison are established.
        (out/"revised/matching_manifest.json").stat()
        (out/"testbenches/dc_archive_note.txt").stat()
        benches={name:(out/"testbenches"/f"tb_ota_2stage_{name}.spice").read_text() for name in ("ac","dc")}
    else:
        prepare_schematic(out)
        benches={name:fresh_bench(out,f"tb_ota_2stage_{name}") for name in ("ac","dc")}
    cases=list(product(CORNERS,(2,4)))
    rows=[]
    with ThreadPoolExecutor(max_workers=4) as pool:
        futures={(case,load,version):pool.submit(measure_case,out,benches,case,load,version)
                 for case,load in cases for version in ("baseline","revised")}
        for case,load in cases:
            name,model,temp,vdd=case
            row=dict(corner=name,model_corner=model,temperature_C=temp,vdd_V=vdd,load_pF=load)
            for version in ("baseline","revised"):
                row[version]=futures[case,load,version].result()
            if any(set(row["baseline"][b])!=set(row["revised"][b]) for b in benches):
                raise ValueError("Paired measurement sets differ")
            rows.append(row)
    write_comparison(out,rows)
    model_file=Path(os.environ["PDKPATH"])/"libs.tech/ngspice/sky130.lib.spice"
    (out/"results.json").write_text(json.dumps({"scope":"schematic-only, paired, no MC or extracted parasitics",
        "model_library":str(model_file),"model_library_sha256":sha256(model_file.read_bytes()).hexdigest(),
        "pdk_resolved_path":str(Path(os.environ["PDKPATH"]).resolve()),
        "simulator":os.popen("ngspice --version").read().splitlines()[:9],
        "rows":rows},indent=2)+"\n")
    print(f"{len(rows)} paired PVT/load cases complete")


if __name__=="__main__":
    main()
