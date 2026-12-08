"""Summarize diagnostic Miller sweeps and compare a two-node model with the accepted RC trace."""
import argparse
import csv
from collections import defaultdict
import json
from pathlib import Path

import numpy as np
from numpy.polynomial import Polynomial as Poly

from explore_ota_compensation import BASELINE, PASSIVE
from passive_models import mim
from pvt_config import A0_MIN_DB, GM_MIN_DB, PM_MIN_DEG
from run_ota_dual_reference_pvt import measures

PVT=Path("work/post-layout/ac-pvt-16s5hakz")
COEFF=json.loads(PASSIVE.read_text())["parameters"]


def write_csv(path,rows):
    if rows:
        with path.open("w") as stream:
            writer=csv.DictWriter(stream,fieldnames=list(rows[0]))
            writer.writeheader()
            writer.writerows(rows)


def condition(r):
    return f"{r['corner']}/{r['temp_C']}C/{r['vdd_V']}V/{r['load_pF']}pF"


def candidates(root,stage):
    groups=defaultdict(list)
    for result in (root/stage).glob("*/*.json"):
        for record in json.loads(result.read_text())["rows"]:
            groups[record["c_ff"],record["r_kohm"]].append(record)
    return groups


def summarize(groups):
    output=[]
    for (c,r),cases in sorted(groups.items()):
        nominal={x["load_pF"]:x for x in cases if
                 (x["corner"],x["temp_C"],x["vdd_V"])==("TT",27,1.8)}
        worst_gm=min((x for x in cases if x["GM_min_dB"] is not None),
                     key=lambda x:x["GM_min_dB"],default=None)
        worst_pm=min(cases,key=lambda x:x["PM_min_deg"])
        worst_ugf=min(cases,key=lambda x:x["UGF_Hz"])
        worst_gain=min(cases,key=lambda x:x["gain_dB"])
        w,l,lr=cases[0]["geometry_um"]
        # Measured PCell periphery is unavailable across the entire grid.
        # This is the qualified outline allowance transported as a proxy.
        area=(w+2.16)*(l+.4)+(.35+1.5)*(lr+4.3)
        gm=None if worst_gm is None else worst_gm["GM_min_dB"]
        pm=worst_pm["PM_min_deg"]
        gain=worst_gain["gain_dB"]
        output.append(dict(c_ff=c,r_kohm=r,c_model_ff=mim(w,l,COEFF)["model_ff"],
                           r_model_kohm=(2000*lr/.35-46.62/.35**2+331.73/.35+20.576)*1e-3,
                           count=len(cases),pass_specs=(gm is not None and gm>=GM_MIN_DB and
                                 pm>=PM_MIN_DEG and gain>=A0_MIN_DB),
                           gm_min_dB=gm,gm_limit=condition(worst_gm) if worst_gm else "",
                           pm_min_deg=pm,pm_limit=condition(worst_pm),gain_min_dB=gain,
                           ugf_min_MHz=worst_ugf["UGF_Hz"]/1e6,ugf_limit=condition(worst_ugf),
                           nominal_2p_MHz=nominal.get(2,{}).get("UGF_Hz",0)/1e6,
                           nominal_4p_MHz=nominal.get(4,{}).get("UGF_Hz",0)/1e6,
                           current_min_uA=min(x["gm_current_A"] for x in cases)*1e6,
                           current_max_uA=max(x["gm_current_A"] for x in cases)*1e6,
                           estimated_passive_area_um2=area,cap_W_um=w,cap_L_um=l,res_L_um=lr))
    for current in output:
        def score(z):
            return (z["gm_min_dB"] or -1e4,z["nominal_4p_MHz"],-z["estimated_passive_area_um2"])
        this=score(current)
        current["pareto_electrical_feasible"]=current["pass_specs"] and not any(
            other["pass_specs"] and all(a>=b for a,b in zip(score(other),this)) and score(other)!=this
            for other in output)
    return output


