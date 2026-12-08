"""Summarize checkpointed PVT and scoped OTA diagnostic results."""
import argparse
from collections import defaultdict
import csv
from itertools import product
import json
from pathlib import Path
import re
import statistics
from math import atan2, degrees, pi

from pvt_config import A0_MIN_DB, GM_MIN_DB, PM_MIN_DEG
from report_ota_layout_characterization import crossing, table
from run_ota_post_layout_pvt import ARCHIVE, CORE, core, load_checkpoints, read_trace
from run_ota_dual_reference_pvt import measures


THRESHOLDS = {"gain_dB":A0_MIN_DB,"PM_min_deg":PM_MIN_DEG,"GM_min_dB":GM_MIN_DB}
METRICS = ("dc_gain_dB","gain_dB","UGF_Hz","PM_min_deg","GM_min_dB","current_A","vout_V","bias_V")


def key(r):
    return r["corner"],r["temperature_C"],r["vdd_V"],r["load_pF"]


def csv_rows(path,rows):
    if not rows:
        return
    with path.open("w") as stream:
        writer=csv.DictWriter(stream,fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)


def condition(r):
    return dict(zip(("corner","temperature_C","vdd_V","load_pF"),key(r)))


def main(root):
    output=root/"analysis"
    output.mkdir(exist_ok=True)
    from hashlib import sha256
    paths=dict(CORE, B_archive=ARCHIVE)
    (output/"provenance.json").write_text(json.dumps({name:{"path":str(path),
                         "sha256":sha256(path.read_bytes()).hexdigest()} for name,path in paths.items()},indent=2)+"\n")
    observed=load_checkpoints(root,"matrix")
    archive=[r for r in json.loads(ARCHIVE.read_text()) if r["reference"]=="B"]
    ref={key(r):r for r in archive}
    cross=[]
    for r in observed:
        if r["reference"]=="B":
            baseline=ref[key(r)]
            cross.append(dict(**condition(r),**{"delta_"+m:r[m]-baseline[m] for m in
                         ("gain_dB","UGF_Hz","PM_min_deg","GM_min_dB")
                         if r[m] is not None and baseline[m] is not None}))
            cmp={m:abs(r[m]-baseline[m]) if r[m] is not None and baseline[m] is not None
                 else (0 if r[m] is baseline[m] else float("inf"))
                 for m in ("gain_dB","UGF_Hz","PM_min_deg","GM_min_dB")}
            if any(cmp[m]>tol for m,tol in (("gain_dB",.01),("UGF_Hz",max(100,abs(baseline["UGF_Hz"])*.0005)),("PM_min_deg",.01),("GM_min_dB",.01))):
                raise ValueError(f"Reference B archive agreement outside tolerance: {key(r)}, {cmp}")
            r.update({m:baseline[m] for m in ("gain_dB","UGF_Hz","PM_min_deg","GM_min_dB",
                                              "phase_crossings","unity_crossings")})
    csv_rows(output/"B_archive_crosscheck.csv",cross)
    rows=sorted(observed+load_checkpoints(root,"limits"),
                key=lambda r:(r["reference"],key(r)))
    csv_rows(output/"pvt_metrics.csv",[dict(reference=r["reference"],**condition(r),
                                            **{m:r[m] for m in METRICS}) for r in rows])
    (output/"pvt_crossings.json").write_text(json.dumps(rows,indent=2,allow_nan=False)+"\n")
    violations=[]
    for r in rows:
        for m,limit in THRESHOLDS.items():
            value=r[m]
            if value is None or value>=limit:
                continue
            b=ref[key(r)][m]
            state=("pre-existing schematic" if b is not None and b<limit else "additional post-layout")
            violations.append(dict(reference=r["reference"],**condition(r),metric=m,limit=limit,
                                   value=value,B_value=b,classification=state))
    csv_rows(output/"violations.csv",violations)
    minima=[]
    for view,load in product(("B","C","D","E","F"),(2,4)):
        subset=[r for r in rows if r["reference"]==view and r["load_pF"]==load]
        for metric in METRICS:
            covered=[r for r in subset if r[metric] is not None]
            if covered:
                a=min(covered,key=lambda r:r[metric])
                b=max(covered,key=lambda r:r[metric])
                minima.append(dict(reference=view,load_pF=load,metric=metric,condition_count=len(covered),
                    minimum=a[metric],min_corner=a["corner"],min_temp_C=a["temperature_C"],min_vdd_V=a["vdd_V"],
                    maximum=b[metric],max_corner=b["corner"],max_temp_C=b["temperature_C"],max_vdd_V=b["vdd_V"]))
    csv_rows(output/"limits.csv",minima)
    lookup={(r["reference"],key(r)):r for r in rows}
    deltas=[]
    for r in rows:
        for view in {"B":(),"C":("B",),"D":("B","C"),"E":("B","D"),"F":("E",)}[r["reference"]]:
            other=lookup.get((view,key(r)))
            if other:
                for m in METRICS:
                    a,b=r[m],other[m]
                    if a is not None and b is not None:
                        deltas.append(dict(reference=r["reference"],comparison=view,**condition(r),
                                           metric=m,value=a,baseline=b,signed_delta=a-b,
                                           relative_percent=(100*(10**((a-b)/20)-1)
                                               if m.endswith("_dB") else 100*(a-b)/abs(b) if b else None)))
    csv_rows(output/"deltas.csv",deltas)
    diagnostics(root,output)
    operating_points(root,output)
    if rows:
        plots(rows,output)
    psrr_plot(root,output)


