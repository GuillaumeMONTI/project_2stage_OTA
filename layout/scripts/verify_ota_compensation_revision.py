"""Audit and extract a routed Reference C candidate independently of routing."""
import argparse
from collections import Counter, defaultdict
import json
from pathlib import Path
import xml.etree.ElementTree as ET

import klayout.db as db

from audit_ota_inputs import audit as audit_inputs, preview
from audit_ota_policy import audit as audit_policy
from diagnose_approved_ota import CELL, extract, load, observed
from eda_tools import verify_magic_drc
from ota_full import verify_unit_properties
from ota_resistance_mesh import route_model
from schematic_input import ROOT


def write(path, data):
    path.write_text(json.dumps(data, indent=2) + "\n")


def device_audit(route, placement):
    expected = load(placement / "placement.json")
    raw = verify_unit_properties(route, CELL, expected["ports"], reference="reference_with_dummies.spice")
    layout = db.Layout()
    layout.read(str(route / f"{CELL}.gds"))
    top = layout.cell(CELL)

    def geometry(layer):
        return db.Region(top.begin_shapes_rec(layout.layer(layer, 20))).merged()

    def coordinate(um):
        return round(um / layout.dbu)

    def box_id(box):
        return box.left, box.bottom, box.right, box.top

    channels = geometry(65) & geometry(66)
    wells = list(geometry(64).each())
    domains = defaultdict(set)
    centers = defaultdict(list)
    boxes = []
    for device in expected["devices"]:
        x, y = (v * .005 for v in device["center_grid"])
        w, length = device["w_um"], device["l_um"]
        dx, dy = (length, w) if device["orientation"] == "R0" else (w, length)
        boxes.append(tuple(map(coordinate, (x-dx/2, y-dy/2, x+dx/2, y+dy/2))))
        name = device["instance"]
        if not name.startswith("DU_"):
            centers[name].append((x, y))
        matches = [i for i, well in enumerate(wells) if well.inside(db.Point(coordinate(x), coordinate(y)))]
        bulk = device["dgsb"][3]
        if bulk == "GND" and matches or bulk != "GND" and len(matches) != 1:
            raise ValueError(f"{name} well/domain mismatch at {x},{y}")
        for i in matches:
            domains[i].add(bulk)
    actual = Counter(box_id(p.bbox()) for p in channels.merged().each())
    bias = {i: sorted(nets) for i, nets in domains.items()}
    centroids = {key: [sum(v)/len(v) for v in zip(*points)] for key, points in centers.items()}
    if actual != Counter(boxes) or raw != len(boxes) + 2 or len(wells) != 2 or sorted(bias.values()) != [["VCM"], ["VDD"]]:
        raise ValueError("Independent device-property/geometry verification failed")
    if any(abs(a-b)>1e-8 for a,b in zip(centroids["PDIFF_P"],centroids["PDIFF_N"])):
        raise ValueError("PDIFF centroids differ")
    return dict(unreduced_terminal_property_matches=raw, gds_channel_count=sum(actual.values()),
                exact_expected_channel_boxes=len(boxes), nwell_components=len(wells),
                nwell_device_bulk_intent=bias, centroids_um=centroids)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("route", type=Path)
    parser.add_argument("placement", type=Path)
    parser.add_argument("parent_route", type=Path)
    args = parser.parse_args()
    route, placement, parent = (p.resolve() for p in (args.route, args.placement, args.parent_route))
    verify_magic_drc(route)
    markers = ET.parse(route / "klayout-drc.lyrdb").findall(".//item")
    if markers or "Final result: Circuits match uniquely." not in (route / "lvs.log").read_text():
        raise ValueError(f"KLayout reported {len(markers)} DRC markers or Netgen match failed")
    write(route/"raw_device_audit.json", device_audit(route, placement))
    policy = audit_policy(route, placement)
    write(route/"physical_policy_audit.json", policy)
    if policy["findings"]:
        raise ValueError(policy["findings"])
    observed(route, placement, load(ROOT/"layout/constraints/analog_physical_policy.json"),
             preview_status="verified physical candidate")
    extract(route, verified=True)
    tcl = [parent/"fixed/input_pair.tcl", parent/"layout.tcl", route/"layout.tcl"]
    inputs = audit_inputs(route, tcl)
    write(route/"input_audit.json", inputs)
    preview(route, route/"input-routing-annotated.png")
    coverage = load(route/"pex-diagnostic/coverage.json")["distributed_rc"]["sensitive_elements"]
    if any(not any(row[0].lower().startswith("r") for row in coverage[net]) for net in ("net1", "Vout")):
        for step in (.02, .01):
            mesh, diagnostic = route_model(route, placement, step)
            suffix = round(step*1000)
            write(route/f"diagnostic_metal_rc_{suffix}nm.json", mesh)
            (route/f"diagnostic_metal_r_{suffix}nm.spice").write_text(diagnostic)
    write(route/"qualification.json", {
        "magic_drc": 0, "klayout_drc": 0, "netgen": "Circuits match uniquely.",
        "status": "physical verification and extraction complete"
    })


if __name__ == "__main__":
    main()
