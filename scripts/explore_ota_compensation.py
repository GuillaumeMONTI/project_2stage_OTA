"""Diagnostic sweeps of the approved OTA extraction with passive model geometry overrides."""
import argparse
from itertools import product
import json
from pathlib import Path
import re
from tempfile import mkdtemp

from characterize_ota_layout import CELL, PINS, ROOT
from pvt_config import PROCESS_CORNERS, TEMPERATURES_C, SUPPLIES_V
from run_ota_post_layout_pvt import core, model_include, read_trace, simulate
from run_ota_dual_reference_pvt import measures

WORK = Path("work/post-layout/compensation-16s5hakz")
MODELS = dict(PROCESS_CORNERS)
BASELINE = (734.53, 180.45)
COARSE_C = (500,650,BASELINE[0],850,1000,1200)
COARSE_R = (60,100,140,BASELINE[1],220,260,300)
SCREEN = (("TT",27,1.8),("SNFP",-40,1.98),("FNSP",-40,1.62),
          ("SS",125,1.8),("FNSP",125,1.62))
PASSIVE = ROOT/"work/layout/floorplan-exploration/passive-0a186lgj/passive_measurements.json"


def dimensions(c_ff,r_kohm):
    from passive_models import iso_length
    coeff=json.loads(PASSIVE.read_text())["parameters"]
    w=21.0
    l=round(iso_length(w,c_ff,coeff),2)
    end=-46.62/.35**2+331.73/.35+20.576
    lr=round((r_kohm*1e3-end)*.35/2000,3)
    if (c_ff,r_kohm)==BASELINE:
        l,lr=17.19,31.49
    if not (2 <= l <= 30 and lr>0):
        raise ValueError(f"Geometry out of screen: {w}, {l}, {lr}")
    return w,l,lr


def diagnostic_body():
    rows=core("E")
    edits=0
    for i,line in enumerate(rows):
        if line.startswith("X") and "res_xhigh_po_0p35" in line:
            rows[i]=re.sub(r"\bl=\S+", "l={mr_l}",line)
            edits+=1
        if line.startswith("X") and "cap_mim_m3_1" in line:
            rows[i]=re.sub(r"\bw=\S+", "w={mc_w}",re.sub(r"\bl=\S+","l={mc_l}",line))
            edits+=1
    assert edits==2
    return rows


def prepare(root,stage,output, candidates_path=None):
    if stage=="coarse":
        candidates=list(product(COARSE_C, COARSE_R))
        corners=SCREEN
    else:
        candidates=json.loads(candidates_path.read_text())
        corners=SCREEN if stage=="refine" else tuple((c,t,v) for (c,_),t,v in
                 product(PROCESS_CORNERS,TEMPERATURES_C,SUPPLIES_V))
    jobs=[]
    cached=[]
    # Two or four geometry points in a process avoid repeated model parsing
    # without tying every result in a corner to one subprocess.
    chunk=4 if stage in {"coarse","refine"} else 2
    for corner,temp,vdd in corners:
        case=f"{corner}_{temp}_{vdd:.2f}"
        pending=[]
        for c,r in candidates:
            name=f"c{c:g}_r{r:g}"
            if (root/stage/case/f"{name}.json").exists():
                cached.append(f"{case}/{name}")
            else:
                pending.append([c,r])
        for i in range(0,len(pending),chunk):
            block=pending[i:i+chunk]
            jobs.append(dict(stage=f"Miller {stage} AC",activity=f"{case} {i//chunk+1} ({len(block)} points)",
                command=["/home/guillaume/eda/bin/iic-run","python3","scripts/explore_ota_compensation.py",
                         "case",str(root),stage,corner,str(temp),str(vdd),json.dumps(block)]))
    output.mkdir(parents=True,exist_ok=True)
    (output/"tasks.json").write_text(json.dumps(jobs,indent=2)+"\n")
    (output/"reused_checkpoints.json").write_text(json.dumps(cached,indent=2)+"\n")
    (output/"grid.json").write_text(json.dumps(candidates,indent=2)+"\n")