def diagnostics(root,output):
    rows=[]
    for path in sorted((root/"probes").glob("*/*/complete.json")):
        case,name=path.parent.parent.name,path.parent.name
        for load in (2,4):
            result=measures(read_trace(path.parent/f"gain_{load}.dat"))
            psrr_data=read_trace(path.parent/f"psrr_{load}.dat")
            record=dict(case=case,probe=name,load_pF=load,changed=json.loads(path.read_text())["changed"],
                        **{k:result[k] for k in ("gain_dB","UGF_Hz","PM_min_deg","GM_min_dB")})
            for f in (1,1000,100000,1000000,10000000):
                record[f"PSRR_{f}Hz_dB"]=min(psrr_data,key=lambda p:abs(p[0]-f))[1]
            rows.append(record)
    reference={(r["case"],r["load_pF"]):r for r in rows if r["probe"]=="E_baseline"}
    for record in rows:
        baseline=reference.get((record["case"],record["load_pF"]))
        for key in ("gain_dB","UGF_Hz","PM_min_deg","GM_min_dB","PSRR_1000000Hz_dB"):
            record["delta_"+key]=(record[key]-baseline[key]
               if baseline and record[key] is not None and baseline[key] is not None else None)
    csv_rows(output/"cap_psrr_probes.csv",rows)
    transient=[]
    for path in sorted((root/"transient").glob("*/*/complete.json")):
        for step in (2,10):
            t,_,v=table(path.parent/f"tran_{step}ns.dat").T
            result={}
            for edge,up,levels,start,stop in (("rise",True,(.51,.69),5e-6,15e-6),
                                               ("fall",False,(.69,.51),15e-6,20e-6)):
                mask=(t>=start-2e-8)&(t<stop)
                tt,yy=t[mask],v[mask]
                a,b=(crossing(tt,yy,q,up) for q in levels)
                result[f"{edge}_V_per_us"]=.18e-6/(b-a) if a is not None and b is not None else None
                hits=((yy[:-1]<levels[1])&(yy[1:]>=levels[1]) if up else
                      (yy[:-1]>levels[1])&(yy[1:]<=levels[1]))
                count=int(hits.sum())
                result[f"{edge}_end_threshold_crossings"]=count
                last=crossing(tt[::-1],yy[::-1],levels[1],not up) if count else None
                result[f"{edge}_to_last_crossing_V_per_us"]=.18e-6/(last-a) if last is not None and a is not None else None
            transient.append(dict(case=path.parent.parent.name,view=path.parent.name,step_ns=step,**result))
    csv_rows(output/"transient_steps.csv",transient)
    currents=[]
    for path in sorted((root/"transient").glob("*/*/complete.json")):
        for step in (2,10):
            branch=path.parent/f"branch_{step}ns.dat"
            if not branch.exists():
                continue
            t,_,v=table(path.parent/f"tran_{step}ns.dat").T
            time,p,n,m,out_s1,net1=table(branch).T
            if len(time)!=len(t) or max(abs(time-t))>1e-14:
                raise ValueError(f"Unaligned slew current trace: {branch}")
            for label,up,levels in (("rise",True,(.51,.69)),("fall",False,(.69,.51))):
                a,b=(crossing(t,v,q,up) for q in levels)
                if a is None or b is None:
                    continue
                import numpy as np
                x=np.concatenate(([a],t[(t>a)&(t<b)],[b]))
                def average(y):
                    resolved=np.interp(x,t,y)
                    return float(np.sum((resolved[:-1]+resolved[1:])*np.diff(x))/(2*(b-a)))
                currents.append(dict(case=path.parent.parent.name,view=path.parent.name,step_ns=step,edge=label,
                    p_into_device_uA=average(p)*1e6,n_into_device_uA=average(n)*1e6,
                    miller_R_into_device_uA=average(m)*1e6,
                    CL_current_uA=2e-6*(levels[1]-levels[0])/(b-a),
                    mean_out_s1_V=average(out_s1),mean_net1_V=average(net1)))
    csv_rows(output/"slew_branch_currents.csv",currents)
    phasor_out=root/"psrr-phasors"
    if (phasor_out/"complete.json").exists():
        data=table(phasor_out/"phasors.dat")[0]
        inventory=json.loads((phasor_out/"mapping.json").read_text())
        volts=dict(zip(inventory["nodes"],data[1::2]+1j*data[2::2],strict=True))
        volts["GND"]=0
        branch=[]
        for name,a,b,value in inventory["branches"]:
            cap=float(value[:-1])*{"f":1e-15,"p":1e-12}[value[-1]] if value[-1].isalpha() else float(value)
            dv=volts[a]-volts[b]
            current=2j*pi*data[0]*cap*dv
            branch.append(dict(name=name,node_a=a,node_b=b,cap_fF=cap*1e15,drive_V_per_V=abs(dv),
                               current_nA_per_V=abs(current)*1e9,phase_deg=degrees(atan2(current.imag,current.real))))
        csv_rows(output/"psrr_edge_phasors.csv",branch)


