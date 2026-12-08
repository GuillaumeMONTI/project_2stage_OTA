"""Diagnostic metal-only resistance model from observed GDS polygons."""
import argparse
import json
import os
from pathlib import Path
import re

import klayout.db as db
import numpy as np
from scipy.sparse import coo_matrix
from scipy.sparse.linalg import splu

from diagnose_approved_ota import CELL, load
from schematic_input import ROOT
from trace_gds import PhysicalNets


def nominal_coefficients():
    path = Path(os.environ["PDKPATH"]) / "libs.tech/magic/sky130A.tech"
    text = path.read_text()
    patterns = {f"M{layer}": rf"^ resist \(allm{layer}\)/metal{layer}\s+(\d+)"
                for layer in (1, 2, 3)}
    patterns.update(VIA1=r"^ contact m2c\s+(\d+)", VIA2=r"^ contact m3c\s+(\d+)")
    return {key: int(re.search(pattern, text, re.M)[1])/1000 for key, pattern in patterns.items()}


def model(shapes, cuts, terminals, step, coefficients):
    grid = {}
    for layer, polygons in shapes.items():
        for poly in polygons:
            b = poly.bbox()
            for x in range(b.left//step, b.right//step+1):
                for y in range(b.bottom//step, b.top//step+1):
                    if poly.inside(db.Point(step*x+step//2, step*y+step//2)):
                        grid.setdefault((layer, x, y), len(grid))
    electrodes = {}
    for index, (layer, box) in enumerate(terminals):
        hits = {i for (z, x, y), i in grid.items()
                if z == layer and box.contains(db.Point(step*x+step//2, step*y+step//2))}
        if not hits or electrodes.keys() & hits:
            raise ValueError(f"Empty or overlapping electrode {index}")
        electrodes.update(dict.fromkeys(hits, index))
    internal = {i: j+len(terminals) for j, i in enumerate(sorted(set(grid.values())-electrodes.keys()))}
    nodes = internal | electrodes
    row, col, data = [], [], []
    def connect(a, b, g):
        a, b = nodes[a], nodes[b]
        if a != b:
            row.extend((a, b, a, b))
            col.extend((a, b, b, a))
            data.extend((g, g, -g, -g))
    for (layer, x, y), i in grid.items():
        for nx, ny in ((x+1, y), (x, y+1)):
            j = grid.get((layer, nx, ny))
            if j is not None:
                connect(i, j, 1/coefficients[layer])
    for name, lower, upper, poly in cuts:
        b = poly.bbox()
        links = [(grid[lower, x, y], grid[upper, x, y])
                 for x in range(b.left//step, b.right//step+1)
                 for y in range(b.bottom//step, b.top//step+1)
                 if (lower, x, y) in grid and (upper, x, y) in grid
                 and poly.inside(db.Point(x*step+step//2, y*step+step//2))]
        if not links:
            raise ValueError(f"No mesh cells for {name} at {b}")
        for a, b in links:
            connect(a, b, 1/(len(links)*coefficients[name]))
    size = len(terminals)+len(internal)
    matrix = coo_matrix((data, (row, col)), shape=(size, size)).tocsc()
    n = len(terminals)
    edge = matrix[:n, n:]
    reduced = matrix[:n, :n].toarray() - edge @ splu(matrix[n:, n:]).solve(edge.T.toarray())
    reduced = (reduced + reduced.T)/2
    return reduced


def qualify(step, coefficients):
    # Ten-micrometre strip. Full-width end electrodes one cell deep.
    length, width = 10000, 400
    shape = db.Polygon(db.Box(0, 0, length, width))
    left = db.Box(0, 0, step-1, width)
    right = db.Box(length-step, 0, length, width)
    one = model({"M2": [shape]}, [], [("M2", left), ("M2", right)], step, coefficients)
    expected = coefficients["M2"]*(length-step)/width
    # A full-width cut at the end of one strip joins a second strip.
    # Common equipotential end pads are approximated by a wide cut
    # occupying exactly one row of mesh cells.
    another = model({"M2": [shape], "M3": [shape]}, [("VIA2", "M2", "M3", db.Polygon(right))],
                    [("M2", left), ("M3", left)], step, coefficients)
    stacked = expected + coefficients["M3"]*(length-step)/width + coefficients["VIA2"]
    report = {"strip_expected_ohm": expected, "strip_mesh_ohm": -1/one[0, 1],
              "stack_expected_ohm": stacked, "stack_mesh_ohm": -1/another[0, 1]}
    if max(abs(report["strip_mesh_ohm"]/expected-1), abs(report["stack_mesh_ohm"]/stacked-1)) > .002:
        raise ValueError(f"Qualification failed: {report}")
    return report


def route_model(route, placement, step_um):
    coeff = nominal_coefficients()
    process = load(ROOT / "layout/technology/sky130A_inspection.json")
    process["cuts"] = {name: v for name, v in process["cuts"].items() if name in {"VIA1", "VIA2"}}
    gds = PhysicalNets(route / f"{CELL}.gds", CELL, process)
    geometry = load(placement / "approved_floorplan.json")["physical_geometry"]
    if gds.dbu != .001:
        raise ValueError("This diagnostic is qualified with 1 nm GDS units")
    step = round(step_um/gds.dbu)
    access = load(route / "access.json")
    report = {"step_um": step_um, "nominal_ohm_per_square_or_cut": coeff,
              "qualification": qualify(step, coeff)}
    deck = ["* Diagnostic metal-only mesh estimates. Not an extracted SPICE view."]
    for net in ("net1", "Vout"):
        pts = [(f"M{z}", x*5, y*5) for z, x, y in access[net]]
        layer, x, y = pts[0]
        seed, = gds.at(layer, db.Point(x, y))
        shape_map = {}
        cuts = []
        clip = None
        if net == "net1":
            cap, = geometry["capacitors"]
            edge = round(sum(cap["footprint"][::2]) / gds.dbu)
            # End at the compensation plate's right-side edge. Exclude
            # spreading inside the MIM plate and the internal device model.
            clip = db.Box(edge-100, -100000, 200000, 200000)
            pts = [pts[0], ("M3", edge-50, pts[1][2])]
            labels = ["RMILLER_M1", "CMILLER_PLATE_EDGE"]
        else:
            labels = ["NLOAD_2_0", "NLOAD_2_1", *[f"PTAIL_2_{i}" for i in range(6)],
                      "RMILLER_M1", "Vout_pin"]
        for layer, i in gds.trace(seed):
            poly = gds.parts[layer][i]
            if layer in coeff and layer.startswith("M"):
                region = db.Region(poly)
                if layer == "M3" and clip is not None:
                    region &= db.Region(clip)
                shape_map.setdefault(layer, []).extend(region.each())
            elif layer in process["cuts"]:
                (lower,), (upper,) = process["cuts"][layer]
                cuts.append((layer, lower, upper, poly))
        terminals = [(z, db.Box(x-50, y-50, x+50, y+50)) for z, x, y in pts]
        reduced = model(shape_map, cuts, terminals, step, coeff)
        ground = 0 if net == "net1" else len(labels)-1
        included = [i for i in range(len(labels)) if i != ground]
        diagonal = np.diag(np.linalg.inv(reduced[np.ix_(included, included)]))
        report[net] = {"reference_electrode": labels[ground],
                       "terminal_positions_um": dict(zip(labels, ((z, x*.001, y*.001) for z, x, y in pts))),
                       "effective_resistance_ohm": dict(zip((labels[i] for i in included), map(float, diagonal)))}
        deck.append(f".subckt diagnostic_{net} " + " ".join(labels))
        for i, a in enumerate(labels):
            for j, b in enumerate(labels[:i]):
                if reduced[i, j] < -1e-10:
                    deck.append(f"R{i}_{j} {a} {b} {-1/reduced[i,j]:.9g}")
        deck.append(f".ends diagnostic_{net}")
    return report, "\n".join(deck)+"\n"


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("route", type=Path)
    parser.add_argument("placement", type=Path)
    parser.add_argument("--step-um", type=float, required=True)
    args = parser.parse_args()
    report, deck = route_model(args.route, args.placement, args.step_um)
    suffix = round(args.step_um*1000)
    (args.route / f"diagnostic_metal_rc_{suffix}nm.json").write_text(json.dumps(report, indent=2)+"\n")
    (args.route / f"diagnostic_metal_r_{suffix}nm.spice").write_text(deck)
