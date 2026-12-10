"""Resumable final OTA combined SKY130 process and mismatch campaign."""
import argparse
from hashlib import sha256
from itertools import product
import json
import math
import os
from pathlib import Path
import re
import subprocess
from tempfile import mkdtemp
import time

from spice_consistency import assert_consistent
from characterize_ota_layout import CELL, PINS, ROOT, block, normalized_schematic
from pvt_config import TEMPERATURES_C, SUPPLIES_V
from requalify_ota_compensation import failed, write
from run_ota_dual_reference_pvt import measures
from run_ota_post_layout_pvt import read_trace, simulate

WORK = Path("work/post-layout/final-statistical")
PHYS = Path("work/layout/ota_approved_implementation/compensation-C-local1")
SOURCES = {"C_schematic": PHYS/"reference-C/ota_2stage_transistor.spice",
           "C_magic_rc": PHYS/"route-spacing-repair/pex-diagnostic/distributed_rc.spice"}
MODES = {"off":(0,0), "process":(1,0), "mismatch":(0,1), "combined":(1,1)}
LIB = Path("/foss/pdks/sky130A/libs.tech/combined/sky130.lib.spice")
CONDITIONS = tuple(product(TEMPERATURES_C, SUPPLIES_V))


def body(view):
    path = ROOT/SOURCES[view]
    rows = normalized_schematic(path) if view=="C_schematic" else block(path)
    mos = [x.lower().split() for x in rows if x.startswith("X") and "fet_01v8" in x]
    count = sum(int(next((x.split("=")[1] for x in m if x.startswith("mult=")),"1")) for m in mos)
    assert count == (36 if view=="C_schematic" else 88)
    assert all(next((x for x in m if x.startswith("nf=")),"nf=1")=="nf=1" for m in mos)
    return rows, mos


def statistical_models(pr, mm, *, all_models=False, model_cache=None):
    if all_models:
        return [f".lib {LIB} mc",f".param MC_PR_SWITCH={pr} MC_MM_SWITCH={mm}"]
    # Preserve the order and parameter files from the installed mc section.
    # Uninstantiated model families are omitted to avoid repeated parsing.
    paths = ["continuous/parameters_fet_tt.spice", "continuous/parameters_res_nom.spice",
             "continuous/parameters_cap_nom.spice", "continuous/models_global.spice",
             "continuous/models_fet/sky130_fd_pr__nfet_01v8.spice",
             "continuous/models_fet/sky130_fd_pr__pfet_01v8.spice",
             "continuous/models_resistors.spice", "continuous/models_capacitors.spice",
             "parameters/critical.spice","parameters/montecarlo.spice"]
    return [f".param MC_PR_SWITCH={pr} MC_MM_SWITCH={mm}",
            ".param corner_factor=1 process_mc_factor=1 mismatch_factor=1",
            *(f'.include "{(model_cache if model_cache and "/models_fet/" in segment else LIB.parent)/ (Path(segment).name if model_cache and "/models_fet/" in segment else segment)}"'
              for segment in paths)]


