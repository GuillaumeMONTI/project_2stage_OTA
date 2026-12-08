"""Measure pair-specific PSRR on topology-validated extracted capacitances."""
import argparse
import json
import os
from pathlib import Path
from tempfile import mkdtemp

from characterize_ota_layout import CELL, PINS, block
from run_ota_post_layout_pvt import model_include, simulate
from requalify_ota_compensation import write

PHY=Path("work/layout/ota_approved_implementation/compensation-C-local1/route-spacing-repair")
BIAS="ibias_500nA"
PAIRS=[("VDD","Vout"),("GND","Vout"),("VDD","out_s1"),("GND","out_s1"),
       (BIAS,"Vout"),(BIAS,"VDD"),(BIAS,"GND"),(BIAS,"VCM"),("VCM","Vout"),("VCM","out_s1")]
SCOPES={f"{a}--{b}":[(a,b)] for a,b in PAIRS}
SCOPES.update(base=[],bias=[PAIRS[i] for i in (4,6,7)],supply_output=PAIRS[:2],first_stage=PAIRS[2:4]+PAIRS[-1:])


def run(root,scope):
    os.environ.update(OMP_NUM_THREADS="1",OMP_THREAD_LIMIT="1")
    out=root/"psrr"/scope
    out.mkdir(exist_ok=True,parents=True)
    if (out/"result.json").exists():
        return
    inventory=json.loads((root/"inventory/route-spacing-repair/distributed_rc/inventory.json").read_text())
    pairs=set(map(frozenset,SCOPES[scope]))
    matches={e["element"]:e for e in inventory["elements"] if e["kind"]!="resistance"
             and frozenset((e["net_a"],e["net_b"])) in pairs}
    core=[]
    for line in block(PHY/"pex-diagnostic/distributed_rc.spice"):
        words=line.split()
        if words and words[0] in matches:
            words[3]=f"{matches[words[0]]['value_SI']*.5:.12g}"
            line=" ".join(words)
        core.append(line)
    op=Path("work/post-layout/compensation-C/route-spacing-repair/matrix/TT_27_1.80/result.json")
    bias=next(r["bias_V"] for r in json.loads(op.read_text())["rows"] if r["reference"]=="E")
    cases=(("ideal",1e15,0),("fixed100k",1e5,0),("fixed1M",1e6,0),("fixed10M",1e7,0),
           ("track100k",1e5,1),("track1M",1e6,1),("track10M",1e7,1))
    commands=[".control","set num_threads=1","set wr_singlescale","set wr_vecnames","set numdgt=12"]
    for tag,r,t in cases:
        commands += [f"alter Rsource {r:g}",f"alter @Vref[acmag] = {t}",
                     "ac dec 60 1k 100Meg",f"wrdata {tag}.dat -db(v(out)/v(vdd))"]
    deck=["PSRR one physical coupling perturbation",*model_include("tt"),".temp 27",
          f".subckt {CELL} {PINS}",*core,f".ends {CELL}",
          f"X1 vdd bias out in out 0 {CELL}", "Vsup vdd 0 dc 1.8 ac 1","Vin in 0 .6","Ibias bias 0 500n",
          "Rsource bias ref 1e15",f"Vref ref 0 dc {bias:.12g} ac 0","Cload out 0 4p",
          *commands,"quit",".endc",".end",""]
    attempt=Path(mkdtemp(prefix="attempt-",dir=out))
    (attempt/"bench.spice").write_text("\n".join(deck))
    simulate(attempt,timeout=420)
    write(out/"result.json",dict(attempt=attempt.name,cases=cases,fraction=.5,matches=list(matches.values())))


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("root",type=Path)
    p.add_argument("scope",nargs="?",choices=SCOPES)
    a=p.parse_args()
    if a.scope:
        run(a.root,a.scope)
    else:
        batch=a.root/"psrr-paths"
        batch.mkdir(exist_ok=True,parents=True)
        write(batch/"tasks.json",[dict(stage="Pair-specific PSRR",activity=s,command=[
              "/home/guillaume/eda/bin/iic-run","python3","scripts/probe_ota_supply_paths.py",str(a.root),s])
              for s in SCOPES])
