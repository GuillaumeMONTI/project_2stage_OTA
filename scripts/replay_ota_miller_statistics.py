"""Screen bounded compensation alternatives using saved and independent seeds."""
import argparse
import json
import os
from pathlib import Path
import re
from tempfile import mkdtemp

from requalify_ota_compensation import write
from run_ota_final_mc import deck, result
from run_ota_post_layout_pvt import simulate
from sweep_ota_miller_resistance import geometry

HISTORY=Path("work/post-layout/final-statistical")
VIEW="C_magic_rc"
POINTS=((885,115),(950,110),(1000,105),(1000,100),(1050,100),(1100,95),(1150,95))
CONDITIONS=((-40,1.62,2,"GM_min_dB"),(-40,1.8,2,"GM_min_dB"),(-40,1.98,2,"GM_min_dB"),
            (125,1.8,4,"PM_min_deg"),(125,1.98,4,"PM_min_deg"))


def existing():
    for t,v,load,metric in CONDITIONS:
        rows=[(json.loads(p.read_text()),p) for p in (HISTORY/"full"/VIEW/f"{t}_{v:.2f}").glob("*/result.json")]
        ordered=sorted(rows,key=lambda x:next(r[metric] for r in x[0]["rows"] if r["load_pF"]==load))
        indices=(0,9,29,53,75,149,225,299) if t<0 else (0,49,149,299)
        for i in indices:
            saved,path=ordered[i]
            yield dict(t=t,v=v,seed=saved["rows"][0]["seed"],source=str(path),rank=i+1,
                       criterion=metric,load=load)


def prepare(root,batch,mode,shortlist):
    points=POINTS if mode=="saved" else tuple(tuple(x) for x in json.loads(shortlist.read_text()))
    cases=list(existing()) if mode=="saved" else [
        dict(t=t,v=v,source=None,criterion=k,load=load,seed=910001+1000*index+i)
        for index,(t,v,load,k) in enumerate(CONDITIONS) for i in range(36)]
    batch.mkdir(exist_ok=True,parents=True)
    write(batch/"sample_manifest.json",cases)
    tasks=[]
    for c,r in points:
        for i in range(0,len(cases),8):
            group=cases[i:i+8]
            tasks.append(dict(stage=f"Miller {mode} statistical screen",activity=f"{c}/{r} group {i//8+1}",
                command=["/home/guillaume/eda/bin/iic-run","python3","scripts/replay_ota_miller_statistics.py",
                         str(root),"run",mode,str(c),str(r),json.dumps(group)]))
    write(batch/"tasks.json",tasks)


def run(root,mode,c,r,cases):
    os.environ.update(OMP_NUM_THREADS="1",OMP_THREAD_LIMIT="1",OMP_WAIT_POLICY="PASSIVE")
    w,l,lr=geometry(c,r)
    for x in cases:
        out=root/mode/f"c{c:g}_r{r:g}"/str(x["seed"])
        out.mkdir(exist_ok=True,parents=True)
        if (out/"result.json").exists():
            continue
        if x["source"]:
            source=Path(x["source"])
            original=json.loads(source.read_text())
            bench=(source.parent/original["attempt"]/"bench.spice").read_text()
            if (c,r)==(885,115):
                write(out/"result.json",dict(**x,scalars=original["scalars"],rows=original["rows"],reused=True))
                continue
        else:
            bench=deck(VIEW,x["t"],x["v"],x["seed"],"combined",60,
                       model_cache=(HISTORY/"models").resolve())
        def patch(match):
            line=match[0]
            line=re.sub(r"\bl=[^ ]+",f"l={l if 'cap_mim' in line else lr:g}",line)
            return re.sub(r"\bw=[^ ]+",f"w={w:g}",line) if "cap_mim" in line else line
        bench,count=re.subn(r"(?m)^X[^\n]+(?:cap_mim_m3_1|res_xhigh_po_0p35)[^\n]*",patch,bench)
        if count!=2:
            raise ValueError(f"Passive replacement count {count}")
        attempt=Path(mkdtemp(prefix="attempt-",dir=out))
        (attempt/"bench.spice").write_text(bench)
        simulate(attempt,timeout=140)
        scalars,rows=result(attempt,VIEW,x["t"],x["v"],x["seed"],"combined",60)
        if x["source"] and any(scalars[k]!=original["scalars"][k] for k in ("v(polycd)","v(polysheet)","v(model_pr)","v(model_mm)")):
            raise ValueError("Saved process sentinels changed")
        write(out/"result.json",dict(**x,attempt=attempt.name,scalars=scalars,rows=rows))


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("root",type=Path)
    sub=p.add_subparsers(dest="action",required=True)
    a=sub.add_parser("prepare")
    a.add_argument("batch",type=Path)
    a.add_argument("mode",choices=("saved","independent"))
    a.add_argument("--shortlist",type=Path)
    b=sub.add_parser("run")
    b.add_argument("mode")
    b.add_argument("cap",type=float)
    b.add_argument("res",type=float)
    b.add_argument("cases")
    a=p.parse_args()
    if a.action=="prepare":
        prepare(a.root,a.batch,a.mode,a.shortlist)
    else:
        run(a.root,a.mode,a.cap,a.res,json.loads(a.cases))
