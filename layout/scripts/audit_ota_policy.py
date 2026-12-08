"""Audit exported OTA upper-metal policy, capacitor projection and guard ties."""
import argparse
import json
from pathlib import Path

import klayout.db as db

from diagnose_approved_ota import CELL, load
from physical_policy import check
from schematic_input import ROOT
from trace_gds import PhysicalNets


def audit(route, placement):
    process = load(ROOT / "layout/technology/sky130A_inspection.json")
    gds = PhysicalNets(route / f"{CELL}.gds", CELL, process)
    placed = PhysicalNets(placement / f"{CELL}.gds", CELL, dict(process, cuts={}, labels={}))
    expected = load(placement / "approved_floorplan.json")
    intent = expected["physical_geometry"]
    policy = load(ROOT / "layout/constraints/analog_physical_policy.json")
    access = load(route / "access.json")
    checks = check(policy, intent)
    def coord(value):
        return round(value / gds.dbu)
    def box(rect):
        x, y, w, h = rect
        return db.Box(*map(coord, (x, y, x + w, y + h)))
    def point(x, y):
        return db.Point(coord(x), coord(y))
    def trace_at(layer, pt):
        return set().union(*(gds.trace(key) for key in gds.at(layer, pt)))

    wires = {name: gds.trace(key) for name, (key, _) in gds.ports.items()}
    for net in ("out_s1", "net1"):
        # The approved layout defines the compensation terminal drops.
        terminal = "top" if net == "out_s1" else "bottom"
        exception = next(e for e in intent["exceptions"] if e["id"] == f"CMILLER-{terminal}-drop")
        x, y, w, h = exception["window"]
        wires[net] = trace_at("M2", point(x+w/2, y+h/2))
    for cap in intent["capacitors"]:
        projection = db.Region(box(cap["box"]))
        for layer in cap["protected_layers"]:
            allow = db.Region()
            for rect in cap["occupied_geometry"].get(layer, ()):
                allow.insert(box(rect))
            for exc in intent["exceptions"]:
                if exc.get("capacitor") != cap["id"] or layer not in exc["layers"]:
                    continue
                terminal_shapes = db.Region()
                for key, i in wires.get(exc["net"], ()):
                    if key == layer:
                        terminal_shapes.insert(gds.parts[key][i])
                allow |= db.Region(box(exc["window"])) & terminal_shapes
            # Allow the as-placed PCell's observed conductor inside the
            # occupied footprint, plus the scoped terminal exceptions.
            if layer in {"M3", "M4"}:
                allow |= placed.regions[layer] & db.Region(box(cap["footprint"]))
            intruding = (gds.regions[layer] & projection) - allow
            if not intruding.is_empty():
                checks.append(f"{cap['id']} {layer} outside authorized geometry: {intruding.area()*gds.dbu**2:.6f} um²")

    for layer in ("M3", "M4", "M5"):
        allowed = db.Region()
        for rect in intent["shapes"]:
            if rect["layer"] != layer:
                continue
            region = db.Region(box(rect["box"]))
            actual = db.Region()
            for key, i in wires.get(rect["net"], ()):
                if key == layer:
                    actual.insert(gds.parts[key][i])
            allowed |= region & actual
        for cap in intent["capacitors"]:
            if layer in {"M3", "M4"}:
                allowed |= placed.regions[layer] & db.Region(box(cap["footprint"]))
        for exc in intent["exceptions"]:
            if layer in exc["layers"]:
                conductor = db.Region()
                for key, i in wires.get(exc["net"], ()):
                    if key == layer:
                        conductor.insert(gds.parts[key][i])
                allowed |= db.Region(box(exc["window"])) & conductor
        if layer == "M3":
            # The two square landings are local M2-to-rail transitions.
            # Derive their windows from observed port locations and the
            # adapter's actual VIA2 landing geometry.
            tech = load(ROOT / "layout/technology/sky130A_magic.json")
            width = tech["metal_transitions"]["VIA2"]["pad_um"]
            for net in ("VDD", "GND"):
                _, p = gds.ports[net]
                x, y = p.x*gds.dbu, p.y*gds.dbu
                allowed.insert(box((x-width/2, y-width/2, width, width)))
        outside = gds.regions[layer] - allowed
        if not outside.is_empty():
            checks.append(f"{layer} outside allocated geometry: {outside.area()*gds.dbu**2:.6f} um²")

    rings = []
    for block in expected["blocks"]:
        bx, by = block["origin"]
        struct = block["option"].get("structure", {})
        for ring in struct.get("rings", []):
            x, y, w, h = ring["box"]
            net = ring["net"]
            side_traces = [trace_at("M1", point(bx+side, by+y+h/2)) for side in (x, x+w)]
            anchors = set()
            for z, x, y in access[net]:
                anchors.update(gds.at(f"M{z}", point(x*.005, y*.005)))
            tap_sets = [{i for layer, i in trace if layer == "P+ tap"} for trace in side_traces]
            tied = bool(set.intersection(*side_traces) & anchors)
            continuous_tap = any(gds.parts["P+ tap"][i].bbox().width()*gds.dbu > w-.30
                                 for i in set.intersection(*tap_sets))
            rings.append(dict(group=block["group"], net=net, kind=ring["kind"],
                              tied_to_access=tied, continuous_tap=continuous_tap))
            if not (tied and continuous_tap):
                checks.append(f"{block['group']} {ring['kind']} continuity/tie unconfirmed")
    return {"findings": checks, "rings": rings,
            "scope": "GDS conductor trace at supply rails and terminal drops, capacitor projection, ring taps and ties"}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("route", type=Path)
    parser.add_argument("placement", type=Path)
    args = parser.parse_args()
    (args.route / "physical_policy_audit.json").write_text(
        json.dumps(audit(args.route, args.placement), indent=2) + "\n")
