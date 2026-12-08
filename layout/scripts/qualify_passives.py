"""Generate and inspect isolated capacitor and resistor comparison cells."""

from hashlib import sha256
import json
from pathlib import Path
import re
from xml.etree import ElementTree

from eda_tools import execute_magic, verify_gds_drc
from ota_devices import rectangles
from passive_models import iso_length, mim, number, precision_poly
from schematic_input import SCRIPTS


def coefficients(pdk):
    root = pdk/"libs.tech/ngspice"
    resistance = root/"r+c/res_typical__cap_typical.spice"
    capacitance = root/"r+c/res_typical__cap_typical__lin.spice"
    model = root/"sky130_fd_pr__model__r+c.model.spice"
    return {
        "dimension_bias_um": (number(model,"m3_dw")+number(resistance,"tol_m3"))*1e6,
        "area_F_per_um2":number(capacitance,"camimc"), "edge_F_per_um":number(capacitance,"cpmimc"),
        "m3_ohm_per_square":number(resistance,"rm3"), "via3_ohm":number(resistance,"rcvia3"),
    }, resistance, model


def geometry_bounds(shapes, scale):
    box = [fn(r[axis]*scale for boxes in shapes.values() for r in boxes)
           for axis,fn in enumerate((min,min,max,max))]
    return [round(value,3) for value in (box[0],box[1],box[2]-box[0],box[3]-box[1])]


def characterize(out, pdk, tech, cfg):
    coeff, resistance, _ = coefficients(pdk)
    target = mim(19,19,coeff)["model_ff"]
    types = {"C":"sky130_fd_pr__cap_mim_m3_1","R":"sky130_fd_pr__res_xhigh_po_0p35"}
    tcl = pdk/"libs.tech/magic/sky130A.tcl"
    tcl_text = tcl.read_text()
    cap_defaults = tcl_text.split("proc sky130::sky130_fd_pr__cap_mim_m3_1_defaults",1)[1].split("\n}",1)[0]
    bounds = {key:float(re.search(rf"\b{key} ([\d.]+)",cap_defaults)[1])
              for key in ("wmin","lmin","wmax","lmax")}
    requests = []
    screen = cfg["optimizable"]["CMILLER"]
    for w in screen["width_samples_um"]:
        l = 19 if w==19 else round(iso_length(w,target,coeff),2)
        if bounds["wmin"]<=w<=bounds["wmax"] and bounds["lmin"]<=l<=bounds["lmax"]:
            requests.append(("C",w,l,1))
    requests.append(("R",.35,31.5,1))
    requests.extend(("R",.35,l,n) for n,l in cfg["optimizable"]["RMILLER"]["snake_trials"])
    table = []
    for index,(kind,w,l,folds) in enumerate(requests):
        name = f"passive_{index:02}"
        work = out/name
        work.mkdir()
        opts = f"w {w:g} l {l:g} doports 0 guard 0"
        if folds>1:
            opts += f" snake 1 nx {folds}"
        commands = [f"source {{{SCRIPTS/'mirror_magic.tcl'}}}",f"load {name}",
                    f"draw_device {types[kind]} {{{opts}}}", "property FIXED_BBOX {}",
                    f"save {name}"]
        execute_magic(work,"primitive",commands,pdk)
        raw = rectangles(work/f"{name}.mag")
        scale = tech["grid_um"]
        commands = [f"source {{{SCRIPTS/'mirror_magic.tcl'}}}", f"load {name}"]
        if kind=="R":
            # Use the same URPM mask margin as the accepted straight OTA primitive.
            xl, yl, width, height = geometry_bounds({"res":raw["xpolycontact"]},scale)
            hint = [round(v/(2*scale)) for v in (xl-.475,yl-.20,xl+width+.475,yl+height+.20)]
            commands.append("property MASKHINTS_URPM {"+" ".join(map(str,hint))+"}")
        commands.extend([f"check_and_export {name}","extract all","ext2spice lvs","ext2spice merge none",
                         "ext2spice cthresh 0","ext2spice -o parasitics.spice"])
        execute_magic(work,"physical",commands,pdk)
        match = re.search(r"Total DRC errors found:\s*(\d+)",(work/"physical.log").read_text())
        magic_errors = int(match[1]) if match else None
        try:
            verify_gds_drc(work,name,tech,pdk)
        except RuntimeError:
            pass
        db = work/"klayout-drc.lyrdb"
        markers = len(ElementTree.parse(db).find("items")) if db.exists() else None
        ext = (work/f"{name}.ext").read_text().splitlines()
        devices = [line for line in ext if line.startswith("device ")]
        model_record = [line for line in devices if types[kind] in line]
        spice = (work/"parasitics.spice").read_text()
        device_lines = [line for line in spice.splitlines() if line.startswith("X") and types[kind] in line]
        effective = {key:float(v) for key,v in re.findall(r"\b([wl])=([\d.]+)",device_lines[0])} if len(device_lines)==1 else {}
        electrical = mim(w,effective.get("l",l),coeff) if kind=="C" else precision_poly(w,effective.get("l",l),resistance,
                 pdk/"libs.ref/sky130_fd_pr/spice/sky130_fd_pr__res_xhigh_po__base.model.spice")
        entry = {"cell":name,"kind":kind,"w_um":w,"l_um":l,"folds":folds,"model":types[kind],
                 "bbox_um":geometry_bounds(raw,scale),"magic_errors":magic_errors,"klayout_markers":markers,
                 "extracted_devices":devices,"effective_spice_geometry_um":effective,
                 "raw_device_count":len(model_record),"electrical":electrical,
                 "ext_capacitance_records":[line for line in ext if line.startswith(("cap ","node "))],
                 "eligible": magic_errors==markers==0 and len(devices)==len(model_record)==1}
        if kind=="C":
            entry["eligible"] &= (effective=={"w":w,"l":l} and
                                 abs(electrical["model_ff"]-target)<=screen["capacitance_screen_ff"])
        else:
            body_target = cfg["frozen_electrical"]["RMILLER_nominal_ohm"]
            entry["eligible"] &= ("l" in effective and
                                 abs(electrical["nominal_body_ohm"]/body_target - 1) <=
                                 cfg["optimizable"]["RMILLER"]["resistance_relative_screen"])
        table.append(entry)
    source = pdk/"libs.ref/sky130_fd_pr/spice/sky130_fd_pr__cap_mim_m3_1.model.spice"
    (out/"passive_measurements.json").write_text(json.dumps({
        "cap_model_sha256":sha256(source.read_bytes()).hexdigest(),"cap_generator_bounds_um":bounds,
        "parameters":coeff,"baseline_model_ff":target,"primitives":table},indent=2)+"\n")
    return table, coeff
