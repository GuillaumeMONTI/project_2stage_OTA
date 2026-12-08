"""Observed checks and PEX diagnostics for a routed OTA iteration."""
import argparse
from collections import Counter, defaultdict
import json
import os
from pathlib import Path
import re
from shutil import copy2
import xml.etree.ElementTree as ET

import klayout.db as db
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import PathPatch

from audit_mirror import polygon_path
from eda_tools import execute_magic
from physical_policy import check
from schematic_input import ROOT
from trace_gds import PhysicalNets

CELL="ota_2stage_transistor"
SENSITIVE=("out_s1","vdiode_n","Vin_P","Vin_N","VCM","net1","Vout")
LAYERS={"N-well":(64,20),"Active":(65,20),"Poly":(66,20),"LI":(67,20),
        "M1":(68,20),"M2":(69,20),"M3":(70,20),"M4":(71,20),"MIM":(89,44)}
COLORS={"N-well":"#65a46d","Active":"#8cba8a","Poly":"#f48b7a","LI":"#909cad",
        "M1":"#578dff","M2":"#d7a24f","M3":"#fd7369","M4":"#58dda4","MIM":"#d952bc"}


def load(path):
    return json.loads(path.read_text())


def region_polygons(shape):
    return db.Region(shape).decompose_trapezoids_to_region().each()


def observed(out,base,policy, *, preview_status="verification pending"):
    geometry=load(base/"approved_floorplan.json")
    process=load(ROOT/"layout/technology/sky130A_inspection.json")
    # Do not trace through device-internal MIM or poly structures.
    # This diagnostic covers planar lower-metal continuity and VIA1 cuts.
    process["cuts"]={"VIA1":[["M1"],["M2"]]}
    tracer=PhysicalNets(out/f"{CELL}.gds",CELL,process)
    reach={}
    memberships=defaultdict(set)
    missing=[]
    for name,points in load(out/"access.json").items():
        components=set()
        for z,x,y in points:
            location=db.Point(round(x*.005/tracer.dbu),round(y*.005/tracer.dbu))
            matches=tracer.at(f"M{z}",location)
            if len(matches)!=1:
                missing.append([name,z,x,y])
                continue
            trace=tracer.trace(matches[0])
            components.add(min(trace))
            for key in trace:
                memberships[key].add(name)
        reach[name]=len(components)
    shorts=[{"shape":key,"net_candidates":sorted(names)} for key,names in memberships.items()
            if key[0].startswith("M") and len(names)>1]
    shapes=[]
    intent=geometry["physical_geometry"]
    for key,names in memberships.items():
        name,i=key
        if name not in {"LI","M1","M2","M3","M4"} or len(names)!=1:
            continue
        net=next(iter(names))
        for j,part in enumerate(region_polygons(tracer.parts[name][i])):
            box=part.bbox()
            rect=[v*tracer.dbu for v in (box.left,box.bottom,box.width(),box.height())]
            # Upper-metal polygons can include qualified primitive paint and supply pads.
            # Preserve the raw traced geometry and audit standalone rectangles separately.
            if name in {"M1","M2"}:
                shapes.append({"id":f"{name}.{i}.{j}","net":net,"layer":name,"box":rect,"kind":"observed"})
    # This first observed pass is limited to M1/M2 and intentionally excludes
    # ambiguous and unidentified metal. It must not be used as a passing audit.
    findings=check(policy,dict(intent,shapes=shapes))
    report={"scope":"diagnostic only; M1/M2/VIA1 continuity and known-net lower-metal checks",
            "net_components":reach,"missing_access":missing,"short_candidate_shapes":shorts,
            "known_lower_metal_findings":findings,
            "violating_shape_detail":[shape for shape in shapes if any(
                finding.startswith(shape["id"]+":") for finding in findings)]}
    (out/"observed_geometry_diagnostic.json").write_text(json.dumps(report,indent=2)+"\n")
    layout=tracer.layout
    top=layout.cell(CELL)
    bbox=top.bbox()
    report["gds_dimensions_um"]=[bbox.width()*layout.dbu,bbox.height()*layout.dbu]
    for selection in ("overview","M1","M2","M3-M4","input-array"):
        layers=LAYERS if selection in {"overview","input-array"} else {
            k:v for k,v in LAYERS.items() if k in selection.split("-")}
        fig,ax=plt.subplots(figsize=(11,9))
        ax.set_facecolor("#181e29")
        for name,(layer,datatype) in layers.items():
            idx=layout.find_layer(layer,datatype)
            if idx is None: continue
            for polygon in db.Region(top.begin_shapes_rec(idx)).merged().each():
                ax.add_patch(PathPatch(polygon_path(polygon,layout.dbu),facecolor=COLORS[name],
                                       edgecolor=COLORS[name],linewidth=.28,alpha=.56))
        for block in geometry["blocks"]:
            x,y=block["origin"]
            w,h=block["option"]["size"]
            if selection=="input-array" and block["group"]=="PDIFF":
                ax.set(xlim=(x,x+w),ylim=(y,y+h))
            ax.text(x+w/2,y+h-.7,block["group"],color="white",ha="center",fontsize=9)
        if selection!="input-array":
            ax.set(xlim=(bbox.left*layout.dbu-.5,bbox.right*layout.dbu+.5),
                   ylim=(bbox.bottom*layout.dbu-.5,bbox.top*layout.dbu+.5))
        ax.set_aspect("equal")
        ax.set(xlabel="X (µm)",ylabel="Y (µm)",title=f"OTA route — {selection} — {preview_status}")
        fig.savefig(out/f"{selection}.png",dpi=140,bbox_inches="tight")
        plt.close(fig)
    (out/"observed_geometry_diagnostic.json").write_text(json.dumps(report,indent=2)+"\n")


