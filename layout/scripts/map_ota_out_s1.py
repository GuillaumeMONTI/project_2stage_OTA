"""Locate saved Magic out_s1 RC anchors on exported GDS without inferring field contributions."""
import argparse
import csv
import json
from pathlib import Path
import re

import klayout.db as db
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import PathPatch

from audit_mirror import polygon_path
from diagnose_approved_ota import CELL, load
from schematic_input import ROOT
from trace_gds import PhysicalNets


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("route",type=Path)
    parser.add_argument("placement",type=Path)
    parser.add_argument("output",type=Path)
    args=parser.parse_args()
    args.output.mkdir(parents=True,exist_ok=True)
    tech=load(ROOT/"layout/technology/sky130A_inspection.json")
    tech["cuts"]={"VIA1":[["M1"],["M2"]],"VIA2":[["M2"],["M3"]],"VIA3":[["M3"],["M4"]]}
    physical=PhysicalNets(args.route/f"{CELL}.gds",CELL,tech)
    pex=args.route/"pex-diagnostic"
    anchors={}
    for line in (pex/f"{CELL}.res.ext").read_text().splitlines():
        match=re.match(r'^rnode "(\S+)" \S+ \S+ (-?\d+) (-?\d+) ',line)
        if match:
            name,x,y=match.groups()
            anchors[name]=(int(x)*.005,int(y)*.005)
    access=load(args.route/"access.json")
    names=("out_s1","vdiode_n","VCM","Vin_P","Vin_N","net1","Vout","VDD","ibias_500nA")
    shapes={}
    def point(x,y):
        return db.Point(round(x/physical.dbu),round(y/physical.dbu))
    for name in names:
        parts=set()
        for z,x,y in access[name]:
            for seed in physical.at(f"M{z}",point(x*.005,y*.005)):
                parts |= physical.trace(seed)
        shapes[name]={metal:db.Region() for metal in ("M1","M2","M3","M4")}
        for metal,index in parts:
            if metal in shapes[name]:
                shapes[name][metal].insert(physical.parts[metal][index])
    records=[]
    for row in (pex/"distributed_rc.spice").read_text().splitlines():
        words=row.split()
        if not row.startswith("C") or len(words)!=4:
            continue
        name,a,b,value=words
        if not a.startswith("out_s1") and not b.startswith("out_s1"):
            continue
        if b.startswith("out_s1"):
            a,b=b,a
        cap=float(value[:-1])*{"f":1,"p":1e3}[value[-1]] if value[-1].isalpha() else float(value)*1e15
        xy=anchors.get(a)
        hits=[metal for metal in shapes["out_s1"] if xy
              and any(poly.inside(point(*xy)) for poly in shapes["out_s1"][metal].each())]
        records.append(dict(element=name,out_s1_node=a,other_node=b,cap_fF=cap,
                            out_s1_anchor_um=xy,other_anchor_um=anchors.get(b),
                            observed_out_s1_metal_at_anchor=hits))
    (args.output/"out_s1_elements.json").write_text(json.dumps(records,indent=2)+"\n")
    with (args.output/"out_s1_elements.csv").open("w") as stream:
        writer=csv.DictWriter(stream,fieldnames=list(records[0]))
        writer.writeheader()
        writer.writerows(records)
    plan=load(args.placement/"approved_floorplan.json")
    fig,ax=plt.subplots(figsize=(11,9))
    ax.set_facecolor("#202733")
    display=("out_s1","VCM","Vin_P","Vin_N","net1","Vout","vdiode_n")
    palette=("#ffb064","#ae7ee7","#59d9f5","#408ecd","#ff587a","#82d98e","#d6cb81")
    for name,color in zip(display,palette,strict=True):
        first=True
        for metal,region in shapes[name].items():
            for poly in region.each():
                alpha=.94 if name=="out_s1" else .28
                ax.add_patch(PathPatch(polygon_path(poly,physical.dbu),facecolor=color,edgecolor=color,
                                        alpha=alpha,linewidth=.3,label=name if first else None))
                first=False
    for block in plan["blocks"]:
        bx,by=block["origin"]
        bw,bh=block["option"]["size"]
        ax.text(bx+bw/2,by+bh-1,block["group"],color="white",ha="center",fontsize=9)
    for terminal, message,offset in (("out_s1.t15","t15 · Miller top terminal",(4,3)),
                                      ("out_s1.t14","t14 · NLOAD_2 gate",(3,4)),
                                      ("out_s1.t13","t13 · NLOAD_2 gate",(-12,5))):
        x,y=anchors[terminal]
        ax.scatter(x,y,s=14,color="white")
        ax.annotate(message,(x,y),(x+offset[0],y+offset[1]),fontsize=8,color="white",
                    arrowprops={"arrowstyle":"-","color":"white"})
    bbox=physical.layout.top_cell().bbox()
    ax.set(xlim=(bbox.left*physical.dbu-1,bbox.right*physical.dbu+1),
           ylim=(bbox.bottom*physical.dbu-1,bbox.top*physical.dbu+1),aspect="equal",
           xlabel="X (µm)",ylabel="Y (µm)",
           title="out_s1 extracted node anchors and exported conductor paths")
    ax.legend(loc="upper left",bbox_to_anchor=(1,1))
    fig.savefig(args.output/"out_s1_geometry.png",dpi=150,bbox_inches="tight")
    plt.close(fig)


if __name__=="__main__":
    main()