def deck(corner,temp,vdd,points,stage):
    lines=["OTA Miller geometry diagnostic",*model_include(MODELS[corner]),f".temp {temp}",
           ".param mc_w=21 mc_l=17.19 mr_l=31.49",
           f".subckt {CELL} {PINS}",*diagnostic_body(),f".ends {CELL}",
           f"X1 VDD ibias_500nA Vout Vin_P Vin_N 0 {CELL}",f"Vdd VDD 0 {vdd}",
           "IBIAS ibias_500nA 0 500n","Vin Vin_P 0 DC .6 AC 1","LFB Vin_N Vout 1G",
           "CFB Vin_N 0 1","Cload Vout 0 2p"]
    if stage=="coarse":
        loads=(2,4)
        samples=80
    elif stage=="refine":
        loads=(2,2.5,3,3.5,4)
        samples=120
    else:
        loads=(2,2.25,2.5,2.75,3,3.25,3.5,3.75,4)
        samples=120
    if stage!="coarse":
        lines.append("Iload_test 0 Vout DC 0 AC 0")
    control=[".control","set wr_singlescale","set wr_vecnames","set numdgt=12"]
    for i,(c,r) in enumerate(points):
        w,l,lr=dimensions(c,r)
        control += [f"alterparam mc_w = {w:g}",f"alterparam mc_l = {l:g}",
                    f"alterparam mr_l = {lr:g}","reset","op",
                    f"echo POINT{i}","print -i(Vdd)","print v(Vout)"]
        if stage=="coarse":
            for load in loads:
                control += [f"alter Cload {load:g}p",f"ac dec {samples} 1 100Meg",
                            "let aol=v(Vout)/(v(Vin_P)-v(Vin_N))",
                            f"wrdata trace_{i}_{load:g}.dat db(aol) (180/pi)*cph(aol)"]
        else:
            control += [f"ac dec {samples} 1 100Meg",
                        f"wrdata drive_{i}.dat v(Vout) v(Vin_N)",
                        "alter @Vin[acmag] = 0","alter @Iload_test[acmag] = 1",
                        f"ac dec {samples} 1 100Meg",
                        f"wrdata impedance_{i}.dat v(Vout) v(Vin_N)"]
    return "\n".join([*lines,*control,"quit",".endc",".end",""]),loads,samples


def loaded_traces(directory,index,loads):
    """Apply the exact single-node AC load update to two SPICE solves."""
    import numpy as np
    driven=np.asarray(read_trace(directory/f"drive_{index}.dat"))
    zin=np.asarray(read_trace(directory/f"impedance_{index}.dat"))
    if driven.shape!=zin.shape or driven.shape[1]!=5 or not np.array_equal(driven[:,0],zin[:,0]):
        raise ValueError("Incompatible AC load basis traces")
    f=driven[:,0]
    v0=driven[:,1]+1j*driven[:,2]
    vn0=driven[:,3]+1j*driven[:,4]
    zout=zin[:,1]+1j*zin[:,2]
    zn=zin[:,3]+1j*zin[:,4]
    traces={}
    for load in loads:
        y=2j*np.pi*f*(load-2)*1e-12
        vout=v0/(1+zout*y)
        vminus=vn0-zn*y*vout
        aol=vout/(1-vminus)
        trace=np.column_stack((f,20*np.log10(abs(aol)),np.unwrap(np.angle(aol))*180/np.pi))
        np.savetxt(directory/f"trace_{index}_{load:g}.dat",trace,fmt="%.12e",
                   header="frequency_Hz gain_dB phase_deg",comments="")
        traces[load]=trace.tolist()
    return traces



def case(root,stage,corner,temp,vdd,points):
    base=root/stage/f"{corner}_{temp}_{vdd:.2f}"
    base.mkdir(parents=True,exist_ok=True)
    points=[p for p in points if not (base/f"c{p[0]:g}_r{p[1]:g}.json").is_file()]
    if not points:
        return
    directory=Path(mkdtemp(prefix="attempt-",dir=base))
    text,loads,samples=deck(corner,temp,vdd,points,stage)
    (directory/"bench.spice").write_text(text)
    simulate(directory,timeout=420)
    log=(directory/"ngspice.log").read_text()
    for i,(c,r) in enumerate(points):
        marker=log.split(f"POINT{i}\n",1)[1]
        current=float(re.search(r"-i\(vdd\)\s*=\s*(\S+)",marker)[1])
        output=float(re.search(r"v\(vout\)\s*=\s*(\S+)",marker)[1])
        rows=[]
        reconstructed=loaded_traces(directory,i,loads) if stage!="coarse" else {}
        for load in loads:
            trace=reconstructed[load] if reconstructed else read_trace(directory/f"trace_{i}_{load:g}.dat")
            if len(trace)!=8*samples+1:
                raise ValueError("Incomplete simulation trace")
            rows.append(dict(corner=corner,temp_C=temp,vdd_V=vdd,load_pF=load,gm_current_A=current,
                             vout_V=output,c_ff=c,r_kohm=r,geometry_um=dimensions(c,r),**measures(trace)))
        target=base/f"c{c:g}_r{r:g}.json"
        tmp=target.with_suffix(".tmp")
        tmp.write_text(json.dumps({"attempt":directory.name,"rows":rows},indent=2)+"\n")
        tmp.replace(target)


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    commands=parser.add_subparsers(dest="action",required=True)
    p=commands.add_parser("prepare")
    p.add_argument("root",type=Path)
    p.add_argument("stage",choices=("coarse","refine","qualified"))
    p.add_argument("output",type=Path)
    p.add_argument("--candidates",type=Path)
    c=commands.add_parser("case")
    c.add_argument("root",type=Path)
    c.add_argument("stage",choices=("coarse","refine","qualified"))
    c.add_argument("corner",choices=MODELS)
    c.add_argument("temp",type=int)
    c.add_argument("vdd",type=float)
    c.add_argument("points")
    args=parser.parse_args()
    if args.action=="prepare":
        prepare(args.root,args.stage,args.output,args.candidates)
    else:
        case(args.root,args.stage,args.corner,args.temp,args.vdd,json.loads(args.points))
