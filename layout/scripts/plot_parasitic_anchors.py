"""Overlay Magic parasitic node anchors on the corresponding exported GDS."""
import argparse
import json
from pathlib import Path
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import PathPatch
import klayout.db as db

from audit_mirror import polygon_path
from diagnose_approved_ota import CELL

PAIRS=(("VDD","Vout"),("GND","Vout"),("VDD","out_s1"),("GND","out_s1"),
       ("ibias_500nA","Vout"),("ibias_500nA","VDD"),("ibias_500nA","GND"),
       ("ibias_500nA","VCM"),("VCM","Vout"),("VCM","out_s1"))


def draw(route,inventory,out):
    data=json.loads(inventory.read_text())
    layout=db.Layout()
    layout.read(str(route/f"{CELL}.gds"))
    top=layout.cell(CELL)
    boxes={}
    for layer in (68,69,70,71):
        index=layout.find_layer(layer,20)
        boxes[layer]=db.Region(top.begin_shapes_rec(index)).merged() if index is not None else db.Region()
    def locate(anchor):
        if not anchor:
            return []
        at=db.Point(round(anchor["x_um"]/layout.dbu),round(anchor["y_um"]/layout.dbu))
        return [f"M{i-67}" for i,reg in boxes.items() if any(p.inside(at) for p in reg.each())]
    fig,axes=plt.subplots(2,5,figsize=(17,7.5),layout="constrained")
    result=[]
    bbox=top.bbox()
    for ax,pair in zip(axes.flat,PAIRS,strict=True):
        records=[e for e in data["elements"] if e["kind"]!="resistance" and
                 frozenset((e["net_a"],e["net_b"]))==frozenset(pair)]
        records.sort(key=lambda e:e["value_SI"],reverse=True)
        for layer,reg in boxes.items():
            for poly in reg.each():
                ax.add_patch(PathPatch(polygon_path(poly,layout.dbu),facecolor="#647c88",
                                       edgecolor="none",alpha=.12))
        for e in records[:3]:
            for side,color,marker in (("a","#d44c3d","o"),("b","#336bb1","x")):
                anchor=e[f"anchor_{side}"]
                layers=locate(anchor)
                if anchor and (e["kind"]!="substrate_shunt" or e[f"node_{side}"]!="GND"):
                    ax.scatter(anchor["x_um"],anchor["y_um"],color=color,marker=marker,s=18)
                result.append(dict(pair=pair,element=e["element"],endpoint=e[f"node_{side}"],anchor=anchor,metal_layers_at_anchor=layers,
                                   value_fF=e["value_SI"]*1e15,classification=e["kind"]))
        ax.set(xlim=(bbox.left*layout.dbu,bbox.right*layout.dbu),ylim=(bbox.bottom*layout.dbu,bbox.top*layout.dbu),
               title=" / ".join(pair)+f"\n{sum(x['value_SI'] for x in records)*1e15:.2f} fF")
        ax.set_aspect("equal")
        ax.set_xticks([]);ax.set_yticks([])
    fig.suptitle("Reference C · Magic endpoint anchors on exported GDS · markers identify nodes, not coupling polygons")
    fig.savefig(out/"gds_coupling_anchors.pdf")
    fig.savefig(out/"gds_coupling_anchors.png",dpi=170)
    (out/"gds_coupling_anchors.json").write_text(json.dumps(result,indent=2))


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("route",type=Path)
    p.add_argument("inventory",type=Path)
    p.add_argument("out",type=Path)
    a=p.parse_args()
    draw(a.route,a.inventory,a.out)
