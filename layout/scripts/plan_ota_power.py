"""Repack the connected-dummy OTA under lower-metal and supply constraints."""

import argparse
from copy import deepcopy
from hashlib import sha256
import json
from pathlib import Path
from tempfile import mkdtemp

from explore_floorplans import evaluate, preview, search
from explore_ota_adjacency import prepare, rank, terminal_objectives
from ota_devices import rectangles
from physical_policy import capacitor_keepout, check, contains, envelope, inflate, intersects, limits
from review_connected_dummies import augmented_reference
from schematic_input import inventory


def load(path):
    return json.loads(Path(path).read_text())


def boost_mirror_clearance(base, settings):
    options = base["groups"]["NLOAD"]
    mirror = deepcopy(next(o for o in options if o["name"] == "2x2 R0"))
    rows = sorted({site[1] for site in mirror["sites"]})
    delta = settings["active_row_separation_um"] - (rows[1]-rows[0])
    if delta < 0:
        raise ValueError("NLOAD output row cannot encroach on the matched mirror")
    mirror["perimeter_pitch_um"] = settings["native_dummy_pitch_um"]
    mirror["size"][1] += delta
    for site in mirror["sites"]:
        if site[4] == "2":
            site[1] += delta
    mirror["access"]["Vout"][1] += delta
    base["groups"]["NLOAD"] = [mirror]


def make_plan(base, intent, policy, source, settings):
    traffic = settings["lower_metal"]
    base = deepcopy(base)
    boost_mirror_clearance(base, settings["nload_matching"])
    profile = base["physical_structures"]["groups"]["PDIFF"]
    profile["access_margin_um"] = [round(a+b, 3) for a,b in
                                   zip(profile["access_margin_um"], traffic["pdiff_extra_access_each_side_um"])]
    target = {b["group"]: b["option"]["name"] for b in source["blocks"]}
    plan = prepare(base, intent, policy)
    plan["groups"]["PDIFF"] = [o for o in plan["groups"]["PDIFF"] if o["name"] == "4x6 R0"]
    plan["groups"]["PTAIL"] = [o for o in plan["groups"]["PTAIL"] if o["name"] == target["PTAIL"]]
    for net, spec in plan["nets"].items():
        spec["rail"] = net in settings["supply_nets"]
        if net in settings["pin_access"]:
            spec["edge"] = settings["pin_access"][net]["edge"]
    supply = settings["supply"]
    if supply["guard_termination"] != "closed":
        raise ValueError("This OTA uses independently closed guards at the IP boundary")
    specs = [*supply["rails"], *supply["straps"]]
    edge = max(r.get("offset_um", 0) + r["width_um"]/2 for r in specs) + supply["core_clearance_um"]
    width, height = limits(settings["floorplan"])
    plan["heights_um"] = [height]
    plan["max_width_um"] = width
    plan["routing"].update(
        layers=["M2", "M1"], edge_margin_um=edge,
        signal_track_pitch_um=traffic["signal_pitch_um"],
        rail_track_pitch_um=traffic["supply_pitch_um"],
        channel_margin_um=traffic["side_clearance_um"] + traffic["spare_tracks"]*traffic["signal_pitch_um"]/2)
    return plan


def supply_shapes(row, config):
    w, h = row["width_um"], row["height_um"]
    supply = config["supply"]
    margin = supply["boundary_clearance_um"]
    for layer, specs in (("M3", supply["rails"]), ("M4", supply["straps"])):
        for spec in specs:
            net, edge, width = spec["net"], spec["edge"], spec["width_um"]
            horizontal = layer == "M3"
            valid_edges = {"south", "north"} if horizontal else {"west", "east"}
            if edge not in valid_edges or net not in config["supply_nets"]:
                raise ValueError(f"Invalid {layer} supply specification")
            extent = h if horizontal else w
            center = spec.get("center_um")
            if center is None:
                offset = spec["offset_um"]
                center = offset if edge in {"south", "west"} else extent-offset
            if center-width/2 < margin-1e-8 or center+width/2 > extent-margin+1e-8:
                raise ValueError(f"{net} {layer} violates boundary clearance")
            if horizontal:
                box = [margin, center-width/2, w-2*margin, width]
            else:
                rail = next(r for r in supply["rails"] if r["net"] == net)
                rail_center = rail.get("center_um")
                if rail_center is None:
                    rail_center = rail["offset_um"] if rail["edge"] == "south" else h-rail["offset_um"]
                y0 = rail_center if rail["edge"] == "north" else margin
                y1 = h-margin if rail["edge"] == "south" else rail_center
                # Extend a half landing past the rail center so VIA3 can be placed.
                if rail["edge"] == "north":
                    y0, y1 = margin, rail_center + rail["width_um"]/2
                else:
                    y0, y1 = rail_center - rail["width_um"]/2, h-margin
                box = [center-width/2, y0, width, y1-y0]
            yield {"kind": "supply", "id": f"{net}-{layer}-{edge}", "net": net, "layer": layer,
                   "box": [round(v, 3) for v in box]}


