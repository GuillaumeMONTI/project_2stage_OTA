"""Approved OTA geometry checkpoint on the connected-dummy floorplan."""
import argparse
from collections import Counter
import json
import os
from pathlib import Path
import re
from shutil import copy2
from tempfile import mkdtemp

from eda_tools import execute_magic, verify_gds_drc
from magic_geometry import PaintRoutes
from ota_devices import center, mos_access, rectangles
from optimize_ota_passives import supply_sizing
from ota_full import write_reference
from schematic_input import ROOT, SCRIPTS, inventory

WORK = ROOT/"work/layout/floorplan-exploration"
PLAN = WORK/"cooptimized-npqji87a"
CONNECTED = WORK/"connected-mos-c6i6_tra"
COUPONS = WORK/"passive-0a186lgj"
REFERENCE = ROOT/"work/ota-passive-evaluation/run-rf2hom6x/revised/ota_2stage_transistor.spice"
CELL = "ota_2stage_transistor"


def load(path):
    return json.loads(path.read_text())


def transform(x,y,turned):
    return (-y,x) if turned else (x,y)


def copy_primitive(source,destination,turned=False):
    if not turned:
        copy2(source,destination)
        return
    pattern=re.compile(r"(?m)^(rect) (-?\d+) (-?\d+) (-?\d+) (-?\d+)$")
    def rotate(match):
        x,y,u,v = map(int,match.groups()[1:])
        return f"rect {-v} {x} {-y} {u}"
    original=source.read_text()
    original=re.sub(r"(?m)^string MASKHINTS_URPM.*\n","",original)
    destination.write_text(pattern.sub(rotate,original))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--floorplan", type=Path)
    parser.add_argument("--output", type=Path)
    parser.add_argument("--reference", type=Path, default=REFERENCE)
    parser.add_argument("--passive-coupons", type=Path, default=COUPONS)
    args = parser.parse_args()
    pdk=Path(os.environ["PDKPATH"])
    tech=load(ROOT/"layout/technology/sky130A_magic.json")
    scale=tech["grid_um"]
    q=lambda value: round(value/scale)
    reviewed=load(args.floorplan) if args.floorplan else load(PLAN/"results.json")["best"]
    passive=load(PLAN/"constraints.json")
    path=ROOT/"work/layout/ota_approved_implementation"
    path.mkdir(exist_ok=True,parents=True)
    out = args.output.resolve() if args.output else Path(mkdtemp(prefix="placement-",dir=path))
    if args.output:
        out.mkdir()
    print(out,flush=True)
    ports,devices=inventory(args.reference)
    measurements=load(CONNECTED/"primitive_measurements.json")
    geom=reviewed["physical_geometry"]
    graphics=PaintRoutes(tech)
    access={}
    physical=[]
    margin=.38

    def land(net,layer,point):
        access.setdefault(net,[]).append((layer,*point))

    def rect(layer,box):
        x,y,w,h=box
        graphics.commands.append(f"rectangle {layer} {q(x)} {q(y)} {q(x+w)} {q(y+h)}")

    # First paint substrate rings, then well rings and the continuous wells.
    for block in reviewed["blocks"]:
        bx,by=block["origin"]
        struct=block["option"].get("structure")
        if not struct:
            continue
        for ring in reversed(struct["rings"]):
            x,y,w,h=ring["box"]
            px,py=q(bx+x+w/2),q(by+y+h/2)
            kind="nwell" if ring["kind"]=="N+ well" else "psub"
            graphics.commands.append(f"tap_ring {px} {py} {q(w)} {q(h)} {kind}")
            for sx in (bx+x,bx+x+w):
                graphics.commands.append(f"substrate_tie {q(sx)} {py} {q(.085)} {q(.90)}")
                land(ring["net"],1,(q(sx),py))
        if well:=struct.get("shared_nwell"):
            x,y,w,h=well["box"]
            rect("nwell",(bx+x,by+y,w,h))

    for block in reviewed["blocks"]:
        group=block["group"]
        option=block["option"]
        bx,by=block["origin"]
        struct=option.get("structure")
        if not struct:
            continue
        turned="R90" in option["name"]
        dummy_pos={tuple(d["center_um"]):d for d in struct["dummies"]}
        columns={}
        for x,y,sx,sy,role in option["sites"]:
            cx,cy=q(bx+x),q(by+y)
            w,l=(sx,sy) if turned else (sy,sx)
            model=struct["model"]
            key=f"{model}:{w:g}:{l:g}"
            primitive=measurements[key]["cell"]
            painted=primitive+("_r90" if turned else "")
            target=out/f"{painted}.mag"
            source=CONNECTED/f"{primitive}.mag"
            if not target.exists():
                copy_primitive(source,target,turned)
            if role=="D":
                name=f'DU_{group}_{dummy_pos[x,y]["id"]}'
                nodes=struct["dummy_dgsb"]
                devices[name]={"model":model,"nets":nodes,"parameters":{"w":f"{w:g}","l":f"{l:g}","nf":"1"}}
            else:
                name=({"A":"PDIFF_N","B":"PDIFF_P"}[role] if group=="PDIFF" else f"{group}_{role}")
                item=devices[name]
                nodes=item["nets"]
                if float(item["parameters"]["w"])!=w or float(item["parameters"]["l"])!=l or model!=item["model"]:
                    raise ValueError(f"Unapproved active change on {name}")
            graphics.commands.append(f"paint_primitive {painted} {cx} {cy}")
            pins=[(cx+dx,cy+dy) for dx,dy in (transform(u,v,turned)
                      for u,v in mos_access(rectangles(source)))]
            if role=="D":
                drain,gate,source_pin=pins
                junction=(drain[0],source_pin[1])
                graphics.wire("metal1",q(.28),drain,junction,source_pin)
                graphics.wire("metal1",q(.28),gate,(gate[0],drain[1]),drain)
                land(nodes[0],1,drain)
            elif group=="PDIFF":
                for net,pin in zip(nodes[:2],pins[:2]):
                    land(net,1,pin)
                columns.setdefault(pins[2][0],[]).append(pins[2])
            else:
                for net,pin in zip(nodes,pins):
                    land(net,1,pin)
            physical.append(dict(instance=name,center_grid=[cx,cy],orientation="R90" if turned else "R0",
                                 model=model,w_um=w,l_um=l,dgsb=nodes))
        for pins in columns.values():
            pins.sort()
            for pt in pins:
                graphics.transition("VIA1",pt)
            graphics.wire("metal2",q(.28),pins[0],pins[-1])
            land("VCM",2,pins[0])
    for variant in (False,True):
        temp=125 if variant else -40
        sample=json.loads(json.dumps(passive))
        sample["supply_screen"]["screen_temperature_C"]=temp
        data=supply_sizing(pdk,sample,reviewed["width_um"],reviewed["height_um"])
        (out/f"supply_screen_{temp}C.json").write_text(json.dumps(data,indent=2)+"\n")
    for patch in geom["shapes"]:
        rect("metal"+patch["layer"][-1],patch["box"])
    # Approved rail/strap junctions have redundant VIA3 cuts along M3.
    for e in geom["exceptions"]:
        if e["purpose"]=="supply_transition":
            x,y,w,h=e["window"]
            for dx in (-.20,.20):
                graphics.transition("VIA3",(q(x+w/2+dx),q(y+h/2)))
    miller=next(b for b in reviewed["blocks"] if b["group"]=="MILLER")
    bx,by=miller["origin"]
    option=miller["option"]
    m=option["optimized_passives"]
    for role,cell,turned in (("C",m["capacitor_cell"],False),("R",m["resistor_cell"],True)):
        x,y,_,_,_=next(site for site in option["sites"] if site[-1]==role)
        leaf=args.passive_coupons/cell/f"{cell}.mag"
        name=f"miller_{role}"
        copy_primitive(leaf,out/f"{name}.mag",turned)
        graphics.commands.append(f"paint_primitive {name} {q(bx+x)} {q(by+y)}")
        if role=="R":
            local=rectangles(out/f"{name}.mag")
            boxes=local["xpolycontact"]
            coords=[fn(b[i] for b in boxes) for i,fn in enumerate((min,min,max,max))]
            # Keep the qualified URPM mask margin, with axes swapped for R90.
            bounds=[coords[0]+q(bx+x-.20),coords[1]+q(by+y-.475),
                    coords[2]+q(bx+x+.20),coords[3]+q(by+y+.475)]
            graphics.commands.append("property MASKHINTS_URPM {"+" ".join(str(round(v/2)) for v in bounds)+"}")
            endpoints=sorted((center(b) for b in local["viali"]),reverse=True)
            for net,(u,v) in zip(("Vout","net1"),endpoints,strict=True):
                land(net,1,(q(bx+x)+u,q(by+y)+v))
    exceptions={e["id"]:e for e in geom["exceptions"]}
    for terminal,layers in (("top",("VIA2","VIA3")),("bottom",("VIA2",))):
        x,y,w,h=exceptions[f"CMILLER-{terminal}-drop"]["window"]
        drop=(q(x+w/2),q(y+h/2))
        for layer in layers:
            graphics.transition(layer,drop)
        route=exceptions["CMILLER-top-M4" if terminal=="top" else "CMILLER-bottom-M3"]["window"]
        x,y,w,h=route
        end=q(x+w-.25 if terminal=="top" else x+.35)
        graphics.wire("metal4" if terminal=="top" else "metal3",q(.44),drop,(end,drop[1]))
        land("out_s1" if terminal=="top" else "net1",2,drop)
    # Area and rail pin landings are preserved as constraints for routing;
    # all signals still have separate unconnected access points at this stage.
    (out/"approved_floorplan.json").write_text(json.dumps(reviewed,indent=2)+"\n")
    (out/"placement.json").write_text(json.dumps({"devices":physical,"unconnected_access":access,
        "ports":ports,"status":"placement and upper-metal access checkpoint; lower-metal routes pending"},indent=2)+"\n")
    write_reference(out,CELL,ports,devices)
    copy2(out/"reference.spice",out/"reference_with_dummies.spice")
    counts=Counter(p["instance"] for p in physical)
    for name,item in devices.items():
        if "fet_01v8" in item["model"] and counts[name]!=int(item["parameters"].get("mult","1")):
            raise ValueError(f"Missing physical channels for {name}")
    commands=[f"source {{{SCRIPTS/'mirror_magic.tcl'}}}",f"set grid_um {scale}",f"load {CELL}"]
    execute_magic(out,"placement",[*commands,*graphics.commands,f"check_and_export {CELL}"],pdk)
    try:
        verify_gds_drc(out,CELL,tech,pdk)
    except RuntimeError as err:
        print(err)
    print(f"{len(physical)} placed MOS; checkpoint only")

if __name__=="__main__":
    main()
