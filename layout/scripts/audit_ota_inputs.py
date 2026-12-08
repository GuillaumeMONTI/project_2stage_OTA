"""Measure traced OTA input geometry and pin-to-gate RC coverage."""
import argparse
from collections import defaultdict
import json
from pathlib import Path
import re

import klayout.db as db
import numpy as np

from diagnose_approved_ota import CELL, load
from schematic_input import ROOT
from trace_gds import PhysicalNets

INPUTS = ("Vin_P", "Vin_N")


def resistance(rows, name):
    def on_net(node):
        return node.lower().split(".")[0] == name.lower()

    gates = [line.split()[2] for line in rows if re.match(r"^X\S+ ", line, re.I)
             and "pfet_01v8" in line and on_net(line.split()[2])]
    resistors = [(a, b, float(value)) for _, a, b, value, *_ in
                 (line.split() for line in rows if re.match(r"^R\S+ ", line, re.I))
                 if on_net(a) and on_net(b)]
    reached = {name}
    while True:
        neighbors = {b for a, b, _ in resistors if a in reached}
        neighbors |= {a for a, b, _ in resistors if b in reached}
        if neighbors <= reached:
            break
        reached |= neighbors
    idx = {node: i for i, node in enumerate(sorted(reached - {name}))}
    matrix = np.zeros((len(idx), len(idx)))
    for a, b, value in resistors:
        if a not in reached or b not in reached:
            continue
        for point, other in ((a, b), (b, a)):
            if point in idx:
                matrix[idx[point], idx[point]] += 1/value
                if other in idx:
                    matrix[idx[point], idx[other]] -= 1/value
    diagonal = np.diag(np.linalg.inv(matrix)) if idx else []
    values = [round(float(diagonal[idx[g]]), 6) if g in idx else None for g in gates]
    caps = []
    for line in rows:
        if re.match(r"^C\S+ ", line, re.I):
            _, a, b, raw = line.split()
            if on_net(a) or on_net(b):
                value = float(raw[:-1])*{"f": 1, "p": 1000}[raw[-1]] if raw[-1].isalpha() else float(raw)*1e15
                caps.append((value, a, b))
    return {"gate_nodes_and_pin_resistance_ohm": list(zip(gates, values)),
            "incident_cap_fF": sum(value for value, _, _ in caps),
            "to_ground_fF": sum(value for value, a, b in caps if "GND" in (a, b)),
            "input_mutual_fF": sum(value for value, a, b in caps if
                                  all(node.lower().split(".")[0] in {"vin_n", "vin_p"} for node in (a, b)))}


def observed_centerlines(physical, components, tcl_files):
    intervals = defaultdict(list)
    for path in tcl_files:
        for line in path.read_text().splitlines():
            if not line.startswith(("route_segment metal1 ", "route_segment metal2 ")):
                continue
            _, metal, _, x1, y1, x2, y2 = line.split()
            x1, y1, x2, y2 = (int(value) for value in (x1, y1, x2, y2))
            if (x1, y1) == (x2, y2):
                continue
            layer = "M" + metal[-1]
            scale = .005 / physical.dbu
            middle = db.Point(round((x1+x2)*scale/2), round((y1+y2)*scale/2))
            hits = set(physical.at(layer, middle)) & components
            span = db.Box(round(min(x1,x2)*scale)-1, round(min(y1,y2)*scale)-1,
                          round(max(x1,x2)*scale)+1, round(max(y1,y2)*scale)+1)
            if not any((db.Region(span) - db.Region(physical.parts[layer][i])).is_empty()
                       for _, i in hits):
                continue
            if y1 == y2:
                intervals[layer, "x", y1].append(sorted((x1, x2)))
            else:
                intervals[layer, "y", x1].append(sorted((y1, y2)))
    lengths = {"M1": 0.0, "M2": 0.0}
    for (layer, _, _), spans in intervals.items():
        end = -float("inf")
        for low, high in sorted(spans):
            lengths[layer] += max(0, high - max(low, end)) * .005
            end = max(end, high)
    return {layer: round(length, 6) for layer, length in lengths.items()}



def audit(route, tcl_files):
    process = load(ROOT / "layout/technology/sky130A_inspection.json")
    physical = PhysicalNets(route / f"{CELL}.gds", CELL, process)
    result = {}
    for net in INPUTS:
        seed, _ = physical.ports[net]
        components = physical.trace(seed)
        result[net] = {"confirmed_route_centerline_um": observed_centerlines(physical, components, tcl_files),
            "exported_layer_area_um2": {
            layer: sum(physical.parts[layer][i].area() * physical.dbu**2
                       for key, i in components if key == layer)
            for layer in ("M1", "M2")},
            "physical_cuts": {cut: sum(key == cut for key, _ in components)
                              for cut in process["cuts"]}}
        pex = route / "pex-diagnostic/distributed_rc.spice"
        if pex.exists():
            result[net]["extraction"] = resistance(pex.read_text().splitlines(), net)
    return result


def preview(route, output):
    import matplotlib.pyplot as plt
    from matplotlib.patches import PathPatch
    from audit_mirror import polygon_path

    process = load(ROOT / "layout/technology/sky130A_inspection.json")
    process["cuts"] = {"VIA1": [["M1"], ["M2"]]}
    physical = PhysicalNets(route / f"{CELL}.gds", CELL, process)
    accesses = load(route / "access.json")
    fig, axis = plt.subplots(figsize=(10, 10))
    axis.set_facecolor("#202733")
    for polygon in physical.channels.each():
        axis.add_patch(PathPatch(polygon_path(polygon, physical.dbu),
                                 facecolor="#596879", edgecolor="none", alpha=.44))
    for name, color in zip(INPUTS, ("#55d8ef", "#f7b664"), strict=True):
        seed, port = physical.ports[name]
        for layer, index in physical.trace(seed):
            alpha = {"M1": .94, "M2": .52, "VIA1": .95}.get(layer)
            if alpha is not None:
                axis.add_patch(PathPatch(polygon_path(physical.parts[layer][index], physical.dbu),
                                         facecolor=color, edgecolor=color, linewidth=.3, alpha=alpha))
        x = [x*.005 for z, x, _ in accesses[name] if z == 1 and x > 1000]
        y = [y*.005 for z, x, y in accesses[name] if z == 1 and x > 1000]
        axis.scatter(x, y, color=color, facecolors="none", s=38, label=f"{name} gate accesses")
        axis.scatter(port.x*physical.dbu, port.y*physical.dbu, marker="s", s=21, color=color)
    axis.set(xlim=(-1, 32), ylim=(43, 76), aspect="equal", xlabel="X (µm)", ylabel="Y (µm)",
             title="PDIFF input routing · M1 solid, M2 translucent · squares mark pins")
    axis.legend(loc="lower left")
    fig.savefig(output, dpi=160, bbox_inches="tight")
    plt.close(fig)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("route", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--route-tcl", action="append", type=Path)
    parser.add_argument("--preview", type=Path)
    args = parser.parse_args()
    args.output.write_text(json.dumps(audit(args.route, args.route_tcl or [args.route / "layout.tcl"]), indent=2) + "\n")
    if args.preview:
        preview(args.route, args.preview)