def grid_plots(output,stage,summary):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    c=sorted({x["c_ff"] for x in summary})
    r=sorted({x["r_kohm"] for x in summary})
    index={(x["c_ff"],x["r_kohm"]):x for x in summary}
    fig,axes=plt.subplots(2,3,figsize=(14,8),layout="constrained")
    fields=(("gm_min_dB","Worst GM (dB)",10),("pm_min_deg","Worst PM (°)",60),
            ("pass_specs","Electrical spec region",.5),
            ("nominal_2p_MHz","Nominal 2 pF UGF (MHz)",1),
            ("nominal_4p_MHz","Nominal 4 pF UGF (MHz)",1),
            ("ugf_min_MHz","Worst UGF (MHz)",1))
    for ax,(field,title,target) in zip(axes.flat,fields,strict=True):
        z=np.array([[index.get((x,y),{}).get(field,np.nan) for x in c] for y in r],dtype=float)
        if len(c)>1 and len(r)>1:
            mesh=ax.pcolormesh(c,r,z,shading="nearest",cmap="viridis")
            levels={"gm_min_dB":[8,10,11,12,14,16],"pm_min_deg":[50,60,65,70,80],
                    "pass_specs":[]}.get(field,[.65,.75,.85,.95,1,1.15])
            if np.isfinite(z).any():
                levels=[n for n in levels if np.nanmin(z)<n<np.nanmax(z)]
                if levels and stage!="qualified":
                    lines=ax.contour(c,r,z,levels=levels,colors="white",
                                     linewidths=[1.25 if n==target else .6 for n in levels])
                    ax.clabel(lines,inline=True,fontsize=8)
        else:
            cs,rs=[i["c_ff"] for i in summary],[i["r_kohm"] for i in summary]
            mesh=ax.scatter(cs,rs,c=[float(i[field]) if i[field] is not None else np.nan for i in summary],s=80)
        ax.scatter(*BASELINE,marker="x",c="#ef8829",s=45)
        fig.colorbar(mesh,ax=ax)
        ax.set(xlabel="CMILLER target (fF)",ylabel="RMILLER target (kΩ)",title=title)
    fig.suptitle(f"Miller diagnostic {stage} · sampled temperatures and loads")
    fig.savefig(output/f"{stage}_design_space.png",dpi=150)
    plt.close(fig)
    fig,ax=plt.subplots(figsize=(8,5),layout="constrained")
    for point in summary:
        if point["gm_min_dB"] is None:
            continue
        p=ax.scatter(point["nominal_4p_MHz"],point["gm_min_dB"],
                     s=max(12,point["estimated_passive_area_um2"]/10),
                     color="#248979" if point["pass_specs"] else "#a5a9ae",
                     edgecolors="black" if point["pareto_electrical_feasible"] else "none")
        if point["pareto_electrical_feasible"] and stage!="coarse":
            ax.annotate(f'{point["c_ff"]:g}/{point["r_kohm"]:g}',p.get_offsets()[0],fontsize=8)
    ax.axhline(GM_MIN_DB,color="#4f4f4f",linestyle="--",linewidth=1)
    ax.set(title=f"{stage.capitalize()} stability and bandwidth · marker area ∝ passive estimate",
           xlabel="Nominal 4 pF UGF (MHz)",ylabel="Worst sampled GM (dB)")
    ax.grid(alpha=.22)
    fig.savefig(output/f"{stage}_pareto.png",dpi=150)
    plt.close(fig)


def transfer(f,gm1,gm2,g1,g2,c1,c2,cm,rm):
    s=2j*np.pi*f
    y=s*cm/(1+s*rm*cm)
    return gm1*(gm2-y)/((g1+s*c1)*(g2+s*c2)+y*(g1+g2+gm2+s*(c1+c2)))


def dominant_frequency(f,gain):
    """Empirical -3 dB frequency of the low-frequency open-loop response."""
    hit=np.flatnonzero(gain<=gain[0]-3)
    if not len(hit) or hit[0]==0:
        raise ValueError("Dominant pole is outside saved AC range")
    i=hit[0]
    return float(10**np.interp(gain[0]-3,gain[i-1:i+1][::-1],np.log10(f[i-1:i+1][::-1])))


def rational_fit(f,h,p1):
    """Infer effective poles/zeros from the complex AC response in a finite band."""
    scale=1e6
    s=1j*f/scale
    # Anchor the dominant pole using the measured low-frequency
    # rolloff rather than letting it trade against fast fitted roots.
    h=h*(1+1j*f/p1)
    h=h/abs(h[0])
    num,den=2,3
    xn=np.column_stack([s**k for k in range(num+1)])
    xd=np.column_stack([s**k for k in range(1,den+1)])
    a=np.column_stack((xn,-h[:,None]*xd))
    w=1/np.maximum(abs(h),1e-10)
    for _ in range(4):
        aw,bw=a*w[:,None],h*w
        x=np.linalg.lstsq(np.vstack((aw.real,aw.imag)),np.r_[bw.real,bw.imag],rcond=None)[0]
        d=1+xd@x[num+1:]
        w=1/(np.maximum(abs(h),1e-10)*np.maximum(abs(d),1e-12))
    fit=(xn@x[:num+1])/d
    rms=float(np.sqrt(np.mean(abs((fit-h)/h)**2)))
    def roots(p):
        return [[float(v.real*scale),float(v.imag*scale)] for v in Poly(p).roots()]
    return rms,[[-p1,0],*roots(np.r_[1,x[num+1:]])],roots(x[:num+1])