def deck(view, temp, supply, seed, mode, samples=60, probe=False, all_models=False, model_cache=None):
    pr, mm = MODES[mode]
    rows, mos = body(view)
    marker = ('@m.x1.'+mos[0][0]+'.m'+next(x for x in mos[0] if "fet_01v8" in x))
    probes = []
    if probe:
        probes = [f"print {marker}[id] {marker}[gm] {marker}[gds] {marker}[vth]"]
    lines = [f"OTA {view} combined statistical bench", f".options seed={seed}",
             *statistical_models(pr,mm,all_models=all_models,model_cache=model_cache),
             f".temp {temp}", f".subckt {CELL} {PINS}",*rows,f".ends {CELL}",
             f"X1 VDD ibias_500nA Vout Vin_P Vin_N 0 {CELL}", f"Vdd VDD 0 {supply}",
             "IBIAS ibias_500nA 0 500n","Vin Vin_P 0 DC .6 AC 1","LFB Vin_N Vout 1G",
             "CFB Vin_N 0 1","Cload Vout 0 2p",
             "Vpr model_pr 0 {MC_PR_SWITCH}","Vmm model_mm 0 {MC_MM_SWITCH}",
             "Vpolycd polycd 0 {sw_polycd}",
             "Vpolyres polysheet 0 {sw_sky130_fd_pr__res_xhigh_po_rs}",
             ".control", *(["set num_threads=1"] if os.environ.get("OMP_THREAD_LIMIT")=="1" else []),
             "set wr_singlescale","set wr_vecnames","set numdgt=13","op",
             "print v(Vout)","print -i(Vdd)","print v(ibias_500nA)",
             "print v(model_pr) v(model_mm) v(polycd) v(polysheet)",
             *probes]
    for load in (2,4):
        if load==4:
            lines.append("alter Cload 4p")
        lines.extend([f"ac dec {samples} 1 100Meg", "let aol=v(Vout)/(v(Vin_P)-v(Vin_N))",
                      f"wrdata ac_{load}.dat db(aol) (180/pi)*cph(aol)"])
    text = "\n".join([*lines,"quit",".endc",".end",""])
    assert_consistent((ROOT / SOURCES[view]).read_text(), text, CELL)
    return text


def result(directory, view, t, v, seed, mode, samples):
    log = (directory/"ngspice.log").read_text()
    scalars = {key.lower():float(value) for key,value in re.findall(
        r"(?m)^\s*(\S+)\s*=\s*([-+\d.eE]+)\s*$",log)}
    if (scalars["v(model_pr)"],scalars["v(model_mm)"]) != MODES[mode]:
        raise ValueError(f"Incorrect statistical switches in {directory}")
    rows = []
    for load in (2,4):
        trace = read_trace(directory/f"ac_{load}.dat")
        if len(trace)!=8*samples+1 or abs(trace[-1][0]-1e8)>1:
            raise ValueError("Incomplete statistical AC trace")
        levels = measures(trace)
        vos = (scalars["v(vout)"]*(1 + 10**(-levels["gain_dB"]/20))-.6)*1e6
        if not math.isfinite(vos) or not all(math.isfinite(x) for r in trace for x in r):
            raise ValueError("Nonfinite statistical output")
        rows.append(dict(view=view,temp_C=t,vdd_V=v,load_pF=load,seed=seed,mode=mode,
                         vos_uV=vos,current_A=scalars["-i(vdd)"],vout_V=scalars["v(vout)"],
                         **levels,violations=failed(levels)))
    return scalars, rows


def one(base, view, t, v, seed, mode, samples=60, probe=False, all_models=False, model_cache=None):
    base.mkdir(exist_ok=True,parents=True)
    target=base/"result.json"
    if target.is_file():
        return True
    attempt=Path(mkdtemp(prefix="attempt-",dir=base))
    (attempt/"bench.spice").write_text(deck(view,t,v,seed,mode,samples,probe,all_models,model_cache))
    start=time.monotonic()
    try:
        simulate(attempt,timeout=140)
        scalars, rows = result(attempt,view,t,v,seed,mode,samples)
        write(target,dict(attempt=attempt.name,elapsed_s=time.monotonic()-start,scalars=scalars,rows=rows))
        return True
    except (ValueError, KeyError, RuntimeError, OSError, ArithmeticError, subprocess.TimeoutExpired) as err:
        write(attempt/"failure.json",dict(error=str(err),elapsed_s=time.monotonic()-start))
        return False


def seed_at(view, t, v, index):
    return 800001 + index + 1000*CONDITIONS.index((t,v)) + 10000*list(SOURCES).index(view)


