"""Co-optimize the OTA passive shapes and floorplan without changing its circuit."""

import argparse
from copy import deepcopy
from hashlib import sha256
from itertools import product
import json
import os
from pathlib import Path
import shlex

import klayout.db as db
from tempfile import mkdtemp

from explore_floorplans import evaluate, preview, search
from explore_ota_adjacency import distance, rank, terminal_objectives
from ota_devices import center, rectangles
from passive_models import conductor_budget, mim, number
from physical_policy import capacitor_keepout, check, inflate, intersects
from plan_ota_power import annotate, load, make_plan
from qualify_passives import characterize, coefficients


def rotate(x, y, orientation):
    return {"R0":(x,y),"R90":(-y,x),"R180":(-x,-y),"R270":(y,-x)}[orientation]


def turned_box(box, orientation):
    x,y,w,h = box
    points = [rotate(a,b,orientation) for a,b in product((x,x+w),(y,y+h))]
    xs,ys = zip(*points)
    return [min(xs),min(ys),max(xs)-min(xs),max(ys)-min(ys)]


def bounds(boxes):
    x,y = (min(b[i] for b in boxes) for i in (0,1))
    r,t = (max(b[i]+b[i+2] for b in boxes) for i in (0,1))
    return [x,y,r-x,t-y]


def measured_shapes(path, grid):
    names = {"metal3":"M3","via3":"VIA3","mimcap":"MIM","mimcapcontact":"MIM_CONTACT","metal4":"M4"}
    return {names[layer]: [[round(v*grid,3) for v in (x,y,u-x,z-y)]
                           for x,y,u,z in rects]
            for layer,rects in rectangles(path).items() if layer in names}


def cap_variant(entry, orientation, out, grid, mim_rules):
    name = entry["cell"]
    geom = measured_shapes(out/name/f"{name}.mag",grid)
    fx,fy,fw,fh = bounds([b for rects in geom.values() for b in rects])
    padding = mim_rules["clearance_um"]
    left,right = fx-padding-.65,fx+fw+padding+.65
    plate = max(geom["MIM_CONTACT"],key=lambda r:r[2]*r[3])
    contact = max(geom["VIA3"],key=lambda r:r[2]*r[3])
    top_y = plate[1]+plate[3]/2
    bottom_y = contact[1]+contact[3]/2
    top_right = plate[0]+plate[2]/2+.23
    bottom_left = contact[0]-.20
    specs = [("top-M4","top","out_s1",["M4"],[left-.35,top_y-.35,top_right-left+.35,.70]),
             ("top-drop","top","out_s1",["M2","M3"],[left-.35,top_y-.35,.70,.70]),
             ("bottom-M3","bottom","net1",["M3"],[bottom_left,bottom_y-.35,right+.35-bottom_left,.70]),
             ("bottom-drop","bottom","net1",["M2"],[right-.35,bottom_y-.35,.70,.70])]
    windows = [dict(id="CMILLER-"+key, terminal=terminal, net=net, layers=layers,
                    window=turned_box(box,orientation), purpose="capacitor_terminal",capacitor="CMILLER",
                    reason="Shortest qualified plate escape to a lower-metal landing",
                    evidence=f"{name}: Magic MIM landing rectangles and scoped transition")
               for key,terminal,net,layers,box in specs]
    shapes = {layer:[turned_box(b,orientation) for b in rects] for layer,rects in geom.items()}
    protected = capacitor_keepout("CMILLER","MIM",shapes,(0,0),padding,mim_rules["protected_layers"])
    limit = bounds([protected["box"],*(e["window"] for e in windows)])
    return dict(entry,orientation=orientation,shapes=shapes,keepout=protected["box"],
                block=limit,exceptions=windows,top_drop=rotate(left,top_y,orientation),
                bottom_drop=rotate(right,bottom_y,orientation),footprint=protected["footprint"])