def baseline_model(output):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    source=list(csv.DictReader((PVT/"analysis/device_group_operating_points.csv").open()))
    rows=[]
    cm=mim(21,17.19,COEFF)["model_ff"]*1e-15
    rm=180530.6617143
    keys=(("SNFP",-40,1.98),("TT",27,1.8),("SNFP",27,1.98),("SNFP",125,1.98),
          ("SS",125,1.8),("FNSP",125,1.62))
    fig,axes=plt.subplots(2,3,figsize=(14,8),layout="constrained")
    phase_fig,phase_axes=plt.subplots(2,3,figsize=(14,8),layout="constrained")
    for ax,phase_ax,(corner,temp,vdd) in zip(axes.flat,phase_axes.flat,keys,strict=True):
        group={r["group"]:r for r in source if r["reference"]=="E" and
               (r["corner"],int(r["temperature_C"]),float(r["vdd_V"]))==(corner,temp,vdd)}
        def value(block,field):
            return float(group[block][field])
        gm1=.5*sum(value(x,"sum_gm_S") for x in ("PDIFF_P","PDIFF_N"))
        gm2=value("NLOAD_2","sum_gm_S")
        g1=sum(value(x,"sum_gds_S") for x in ("PDIFF_P","NLOAD_1"))
        g2=sum(value(x,"sum_gds_S") for x in ("NLOAD_2","PTAIL_2"))
        c1=value("NLOAD_2","sum_cgg_F")+(94.26303-32.4204)*1e-15
        cm_total=cm+32.4204e-15
        base=PVT/"matrix"/f"{corner}_{temp}_{vdd:.2f}"
        selected=base/json.loads((base/"result.json").read_text())["attempt"]
        for load,line in ((2,"-"),(4,"--")):
            f,db,phase=np.loadtxt(selected/f"ac_E_{load}.dat",skiprows=1).T
            c2=load*1e-12+20.65706e-15
            h=transfer(f,gm1,gm2,g1,g2,c1,c2,cm_total,rm)
            m=20*np.log10(abs(h))
            p=np.unwrap(np.angle(h))*180/np.pi
            theory=measures(np.column_stack((f,m,p)).tolist())
            real=measures(np.column_stack((f,db,phase)).tolist())
            p1=dominant_frequency(f,db)
            mask=(f>=1e3)&(f<=15e6)
            rms,roots,zeros=rational_fit(f[mask],10**(db[mask]/20)*np.exp(1j*phase[mask]*np.pi/180),p1)
            s=Poly([0,1e6])
            d=(g1+s*c1)*(g2+s*c2)*(1+s*rm*cm_total)+s*cm_total*(g1+g2+gm2+s*(c1+c2))
            rows.append(dict(corner=corner,temp_C=temp,vdd_V=vdd,load_pF=load,gm1_uS=1e6*gm1,
                gm2_uS=1e6*gm2,g1_nS=1e9*g1,g2_nS=1e9*g2,c1_ff=c1*1e15,c2_ff=c2*1e15,
                cm_effective_ff=cm_total*1e15,measured_dominant_3dB_Hz=p1,Allen_p1_Hz=gm1/(2*np.pi*cm_total*(gm1*gm2/(g1*g2))),
                Allen_p2_Hz=gm2/(2*np.pi*c2),Allen_nulling_pole_Hz=1/(2*np.pi*rm*c1),
                LHP_zero_Hz=1/(2*np.pi*cm_total*(rm-1/gm2)),
                model_poles_Hz=json.dumps([[float(q.real*1e6/(2*np.pi)),float(q.imag*1e6/(2*np.pi))] for q in d.roots()]),
                rational_fit_poles_Hz=json.dumps(roots),rational_fit_zeros_Hz=json.dumps(zeros),
                rational_fit_relative_rms=rms,
                measured_phase_cross_Hz=real["phase_crossings"][0]["frequency_Hz"] if real["phase_crossings"] else None,
                **{f"analytical_{k}":theory[k] for k in ("gain_dB","UGF_Hz","PM_min_deg","GM_min_dB")},
                **{f"measured_{k}":real[k] for k in ("gain_dB","UGF_Hz","PM_min_deg","GM_min_dB")}))
            ax.semilogx(f,db,line,color="#216293",label=f"{load} pF RC")
            ax.semilogx(f,m,line,color="#b05424",label=f"{load} pF model")
            phase_ax.semilogx(f,phase,line,color="#216293",label=f"{load} pF RC")
            phase_ax.semilogx(f,p,line,color="#b05424",label=f"{load} pF model")
        phase_ax.axhline(-180,color="gray",linewidth=.6)
        phase_ax.set(title=f"{corner}, {temp} °C, {vdd:g} V",xlabel="Frequency (Hz)",ylabel="Phase (°)")
        phase_ax.grid(alpha=.2)
        ax.axhline(0,color="gray",linewidth=.6)
        ax.set(title=f"{corner}, {temp} °C, {vdd:g} V",xlabel="Frequency (Hz)",ylabel="Gain (dB)")
        ax.grid(alpha=.2)
    axes[0,0].legend(fontsize=8)
    fig.savefig(output/"baseline_pole_zero_comparison.png",dpi=150)
    plt.close(fig)
    phase_axes[0,0].legend(fontsize=8)
    phase_fig.savefig(output/"baseline_phase_comparison.png",dpi=150)
    plt.close(phase_fig)
    write_csv(output/"baseline_pole_zero.csv",rows)