def sample_group(root, view, t, v, lower, upper):
    base=root/"full"/view/f"{t}_{v:.2f}"
    if (root/"single-thread-qualified.json").is_file():
        os.environ.update(OMP_NUM_THREADS="1", OMP_THREAD_LIMIT="1", OMP_WAIT_POLICY="PASSIVE")
    success=True
    for index in range(lower,upper):
        seed=seed_at(view,t,v,index)
        ok=one(base/f"s{index:03d}",view,t,v,seed,"combined",model_cache=(root/"models").resolve())
        success=success and ok
    return success


def prepare(root,batch,stage):
    batch.mkdir(exist_ok=True,parents=True)
    new, cached = [], []
    def task(activity, args):
        new.append(dict(stage=f"Final OTA statistical {stage}", activity=activity,
                        command=["/home/guillaume/eda/bin/iic-run","python3","scripts/run_ota_final_mc.py",str(root),*args]))
    if stage=="pilot":
        def add_pilot(view, mode, seed, tag, count):
            path = root/"pilot"/view/f"{mode}-{seed}-{tag}"/"result.json"
            if path.is_file():
                cached.append(str(path))
            else:
                task(f"{view} {mode} {tag} seed {seed}",["pilot",view,mode,str(seed),tag,str(count)])
        for view in SOURCES:
            for mode in MODES:
                for seed in range(69501,69504):
                    add_pilot(view,mode,seed,"base",60)
            for tag,count in (("replicate",60),("dense",200),("full_library",60),("pruned",60)):
                add_pilot(view,"combined",69501,tag,count)
            for seed in (69502,69503):
                add_pilot(view,"combined",seed,"pruned",60)
    else:
        status=json.loads((root/"pilot-qualification.json").read_text())
        if status["status"]!="pass":
            raise ValueError("Pilot qualification must pass before starting the full campaign")
        for view,(t,v) in product(SOURCES,CONDITIONS):
            for lower in range(0,300,10):
                upper=lower+10
                base=root/"full"/view/f"{t}_{v:.2f}"
                if all((base/f"s{i:03d}"/"result.json").is_file() for i in range(lower,upper)):
                    cached.append(f"{view} {t} {v} {lower}:{upper}")
                    continue
                task(f"{view} {t}C {v:.2f}V samples {lower}:{upper}",
                     ["group",view,str(t),str(v),str(lower),str(upper)])
    write(batch/"tasks.json",new)
    write(batch/"reused_checkpoints.json",cached)


def qualify(root):
    evidence={}
    keys=("gain_dB","UGF_Hz","PM_min_deg","GM_min_dB","current_A","vos_uV")
    for view in SOURCES:
        def get(mode, seed, tag="base"):
            return json.loads((root/"pilot"/view/f"{mode}-{seed}-{tag}"/"result.json").read_text())

        modes={mode:[get(mode,seed) for seed in range(69501,69504)] for mode in MODES}
        base=modes["combined"][0]
        repeat=get("combined",69501,"replicate")
        dense=get("combined",69501,"dense")
        library=get("combined",69501,"full_library")
        assert base["rows"]==repeat["rows"]
        probes={mode:{"offset_uV":[d["rows"][0]["vos_uV"] for d in data],
                      "polycd":[d["scalars"]["v(polycd)"] for d in data],
                      "sheet":[d["scalars"]["v(polysheet)"] for d in data]}
                for mode,data in modes.items()}
        assert len(set(probes["off"]["offset_uV"]))==1
        assert len(set(probes["mismatch"]["offset_uV"]))==3 and len(set(probes["mismatch"]["polycd"]))==1
        assert all(len(set(probes[name]["polycd"]))==3 for name in ("process","combined"))
        def difference(other):
            return {k:max(abs(a[k]-b[k]) for a,b in zip(base["rows"],other["rows"])) for k in keys}
        dense_delta=difference(dense)
        library_delta=difference(library)
        pruned=[get("combined",s,"pruned") for s in range(69501,69504)]
        for original, compact in zip(modes["combined"],pruned,strict=True):
            assert original["rows"]==compact["rows"]
        assert dense_delta["UGF_Hz"] < 100 and dense_delta["PM_min_deg"] < .02 and dense_delta["GM_min_dB"] < .02
        assert library_delta["UGF_Hz"] < .01 and library_delta["vos_uV"] < .001
        evidence[view]=dict(switch_tests=probes,dense_grid_max_delta=dense_delta,full_library_max_delta=library_delta,
                            repeatable=True,measured_seconds=[d["elapsed_s"] for d in modes["combined"]],
                            pruned_model_seconds=[d["elapsed_s"] for d in pruned])
    write(root/"pilot-qualification.json",{"status":"pass","views":evidence,
                                          "sources":{v:sha256((ROOT/p).read_bytes()).hexdigest() for v,p in SOURCES.items()}})


