"""Consolidate final OTA electrical evidence and statistical distributions."""
import argparse
from collections import defaultdict
import csv
import json
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

from run_ota_final_mc import CONDITIONS, SOURCES, WORK, seed_at

METRICS = {
    "vos_uV": ("Input-referred offset", "µV", 1, None),
    "gain_dB": ("Low-frequency gain", "dB", 1, 80),
    "UGF_Hz": ("Unity-gain frequency", "MHz", 1e-6, None),
    "PM_min_deg": ("Phase margin", "°", 1, 60),
    "GM_min_dB": ("Gain margin", "dB", 1, 10),
    "current_A": ("Quiescent current", "µA", 1e6, None),
}
COLORS = {"C_schematic":"#2377a4","C_magic_rc":"#b65525"}
LABELS = {"C_schematic":"Final schematic","C_magic_rc":"Final Magic RC"}
BASE = Path("work/post-layout")
FINAL = BASE/"compensation-C/route-spacing-repair"


def read(path):
    return json.loads(path.read_text())


def table(path,rows):
    if not rows:
        return
    with path.open("w") as stream:
        writer=csv.DictWriter(stream,fieldnames=rows[0].keys())
        writer.writeheader()
        writer.writerows(rows)


def save(fig,out,name):
    for suffix in ("pdf","png"):
        fig.savefig(out/f"{name}.{suffix}",dpi=160)
    plt.close(fig)


def deterministic(root,out):
    old=read(BASE/"review-16s5hakz/metrics.json")
    archived={"A":"A_schematic","B":"B_schematic","E":"B_magic_rc"}
    final={"B":"C_schematic","C":"C_device_only","D":"C_coupling_only","E":"C_magic_rc"}
    fields=("gain_dB","UGF_Hz","PM_min_deg","GM_min_dB","supply_A","vout_V","bias_V","out_s1_V",
            "vdiode_n_V","VCM_V","net1_V","sr_rise_V_us","sr_fall_V_us","settle_rise_s",
            "settle_fall_s","closed_bw_Hz","psrr_1MHz_dB","inoise_V","onoise_V")
    output=[]
    def add(variant, condition, metrics):
        output.append(dict(representation=variant,condition=condition,**{k:metrics.get(k) for k in fields}))
    for letter, name in archived.items():
        for cl in (2,4):
            add(name,f"TT_27_1.80_{cl}p",old[f"{letter}_{cl}p"])
    for p in (FINAL/"nominal/cases").glob("*/metrics.json"):
        v,cl=p.parent.name.split("_")
        add(final[v],f"TT_27_1.80_{cl}",read(p))
    for p in (root/"critical").glob("*/cases/*/metrics.json"):
        v,cl=p.parent.name.split("_")
        add(final[v],f"{p.parents[2].name}_{cl}",read(p))
    table(out/"deterministic_performance.csv",output)
    compare=[]
    for p in sorted((root/"diagnostic").glob("*/result.json")):
        rows=read(p)["rows"]
        for cl in (2,4):
            variants={r["reference"]:r for r in rows if r["load_pF"]==cl}
            for k in ("gain_dB","UGF_Hz","PM_min_deg","GM_min_dB","current_A","vout_V"):
                old,new=(variants[v][k] for v in ("E","F"))
                compare.append(dict(condition=p.parent.name,load_pF=cl,metric=k,
                                    C_magic_rc=old,C_diagnostic_mesh=new,delta=new-old))
    table(out/"resistance_sensitivity.csv",compare)
    fig,axes=plt.subplots(1,2,figsize=(11,4),layout="constrained")
    nominal=BASE/"nominal-16s5hakz/cases"
    for ax, cl in zip(axes,(2,4)):
        for directory,label,color in ((nominal/f"A_{cl}p","A schematic","#777777"),
                (nominal/f"B_{cl}p","B schematic","#55a868"),(nominal/f"E_{cl}p","B Magic RC","#cc79a7"),
                (FINAL/f"nominal/cases/B_{cl}p","C schematic","#2377a4"),
                (FINAL/f"nominal/cases/E_{cl}p","C Magic RC","#b65525")):
            trace=directory/"open.dat"
            if trace.exists():
                f,gain,_=np.loadtxt(trace,skiprows=1).T
                ax.semilogx(f,gain,label=label,color=color)
        ax.set(title=f"TT, 27 °C, 1.8 V, {cl} pF",xlabel="Frequency (Hz)",ylabel="Open-loop gain (dB)")
        ax.grid(alpha=.22)
        ax.legend(fontsize=8)
    save(fig,out,"nominal_open_loop")


