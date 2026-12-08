"""Experimental lower-metal routing iteration for the approved OTA placement."""
import argparse
from collections import Counter, defaultdict
import json
from itertools import pairwise
from math import ceil, floor
import os
from pathlib import Path
import subprocess
from tempfile import mkdtemp

import klayout.db as db

from eda_tools import execute_magic, verify_gds_drc
from magic_geometry import PaintRoutes
from schematic_input import ROOT, SCRIPTS

CELL="ota_2stage_transistor"
GRID=.11
Q=.005
NETS=("Vin_P","GND","Vin_N","vdiode_n","out_s1","net1","VCM","ibias_500nA","Vout","VDD")
ORDER={net:idx for idx,net in enumerate(NETS)}
ALL=(1<<len(NETS))-1


def load(path):
    return json.loads(path.read_text())


def gather(base,row,checkpoint,paint,tech,prewired):
    access=checkpoint["unconnected_access"]
    geometry=row["physical_geometry"]
    # Add supply feed landings on the planned M3 perimeter rails.
    for net,x in (("VDD",55.90),("GND",46.38)):
        rail=next(p["box"] for p in geometry["shapes"] if p["id"] in
                  {"VDD-M3-north","GND-M3-south"} and p["net"]==net)
        y=round((rail[1]+rail[3]/2)/Q)
        px=round(x/Q)
        paint.transition("VIA2",(px,y))
        paint.port("metal3",net,checkpoint["ports"].index(net)+1,round(.30/Q),(px,y))
        access[net].append([2,px,y])
    for name in checkpoint["ports"]:
        if name in {"VDD","GND",*prewired}:
            continue
        x,y=row["pins"][name]
        x=min(row["width_um"]-.40,max(.40,x))
        y=min(row["height_um"]-.40,max(.40,y))
        point=(round(x/GRID)*round(GRID/Q),round(y/GRID)*round(GRID/Q))
        px,py=point
        pad=round(.18/Q)
        paint.commands.append(f"rectangle metal2 {px-pad} {py-pad} {px+pad} {py+pad}")
        paint.port("metal2",name,checkpoint["ports"].index(name)+1,round(.28/Q),point)
        access[name].append([2,*point])
    return access


def paint_input_pair(access, ports, paint, spacing, y_shift_um=0):
    """Use repeated gate branches and two spines per PDIFF column."""
    nets = ("Vin_P", "Vin_N")
    columns = sorted({x for name in nets for _, x, _ in access[name]})
    width = round(.28 / Q)
    x_pin = round(.40 / Q)
    for bank, name in enumerate(nets):
        bus_y = round(((46.145 if bank == 0 else 73.625) + y_shift_um) / Q)
        spines = []
        for column, gate_x in enumerate(columns):
            offset = (.55, .55 + spacing)[(column + bank) % 2]
            spine_x = gate_x - round(offset / Q)
            spines.append(spine_x)
            gate_rows = sorted(y for _, x, y in access[name] if x == gate_x)
            if len(gate_rows) != 2:
                raise ValueError(f"{name} column {column} requires two gates")
            # Shift every gate branch away from the adjacent drain landing.
            # Use the same jog on both banks and keep the horizontal feeds
            # clear of the largest VIA1 enclosure at the boundary rows.
            contact_rows = [y + round(.04 / Q) for y in gate_rows]
            for y, contact_y in zip(gate_rows, contact_rows, strict=True):
                paint.wire("metal1", width, (gate_x, y), (gate_x, contact_y),
                           (spine_x, contact_y))
                paint.transition("VIA1", (spine_x, contact_y))
            paint.transition("VIA1", (spine_x, bus_y))
            ys = [bus_y, *contact_rows]
            paint.wire("metal2", width, (spine_x, min(ys)), (spine_x, max(ys)))
        # The feed is straight with one repeated connection per column.
        paint.wire("metal1", width, (x_pin, bus_y), (max(spines), bus_y))
        paint.port("metal1", name, ports.index(name) + 1, width, (x_pin, bus_y))
        access[name].append([1, x_pin, bus_y])