def build_models(root):
    models=root/"models"
    models.mkdir(exist_ok=True,parents=True)
    all_mos=[m for view in SOURCES for m in body(view)[1]]
    for polarity in ("nfet","pfet"):
        model=f"sky130_fd_pr__{polarity}_01v8.spice"
        dimensions=set()
        for device in all_mos:
            if not any(f"__{polarity}_01v8" in x for x in device):
                continue
            p=dict(x.split("=",1) for x in device if "=" in x)
            dimensions.add((float(p["w"])*1e-6,float(p["l"])*1e-6))
        source=LIB.parent/"continuous/models_fet"/model
        prefix,*bins=re.split(r"(?mi)(?=^\.model\s)",source.read_text())
        last,ending=re.split(r"(?mi)(?=^\.ends\b)",bins[-1],maxsplit=1)
        bins[-1]=last
        used=[]
        covered=set()
        for b in bins:
            limits={k.lower():float(v) for k,v in re.findall(r"(?i)\b([wl]m(?:in|ax))\s*=\s*([\d.eE+-]+)",b)}
            hits={(w,l) for w,l in dimensions if limits["wmin"]-1e-12<=w<=limits["wmax"]+1e-12
                  and limits["lmin"]-1e-12<=l<=limits["lmax"]+1e-12}
            if hits:
                used.append(b)
                covered.update(hits)
        if covered!=dimensions:
            raise ValueError(f"{model} missing bins for {dimensions-covered}")
        (models/model).write_text(prefix+"".join(used)+ending)
        print(f"{model}: retained {len(used)} of {len(bins)} bins")


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("root",type=Path)
    sub=p.add_subparsers(dest="action",required=True)
    pr=sub.add_parser("prepare")
    pr.add_argument("batch",type=Path)
    pr.add_argument("stage",choices=("pilot","full"))
    sub.add_parser("qualify")
    sub.add_parser("build-models")
    a=sub.add_parser("pilot")
    a.add_argument("view",choices=SOURCES)
    a.add_argument("mode",choices=MODES)
    a.add_argument("seed",type=int)
    a.add_argument("tag")
    a.add_argument("samples",type=int)
    g=sub.add_parser("group")
    g.add_argument("view",choices=SOURCES)
    g.add_argument("temp",type=int)
    g.add_argument("supply",type=float)
    g.add_argument("lower",type=int)
    g.add_argument("upper",type=int)
    args=p.parse_args()
    if args.action=="prepare":
        prepare(args.root,args.batch,args.stage)
    elif args.action=="qualify":
        qualify(args.root)
    elif args.action=="build-models":
        build_models(args.root)
    elif args.action=="pilot":
        base=args.root/"pilot"/args.view/f"{args.mode}-{args.seed}-{args.tag}"
        raise SystemExit(not one(base,args.view,27,1.8,args.seed,args.mode,args.samples,True,
                                 args.tag=="full_library",
                                 (args.root/"models").resolve() if args.tag=="pruned" else None))
    else:
        raise SystemExit(not sample_group(args.root,args.view,args.temp,args.supply,args.lower,args.upper))