def resistor_variants(entry, out, grid, orientations):
    name = entry["cell"]
    raw = rectangles(out/name/f"{name}.mag")
    ports = sorted((x*grid,y*grid) for x,y in map(center,raw["viali"]))
    ports.sort(key=lambda p:p[1])
    if len(ports)!=2:
        raise ValueError("Expected two straight resistor terminal landings")
    layout = db.Layout()
    layout.read(str(out/name/f"{name}.gds"))
    box = layout.cell(name).bbox()
    gds_bounds = [round(v*layout.dbu, 3) for v in (box.left,box.bottom,box.width(),box.height())]
    return [dict(entry, orientation=o, box=turned_box(gds_bounds,o),
                 output=rotate(*ports[0],o),net1=rotate(*ports[1],o)) for o in orientations]


def join_options(cap, res):
    """Place the resistor along one of the capacitor reserve's four edges."""
    ax,ay,aw,ah = cap["block"]
    bx,by,bw,bh = res["box"]
    cx,cy,cw,ch = cap["footprint"]
    pad = .55
    for side in ("east","west","north","south"):
        for centered in (True,False):
            if side in {"east","west"}:
                x = ax+aw+pad-bx if side=="east" else ax-pad-bx-bw
                y = ay+ah/2-by-bh/2 if centered else cap["bottom_drop"][1]-res["net1"][1]
            else:
                y = ay+ah+pad-by if side=="north" else ay-pad-by-bh
                x = ax+aw/2-bx-bw/2 if centered else cap["bottom_drop"][0]-res["net1"][0]
            box = [x+bx,y+by,bw,bh]
            if intersects(box,cap["keepout"]):
                continue
            pin = (x+res["net1"][0],y+res["net1"][1])
            start = cap["bottom_drop"]
            # Use two possible elbows. For a blocked connection, estimate
            # the shorter path via the corners of a cleared projection.
            keep = inflate(cap["keepout"],.22)
            kx,ky,kw,kh = keep
            points = [start,pin,(kx,ky),(kx+kw,ky),(kx,ky+kh),(kx+kw,ky+kh)]
            def clear(a,b):
                for corner in ((a[0],b[1]),(b[0],a[1])):
                    segments = [[min(u[0],v[0]),min(u[1],v[1]),abs(u[0]-v[0]),abs(u[1]-v[1])]
                                for u,v in ((a,corner),(corner,b)) if u!=v]
                    if not any(intersects(segment,keep) for segment in segments):
                        return True
                return False
            paths = [distance(start,pin)] if clear(start,pin) else [
                distance(start,a)+distance(a,b)+distance(b,pin)
                for a,b in product(points[2:],repeat=2)
                if clear(start,a) and clear(a,b) and clear(b,pin)]
            if not paths:
                continue
            xl,yl,width,height = inflate(bounds([cap["block"],box]),.60)
            ox,oy = x+res["output"][0],y+res["output"][1]
            tx,ty = cap["top_drop"]
            metadata = {"capacitor_cell":cap["cell"],"capacitor_wl_um":[cap["w_um"],cap["l_um"]],
                        "capacitor_orientation":cap["orientation"],"capacitor_electrical":cap["electrical"],
                        "resistor_orientation":res["orientation"],"resistor_electrical":res["electrical"],
                        "resistor_cell":res["cell"],"resistor_folds":res["folds"],
                        "resistor_generator_segment_um":res["l_um"],
                        "resistor_effective_geometry_um":res["effective_spice_geometry_um"],
                        "cap_shapes":cap["shapes"],"exceptions":cap["exceptions"],
                        "res_output_offset_um":res["output"],"net1_span_um":round(min(paths),3)}
            yield {"name":f'{cap["w_um"]:g}x{cap["l_um"]:g} MIM {cap["orientation"]}, R {side} {res["orientation"]}',
                   "size":[round(width,3),round(height,3)],
                   "sites":[[round(-xl,3),round(-yl,3),cw,ch,"C"],
                            [round(x-xl,3),round(y-yl,3),bw,bh,"R"]],
                   "access":{"out_s1":[tx-xl,ty-yl],"Vout":[ox-xl,oy-yl]},
                   "access_penalty":int(cap["orientation"]!="R0"),
                   "local_net_span_um":{"net1":round(min(paths),3)},
                   "optimized_passives":metadata}