def keepout_geometry(row, cap_shapes, config):
    miller = next(b for b in row["blocks"] if b["group"] == "MILLER")
    mx, my = miller["origin"]
    cx, cy, _, _, _ = next(s for s in miller["option"]["sites"] if s[4] == "C")
    passive = miller["option"].get("optimized_passives")
    rule = config["mim"]
    if passive:
        cap = capacitor_keepout("CMILLER","MIM",passive["cap_shapes"],(mx+cx,my+cy),
                                rule["clearance_um"],rule["protected_layers"])
        cap["terminal_nets"] = {"top":"out_s1","bottom":"net1"}
        windows = [dict(e,window=[mx+cx+e["window"][0],my+cy+e["window"][1],*e["window"][2:]])
                   for e in passive["exceptions"]]
        return cap, windows
    cap_x, cap_y = mx+cx, my+cy
    cap = capacitor_keepout("CMILLER", "MIM", cap_shapes, (cap_x,cap_y),
                           rule["clearance_um"], rule["protected_layers"])
    cap["terminal_nets"] = {"top":"out_s1","bottom":"net1"}
    x, y, w, h = cap["footprint"]
    kx, _, kw, _ = cap["box"]
    rx, ry, rw, rh, _ = next(s for s in miller["option"]["sites"] if s[4] == "R")
    target_y = my + (ry+rh/2-1.15 if rh > rw else ry)
    bottom_y = min(max(target_y, y+.45), y+h-.45)
    top_y = cap_y+3.2
    west_drop = kx-.65
    east_drop = kx+kw+.65
    # Keep upper-layer exceptions confined to a terminal stripe or a
    # single transition landing. The signal travels in M1/M2 after escape.
    windows = [
        {"id":"CMILLER-top-M4", "terminal":"top", "net":"out_s1", "layers":["M4"],
         "window":[west_drop-.35, top_y-.35, cap_x-(west_drop-.35), .70]},
        {"id":"CMILLER-top-drop", "terminal":"top", "net":"out_s1", "layers":["M2","M3"],
         "window":[west_drop-.35, top_y-.35, .70, .70]},
        {"id":"CMILLER-bottom-M3", "terminal":"bottom", "net":"net1", "layers":["M3"],
         "window":[x+w-1.10, bottom_y-.35, east_drop+.35-(x+w-1.10), .70]},
        {"id":"CMILLER-bottom-drop", "terminal":"bottom", "net":"net1", "layers":["M2"],
         "window":[east_drop-.35, bottom_y-.35, .70, .70]},
    ]
    for item in windows:
        item.update(purpose="capacitor_terminal", capacitor="CMILLER",
                    reason="Connect the dedicated MIM landing and descend to lower-metal routing",
                    evidence="Measured terminal layer geometry and bounded candidate escape window")
    return cap, windows


