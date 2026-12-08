"""Attribute foundry metal spacing markers to observed routed components."""
import argparse
from collections import Counter, defaultdict
import json
from pathlib import Path
import re
import xml.etree.ElementTree as ET

import klayout.db as db

from diagnose_approved_ota import CELL, load
from schematic_input import ROOT
from trace_gds import PhysicalNets


def audit(route, placement):
    process = load(ROOT / "layout/technology/sky130A_inspection.json")
    process["cuts"] = {"VIA1": [["M1"], ["M2"]]}
    physical = PhysicalNets(route / f"{CELL}.gds", CELL, process)
    original = PhysicalNets(placement / f"{CELL}.gds", CELL, process)
    names = defaultdict(set)
    for net, points in load(route / "access.json").items():
        for layer, x, y in points:
            point = db.Point(round(x * .005 / physical.dbu), round(y * .005 / physical.dbu))
            for component in physical.at(f"M{layer}", point):
                for member in physical.trace(component):
                    names[member].add(net)

    floorplan = load(placement / "approved_floorplan.json")
    markers = []
    items = ET.parse(route / "klayout-drc.lyrdb").findall("./items/item")
    for item in items:
        rule = item.findtext("category").strip("'")
        if rule not in {"m1.2", "m2.2"}:
            continue
        coords = [float(v) for v in re.findall(r"-?\d+(?:\.\d+)?", item.findtext("values/value"))]
        if len(coords) != 8:
            raise ValueError(f"Expected spacing edge pair: {coords}")
        layer = rule[:2].upper()
        sides = []
        for x1, y1, x2, y2 in (coords[:4], coords[4:]):
            scale = physical.dbu
            edge = db.Edge(round(x1/scale), round(y1/scale), round(x2/scale), round(y2/scale))
            matches = []
            for index, polygon in enumerate(physical.parts[layer]):
                if not polygon.bbox().enlarged(2).touches(edge.bbox()):
                    continue
                if any(side.distance_abs(edge.bbox().center()) <= 2 and
                       side.bbox().enlarged(2).contains(edge.bbox().center()) for side in polygon.each_edge()):
                    matches.append(index)
            fixed = any(side.distance_abs(edge.bbox().center()) <= 2 and
                        side.bbox().enlarged(2).contains(edge.bbox().center())
                        for polygon in original.parts[layer] for side in polygon.each_edge())
            sides.append({"nets": sorted({net for i in matches for net in names[layer, i]}),
                          "components": matches, "fixed_edge": fixed})
        x, y = sum(coords[::2])/4, sum(coords[1::2])/4
        zone = "intergroup"
        for block in floorplan["blocks"]:
            bx, by = block["origin"]
            w, h = block["option"]["size"]
            if bx <= x <= bx + w and by <= y <= by + h:
                zone = block["group"]
                break
        root = ("fixed-to-fixed" if all(side["fixed_edge"] for side in sides) else
                "route-to-fixed" if any(side["fixed_edge"] for side in sides) else "route-to-route")
        markers.append(dict(layer=layer, zone=zone, edge_origin=root, center_um=[x, y], sides=sides))
    grouped = Counter((m["layer"], m["zone"], m["edge_origin"],
                       " / ".join("+".join(s["nets"]) or "unattributed" for s in m["sides"])) for m in markers)
    report = {"scope": "Edge attribution by exported geometry; fixed-edge coincidence is not proof of cause.",
              "groups": [{"layer": l, "zone": z, "edge_origin": r, "nets": n, "count": c}
                         for (l, z, r, n), c in sorted(grouped.items())],
              "markers": markers}
    return report


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("route", type=Path)
    parser.add_argument("placement", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    args.output.write_text(json.dumps(audit(args.route, args.placement), indent=2) + "\n")