def detail(root,output):
    reference=json.loads((PVT.parent/"review-16s5hakz/metrics.json").read_text())
    out=[]
    metrics=("supply_A","vout_V","UGF_Hz","PM_min_deg","GM_min_dB","closed_bw_Hz","sr_rise_V_us",
             "sr_fall_V_us","settle_rise_s","settle_fall_s","psrr_1MHz_dB","inoise_V","onoise_V")
    for p in (root/"nominal/cases").glob("*/metrics.json"):
        candidate=json.loads(p.read_text())
        name,load=p.parent.name.rsplit("_",1)
        baseline=reference[f"E_{load}"]
        out.extend(dict(candidate=name,load=load,metric=k,value=candidate[k],baseline=baseline[k],
                        delta=candidate[k]-baseline[k],
                        relative_percent=100*(candidate[k]-baseline[k])/baseline[k] if baseline[k] else None)
                   for k in metrics if candidate.get(k) is not None and baseline.get(k) is not None)
    write_csv(output/"nominal_deltas.csv",out)
    geometry=[]
    for p in (root/"geometry").glob("*/geometry.json"):
        record=json.loads(p.read_text())
        proposed=record["best"][0] if record["best"] else None
        if proposed:
            m=proposed["optimized_passives"]
            geometry.append(dict(candidate=p.parent.name,fit=proposed["fits_original_allocation"],
                option=proposed["name"],width_um=proposed["size"][0],height_um=proposed["size"][1],
                area_um2=proposed["reserved_area_um2"],cap_W_um=m["capacitor_wl_um"][0],
                cap_L_um=m["capacitor_wl_um"][1],cap_fF=m["capacitor_electrical"]["model_ff"],
                R_kohm=m["resistor_electrical"]["nominal_small_signal_ohm"]/1e3,
                resistor_folds=m["resistor_folds"],resistor_segment_um=m["resistor_generator_segment_um"],
                resistor_effective_L_um=m["resistor_effective_geometry_um"]["l"],
                net1_span_um=m["net1_span_um"]))
    write_csv(output/"passive_geometry.csv",geometry)



def main(root):
    output=root/"analysis"
    output.mkdir(exist_ok=True)
    for stage in ("coarse","refine","qualified"):
        groups=candidates(root,stage)
        if not groups:
            continue
        summary=summarize(groups)
        write_csv(output/f"{stage}_summary.csv",summary)
        metrics=("c_ff","r_kohm","corner","temp_C","vdd_V","load_pF","gain_dB","UGF_Hz","PM_min_deg","GM_min_dB","gm_current_A","vout_V")
        write_csv(output/f"{stage}_points.csv",[{k:r[k] for k in metrics} for rows in groups.values() for r in rows])
        grid_plots(output,stage,summary)
    baseline_model(output)
    detail(root,output)


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("root",type=Path)
    main(p.parse_args().root)
