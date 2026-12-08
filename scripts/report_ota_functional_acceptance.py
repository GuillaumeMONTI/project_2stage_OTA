"""Consolidate the unchanged-geometry specification-waiver study."""
import argparse
import csv
import json
from pathlib import Path
import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

from replay_ota_functional_acceptance import HIST, WORK, csv_write, trace
from report_ota_final import wilson


def read(path):
    return json.loads(path.read_text())


def saving(fig,out,name):
    for suffix in ("pdf","png"):
        fig.savefig(out/f"{name}.{suffix}",dpi=160)
    plt.close(fig)


def analyze(root):
    out=root/"analysis"
    out.mkdir(exist_ok=True,parents=True)
    threshold=list(csv.DictReader((root/"threshold_compliance.csv").open()))
    conditional=[]
    for r in threshold:
        n=int(r["n"])
        misses=int(r["below"])
        lo,hi=wilson(misses,n)
        conditional.append(dict(**r,fraction=misses/n,wilson_low=lo,wilson_high=hi))
    csv_write(out/"threshold_confidence.csv",conditional)
    all_rows=list(csv.DictReader(HIST.open()))
    stats=[]
    for view in ("C_schematic","C_magic_rc"):
        for t in (-40,27,125):
            for v in (1.62,1.8,1.98):
                for cl in (2,4):
                    values=np.array([float(r["UGF_Hz"]) for r in all_rows if
                        (r["view"],int(r["temp_C"]),float(r["vdd_V"]),int(r["load_pF"]))==(view,t,v,cl)])
                    assert len(values)==300
                    for target in (750000,1000000):
                        stats.append(dict(view=view,temp_C=t,supply_V=v,load_pF=cl,objective_Hz=target,
                            n=len(values),below=int((values<target).sum()),minimum_Hz=values.min(),
                            p05_Hz=np.quantile(values,.05),median_Hz=np.median(values),p95_Hz=np.quantile(values,.95)))
    csv_write(out/"bandwidth_distribution.csv",stats)
    replays=[]
    trajectories=[]
    for file in sorted((root/"cases").glob("*/result.json")):
        d=read(file)
        for size in ("small","large"):
            for metrics in d[size]:
                keys=("seed","temp_C","vdd_V","load_pF","source_ohm","feedback_ohm","step_ns",
                      "original_GM_dB","closed_peaking_dB","closed_bw_Hz","loop_boost","stress_target_GM_dB","bias_ohm")
                replays.append(dict(**{k:d.get(k) for k in keys},label=d["label"],
                                    step=size,**metrics,checkpoint=str(file)))
        if d["seed"]==812018 and d["load_pF"]==2 and d["step_ns"]==10:
            trajectories.append((d,file.parent/d["attempt"]))
    if replays:
        csv_write(out/"functional_transient_metrics.csv",replays)
    fig,axes=plt.subplots(1,2,figsize=(11,4),layout="constrained")
    for ax,cl in zip(axes,(2,4),strict=True):
        for v,color in zip((1.62,1.8,1.98),("#326eaa","#328d70","#b55a36"),strict=True):
            margins=sorted(float(r["GM_min_dB"]) for r in all_rows if r["view"]=="C_magic_rc"
                           and int(r["temp_C"])==-40 and float(r["vdd_V"])==v and int(r["load_pF"])==cl)
            ax.step(margins,np.arange(1,len(margins)+1)/len(margins),where="post",color=color,label=f"{v:g} V")
        for target in (6,8,9,10):
            ax.axvline(target,color="#777777",linewidth=.7,linestyle=":")
        ax.set(title=f"−40 °C, {cl} pF",xlabel="Gain margin (dB)",ylabel="Empirical cumulative fraction")
        ax.legend();ax.grid(alpha=.2)
    saving(fig,out,"gain_margin_waivers")
    if trajectories:
        fig,axes=plt.subplots(2,2,figsize=(12,7),layout="constrained")
        for ax,kind,start in zip(axes.flat,("small","small","large","large"),(5,15,5,15),strict=True):
            for d,path in trajectories:
                if d.get("bias_ohm"):
                    label=f"{d['bias_ohm']/1e3:g} kΩ bias source"
                elif d.get("stress_target_GM_dB"):
                    label=f"≈{d['stress_target_GM_dB']} dB nominal loop stress"
                else:
                    label=f"{d['source_ohm']/1e3:g} kΩ input / {d['feedback_ohm']:g} Ω feedback"
                t,source,wave=trace(path/f"{kind}.dat").T
                mask=(t>=start*1e-6)&(t<(start+6)*1e-6)
                final=d[kind][0 if start==5 else 1]["final_V"]
                ax.plot(t[mask]*1e6-start,(wave[mask]-final)*1e3,label=label,lw=.9)
            ax.set(title=f"{kind.capitalize()} {'rising' if start==5 else 'falling'} step",
                   xlabel="Time after edge (µs)",ylabel="Output relative to final (mV)")
            ax.axhline(0,color="#777777",lw=.5)
            ax.grid(alpha=.2)
        axes[0,0].legend(fontsize=6)
        fig.suptitle("Worst archived GM draw 812018 · 2 pF closed-loop replay")
        saving(fig,out,"worst_draw_transient")


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--root",type=Path,default=WORK)
    analyze(p.parse_args().root)