def role(line):
    words=line.lower().split()
    if not words or not words[0].startswith("x") or not any("fet_01v8" in w for w in words):
        return None
    d,g,s,b=(node.split(".")[0] for node in words[1:5])
    if d==g==s==b:
        return None
    if g in ("vin_n","vin_p"):
        return "PDIFF_"+g[-1].upper()
    if b=="vdd":
        return "PTAIL_1" if "vcm" in (d,s) else "PTAIL_0" if "ibias_500na" in (d,s) else "PTAIL_2"
    return "NLOAD_2" if g=="out_s1" else "NLOAD_0" if "vdiode_n" in (d,s) else "NLOAD_1"


def operating_points(root,output):
    rows=[]
    mapping={v:{line.split()[0].lower():role(line) for line in core(v) if role(line)}
             for v in ("B","C","D","E","F")}
    for path in sorted(root.glob("*/*/result.json")):
        doc=json.loads(path.read_text())
        context=doc["rows"][0]
        for file in sorted((path.parent/doc["attempt"]).glob("op_?.json")):
            view=file.stem[-1]
            group=defaultdict(list)
            for entry,value in json.loads(file.read_text()).items():
                m=re.fullmatch(r"@m\.x[a-z]\.([^.]+)\.[^\[]+\[([^]]+)\]",entry)
                if m:
                    group[m[1]].append((m[2],value))
            aggregated=defaultdict(list)
            for instance, values in group.items():
                label=mapping[view].get(instance)
                if label:
                    aggregated[label].append(dict(values))
            for label,devices in aggregated.items():
                rows.append(dict(reference=view,corner=context["corner"],temperature_C=context["temperature_C"],
                    vdd_V=context["vdd_V"],group=label,instances=len(devices),
                    sum_abs_Id_A=sum(abs(v["id"]) for v in devices),sum_gm_S=sum(v["gm"] for v in devices),
                    sum_gds_S=sum(v["gds"] for v in devices),sum_cgg_F=sum(v["cgg"] for v in devices),
                    min_abs_vds_minus_vdsat_V=min(abs(v["vds"])-abs(v["vdsat"]) for v in devices),
                    median_effective_Vgs_V=statistics.median(v["vgs"]-min(0,v["vds"]) for v in devices)))
    csv_rows(output/"device_group_operating_points.csv",rows)


def psrr_plot(root,output):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    fig,ax=plt.subplots(figsize=(8,5))
    nominal=root.parent/"review-16s5hakz/cases"
    for view in ("B","C","D","E"):
        trace=nominal/f"{view}_4p/psrr.dat"
        if trace.is_file():
            f,y=table(trace).T
            ax.semilogx(f,y,label=view)
    for probe in ("bias_all","bias_vdd","bias_vout","half_layout_C","out_all"):
        trace=root/"probes/tt_27_1.80"/probe/"psrr_4.dat"
        if trace.is_file():
            f,y=table(trace).T
            ax.semilogx(f,y,linestyle="--",label=probe.replace("_"," "))
    ax.set(title="Positive-supply rejection · TT, 27 °C, 1.8 V, 4 pF",
           xlabel="Frequency (Hz)",ylabel="PSRR+ (dB)")
    ax.legend(ncol=2,fontsize=8)
    ax.grid(alpha=.22)
    fig.tight_layout()
    fig.savefig(output/"psrr_path_comparison.png",dpi=150)
    plt.close(fig)



def plots(rows,output):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    fig,axes=plt.subplots(1,2,figsize=(10,4.7),sharey=True)
    for ax,load in zip(axes,(2,4),strict=True):
        for v,c in zip(("B","C","D","E"),("#3647a7","#1d8f78","#d07429","#a73363"),strict=True):
            pts=[r for r in rows if r["reference"]==v and r["load_pF"]==load
                 and r["GM_min_dB"] is not None]
            for t in (-40,27,125):
                values=[r["GM_min_dB"] for r in pts if r["temperature_C"]==t]
                if values:
                    offset={"B":-4.5,"C":-1.5,"D":1.5,"E":4.5}[v]
                    ax.scatter([t+offset]*len(values),values,s=14,alpha=.55,color=c,label=v if t==-40 else None)
        ax.axhline(GM_MIN_DB,color="#4d4d4d",linestyle="--",linewidth=1)
        ax.set(xlabel="Temperature (°C)",title=f"{load} pF")
        ax.set_xticks([-40,27,125])
        ax.grid(alpha=.2)
    axes[0].set_ylabel("Gain margin (dB)")
    if axes[0].get_legend_handles_labels()[0]:
        axes[0].legend()
    fig.tight_layout()
    fig.savefig(output/"gain_margin_temperature.png",dpi=150)
    plt.close(fig)


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("root",type=Path)
    main(parser.parse_args().root)