def extract_parasitics(entry, out):
    """Read substrate capacitance on each extracted capacitor terminal."""
    path = out/entry["cell"]/f'{entry["cell"]}.ext'
    lines = [shlex.split(line) for line in path.read_text().splitlines()]
    nodes = {p[1]:float(p[3]) for p in lines if p[0]=="node"}
    dev = next((p for p in lines if p[0]=="device" and p[2]==entry["model"]),None)
    if entry["kind"]=="C" and dev:
        top,bottom = dev[-6],dev[-3]
        scale = next(float(p[2]) for p in lines if p[0]=="scale")/1000
        return {"top_to_substrate_ff":nodes[top]*scale,"bottom_to_substrate_ff":nodes[bottom]*scale}
    if entry["kind"]=="R" and dev:
        a,b = dev[-6],dev[-3]
        scale = next(float(p[2]) for p in lines if p[0]=="scale")/1000
        mutual = sum(float(p[3]) for p in lines if p[0]=="cap" and {p[1],p[2]}=={a,b})
        return {"magic_terminal_substrate_ff":[nodes[a]*scale,nodes[b]*scale],
                "magic_terminal_mutual_ff":mutual*scale}
    return {}


def via_landings(row, physical, budget, tech):
    geometry = row["physical_geometry"]
    via = budget["via"]["VIA3"]
    pad = tech["metal_transitions"]["VIA3"]["pad_um"]
    # Installed via3.1_a and via3.2 give 0.20 µm cut and 0.20 µm gap.
    span = pad + (via["cuts"]-1)*.40
    for net in geometry["supply_nets"]:
        rail = next(s for s in geometry["shapes"] if s["net"]==net and s["layer"]=="M3")
        strap = next(s for s in geometry["shapes"] if s["net"]==net and s["layer"]=="M4")
        x = strap["box"][0]+strap["box"][2]/2
        y = rail["box"][1]+rail["box"][3]/2
        box = [round(v,3) for v in (x-span/2,y-pad/2,span,pad)]
        key = f"{net}-VIA3-array"
        geometry["exceptions"].append({"id":key,"net":net,"layers":["M3","M4"],
                                        "window":box,"purpose":"supply_transition",
                                        "reason":"Local landing for redundant VIA3 cuts",
                                        "evidence":"Installed VIA3 cut, clearance and adapter landing rules"})
        for layer in ("M3","M4"):
            geometry["shapes"].append(dict(id=f"{key}-{layer}",net=net,layer=layer,
                                           box=box,exception=key,kind="landing"))
    errors = check(physical,geometry)
    if errors:
        raise RuntimeError("\n".join(errors))


def shortlist_variants(options):
    """Keep distinct footprint and escape trade-offs for the global packing."""
    unique = {}
    for option in options:
        key = tuple(option["size"])
        candidate = unique.get(key)
        local = option["optimized_passives"]["net1_span_um"]
        if candidate is None or local < candidate["optimized_passives"]["net1_span_um"]:
            unique[key] = option
    choices = list(unique.values())
    if not choices:
        return []
    metrics = [lambda o:o["size"][0],lambda o:o["size"][1],
               lambda o:o["size"][0]*o["size"][1],
               lambda o:o["optimized_passives"]["net1_span_um"],
               lambda o:2*o["size"][0]+o["size"][1],
               lambda o:o["size"][0]+2*o["size"][1]]
    selected = {}
    for metric in metrics:
        ordered = sorted(choices,key=lambda o:(metric(o),o["optimized_passives"]["net1_span_um"]))
        for part in ordered[:2]:
            selected.setdefault(part["name"]+str(part["size"]),part)
    return list(selected.values())


def supply_sizing(pdk, cfg, w, h):
    _, rc, model = coefficients(pdk)
    metals = {f"M{level}":(number(rc,f"rm{level}"),number(model,f"tc1rm{level}"),
                          number(model,f"tc2rm{level}")) for level in (3,4)}
    vias = {f"VIA{level}":(number(rc,f"rcvia{level}"),number(model,f"tc1rvia{level}"),
                          number(model,f"tc2rvia{level}")) for level in (2,3)}
    return conductor_budget({"M3":w,"M4":h},metals,cfg["supply_screen"],vias)


