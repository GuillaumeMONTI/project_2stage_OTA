"""Finite incremental bias-source impedance screen around the accepted RC extraction."""
import argparse
import csv
import json
from pathlib import Path

from characterize_ota_layout import CELL, PINS
from probe_ota_post_layout import perturb
from run_ota_post_layout_pvt import core, model_include, read_trace, simulate


def run(out, *, bias_dc=.7652759656):
    out.mkdir(parents=True,exist_ok=True)
    lines=["Bias source PSRR sensitivity",*model_include("tt"),".temp 27"]
    controls=[".control","set wr_singlescale","set wr_vecnames","set numdgt=12"]
    base=core("E")
    target,removed=perturb(base,("C",{"ibias_500na"},{"vout","gnd","vcm"},.5))
    direct,changed=perturb(base,("C",{"vdd"},{"vout"},.5))
    states=[]
    for name,rows in (("base",base),("bias_half",target),("direct_half",direct)):
        lines += [f".subckt core_{name} {PINS}",*rows,f".ends core_{name}",
            f"X{name} supply_{name} bias_{name} out_{name} input_{name} out_{name} 0 core_{name}",
            f"Vdd{name} supply_{name} 0 dc 1.8 ac 1",
            f"Vin{name} input_{name} 0 dc .6",f"Ibias{name} bias_{name} 0 500n",
            f"Rsource{name} bias_{name} ref_{name} 1e15",
            f"Vref{name} ref_{name} 0 dc {bias_dc:.12g} ac 0",f"Cload{name} out_{name} 0 4p"]
    states=[("ideal",1e15,0),*( (f"{r:g}_{follow}",r,follow)
            for r in (1e5,1e6,1e7) for follow in (0,1))]
    for tag,resistance,track in states:
        for name in ("base","bias_half","direct_half"):
            controls += [f"alter Rsource{name} {resistance:g}",f"alter @Vref{name}[acmag] = {track}"]
        controls.append("ac dec 100 1k 100Meg")
        for name in ("base","bias_half","direct_half"):
            controls.append(f"wrdata {name}_{tag}.dat -db(v(out_{name})/v(supply_{name}))")
    (out/"bench.spice").write_text("\n".join([*lines,*controls,"quit",".endc",".end",""]))
    (out/"changed.json").write_text(json.dumps({"bias_half":removed,"direct_half":changed},indent=2))
    simulate(out)
    result=[]
    for tag,r,t in states:
        for name in ("base","bias_half","direct_half"):
            trace=read_trace(out/f"{name}_{tag}.dat")
            result.append(dict(state=tag,bias_source_R_ohm=r,supply_tracking_fraction=t,view=name,
                               psrr_1MHz_dB=min(trace,key=lambda x:abs(x[0]-1e6))[1]))
    with (out/"bias_psrr.csv").open("w") as stream:
        writer=csv.DictWriter(stream,fieldnames=list(result[0]))
        writer.writeheader()
        writer.writerows(result)


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("out",type=Path)
    run(p.parse_args().out)
