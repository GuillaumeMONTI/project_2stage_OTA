"""Generate read-only diagnostics for the paired compensation and coupling experiments."""
import csv
import json
from collections import defaultdict
from pathlib import Path
import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

from report_ota_compensation import dominant_frequency, rational_fit
from report_ota_final import wilson
from run_ota_post_layout_pvt import read_trace

ROOT=Path("work/post-layout/miller-robustness")
OUT=ROOT/"analysis"


def records(path):
    return json.loads(path.read_text())


def table(name,rows):
    if rows:
        with (OUT/name).open("w") as stream:
            writer=csv.DictWriter(stream,fieldnames=list(rows[0]))
            writer.writeheader()
            writer.writerows(rows)


def figures(fig,name):
    for ext in ("pdf","png"):
        fig.savefig(OUT/f"{name}.{ext}",dpi=170)
    plt.close(fig)


def sweeps():
    all_rows=[]
    trace_manifest={}
    for path in (ROOT/"refine").glob("*/*.json"):
        data=records(path)
        # Identify this normalized geometry's trace index from the saved ngspice deck.
        attempt=path.parent/data["attempt"]
        import re
        found=re.findall(r"alterparam mc_w = (\S+)\nalterparam mc_l = (\S+)\nalterparam mr_l = (\S+)",(attempt/"bench.spice").read_text())
        for row in data["rows"]:
            c,r=row["c_ff"],row["r_kohm"]
            all_rows.append(row)
            if c in (735,885) and row["corner"]=="SNFP" and row["vdd_V"]==1.98 and row["load_pF"]==2:
                target=tuple(map(float,row["geometry_um"]))
                i=next((i for i,x in enumerate(found) if np.allclose(tuple(map(float,x)),target,atol=.0002)),None)
                if i is not None:
                    trace_manifest[c,r]=(attempt/f"trace_{i}_2.dat",row)
    public=("c_ff","r_kohm","corner","temp_C","vdd_V","load_pF","gain_dB","UGF_Hz","PM_min_deg","GM_min_dB","gm_current_A")
    table("deterministic_sweep.csv",[{k:r[k] for k in public} for r in all_rows])
    fig,axes=plt.subplots(2,2,figsize=(11,8),layout="constrained")
    fits=[]
    first_stage_C=1.42e-13
    second_gm=66.0135e-6
    op=Path("work/post-layout/compensation-C/route-spacing-repair/matrix/SNFP_-40_1.98/result.json")
    result=records(op)
    device=records(op.parent/result["attempt"]/"op_E.json")
    sources=Path("work/layout/ota_approved_implementation/compensation-C-local1/route-spacing-repair/pex-diagnostic/distributed_rc.spice")
    nload=[]
    from characterize_ota_layout import family
    for line in sources.read_text().splitlines():
        terms=line.lower().split()
        if line.startswith("X") and "nfet_01v8" in line and family(terms[2])=="out_s1" and "vout" in (family(terms[1]),family(terms[3])):
            nload.append("@m.xe."+terms[0]+".msky130_fd_pr__nfet_01v8")
    if nload:
        second_gm=sum(device[n+"[gm]"] for n in nload)
        inventory=records(ROOT/"inventory/route-spacing-repair/distributed_rc/inventory.json")
        shunt=0.0
        for e in inventory["elements"]:
            nodes={e["net_a"],e["net_b"]}
            if e["kind"]!="resistance" and "out_s1" in nodes and "net1" not in nodes:
                shunt+=e["value_SI"]
        first_stage_C=sum(device[n+"[cgg]"] for n in nload)+shunt
    for c,color in ((735,"#25769c"),(885,"#a75430")):
        def curve(ax,key,predicate,ls,scale,label):
            rows=sorted((r for r in all_rows if r["c_ff"]==c and predicate(r)),key=lambda r:r["r_kohm"])
            ax.plot([r["r_kohm"] for r in rows],[r[key]*scale for r in rows],ls,marker=".",
                    color=color,label=f"{c} fF {label}")
        cold=lambda r:r["corner"]=="SNFP" and r["vdd_V"]==1.98 and r["load_pF"]==2
        hot=lambda r:r["corner"]=="SS" and r["vdd_V"]==1.8 and r["load_pF"]==4
        nominal=lambda r:r["corner"]=="TT" and r["load_pF"]==4
        curve(axes[0,0],"GM_min_dB",cold,"-",1,"cold 2 pF")
        curve(axes[0,1],"PM_min_deg",hot,"-",1,"hot 4 pF")
        curve(axes[1,0],"UGF_Hz",nominal,"-",1e-6,"nominal 4 pF")
        selected=[]
        for (c0,r),(path,row) in sorted(trace_manifest.items()):
            if c0!=c: continue
            f,db,phase=np.asarray(read_trace(path)).T
            p1=dominant_frequency(f,db)
            mask=(f>=1e3)&(f<=15e6)
            rms,poles,zeros=rational_fit(f[mask],10**(db[mask]/20)*np.exp(1j*phase[mask]*np.pi/180),p1)
            cc=(c+38.8404)*1e-15
            zero=1/(2*np.pi*cc*(r*1e3-1/second_gm))
            pole=1/(2*np.pi*r*1e3*first_stage_C)
            fit_lhp=next((abs(real) for real,imag in zeros if real<0 and abs(imag)<1e-8 and abs(real)<15e6),np.nan)
            selected.append((r,zero,pole,fit_lhp))
            fits.append(dict(c_fF=c,r_kohm=r,gm2_S=second_gm,approx_C1_F=first_stage_C,
                             approx_zero_Hz=zero,approx_resistor_pole_Hz=pole,
                             fitted_poles_Hz=poles,fitted_zeros_Hz=zeros,relative_fit_rms=rms,
                             measured_first_pole_Hz=p1,trace=str(path)))
        if selected:
            x,z,p,fit_lhp=zip(*selected)
            axes[1,1].plot(x,np.array(z)/1e6,color=color,label=f"{c} fF LHP zero")
            axes[1,1].plot(x,np.array(p)/1e6,"--",color=color,label=f"{c} fF resistor pole")
            axes[1,1].scatter(x,np.array(fit_lhp)/1e6,s=14,facecolor="none",edgecolor=color,
                              label=f"{c} fF fitted LHP zero")
    for ax,y,criterion in zip(axes.flat,("Gain margin (dB)","Phase margin (°)","UGF (MHz)","Root frequency (MHz)"),(10,60,1,None)):
        ax.set(xlabel="RMILLER (kΩ)",ylabel=y)
        ax.legend(fontsize=8);ax.grid(alpha=.2)
        if criterion: ax.axhline(criterion,color="#777777",linestyle=":")
    figures(fig,"independent_resistance")
    table("pole_zero_comparison.csv",fits)