def branch_screen(row,pdk,cfg,settings,tech):
    _,rc,model = coefficients(pdk)
    metal = {f"M{k}":(number(rc,f"rm{k}"),number(model,f"tc1rm{k}"),
                     number(model,f"tc2rm{k}")) for k in (1,2)}
    via = {"VIA1":(number(rc,"rcvia"),number(model,"tc1rvia"),number(model,"tc2rvia"))}
    tail = next(b for b in row["blocks"] if b["group"]=="PTAIL")
    # Use the same conservative centre-to-farthest-edge branch length
    # on each layer until the placed network defines actual splits.
    vdd_length = row["height_um"]-tail["origin"][1]+tail["option"]["size"][0]/2
    branches = {"PTAIL_VDD":vdd_length,"PDIFF_VCM":row["hpwl_um"]["VCM"]}
    budget = cfg["supply_screen"]
    reports = {}
    for branch,length in branches.items():
        local = deepcopy(budget)
        local["dc_or_average_A"] = budget["nominal_branch_A"][branch]
        local["peak_budget_A"] = budget["peak_budget_A"] if branch=="PTAIL_VDD" else local["dc_or_average_A"]
        local["minimum_width_by_layer_um"] = {f"M{k}":tech["routing_layers"][f"metal{k}"]["rail_width_um"]
                                              for k in (1,2)}
        item = conductor_budget({"M1":length,"M2":length},metal,local,via)
        item["reserved_width_um"] = settings["lower_metal"]["supply_branch_width_um" if branch=="PTAIL_VDD"
                                                                   else "wire_width_um"]
        reports[branch] = item
    return reports


def passive_choice(row):
    return next(b["option"]["optimized_passives"] for b in row["blocks"] if b["group"]=="MILLER")