def mirror_region(row, settings):
    block = next(b for b in row["blocks"] if b["group"] == "NLOAD")
    x, y = block["origin"]
    option = block["option"]
    sites = {s[4]: s for s in option["sites"] if s[4] in {"0","1"}}
    left, right = sites["0"], sites["1"]
    output_y = min(s[1] for s in option["sites"] if s[4] == "2")
    if (left[1:] != [right[1], *right[2:4], "0"]
            or abs(left[0] + right[0] - option["size"][0]) > 1e-8):
        raise ValueError("NLOAD mirror units lack equivalent reflected placement")
    replicas = [d for d in option["structure"]["dummies"] if
                d["adjacent_role"] in {"0","1"} and d["center_um"][1] == left[1]]
    if len(replicas) != 2 or any((d["w_um"],d["l_um"]) != (3.6,12) for d in replicas):
        raise ValueError("NLOAD mirror row lacks matched side replicas")
    return {"id":"NLOAD_0_1-matching-zone", "layers":["LI","M1","M2","M3","M4"],
            "allowed_nets":settings["nload_matching"]["mirror_allowed_nets"],
            "box":[x,y,option["size"][0],(left[1]+output_y)/2]}


def annotate(row, settings, physical, cap_shapes):
    old_size = row["width_um"], row["height_um"]
    w, h = envelope(settings["floorplan"], old_size)
    row.update(width_um=w, height_um=h, area_um2=round(w*h,3),
               aspect_ratio=round(max(w,h)/min(w,h),3))
    shapes = list(supply_shapes(row, settings))
    for net, spec in settings["pin_access"].items():
        old_x, old_y = row["pins"][net]
        edge = spec["edge"]
        boundary = edge in {"west","east"}
        tangent = spec.get("offset_um", old_y if boundary else old_x)
        if not 0 <= tangent <= (h if boundary else w):
            raise ValueError(f"{net} pin lies outside its configured edge")
        row["pins"][net] = [0 if edge=="west" else w, tangent] if boundary else [
            tangent, 0 if edge=="south" else h]
    cap, windows = keepout_geometry(row, cap_shapes, settings)
    initial = settings["pin_access"]
    if initial["Vin_N"]["edge"] != initial["Vin_P"]["edge"]:
        return None
    if sum(abs(a-b) for a,b in zip(row["pins"]["Vin_N"], row["pins"]["Vin_P"])) < 2:
        return None
    passive = next(b for b in row["blocks"] if b["group"] == "MILLER")
    if any(not contains([*passive["origin"],*passive["option"]["size"]], e["window"])
           for e in windows):
        return None
    zone = mirror_region(row, settings)
    observed = {"envelope":[0,0,w,h], "supply_nets":settings["supply_nets"], "shapes":shapes,
                "capacitors":[cap], "exceptions":windows, "restricted_regions":[zone]}
    if not contains(observed["envelope"], cap["box"]) or check(physical, observed):
        return None
    for block in row["blocks"]:
        box = [*block["origin"], *block["option"]["size"]]
        if any(intersects(box, inflate(shape["box"], settings["supply"]["core_clearance_um"])) for shape in shapes):
            return None
        if block["group"] != "MILLER" and intersects(box, cap["box"]):
            return None
    # Preserve a no-crossing region for the capacitor, including route reservations
    # in the strips between neighboring groups.
    if any(c["nets"] and intersects(c["box"],cap["box"]) for c in row["channels"]):
        return None
    miller = next(b for b in row["blocks"] if b["group"] == "MILLER")
    mx, my = miller["origin"]
    rx, ry, rw, rh, _ = next(site for site in miller["option"]["sites"] if site[4] == "R")
    if "optimized_passives" in miller["option"]:
        dx,dy = miller["option"]["optimized_passives"]["res_output_offset_um"]
        ax,ay = rx+dx,ry+dy
    else:
        ax, ay = (rx, ry-rh/2+1.15) if rh > rw else (rx-rw/2+1.15, ry)
    if intersects([mx+ax-.20,my+ay-.20,.40,.40], cap["box"]):
        return None
    traffic = settings["lower_metal"]
    for c in row["channels"]:
        across = c["box"][2 if c["layer"]=="M2" else 3]
        available = across-2*traffic["side_clearance_um"]
        needed = sum(traffic["supply_pitch_um"] if n in settings["supply_nets"] else
                     traffic["signal_pitch_um"] for n in c["nets"])
        needed += traffic["spare_tracks"]*traffic["signal_pitch_um"] if c["nets"] else 0
        if c["nets"] and needed > available+1e-8:
            return None
        c.update(available_um=round(available,3), required_um=round(needed,3))
    row["physical_geometry"] = observed
    return row


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("settings", type=Path)
    args = parser.parse_args()
    settings = load(args.settings)
    physical = load(settings["physical_policy"])
    connected = Path(settings["connected_dummy_run"])
    base_settings = load(connected/"constraints.json")
    intent = load(base_settings["historical_intent"])
    base = load(intent["base_constraints"])
    if sha256(Path(base["schematic"]).read_bytes()).hexdigest() != base["schematic_sha256"]:
        raise ValueError("Frozen schematic hash mismatch")
    tech = load(base["physical_structures"]["technology_adapter"])
    scale = tech["grid_um"]
    layer_names = {"metal3":"M3","via3":"VIA3","mimcap":"MIM","mimcapcontact":"MIM_CONTACT","metal4":"M4"}
    cap_shapes = {layer_names[k]: [[round(v*scale,3) for v in (x,y,u-x,z-y)]
                                   for x,y,u,z in boxes]
                  for k,boxes in rectangles(Path(settings["mim"]["primitive"])).items() if k in layer_names}
    measured = {k:v["contacted_half_extents_xy_um"] for k,v in load(connected/"primitive_measurements.json").items()}
    connected_policy = dict(base_settings["policy"], primitive_extents_um=measured)
    source = load(connected/"results.json")["candidates"][0]
    plan = make_plan(base, intent, connected_policy, source, settings)
    traffic = settings["lower_metal"]
    m1, m2 = (tech["routing_layers"][k] for k in ("metal1","metal2"))
    if traffic["signal_pitch_um"] < max(traffic["wire_width_um"], tech["metal_transitions"]["VIA1"]["pad_um"]) + max(m1["minimum_space_um"],m2["minimum_space_um"]):
        raise ValueError("Signal pitch is below the wire or VIA1 spacing budget")
    column = intent["input_pitch_um"][0]
    if traffic["pdiff_column_tracks"]*traffic["signal_pitch_um"] > column:
        raise ValueError("PDIFF M2 column track budget exceeds pitch")
    if traffic["pdiff_header_tracks_per_side"]*traffic["signal_pitch_um"] > traffic["pdiff_extra_access_each_side_um"][1]:
        raise ValueError("PDIFF M1 header budget exceeds reserved space")
    rows = []
    for p in search(plan):
        candidate = evaluate(p,plan)
        if candidate is None:
            continue
        row = annotate(candidate,settings,physical,cap_shapes)
        if row is None:
            continue
        row = terminal_objectives(row,intent,honor_vout_pin=True)
        row["score"] = rank(row,intent["ranking"])
        rows.append(row)
    if not rows:
        raise RuntimeError("No guarded placement fits the layer, supply and keep-out allowances")
    rows.sort(key=lambda r:r["score"])
    prior = settings["prior_envelope_um"]
    inside = next((r for r in rows if r["width_um"]<=prior[0] and r["height_um"]<=prior[1]),None)
    output = Path(mkdtemp(prefix="lower-metal-",dir=connected.parent))
    result = {"status":"placement and policy geometry only", "feasible_arrangements":len(rows),
              "best":rows[0], "best_within_prior_envelope":inside,
              "minimum_area":min(rows,key=lambda r:r["area_um2"]),
              "prior_envelope_um":prior,
              "capacity":{"pdiff_column_pitch_um":column,"pdiff_M2_column_tracks":traffic["pdiff_column_tracks"],
                          "pdiff_M1_header_tracks_per_side":traffic["pdiff_header_tracks_per_side"]}}
    (output/"results.json").write_text(json.dumps(result,indent=2)+"\n")
    (output/"policy_geometry.json").write_text(json.dumps(rows[0]["physical_geometry"],indent=2)+"\n")
    (output/"constraints.json").write_bytes(args.settings.read_bytes())
    preview(rows[0],output/"floorplan.svg","OTA 4×6 R0 · lower-metal routing and perimeter supplies")
    functional = connected/"reference.spice"
    _, devices = inventory(functional)
    augmented_reference(output, functional, base_settings, rows[0], devices)
    print(output)


if __name__ == "__main__":
    main()
