"""Fixed-capacitance resistance screen using the frozen Reference C extraction."""
import argparse
import json
from pathlib import Path

import explore_ota_compensation as sweep
import requalify_ota_compensation as revision

WORK = Path("work/post-layout/miller-robustness")
ELECTRICAL = Path("work/post-layout/compensation-C/route-spacing-repair")
RESISTANCES = (60,80,100,115,130,150,180,220,250)
CORNERS = (("TT",27,1.8),("SNFP",-40,1.98),("SNFP",-40,1.62),
           ("SS",125,1.8),("FNSP",125,1.62))


def geometry(c,r):
    from passive_models import iso_length
    coefficients=json.loads(sweep.PASSIVE.read_text())["parameters"]
    w,l = {735:(21,17.19),885:(24,18.15)}.get(c,(24,round(iso_length(24,c,coefficients),2)))
    end = -46.62/.35**2+331.73/.35+20.576
    return w,l,20.03 if r==115 else round((r*1000-end)*.35/2000,3)


def prepare(root,batch, joint=False):
    points=([[950,110],[1000,105],[1000,100],[1050,100],[1100,95],[1150,95]]
            if joint else [[c,r] for c in (735,885) for r in RESISTANCES])
    tasks=[]
    for corner,temp,supply in CORNERS:
        for i in range(0,len(points),3):
            block=points[i:i+3]
            tasks.append(dict(stage="Fixed-capacitance Miller resistance",
                activity=f"{corner} {temp}C {supply:g}V {block}",command=[
                    "/home/guillaume/eda/bin/iic-run","python3",__file__.split("/")[-2]+"/"+Path(__file__).name,
                    str(root),"case",corner,str(temp),str(supply),json.dumps(block)]))
    batch.mkdir(exist_ok=True,parents=True)
    (batch/"tasks.json").write_text(json.dumps(tasks,indent=2))


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("root",type=Path)
    sub=p.add_subparsers(dest="action",required=True)
    a=sub.add_parser("prepare")
    a.add_argument("batch",type=Path)
    a.add_argument("--joint",action="store_true")
    c=sub.add_parser("case")
    c.add_argument("corner")
    c.add_argument("temp",type=int)
    c.add_argument("supply",type=float)
    c.add_argument("points")
    args=p.parse_args()
    if args.action=="prepare":
        prepare(args.root,args.batch,args.joint)
    else:
        revision.configure(ELECTRICAL)
        sweep.dimensions=geometry
        sweep.case(args.root,"refine",args.corner,args.temp,args.supply,json.loads(args.points))