def inventory():
    def read(route):
        path=ROOT/"inventory"/route/"distributed_rc"
        data=records(path/"inventory.json")
        pairs=defaultdict(float)
        for e in data["elements"]:
            if e["kind"]!="resistance":
                k=(e["kind"],*sorted((e["net_a"],e["net_b"])))
                pairs[k]+=e["value_SI"]*1e15
        return pairs
    old,new=(read(n) for n in ("route-16s5hakz","route-spacing-repair"))
    table("layout_capacitance_deltas.csv",[
        dict(kind=k[0],net_a=k[1],net_b=k[2],previous_fF=old.get(k,0),current_fF=new.get(k,0),
             delta_fF=new.get(k,0)-old.get(k,0)) for k in sorted(old.keys()|new.keys())])


def spice_psrr():
    directory=ROOT/"psrr"
    if not (directory/"base/result.json").exists(): return
    base=records(directory/"base/result.json")
    rows=[]
    traces=[]
    for p in directory.glob("*/result.json"):
        scope=p.parent.name
        d=records(p)
        for tag,r,t in d["cases"]:
            f,y=np.asarray(read_trace(p.parent/d["attempt"]/f"{tag}.dat")).T
            _,b=np.asarray(read_trace(directory/"base"/base["attempt"]/f"{tag}.dat")).T
            for frequency in (1e4,1e5,1e6,1e7):
                i=np.argmin(abs(f-frequency))
                rows.append(dict(scope=scope,bias_state=tag,bias_R_ohm=r,tracking=t,frequency_Hz=f[i],
                                 baseline_dB=b[i],perturbed_dB=y[i],delta_dB=y[i]-b[i],
                                 removed_fF=sum(e["value_SI"] for e in d["matches"])*.5e15))
            traces.append((scope,tag,f,y-b))
    table("psrr_sensitivity.csv",rows)
    ranked=[]
    for state in ("ideal","track1M","fixed1M"):
        entries=[r for r in rows if r["bias_state"]==state and r["frequency_Hz"]==1e6 and "--" in r["scope"]]
        impact={r["scope"]:i for i,r in enumerate(sorted(entries,key=lambda r:abs(r["delta_dB"]),reverse=True),1)}
        for i,r in enumerate(sorted(entries,key=lambda r:r["removed_fF"],reverse=True),1):
            ranked.append(dict(magnitude_rank=i,impact_rank=impact[r["scope"]],**r))
    table("psrr_ranked_1MHz.csv",ranked)
    fig,axes=plt.subplots(1,3,figsize=(14,4),layout="constrained")
    for ax,tag in zip(axes,("ideal","track1M","fixed1M")):
        for scope,name,f,delta in traces:
            if name==tag and scope in ("bias","VDD--Vout","GND--Vout","ibias_500nA--GND","VCM--out_s1","first_stage"):
                ax.semilogx(f,delta,label=scope)
        ax.set(title=tag,xlabel="Frequency (Hz)",ylabel="PSRR change (dB)",xlim=(1e3,1e8))
        ax.grid(alpha=.2)
    axes[0].legend(fontsize=7)
    figures(fig,"psrr_paths")