def wilson(failures,n):
    if not n:
        return None,None
    z=1.959963984540054
    p=failures/n
    midpoint=(p+z*z/(2*n))/(1+z*z/n)
    radius=z*np.sqrt(p*(1-p)/n+z*z/(4*n*n))/(1+z*z/n)
    return max(0,midpoint-radius),min(1,midpoint+radius)


def statistical(root,out,partial):
    groups=defaultdict(list)
    rows, unresolved = [], []
    for view in SOURCES:
        for t,v in CONDITIONS:
            for i in range(300):
                sample=root/"full"/view/f"{t}_{v:.2f}"/f"s{i:03d}"
                file=sample/"result.json"
                if not file.exists():
                    attempts=list(sample.glob("*/failure.json"))
                    unresolved.append(dict(view=view,temp_C=t,vdd_V=v,index=i,seed=seed_at(view,t,v,i),
                                           status="failed" if attempts else "missing",
                                           attempt=attempts[-1].as_posix() if attempts else ""))
                    continue
                checkpoint=read(file)
                assert [r["load_pF"] for r in checkpoint["rows"]]==[2,4]
                assert all(r["seed"]==seed_at(view,t,v,i) for r in checkpoint["rows"])
                for r in checkpoint["rows"]:
                    r={**r,"index":i,"checkpoint":str(file)}
                    groups[view,t,v,r["load_pF"]].append(r)
                    rows.append(r)
    if not partial and any(r["status"]=="missing" for r in unresolved):
        raise ValueError("Full campaign has missing checkpoints")
    table(out/"samples.csv",rows)
    if unresolved:
        table(out/"unresolved.csv",unresolved)
    else:
        (out/"unresolved.csv").write_text("view,temp_C,vdd_V,index,seed,status,attempt\n")
    summary=[]
    paired=[]
    for (view,t,v,cl),subset in groups.items():
        failures=sum(bool(r["violations"]) for r in subset)
        lo,hi=wilson(failures,len(subset))
        paired.append(dict(view=view,temp_C=t,vdd_V=v,load_pF=cl,n=len(subset),any_spec_fail=failures,
                           fail_fraction=failures/len(subset),wilson_95_low=lo,wilson_95_high=hi))
        for key,(title,units,scale,minimum) in METRICS.items():
            val=np.array([r[key]*scale for r in subset if r[key] is not None])
            if not len(val):
                continue
            mean=val.mean()
            sigma=val.std(ddof=1) if len(val)>1 else float("nan")
            p01,p05,p50,p95,p99=np.quantile(val,[.01,.05,.5,.95,.99])
            failures=int((val<minimum).sum()) if minimum is not None else None
            lo,hi=wilson(failures,len(val)) if failures is not None else (None,None)
            skew=np.mean(((val-mean)/sigma)**3) if sigma>0 else None
            summary.append(dict(view=view,temp_C=t,vdd_V=v,load_pF=cl,metric=key,units=units,n=len(val),
                mean=mean,stddev=sigma,p01=p01,p05=p05,median=p50,p95=p95,p99=p99,min=val.min(),max=val.max(),
                mean_minus_3sigma=mean-3*sigma,mean_plus_3sigma=mean+3*sigma,skew=skew,missing=len(subset)-len(val),
                spec_fail=failures,fail_fraction=failures/len(val) if failures is not None else None,
                wilson_95_low=lo,wilson_95_high=hi))
    table(out/"statistics.csv",summary)
    table(out/"condition_violations.csv",paired)
    table(out/"stability_failures.csv",[r for r in rows if r["violations"]])
    limiting=[]
    for (view,t,v,cl), subset in groups.items():
        for key in ("gain_dB","PM_min_deg","GM_min_dB"):
            available=[r for r in subset if r[key] is not None]
            if available:
                row=min(available,key=lambda r:r[key])
                limiting.append(dict(view=view,temp_C=t,vdd_V=v,load_pF=cl,metric=key,value=row[key],
                                     index=row["index"],seed=row["seed"],checkpoint=row["checkpoint"]))
    table(out/"limiting_realizations.csv",limiting)
    if not groups:
        return
    fig,axes=plt.subplots(2,3,figsize=(13,7),layout="constrained")
    for ax,(key,(title,units,scale,minimum)) in zip(axes.flat,METRICS.items(),strict=True):
        data={view:[r[key]*scale for r in groups.get((view,27,1.8,2),()) if r[key] is not None] for view in SOURCES}
        available=[x for values in data.values() for x in values]
        if len(available)>1:
            edge=np.linspace(min(available),max(available),27)
            for view,values in data.items():
                if values:
                    ax.hist(values,bins=edge,weights=np.full(len(values),100/len(values)),histtype="step",
                            linewidth=1.5,color=COLORS[view],label=f"{LABELS[view]} (n={len(values)})")
        if minimum is not None and available and min(available)-np.ptp(available)*.2 <= minimum <= max(available):
            ax.axvline(minimum, color="#333333", linestyle="--", linewidth=1)
        ax.set(xlabel=f"{title} ({units})",ylabel="Observations per bin (%)")
        ax.grid(alpha=.14)
    if axes[0,0].get_legend_handles_labels()[0]:
        axes[0,0].legend(fontsize=8)
    fig.suptitle("Combined process and mismatch · 1.8 V, 27 °C, 2 pF")
    save(fig,out,"nominal_distributions")
    fig,axes=plt.subplots(2,3,figsize=(13,7),layout="constrained")
    for ax,(key,(title,units,scale,minimum)) in zip(axes.flat,METRICS.items(),strict=True):
        for j,view in enumerate(SOURCES):
            for load,line in ((2,"-"),(4,"--")):
                data={ (r["temp_C"],r["vdd_V"]):r for r in summary if
                       r["view"]==view and r["load_pF"]==load and r["metric"]==key }
                x=np.arange(len(CONDITIONS))+(j-.5)*.11
                median=[data.get(c,{}).get("median",np.nan) for c in CONDITIONS]
                p05=[data.get(c,{}).get("p05",np.nan) for c in CONDITIONS]
                p95=[data.get(c,{}).get("p95",np.nan) for c in CONDITIONS]
                ax.plot(x,median,line, marker=".",color=COLORS[view],label=f"{LABELS[view]}, {load} pF")
                ax.fill_between(x,p05,p95,color=COLORS[view],alpha=.09)
        if minimum is not None:
            ax.axhline(minimum, color="#333333", linestyle=":", linewidth=1)
        ax.set_xticks(range(len(CONDITIONS)),[f"{t} °C\n{v:g} V" for t,v in CONDITIONS],fontsize=6)
        ax.set(ylabel=f"{title} ({units})")
        ax.grid(alpha=.14)
    axes[0,0].legend(fontsize=7)
    fig.suptitle("Median and empirical 5th–95th percentiles")
    save(fig,out,"voltage_temperature")
    fig,axes=plt.subplots(1,2,figsize=(10,4),layout="constrained")
    corr=[]
    for ax,view in zip(axes,SOURCES,strict=True):
        subset=[r for r in groups.get((view,27,1.8,2),()) if r["GM_min_dB"] is not None]
        if len(subset)>2:
            arr=np.array([[r[k] for k in METRICS] for r in subset]).T
            matrix=np.corrcoef(arr)
            for i,key in enumerate(METRICS):
                for j,other in enumerate(METRICS):
                    corr.append(dict(view=view,metric=key,paired_metric=other,pearson=matrix[i,j]))
            mesh=ax.imshow(matrix,vmin=-1,vmax=1,cmap="RdBu_r")
            fig.colorbar(mesh,ax=ax,shrink=.75)
        captions=["Offset","Gain","UGF","PM","GM","Iq"]
        ax.set_xticks(range(6),captions,rotation=35,ha="right")
        ax.set_yticks(range(6),captions)
        ax.set_title(LABELS[view])
    fig.suptitle("Within-representation correlations at nominal 2 pF")
    save(fig,out,"metric_correlations")
    table(out/"correlations.csv",corr)
    fig,axes=plt.subplots(2,2,figsize=(11,6),layout="constrained",sharex=True)
    for row,view in enumerate(SOURCES):
        for col,cl in enumerate((2,4)):
            ax=axes[row,col]
            for key, color in zip(("gain_dB","PM_min_deg","GM_min_dB"),("#4969aa","#54a487","#bb632e")):
                per={(r["temp_C"],r["vdd_V"]):r["fail_fraction"] for r in summary if
                     r["view"]==view and r["load_pF"]==cl and r["metric"]==key}
                ax.plot(range(len(CONDITIONS)),[100*per[c] if c in per else np.nan for c in CONDITIONS],
                        marker=".",color=color,label=METRICS[key][0])
            ax.set(title=f"{LABELS[view]}, {cl} pF",ylabel="Observed violations (%)")
            ax.set_xticks(range(len(CONDITIONS)),[f"{t} °C\n{v:g} V" for t,v in CONDITIONS],fontsize=7)
            ax.grid(alpha=.2)
    axes[0,0].legend(fontsize=8)
    save(fig,out,"specification_violations")


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--root",type=Path,default=WORK)
    p.add_argument("--partial",action="store_true")
    a=p.parse_args()
    out=a.root/"analysis"
    out.mkdir(exist_ok=True,parents=True)
    deterministic(a.root,out)
    statistical(a.root,out,a.partial)