def extract(out, *, verified=False):
    dst=out/"pex-diagnostic"
    dst.mkdir(exist_ok=True)
    copy2(out/f"{CELL}.mag",dst/f"{CELL}.mag")
    pdk=Path(os.environ["PDKPATH"])
    commands = [
        f"load {CELL}", "extract do coupling", "extract do resistance", "extract all",
        "ext2spice lvs", "ext2spice merge none","ext2spice -o devices_only.spice",
        "ext2spice cthresh 0","ext2spice -o coupling_only.spice",
        "extresist threshold 10","extresist minres 1","extresist mindelay 0",
        "ext2spice extresist on","ext2spice -o distributed_rc.spice",
    ]
    kinds = ["coupling_only", "distributed_rc"]
    if not verified:
        commands += ["extresist include net1","extresist simplify off","extresist threshold 0","extresist minres 0",
        "extresist all","ext2spice -o forced_net1.spice",
        ]
        kinds.append("forced_net1")
    execute_magic(dst,"pex",commands,pdk)
    report={"status":"extraction from a verified route" if verified else "diagnostic extraction from an unverified route"}
    for kind in kinds:
        rows=(dst/f"{kind}.spice").read_text().splitlines()
        resistors=[l.split() for l in rows if re.match(r"^R\S+\s",l,re.I)]
        caps=[l.split() for l in rows if re.match(r"^C\S+\s",l,re.I)]
        report[kind]={"resistors":len(resistors),"capacitors":len(caps),
                      "sensitive_elements":{n:[l for l in caps+resistors if any(
                          v.lower()==n.lower() or v.lower().startswith(n.lower()+".") for v in l[1:3])]
                          for n in SENSITIVE}}
    (dst/"coverage.json").write_text(json.dumps(report,indent=2)+"\n")
    if verified:
        from parasite_inventory import inventory, reports
        procedure = load(ROOT/"layout/technology/sky130A_magic.json")
        for view in ("coupling_only", "distributed_rc"):
            result = inventory(dst, {}, procedure["grid_um"], view)
            reports(dst/"inventory"/view, result, {})


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("route",type=Path)
    parser.add_argument("placement",type=Path)
    args=parser.parse_args()
    observed(args.route.resolve(),args.placement.resolve(),load(ROOT/"layout/constraints/analog_physical_policy.json"))
    extract(args.route.resolve())

if __name__=="__main__":
    main()