def statistics():
    summaries=[]
    all_rows=[]
    for mode in ("saved","independent"):
        for candidate in (ROOT/mode).glob("*"):
            groups=defaultdict(list)
            for file in candidate.glob("*/result.json"):
                d=records(file)
                for r in d["rows"]:
                    groups[(d["t"],d["v"],r["load_pF"])].append(r)
                    all_rows.append(dict(stage=mode,candidate=candidate.name,**{k:r[k] for k in
                       ("seed","temp_C","vdd_V","load_pF","gain_dB","UGF_Hz","PM_min_deg","GM_min_dB","current_A","violations")}))
            for (t,v,load),rows in sorted(groups.items()):
                n=len(rows)
                for key in ("GM_min_dB","PM_min_deg","UGF_Hz","gain_dB","current_A"):
                    values=[r[key] for r in rows]
                    fail=sum(key in r["violations"] for r in rows)
                    a,b=wilson(fail,n) if mode=="independent" and key in ("GM_min_dB","PM_min_deg","gain_dB") else (None,None)
                    summaries.append(dict(stage=mode,candidate=candidate.name,temp_C=t,supply_V=v,load_pF=load,metric=key,
                       n=n,failures=fail,rate=fail/n,wilson_low=a,wilson_high=b,min=min(values),
                       p05=np.quantile(values,.05),median=np.median(values),p95=np.quantile(values,.95),max=max(values)))
    table("statistical_samples.csv",all_rows)
    table("statistical_summary.csv",summaries)
    if not all_rows:
        return
    fig,axes=plt.subplots(1,2,figsize=(11,4),layout="constrained")
    for ax,metric,t,v,cl,target in ((axes[0],"GM_min_dB",-40,1.98,2,10),
                                  (axes[1],"PM_min_deg",125,1.8,4,60)):
        names=sorted({r["candidate"] for r in all_rows if r["stage"]=="independent"})
        for name in names:
            values=sorted(r[metric] for r in all_rows if r["candidate"]==name and r["stage"]=="independent"
                          and (r["temp_C"],r["vdd_V"],r["load_pF"])==(t,v,cl))
            if values:
                ax.step(values,np.arange(1,len(values)+1)/len(values),where="post",label=f"{name} · n={len(values)}")
        ax.axvline(target,color="#666666",linestyle=":")
        ax.set(xlabel=metric,ylabel="Empirical cumulative fraction",title=f"{t} °C, {v:g} V, {cl} pF")
        ax.grid(alpha=.2)
        if ax.get_legend_handles_labels()[0]: ax.legend(fontsize=8)
    figures(fig,"independent_statistical_tails")


if __name__=="__main__":
    OUT.mkdir(exist_ok=True,parents=True)
    sweeps()
    inventory()
    spice_psrr()
    statistics()
