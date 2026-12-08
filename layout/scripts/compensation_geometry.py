"""Generate isolated PDK passive coupons and screen packing for diagnostic candidates."""
import argparse
from itertools import product
import json
import os
from pathlib import Path
import re
import xml.etree.ElementTree as ET

from eda_tools import execute_magic, verify_gds_drc
from optimize_ota_passives import cap_variant, resistor_variants, join_options, extract_parasitics
from ota_devices import rectangles
from passive_models import iso_length, mim, precision_poly
from qualify_passives import coefficients, geometry_bounds
from schematic_input import ROOT, SCRIPTS

TYPES={"C":"sky130_fd_pr__cap_mim_m3_1","R":"sky130_fd_pr__res_xhigh_po_0p35"}


def coupon(parent, name, kind, w, l, folds, pdk, tech):
    directory=parent/name
    directory.mkdir(exist_ok=True)
    tcl=f"source {{{SCRIPTS/'mirror_magic.tcl'}}}"
    opts=f"w {w:g} l {l:g} doports 0 guard 0"
    if folds>1:
        opts+=f" snake 1 nx {folds}"
    if not (directory/f"{name}.mag").is_file():
        execute_magic(directory,"draw",[tcl,f"load {name}",f"draw_device {TYPES[kind]} {{{opts}}}",
                                       "property FIXED_BBOX {}",f"save {name}"],pdk)
    raw=rectangles(directory/f"{name}.mag")
    grid=tech["grid_um"]
    commands=[tcl,f"load {name}"]
    if kind=="R":
        x,y,a,b=geometry_bounds({"poly":raw["xpolycontact"]},grid)
        bounds=[x-.475,y-.20,x+a+.475,y+b+.20]
        commands.append("property MASKHINTS_URPM {"+" ".join(str(round(v/(2*grid))) for v in bounds)+"}")
    commands += [f"verify_and_export {name}"]
    if not all((directory/f).is_file() for f in ("physical.log",f"{name}.gds",f"{name}.ext","extracted.spice")):
        execute_magic(directory,"physical",commands,pdk)
    magic=int(re.search(r"Total DRC errors found:\s*(\d+)",(directory/"physical.log").read_text())[1])
    report=directory/"klayout-drc.lyrdb"
    if not report.is_file():
        previous=directory/"klayout-drc.log"
        if previous.exists():
            previous.rename(directory/"klayout-drc-path-attempt.log")
        try:
            verify_gds_drc(directory,name,tech,pdk)
        except RuntimeError:
            if not report.exists():
                raise
    markers=len(ET.parse(report).findall(".//item"))
    ext=(directory/f"{name}.ext").read_text().splitlines()
    devices=[line for line in ext if line.startswith("device ")]
    netlist=[line for line in (directory/"extracted.spice").read_text().splitlines()
             if line.startswith("X") and TYPES[kind] in line]
    effective={k:float(v) for k,v in re.findall(r"\b([wl])=([\d.]+)",netlist[0])} if len(netlist)==1 else {}
    coeff, rfile,_=coefficients(pdk)
    electrical=(mim(w,effective.get("l",l),coeff) if kind=="C" else precision_poly(
        w,effective.get("l",l),rfile,pdk/"libs.ref/sky130_fd_pr/spice/sky130_fd_pr__res_xhigh_po__base.model.spice"))
    return dict(cell=name,kind=kind,w_um=w,l_um=l,folds=folds,model=TYPES[kind],
                bbox_um=geometry_bounds(raw,grid),magic_errors=magic,klayout_markers=markers,
                extracted_devices=devices,ext_capacitance_records=[line for line in ext if line.startswith(("cap ", "node "))],
                effective_spice_geometry_um=effective,electrical=electrical,
                eligible=magic==markers==0 and len(devices)==len(netlist)==1 and bool(effective))


def screen(out,c,r):
    out=out.resolve()
    out.mkdir(parents=True,exist_ok=True)
    if (out/"geometry.json").is_file():
        return
    pdk=Path(os.environ["PDKPATH"])
    tech=json.loads((ROOT/"layout/technology/sky130A_magic.json").read_text())
    coeff,_,_=coefficients(pdk)
    caps=[]
    for w in (18,21,24,27):
        l=round(iso_length(w,c,coeff),2)
        if 2<=l<=30:
            item=coupon(out,f"cap_{w}","C",w,l,1,pdk,tech)
            if item["eligible"]:
                item["electrical"].update(extract_parasitics(item,out))
            caps.append(item)
    end=-46.62/.35**2+331.73/.35+20.576
    target=round((r*1000-end)*.35/2000,3)
    resistors=[]
    for folds,offset in ((1,0),(2,1.33),(3,1.65)):
        segment=round((target-offset)/folds,2)
        for retry in (0,1):
            item=coupon(out,f"res_{folds}_{retry}","R",.35,segment,folds,pdk,tech)
            actual=item["effective_spice_geometry_um"].get("l")
            if actual is None:
                resistors.append(item)
                break
            if abs(actual-target)<=.06 or retry:
                if item["eligible"]:
                    item["electrical"].update(extract_parasitics(item,out))
                item["length_error_um"]=actual-target
                resistors.append(item)
                break
            segment=round(segment+(target-actual)/folds,2)
    approved=json.loads((ROOT/"work/layout/ota_approved_implementation/placement-3do6t1iz/approved_floorplan.json").read_text())
    old=next(block for block in approved["blocks"] if block["group"]=="MILLER")
    old_geom=approved["physical_geometry"]["capacitors"][0]
    rules={"clearance_um":old_geom["footprint"][0]-old_geom["box"][0],
           "protected_layers":old_geom["protected_layers"]}
    grid=tech["grid_um"]
    c_variants=[cap_variant(x,o,out,grid,rules) for x in caps if x["eligible"] for o in ("R0","R90")]
    r_variants=[p for x in resistors if x["eligible"] and abs(x["length_error_um"])<=.06
                for p in resistor_variants(x,out,grid,("R0","R90"))]
    combos=[p for x,y in product(c_variants,r_variants) for p in join_options(x,y)]
    for p in combos:
        w,h=p["size"]
        p["fits_original_allocation"]=w<=old["option"]["size"][0] and h<=old["option"]["size"][1]
        p["reserved_area_um2"]=w*h
    combos.sort(key=lambda p:(not p["fits_original_allocation"],p["reserved_area_um2"],p["local_net_span_um"]["net1"]))
    (out/"geometry.json").write_text(json.dumps(dict(c_ff=c,r_kohm=r,
        existing_reservation_um=old["option"]["size"],capacitor_coupons=caps,resistor_coupons=resistors,
        combinations=len(combos),best=combos[:12]),indent=2)+"\n")


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("out",type=Path)
    p.add_argument("c_ff",type=float)
    p.add_argument("r_kohm",type=float)
    a=p.parse_args()
    screen(a.out,a.c_ff,a.r_kohm)
