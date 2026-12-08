"""Plan and analyze replay probes for limiting Monte Carlo realizations."""
import argparse
from collections import defaultdict
import json
from pathlib import Path

import numpy as np

from report_ota_compensation import dominant_frequency, rational_fit
from run_ota_final_mc import SOURCES, WORK
from requalify_ota_compensation import write


def find(root):
    groups=defaultdict(list)
    for p in (root/"full").glob("*/*/*/result.json"):
        data=json.loads(p.read_text())
        for row in data["rows"]:
            groups[row["view"],row["load_pF"]].append((row,p))
    return groups


def select(root,batch):
    cases={}
    for view in SOURCES:
        for metric,cl in (("GM_min_dB",2),("PM_min_deg",4)):
            rows=find(root)[view,cl]
            if not rows:
                continue
            worst,path=min((p for p in rows if p[0][metric] is not None),key=lambda p:p[0][metric])
            matching=[p for p in rows if all(p[0][k]==worst[k] for k in ("vdd_V","temp_C"))]
            matching=sorted(matching,key=lambda p:p[0][metric])
            typical,_=matching[len(matching)//2]
            for label,row in (("worst",worst),("typical",typical)):
                description=f"{view} {metric} {cl}p {label}"
                cases[description]=dict(view=view,metric=metric,load_pF=cl,role=label,
                                        temp=row["temp_C"],supply=row["vdd_V"],seed=row["seed"])
    jobs=[]
    seen=set()
    for activity,c in cases.items():
        args=[str(c[k]) for k in ("view","temp","supply","seed")]
        if tuple(args) in seen:
            continue
        seen.add(tuple(args))
        jobs.append(dict(stage="Final statistical stability diagnostics",activity=activity,command=[
            "/home/guillaume/eda/bin/iic-run","python3","scripts/probe_ota_mc_realization.py",str(root),*args,"--exact"]))
    batch.mkdir(exist_ok=True,parents=True)
    write(batch/"tasks.json",jobs)
    write(batch/"selection.json",cases)


def report(root,batch):
    selected=json.loads((batch/"selection.json").read_text())
    output=[]
    for _,c in selected.items():
        path=root/"exact-probes"/f"{c['view']}_{c['temp']}_{c['supply']:.2f}_{c['seed']}_combined"
        replay=json.loads((path/"result.json").read_text())
        row=next(r for r in replay["rows"] if r["load_pF"]==c["load_pF"])
        source=path/replay["attempt"]/f"ac_{c['load_pF']}.dat"
        f,db,phase=np.loadtxt(source,skiprows=1).T
        p1=dominant_frequency(f,db)
        mask=(f>=1e3)&(f<=15e6)
        rms,poles,zeros=rational_fit(f[mask],10**(db[mask]/20)*np.exp(1j*phase[mask]*np.pi/180),p1)
        op=replay["scalars"]
        classified=defaultdict(list)
        for inst,terminals in replay["device_terminal_families"].items():
            if len(set(terminals))==1:
                continue
            d,g,s,b=terminals
            if g in ("vin_n","vin_p"):
                key="input_"+g
            elif "vout" in (d,s) and g=="out_s1":
                key="output_n"
            elif "vout" in (d,s) and g=="ibias_500na":
                key="output_p"
            elif g=="vdiode_n":
                key="first_stage_load"
            else:
                continue
            classified[key].append(inst)
        groups={name:{metric:sum(op.get(inst+"["+metric+"]",0) for inst in instances)
                      for metric in ("gm","gds","cgg","cgd")} for name,instances in classified.items()}
        output.append(dict(**c,checkpoint=str(path),gain_dB=row["gain_dB"],UGF_Hz=row["UGF_Hz"],
                           PM_min_deg=row["PM_min_deg"],GM_min_dB=row["GM_min_dB"],
                           bias_V=op["v(ibias_500na)"],current_A=row["current_A"],
                           p1_Hz=p1,fit_rel_rms=rms,effective_poles_Hz=poles,effective_zeros_Hz=zeros,
                           device_groups=groups))
    write(root/"analysis/outlier_stability_diagnostics.json",output)


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("stage",choices=("select","report"))
    p.add_argument("batch",type=Path)
    p.add_argument("--root",type=Path,default=WORK)
    a=p.parse_args()
    (select if a.stage=="select" else report)(a.root,a.batch)
