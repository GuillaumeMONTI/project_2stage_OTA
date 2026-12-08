"""Check Reference C closed-loop functionality using selected archived random draws."""
import argparse
import csv
import json
import os
from pathlib import Path
from tempfile import mkdtemp

import numpy as np

from requalify_ota_compensation import write
from run_ota_post_layout_pvt import simulate
from report_ota_layout_characterization import crossing

WORK=Path("work/post-layout/reference-C-acceptance")
HIST=Path("work/post-layout/final-statistical/analysis/samples.csv")
LEVELS=(6,8,9,10)


def csv_write(path,rows):
    with path.open("w") as stream:
        writer=csv.DictWriter(stream,fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)


def prepare(root,batch):
    with HIST.open() as stream:
        population=list(csv.DictReader(stream))
    assert len(population)==10800
    keys={(r["view"],r["seed"],r["load_pF"]) for r in population}
    assert len(keys)==len(population)
    groups={}
    for row in population:
        gid=tuple(row[k] for k in ("view","temp_C","vdd_V","load_pF"))
        groups.setdefault(gid,[]).append(float(row["GM_min_dB"]))
    result=[]
    for (view,t,v,cl),margins in sorted(groups.items()):
        assert len(margins)==300
        for criterion in LEVELS:
            result.append(dict(view=view,temp_C=t,supply_V=v,load_pF=cl,criterion_dB=criterion,n=len(margins),
                         below=sum(x<criterion for x in margins),equal=sum(x==criterion for x in margins),
                         minimum_dB=min(margins),p01_dB=np.quantile(margins,.01),p05_dB=np.quantile(margins,.05)))
    root.mkdir(exist_ok=True,parents=True)
    csv_write(root/"threshold_compliance.csv",result)
    rc=[r for r in population if r["view"]=="C_magic_rc"]
    cold=[r for r in rc if r["temp_C"]=="-40" and r["load_pF"]=="2"]
    seeds={r["seed"]:(r,"GM < 9 dB") for r in cold if float(r["GM_min_dB"])<9}
    for supply in ("1.62","1.8","1.98"):
        candidates=[r for r in cold if r["vdd_V"]==supply]
        for target in (9.5,10.05):
            row=min(candidates,key=lambda r:abs(float(r["GM_min_dB"])-target))
            seeds.setdefault(row["seed"],(row,f"Near {target:g} dB"))
    for t,load,metric in (("27","2","GM_min_dB"),("125","4","PM_min_deg")):
        subset=sorted((r for r in rc if r["temp_C"]==t and r["load_pF"]==load),key=lambda r:float(r[metric]))
        row=subset[len(subset)//2] if t=="27" else subset[0]
        seeds[row["seed"]]=(row,"Nominal median" if t=="27" else "Hot minimum PM")
    planned=[]
    worst=min(cold,key=lambda r:float(r["GM_min_dB"]))["seed"]
    for seed,(r,label) in seeds.items():
        scenarios=[(2,100,.001,10),(4,100,.001,10)]
        if label=="GM < 9 dB" or label in ("Nominal median","Hot minimum PM"):
            scenarios.extend([(3,10000,.001,10),(2,100000,.001,10),(4,100000,.001,10)])
        if seed==worst:
            scenarios.extend([(2,100000,100000,10),(4,100000,100000,10),
                              (2,100,.001,5),(2,100000,.001,5)])
        for cl,source,feedback,step in scenarios:
            case=dict(seed=int(seed),checkpoint=r["checkpoint"],label=label,load_pF=cl,source_ohm=source,
                      feedback_ohm=feedback,step_ns=step,original_GM_dB=float(r["GM_min_dB"]),
                      temp_C=int(r["temp_C"]),vdd_V=float(r["vdd_V"]))
            planned.append(case)
    batch.mkdir(exist_ok=True,parents=True)
    write(batch/"manifest.json",planned)
    tasks=[dict(stage="Reference C functional acceptance",activity=f"{c['seed']} {c['load_pF']}p {c['source_ohm']:g}Ω {c['step_ns']}ns",
                command=["/home/guillaume/eda/bin/iic-run","python3","scripts/replay_ota_functional_acceptance.py",
                         str(root),"run",json.dumps(c)]) for c in planned]
    write(batch/"tasks.json",tasks)


def trace(path):
    return np.loadtxt(path,skiprows=1,ndmin=2)


def step_metrics(wave, amplitude, dwell_us=10):
    t,src,y=wave.T
    states=[]
    middle=(5+dwell_us)*1e-6
    end=(5+2*dwell_us)*1e-6
    for name,start,stop,sign in (("rise",5e-6,middle,1),("fall",middle,end,-1)):
        initial=np.median(y[(t>start-.5e-6)&(t<start)])
        mask=(t>=start)&(t<stop)
        tt,yy=t[mask],y[mask]
        final=np.median(yy[tt>=stop-.5e-6])
        excursion=abs(final-initial)
        residual=np.abs(yy-final)
        def last_exit(tol):
            outside=np.flatnonzero(residual>tol)
            if not len(outside):
                return 0.
            i=outside[-1]
            if i>=len(tt)-1:
                return None
            return float((tt[i]+(tt[i+1]-tt[i])*(residual[i]-tol)/(residual[i]-residual[i+1])-start)*1e6)
        error=sign*(yy-final)
        # Record opposite crossings of the final band to separate ringing from slow settling.
        returns=int(np.count_nonzero((error[:-1]>1e-5)&(error[1:]<=1e-5)))
        low,high=initial+sign*.2*amplitude,initial+sign*.8*amplitude
        a,b=(crossing(tt,yy,v,sign>0) for v in (low,high))
        states.append(dict(direction=name,initial_V=float(initial),final_V=float(final),
            excursion_V=float(excursion),overshoot_pct=float(max(0,error.max())/excursion*100) if excursion else None,
            settling_1pct_us=last_exit(.01*amplitude),settling_10uV_us=last_exit(1e-5),
            late_pp_uV=float(np.ptp(yy[tt>=stop-.5e-6])*1e6),ring_band_returns=returns,
            slew_V_per_us=.6*amplitude/(b-a)*1e-6 if a is not None and b is not None and b>a else None))
    return states


def simulate_case(root,c):
    os.environ.update(OMP_NUM_THREADS="1",OMP_THREAD_LIMIT="1",OMP_WAIT_POLICY="PASSIVE")
    cp=Path(c["checkpoint"])
    old=json.loads(cp.read_text())
    bench=(cp.parent/old["attempt"]/"bench.spice").read_text()
    prefix=bench.split(".ends ota_2stage_transistor",1)[0]+".ends ota_2stage_transistor\n"
    destination=root/"cases"/f'{c["seed"]}_{c["load_pF"]}p_{c["source_ohm"]:g}_{c["feedback_ohm"]:g}_{c["step_ns"]}ns'
    if "loop_boost" in c:
        destination=destination.with_name(destination.name+f'_beta{c["loop_boost"]:.4f}')
    if "bias_ohm" in c:
        destination=destination.with_name(destination.name+f'_bias{c["bias_ohm"]:g}')
    dwell=c.get("dwell_us",10)
    if dwell!=10:
        destination=destination.with_name(destination.name+f'_dwell{dwell:g}')
    destination.mkdir(exist_ok=True,parents=True)
    if (destination/"result.json").exists():
        return
    attempt=Path(mkdtemp(prefix="attempt-",dir=destination))
    feedback="Vout"
    feedback_source=""
    if "loop_boost" in c:
        feedback="fbboost"
        feedback_source=f"Bboost fbboost Vout v=({c['loop_boost']:.12g}-1)*(v(Vout)-.6)"
    bias_source=""
    if "bias_ohm" in c:
        bias_dc=old["scalars"]["v(ibias_500na)"]
        bias_source=f"Vbref bref 0 {bias_dc:.12g}\nRbias ibias_500nA bref {c['bias_ohm']:g}"
    text=prefix+f"""X1 VDD ibias_500nA Vout Vin_P Vin_N 0 ota_2stage_transistor
Vdd VDD 0 {c['vdd_V']}
Ibias ibias_500nA 0 500n
{bias_source}
Cload Vout 0 {c['load_pF']}p
Vp src 0 pulse(.595 .605 5u 1n 1n {dwell}u {2*dwell}u) ac 1
Rp src Vin_P {c['source_ohm']}
{feedback_source}
Rf {feedback} Vin_N {c['feedback_ohm']}
Vpr model_pr 0 {{MC_PR_SWITCH}}
Vmm model_mm 0 {{MC_MM_SWITCH}}
Vpolycd polycd 0 {{sw_polycd}}
Vpolyres polysheet 0 {{sw_sky130_fd_pr__res_xhigh_po_rs}}
.control
set num_threads=1
set wr_singlescale
set wr_vecnames
set numdgt=13
op
print v(model_pr) v(model_mm) v(polycd) v(polysheet)
ac dec 100 1 100Meg
wrdata closed.dat db(v(Vout)) (180/pi)*cph(v(Vout))
tran {c['step_ns']}n {6+2*dwell}u
wrdata small.dat v(src) v(Vout)
alter @Vp[pulse] = [ .45 .75 5u 1n 1n {dwell}u {2*dwell}u ]
tran {c['step_ns']}n {6+2*dwell}u
wrdata large.dat v(src) v(Vout)
quit
.endc
.end
"""
    (attempt/"bench.spice").write_text(text)
    simulate(attempt,timeout=420)
    import re
    log=(attempt/"ngspice.log").read_text()
    for name in ("model_pr","model_mm","polycd","polysheet"):
        match=re.search(rf"(?m)^v\({name}\)\s*=\s*(\S+)",log)
        if not match or float(match[1])!=old["scalars"][f"v({name})"]:
            raise ValueError(f"Statistical replays changed {name} for {c['seed']}")
    ac=trace(attempt/"closed.dat")
    small,large=(trace(attempt/f"{name}.dat") for name in ("small","large"))
    if abs(np.ptp(small[:,1])-.01)>1e-5 or abs(np.ptp(large[:,1])-.3)>1e-5:
        raise ValueError("Wrong stimulus amplitude")
    bw=crossing(np.log10(ac[:,0]),ac[:,1],ac[0,1]-3,False)
    write(destination/"result.json",dict(loop_boost=c.get("loop_boost",1),**{k:v for k,v in c.items() if k!="loop_boost"},
                            attempt=attempt.name,closed_peaking_dB=float(ac[:,1].max()-ac[0,1]),
                            closed_bw_Hz=10**bw if bw is not None else None,
                            small=step_metrics(small,.01,dwell),large=step_metrics(large,.3,dwell)))


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("root",type=Path)
    sub=p.add_subparsers(dest="action",required=True)
    pp=sub.add_parser("prepare")
    pp.add_argument("batch",type=Path)
    rr=sub.add_parser("run")
    rr.add_argument("case")
    a=p.parse_args()
    if a.action=="prepare":
        prepare(a.root,a.batch)
    else:
        simulate_case(a.root,json.loads(a.case))