def write_proposal(out,pdk,results,baseline_settings):
    choice = passive_choice(results["best"])
    w,l = choice["capacitor_wl_um"]
    typical,_,model = coefficients(pdk)
    root = pdk/"libs.tech/ngspice/r+c"
    corner_rows = {}
    for corner in ("res_typical__cap_typical","res_high__cap_high","res_low__cap_low"):
        rc, linear = root/f"{corner}.spice",root/f"{corner}__lin.spice"
        model_params = dict(typical,dimension_bias_um=(number(model,"m3_dw")+number(rc,"tol_m3"))*1e6,
                            area_F_per_um2=number(linear,"camimc"),edge_F_per_um=number(linear,"cpmimc"))
        before,after = mim(19,19,model_params)["model_ff"],mim(w,l,model_params)["model_ff"]
        corner_rows[corner] = {"baseline_ff":before,"proposed_ff":after,"delta_ff":after-before}
    net1 = min(results["ranked"],key=lambda row:(row["terminal_estimates_um"]["net1"],row["score"]))
    approval = {
        "status":"pending designer approval",
        "frozen_schematic_sha256":sha256(Path(baseline_settings["schematic"]).read_bytes()).hexdigest(),
        "CMILLER":{"baseline_wl_um":[19,19],"proposed_wl_um":[w,l],
                   "orientation":choice["capacitor_orientation"],"ports":["out_s1","net1"],"mf":1},
        "RMILLER":{"baseline_wl_um":[.35,31.5],
                   "proposed_effective_wl_um":[.35,choice["resistor_effective_geometry_um"]["l"]],
                   "folds":choice["resistor_folds"],"generator_segment_um":choice["resistor_generator_segment_um"],
                   "orientation":choice["resistor_orientation"],"ports":["Vout","net1","GND"]},
        "installed_model_corner_screen":corner_rows,
        "shortest_net1_alternative":{"width_um":net1["width_um"],"height_um":net1["height_um"],
                                    "area_um2":net1["area_um2"],"passives":passive_choice(net1),
                                    "terminal_estimates_um":net1["terminal_estimates_um"]}}
    (out/"proposal.json").write_text(json.dumps(approval,indent=2)+"\n")
    preview(net1,out/"short-net1.svg","OTA passive proposal · short net1")
    return approval


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("config",type=Path)
    parser.add_argument("--coupons",type=Path)
    args = parser.parse_args()
    cfg = load(args.config)
    settings = load(cfg["floorplan_constraints"])
    connected = Path(settings["connected_dummy_run"])
    base_settings = load(connected/"constraints.json")
    intent = load(base_settings["historical_intent"])
    base = load(intent["base_constraints"])
    physical = load(settings["physical_policy"])
    if sha256(Path(base["schematic"]).read_bytes()).hexdigest()!=base["schematic_sha256"]:
        raise ValueError("Frozen schematic hash mismatch")
    prior = load(Path(cfg["baseline_run"])/"results.json")["best"]
    tech = load(base["physical_structures"]["technology_adapter"])
    pdk = Path(os.environ["PDKPATH"])
    out = Path(mkdtemp(prefix="cooptimized-",dir=connected.parent.resolve()))
    coupons = args.coupons.resolve() if args.coupons else out
    table = load(coupons/"passive_measurements.json")["primitives"] if args.coupons else characterize(out,pdk,tech,cfg)[0]
    for entry in table:
        if entry["eligible"]:
            entry["electrical"].update(extract_parasitics(entry,coupons))
    grid = tech["grid_um"]
    resistors = [variant for res in table if res["kind"]=="R" and res["eligible"]
                 for variant in resistor_variants(res,coupons,grid,cfg["optimizable"]["RMILLER"]["orientations"])]
    caps = [cap_variant(e,o,coupons,grid,settings["mim"]) for e in table if e["kind"]=="C" and e["eligible"]
            for o in cfg["optimizable"]["CMILLER"]["orientations"]]
    measured = {k:v["contacted_half_extents_xy_um"] for k,v in load(connected/"primitive_measurements.json").items()}
    mos = dict(base_settings["policy"],primitive_extents_um=measured)
    intent["miller_alternatives"] = []
    intent["top_cut_alignments"] = [0,.5]
    design_supply = supply_sizing(pdk,cfg,prior["width_um"],prior["height_um"])
    for layer,key in (("M3","rails"),("M4","straps")):
        for conductor in settings["supply"][key]:
            conductor["width_um"] = design_supply["metal"][layer]["width_um"]
    rows = []
    for cap in caps:
        variants = [option for folded in (False,True)
                    for option in shortlist_variants([o for res in resistors if (res["folds"]>1)==folded
                                                      for o in join_options(cap,res)])]
        if not variants:
            continue
        base["groups"]["MILLER"] = variants
        plan = make_plan(base,intent,mos,prior,settings)
        best = {}
        for p in search(plan):
            row = evaluate(p,plan)
            if row is None or annotate(row,settings,physical,None) is None:
                continue
            row = terminal_objectives(row,intent,honor_vout_pin=True)
            row["score"] = rank(row,intent["ranking"])
            passive = next(b["option"]["optimized_passives"] for b in row["blocks"] if b["group"]=="MILLER")
            group = "straight" if passive["resistor_folds"]==1 else "folded"
            if group not in best or row["score"] < best[group]["score"]:
                best[group] = row
        rows.extend(best.values())
    if not rows:
        raise RuntimeError("No passive alternative passed the placement policy")
    rows.sort(key=lambda row:row["score"])
    best = rows[0]
    straight = next(r for r in rows if any(b["option"].get("optimized_passives",{}).get("resistor_folds")==1
                                           for b in r["blocks"]))
    rail = supply_sizing(pdk,cfg,best["width_um"],best["height_um"])
    if any(rail["metal"][layer]["width_um"] > design_supply["metal"][layer]["width_um"] for layer in ("M3","M4")):
        raise RuntimeError("Repack using the larger supply budget")
    rail["branches"] = branch_screen(best,pdk,cfg,settings,tech)
    via_landings(best,physical,rail,tech)
    for path,data in (("policy_geometry.json",best["physical_geometry"]),
                      ("results.json",{"status":"proposal only","coupon_run":str(coupons),
                                      "baseline_sha256":sha256((Path(cfg["baseline_run"])/"results.json").read_bytes()).hexdigest(),
                                      "best":best,"best_straight_resistor":straight,"ranked":rows,"passives":table,"supply_screen":rail})):
        (out/path).write_text(json.dumps(data,indent=2)+"\n")
    write_proposal(out,pdk,{"best":best,"ranked":rows},base)
    (out/"constraints.json").write_bytes(args.config.read_bytes())
    preview(best,out/"floorplan.svg","OTA passive co-optimization proposal")
    print(out)


if __name__=="__main__":
    main()
