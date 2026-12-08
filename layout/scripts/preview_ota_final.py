"""Render final OTA matching matrices and named routes from verified GDS."""
import argparse
import json
from pathlib import Path
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import PathPatch, Rectangle
import klayout.db as db

from audit_mirror import polygon_path
from diagnose_approved_ota import CELL
from schematic_input import ROOT
from trace_gds import PhysicalNets


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("route",type=Path)
    parser.add_argument("placement",type=Path)
    parser.add_argument("out",type=Path)
    args = parser.parse_args()
    args.out.mkdir(exist_ok=True,parents=True)
    intent=json.loads((args.placement/"approved_floorplan.json").read_text())
    points=json.loads((args.placement/"placement.json").read_text())["devices"]
    access=json.loads((args.route/"access.json").read_text())
    process=json.loads((ROOT/"layout/technology/sky130A_inspection.json").read_text())
    traced=PhysicalNets(args.route/f"{CELL}.gds",CELL,process)
    layout=traced.layout
    top=layout.cell(CELL)

    def geometry(layer):
        index=layout.find_layer(*layer)
        return db.Region(top.begin_shapes_rec(index)).merged() if index is not None else db.Region()

    def fill(ax, parts, color, alpha):
        for p in parts:
            ax.add_patch(PathPatch(polygon_path(p,traced.dbu),facecolor=color,edgecolor=color,alpha=alpha,lw=.35))

    def region(ax, box):
        x,y,w,h=box
        ax.set(xlim=(x,x+w),ylim=(y,y+h),xlabel="X (µm)",ylabel="Y (µm)")
        ax.set_aspect("equal")

    fig,axes=plt.subplots(1,3,figsize=(17,6),layout="constrained")
    colors=("#82bc9b","#8675cf","#e09a47","#3486b2","#ce6f9c")
    for ax,group in zip(axes,("PDIFF","PTAIL","NLOAD"),strict=True):
        block=next(b for b in intent["blocks"] if b["group"]==group)
        x,y=block["origin"]
        w,h=block["option"]["size"]
        for pair,color in (((64,20),"#345468"),((65,20),"#427e63"),((66,20),"#74644b")):
            fill(ax,geometry(pair).each(),color,.6)
        members=[d for d in points if d["instance"].startswith((group,"DU_"+group))]
        names=sorted({d["instance"] for d in members if not d["instance"].startswith("DU_")})
        for d in members:
            cx,cy=(q*.005 for q in d["center_grid"])
            l,wgate=d["l_um"],d["w_um"]
            dx,dy=(l,wgate) if d["orientation"]=="R0" else (wgate,l)
            name=d["instance"]
            dummy=name.startswith("DU_")
            color="#707b86" if dummy else colors[names.index(name)]
            ax.add_patch(Rectangle((cx-dx/2,cy-dy/2),dx,dy,facecolor=color,edgecolor="white",lw=.4))
            label="D" if dummy else name.split("_")[-1]
            ax.text(cx,cy,label,ha="center",va="center",color="white",fontsize=6)
        region(ax,(x,y,w,h))
        ax.set_title(group)
    fig.suptitle("Verified matching matrices · D marks a connected peripheral dummy")
    fig.savefig(args.out/"matching-matrices.png",dpi=170)
    plt.close(fig)

    def net_keys(net):
        if net in traced.ports:
            return traced.trace(traced.ports[net][0])
        layer,x,y=access[net][0]
        point=db.Point(round(x*.005/traced.dbu),round(y*.005/traced.dbu))
        seed,=traced.at(f"M{layer}",point)
        return traced.trace(seed)

    for name,nets,box in (
        ("miller-network",("out_s1","net1","Vout"),(33,22,40,36)),
        ("bias-network",("ibias_500nA","Vout","VCM"),(30,53,43.6,29.3)),
    ):
        fig,ax=plt.subplots(figsize=(11,8),layout="constrained")
        for pair in ((65,20),(66,20),(68,20),(69,20),(70,20),(71,20)):
            fill(ax,geometry(pair).each(),"#a6afb8",.23)
        for net,color in zip(nets,("#1c7d90","#a44f86","#bd7634"),strict=True):
            keys=net_keys(net)
            fill(ax,(traced.parts[l][i] for l,i in keys if l in {"M1","M2","M3","M4","VIA1","VIA2","VIA3"}),color,.77)
            ax.plot([],[],color=color,label=net,linewidth=3)
        if name=="miller-network":
            cap,=intent["physical_geometry"]["capacitors"]
            x,y,w,h=cap["box"]
            ax.add_patch(Rectangle((x,y),w,h,fill=False,edgecolor="#57636d",
                                   linestyle="--",lw=1,label="Capacitor keep-out"))
        region(ax,box)
        ax.legend(loc="upper left")
        ax.set_title(f"Reference C · {name.replace('-', ' ')}")
        fig.savefig(args.out/f"{name}.png",dpi=170)
        plt.close(fig)


if __name__=="__main__":
    main()