def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("placement",type=Path)
    parser.add_argument("--paired-inputs", action="store_true")
    parser.add_argument("--coupling-aware", action="store_true",
                        help="Prefer clearance from the extracted coupling aggressors")
    parser.add_argument("--spine-spacing", type=float, default=.55)
    parser.add_argument("--output", type=Path)
    args=parser.parse_args()
    base=args.placement.resolve()
    tech=load(ROOT/"layout/technology/sky130A_magic.json")
    out = args.output.resolve() if args.output else Path(mkdtemp(prefix="route-",dir=base.parent))
    if args.output:
        out.mkdir()
    print(out,flush=True)
    row=load(base/"approved_floorplan.json")
    checkpoint=load(base/"placement.json")
    paint=PaintRoutes(tech)
    prewired = {"Vin_P", "Vin_N"} if args.paired_inputs else set()
    access=gather(base,row,checkpoint,paint,tech,prewired)
    pdk = Path(os.environ["PDKPATH"])
    commands=[f"source {{{SCRIPTS/'mirror_magic.tcl'}}}",f"set grid_um {Q}",f"load {CELL}"]
    geometry_source = base
    if prewired:
        fixed = out / "fixed"
        fixed.mkdir()
        (fixed / f"{CELL}.mag").write_bytes((base / f"{CELL}.mag").read_bytes())
        pair = PaintRoutes(tech)
        paint_input_pair(access, checkpoint["ports"], pair, args.spine_spacing,
                         row.get("input_template_y_shift_um", 0))
        execute_magic(fixed, "input_pair", [*commands, *pair.commands,
                                           f"check_and_export {CELL}"], pdk)
        geometry_source = fixed
    layout=db.Layout()
    layout.read(str(geometry_source/f"{CELL}.gds"))
    top=layout.cell(CELL)
    step=round(GRID/layout.dbu)
    w=ceil(row["width_um"]/GRID)+1
    h=ceil(row["height_um"]/GRID)+1
    plane=w*h
    masks=[0]*(2*plane)
    via=[0]*plane
    denied=[0]*plane
    owner_conflicts=[]
    (out/"access.json").write_text(json.dumps(access,indent=2)+"\n")

    def raster(mask,box,bit,layer=None):
        x0,y0,x1,y1=box
        lx=max(0,ceil(x0/step))
        ly=max(0,ceil(y0/step))
        ux=min(w-1,floor(x1/step))
        uy=min(h-1,floor(y1/step))
        offset=0 if layer is None else layer*plane
        for y in range(ly,uy+1):
            start=offset+y*w
            for x in range(lx,ux+1):
                mask[start+x]|=bit

    seeds={layer:[(name,db.Point(round(x*Q/layout.dbu),round(y*Q/layout.dbu)))
                 for name,points in access.items() for z,x,y in points if z==layer+1] for layer in (0,1)}
    for z,find in enumerate(((68,20),(69,20))):
        index=layout.layer(*find)
        merged=db.Region(top.begin_shapes_rec(index)).merged()
        for polygon in merged.each():
            hits={name for name,point in seeds[z] if polygon.inside(point)}
            if len(hits)>1:
                owner_conflicts.append([z,sorted(hits),str(polygon.bbox())])
            bit=1<<ORDER[next(iter(hits))] if len(hits)==1 else ALL
            # Exact Manhattan decomposition. Expanding each rectangle computes
            # a conservative fixed-shape clearance at routing grid points.
            fixed=db.Region(polygon)
            if z==0 and polygon.area()*layout.dbu**2 < .083:
                b=polygon.bbox()
                span=round(.40/layout.dbu)
                add=max(0,span-max(b.width(),b.height()))
                if b.width() >= b.height():
                    pad=db.Box(b.left-add//2,b.bottom,b.right+(add+1)//2,b.top)
                else:
                    pad=db.Box(b.left,b.bottom-add//2,b.right,b.top+(add+1)//2)
                if (fixed | db.Region(pad)).area()*layout.dbu**2 >= .083 and (
                        db.Region(pad).sized(round(.145/layout.dbu)) & (merged-fixed)).is_empty():
                    coords=[round(v*layout.dbu/Q) for v in (pad.left,pad.bottom,pad.right,pad.top)]
                    paint.commands.append("rectangle metal1 "+" ".join(map(str,coords)))
                    fixed|=db.Region(pad)
            pieces=fixed.decompose_trapezoids_to_region()
            for piece in pieces.each():
                b=piece.bbox()
                for target,side,layer in ((masks,.29,z),(via,.35,None)):
                    pad=round(side/layout.dbu)
                    raster(target,(b.left-pad,b.bottom-pad,b.right+pad,b.top+pad),bit,layer)
    for cap in row["physical_geometry"]["capacitors"]:
        x,y,cw,ch=cap["box"]
        wire_margin = .28 / 2
        landing_margin = tech["metal_transitions"]["VIA1"]["pad_um"] / 2
        for margin, target in ((wire_margin, masks), (landing_margin, via)):
            keep = [round(v / layout.dbu) for v in
                    (x-margin, y-margin, x+cw+margin, y+ch+margin)]
            if target is via:
                raster(via, keep, ALL)
            else:
                for z in (0, 1):
                    raster(masks, keep, ALL, z)
    for x, y, width, height in row.get("via1_site_exclusions_um", []):
        box = [round(v / layout.dbu) for v in (x, y, x + width, y + height)]
        raster(via, box, ALL)
    for region in row["physical_geometry"]["restricted_regions"]:
        x,y,rw,rh=region["box"]
        box=[round(v/layout.dbu) for v in (x,y,x+rw,y+rh)]
        restricted=ALL
        for net in region["allowed_nets"]:
            restricted&=~(1<<ORDER[net])
        raster(denied,box,restricted)
    (out/"fixed_metal_conflicts.json").write_text(json.dumps(owner_conflicts,indent=2)+"\n")
    endpoints={}
    for net,points in access.items():
        if net in prewired:
            continue
        ids=[]
        for layer,x,y in points:
            gx,gy=(round(v*Q/GRID) for v in (x,y))
            node=(layer-1)*plane+gy*w+gx
            ids.append(node)
            # Attach short sub-grid jogs from exact local pin centres
            # to the grid. These must pass detailed DRC after export.
            end=(gx*round(GRID/Q),gy*round(GRID/Q))
            jog=((x,y),(end[0],y),end)
            paint.wire("metal"+str(layer),round(.28/Q),*jog)
        endpoints[net]=list(dict.fromkeys(ids))
        # Start each crowded tree at its previously difficult access so early
        # branches cannot close the available escape at that terminal.
        hard={"Vin_P":(13.20,54.67),"GND":(31.02,18.04)}.get(net)
        if hard:
            endpoints[net].sort(key=lambda u:abs((u%w)*GRID-hard[0])+abs(((u%plane)//w)*GRID-hard[1]))
    if prewired:
        # Keep the body return and supply feeds routable before allocating
        # channel capacity to the remaining signal trees.
        order = ("VCM", "VDD", "GND", "out_s1", "vdiode_n", "net1", "ibias_500nA", "Vout")
        endpoints["VCM"].sort(key=lambda node: node < plane)
        if args.coupling_aware:
            order = ("VCM", "VDD", "GND", "ibias_500nA", "out_s1", "net1", "vdiode_n", "Vout")
    else:
        order = NETS
    routing_order = (*order, *(net for net in NETS if net not in order))
    def reorder_bits(mask):
        return sum(((mask >> ORDER[net]) & 1) << index for index, net in enumerate(routing_order))
    if prewired:
        mapping = [reorder_bits(mask) for mask in range(ALL + 1)]
        masks, via, denied = ([mapping[mask] for mask in values] for values in (masks, via, denied))
    avoid = {
        "ibias_500nA": {"GND", "VCM", "Vout"},
        "Vout": {"ibias_500nA", "VDD"},
        "out_s1": {"VCM", "Vin_P", "Vin_N", "net1"},
        "net1": {"out_s1"},
    }
    coupling = [sum(1 << i for i, other in enumerate(routing_order) if other in avoid.get(net, ()))
                if args.coupling_aware else 0 for net in routing_order]
    (out/"routing_objectives.json").write_text(json.dumps({
        "order": routing_order, "coupling_aware": args.coupling_aware,
        "clearance_preferences": {net: sorted(nets) for net, nets in avoid.items()} if args.coupling_aware else {}
    }, indent=2)+"\n")
    (out/"router_input.txt").write_text("\n".join(
        [f"{w} {h} {len(NETS)} 3 4"," ".join(map(str,masks))," ".join(map(str,via))," ".join(map(str,denied)),
         *(f"{len(endpoints.get(n,[]))} "+" ".join(map(str,endpoints.get(n,[]))) for n in routing_order),
         " ".join(map(str,coupling))])+"\n")
    binary=out/"route_grid"
    subprocess.run(["g++","-O3","-std=c++17",str(SCRIPTS/"ota_route_grid.cpp"),"-o",str(binary)],check=True)
    with (out/"router_input.txt").open() as source,(out/"router_output.txt").open("w") as log:
        subprocess.run([str(binary)],stdin=source,stdout=log,check=True)
    def decode(node):
        k=round(GRID/Q)
        return node%w*k,(node%plane)//w*k,node//plane+1
    metrics=defaultdict(Counter)
    for line in (out/"router_output.txt").read_text().splitlines():
        status,net,*points=line.split()
        name=routing_order[int(net)]
        if status=="FAIL":
            metrics[name]["unrouted"]+=1
            continue
        route=[decode(int(node)) for node in points]
        for (x,y,z),(u,v,t) in pairwise(route):
            if z==t:
                paint.wire("metal"+str(z),round(.28/Q),(x,y),(u,v))
                metrics[name][f"metal{z}_grid_length"]+=abs(x-u)+abs(y-v)
            else:
                paint.transition("VIA1",(x,y))
                metrics[name]["via1"]+=1
    (out/"routing.json").write_text(json.dumps(dict(metrics),indent=2)+"\n")
    for name in ("reference.spice","reference_with_dummies.spice"):
        (out/name).write_bytes((base/name).read_bytes())
    for net in ("vdiode_n","out_s1","net1","VCM"):
        z,x,y=access[net][0]
        paint.commands.append(f"net_label metal{z} {net} {x} {y}")
    drop = next(e["window"] for e in row["physical_geometry"]["exceptions"] if e["id"]=="CMILLER-top-drop")
    x,y,w,h = drop
    paint.commands.append(f"rectangle metal3 {round((x+w/2-.30)/Q)} {round((y+h/2-.22)/Q)} "
                          f"{round((x+w/2+.30)/Q)} {round((y+h/2+.22)/Q)}")
    # Load a scratch working copy. Preserve the placement checkpoint bytes.
    (out/f"{CELL}.mag").write_bytes((geometry_source/f"{CELL}.mag").read_bytes())
    commands=[f"source {{{SCRIPTS/'mirror_magic.tcl'}}}",f"set grid_um {Q}",f"load {CELL}"]
    execute_magic(out,"layout",[*commands,*paint.commands,f"verify_and_export {CELL}"],Path(os.environ["PDKPATH"]))
    try:
        verify_gds_drc(out,CELL,tech,Path(os.environ["PDKPATH"]))
    except RuntimeError as err:
        print(err)
    from eda_tools import run
    pdk=Path(os.environ["PDKPATH"])
    run(["netgen","-batch","lvs",f"extracted.spice {CELL}",f"reference_with_dummies.spice {CELL}",
         pdk/"libs.tech/netgen/sky130A_setup.tcl","lvs.log"],out,"netgen.log")
    print(json.dumps(metrics))

if __name__=="__main__":
    main()
