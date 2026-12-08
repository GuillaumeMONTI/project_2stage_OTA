"""Annotated rendering of the verified unified OTA geometry."""

import json
import xml.etree.ElementTree as ET

import klayout.db as db
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import Patch, PathPatch

from audit_mirror import polygon_path


def preview(run, cell, pdk, tech, cfg, selected, rc):
    layout = db.Layout()
    layout.read(str(run / f"{cell}.gds"))
    top = layout.cell(cell)
    colors = {}
    for prop in ET.parse(pdk / tech["gds_layer_properties"]).iter("properties"):
        if color := prop.findtext("fill-color"):
            colors.setdefault(prop.findtext("source", "").split("@")[0], color)
    layers = [(64,20,"N-well"), (65,20,"Active"), (65,44,"Tap"), (66,20,"Poly"),
              (79,20,"URPM"), (89,44,"MIM"), (67,20,"LI"), (68,20,"M1"),
              (69,20,"M2"), (70,20,"M3"), (71,20,"M4")]
    fig,ax = plt.subplots(figsize=(13,9),layout="constrained")
    ax.set_facecolor("#141922")
    legend=[]
    for n,d,name in layers:
        idx = layout.find_layer(n,d)
        if idx is None:
            continue
        color = colors.get(f"{n}/{d}", "#e2b974")
        legend.append(Patch(color=color,label=name))
        for polygon in db.Region(top.begin_shapes_rec(idx)).merged().each():
            ax.add_patch(PathPatch(polygon_path(polygon,layout.dbu),facecolor=color,
                                   edgecolor=color,linewidth=.4,alpha=.16 if name=="N-well" else .62))
    for group,item in cfg["groups"].items():
        xl,yl,xh,yh = item["region_um"]
        ax.text((xl+xh)/2, yh-1, group, color="white", fontsize=9, weight="bold", ha="center",
                bbox={"facecolor":"#141922","edgecolor":"none","pad":2})
    for pin,(x,y) in cfg["top_pin_access_um"].items():
        width,height = cfg["envelope_um"]
        dx = 5 if x == 0 else -5 if x == width else 0
        dy = 6 if y < height else -12
        ax.annotate(pin,(x,y),xytext=(dx,dy),textcoords="offset points",color="white",fontsize=9,
                    ha="left" if x==0 else "right" if x==width else "center",
                    bbox={"facecolor":"#141922","edgecolor":"none","pad":1})
    ax.autoscale_view()
    ax.margins(.04)
    ax.set_aspect("equal")
    ax.set(xlabel="X (µm)",ylabel="Y (µm)",title=f"Two-stage OTA · {selected} floorplan")
    ax.legend(handles=legend,loc="upper center",bbox_to_anchor=(.5,-.075),ncol=6)
    fig.savefig(run/"overview.png",dpi=160)
    xl,yl,xh,yh = cfg["groups"]["PDIFF"]["region_um"]
    ax.set(xlim=(xl-1,xh+1),ylim=(yl-1,yh+1),title="OTA input pair · common-centroid placement in parent cell")
    fig.savefig(run/"pdiff_detail.png",dpi=160)
    plt.close(fig)
    (run/"rc_summary.json").write_text(json.dumps(rc,indent=2)+"\n")
