#!/usr/bin/env python3
"""Compare two mirror runs using GDS, the Magic route plan and raw extraction."""

import argparse
from collections import defaultdict
from decimal import Decimal
import json
from pathlib import Path
import shlex

import klayout.db as db


def connected(a, b):
    return all(max(a[i], b[i]) <= min(a[i + 2], b[i + 2]) for i in (0, 1))


def routed_lengths(path, scale):
    segments = defaultdict(list)
    terminals = {}
    for line in path.read_text().splitlines():
        fields = line.split()
        if fields and fields[0] == "route_segment":
            x1, y1, x2, y2 = map(int, fields[3:])
            segments[fields[1]].append((min(x1, x2), min(y1, y2), max(x1, x2), max(y1, y2)))
        if fields and fields[0] == "terminal":
            x, y = map(int, fields[-2:])
            terminals[fields[2]] = (fields[1], (x, y, x, y))
    lengths = {}
    for net, (layer, point) in terminals.items():
        queue = [point]
        attached = set()
        while queue:
            current = queue.pop()
            for segment in segments[layer]:
                if segment not in attached and connected(current, segment):
                    attached.add(segment)
                    queue.append(segment)
        intervals = defaultdict(list)
        for x1, y1, x2, y2 in attached:
            if x1 == x2:
                intervals["V", x1].append((y1, y2))
            else:
                intervals["H", y1].append((x1, x2))
        total = 0
        for spans in intervals.values():
            end = min(start for start, _ in spans)
            for start, stop in sorted(spans):
                total += max(0, stop - max(start, end))
                end = max(end, stop)
        lengths[net] = {layer: scale * total}
    return lengths


def extracted_capacitance(path, output):
    """Magic .ext scale field converts node and pair values to aF."""
    couplings = {}
    shunt = None
    for line in path.read_text().splitlines():
        if not line.startswith(("scale ", "node ", "cap ")):
            continue
        fields = shlex.split(line)
        if fields[0] == "scale":
            to_ff = Decimal(fields[2]) / 1000
        if fields[0] == "node" and fields[1] == output:
            shunt = Decimal(fields[3]) * to_ff
        if fields[0] == "cap" and output in fields[1:3]:
            other = fields[1] if fields[2] == output else fields[2]
            couplings[other] = Decimal(fields[3]) * to_ff
    if shunt is None:
        raise ValueError(f"No extracted output node in {path}")
    return shunt, couplings


def count_source_cuts(cuts, path, scale, tech, source_half_width):
    source_contacts = []
    route_lines = [line.split() for line in path.read_text().splitlines()]
    rail_layer = next(f[1] for f in route_lines if f[:1] == ["terminal"] and f[2] == "GND")
    for f in route_lines:
        if f[:2] == ["route_segment", rail_layer]:
            x1, y1, x2, y2 = map(int, f[3:])
            # The source branch starts at its device and points to the rail.
            if y1 == y2 and y1 != 0:
                source_contacts.append((x1, y1))
    # Ground endpoints are the starts closest to the ground rail. Recover
    # its side even if the layout has a translated origin or is rotated.
    rail_x = int(next(f[-2] for f in route_lines if f[:1] == ["terminal"] and f[2] == "GND"))
    by_row = {}
    # The legacy design has an additional segment from each bulk access to
    # its external trunk. Its landing is farther from the channel center.
    centers = [tuple(map(int, f[2:4])) for f in route_lines if f[:2] == ["place_device", "nmos_unit"]]
    for x, y in centers:
        candidates = [p for p in source_contacts if p[1] == y and (p[0] - x) * (rail_x - x) > 0]
        by_row[y] = min(candidates, key=lambda p: abs(p[0] - x))
    window = {name: Decimal(str(tech[key])) / 2 for name, key in
              (("LICON", "device_contact_column_width_um"),
               ("MCON", "device_contact_column_width_um"), ("VIA1", "landing_width_um"))}
    return {str(Decimal(y) * scale): {
        layer: sum(abs(px - Decimal(x) * scale) <= window[layer]
                   and abs(py - Decimal(y) * scale) <= source_half_width for px, py in points)
        for layer, points in cuts.items()} for y, (x, _) in sorted(by_row.items())}


def measure(directory, tech):
    cell = "nmos_mirror"
    layout = db.Layout()
    layout.read(str(directory / f"{cell}.gds"))
    top = layout.cell(cell)
    dbu = Decimal(str(layout.dbu))
    scale = Decimal(str(tech["grid_um"]))
    cuts = {}
    for name, layer in tech["cut_layers"].items():
        index = layout.find_layer(*layer)
        cuts[name] = [] if index is None else [
            (dbu * shape.bbox().center().x, dbu * shape.bbox().center().y)
            for shape in top.shapes(index).each() if not shape.is_text()]
    box = top.bbox()
    width, height = box.width() * dbu, box.height() * dbu
    script = directory / "layout.tcl"
    lengths = routed_lengths(script, scale)
    extraction = directory / f"{cell}.ext"
    shunt, coupling = extracted_capacitance(extraction, "out_s1")
    channel = next(line.split() for line in extraction.read_text().splitlines() if line.startswith("device "))
    half_width = Decimal(channel[8].split("=")[1]) * scale / 2
    return {
        "width": width, "height": height, "area": width * height, "routes": lengths,
        "cut_counts": {name: len(points) for name, points in cuts.items()},
        "source_counts": count_source_cuts(cuts, script, scale, tech, half_width),
        "shunt": shunt, "coupling": coupling, "total_cap": shunt + sum(coupling.values()),
    }


def format_report(before, after):
    pairs = (before, after)
    rows = [("GDS bounding box (µm)", *(f"{m['width']:.3f} × {m['height']:.3f}" for m in pairs)),
            ("Bounding-box area (µm²)", *(f"{m['area']:.3f}" for m in pairs))]
    for net in before["routes"]:
        for layer in sorted(before["routes"][net].keys() | after["routes"][net].keys()):
            rows.append((f"{net} {layer} route (µm)",
                         *(f"{m['routes'][net].get(layer, 0):.3f}" for m in pairs)))
    rows.append(("Total routed centerline (µm)",
                 *(f"{sum(v for r in m['routes'].values() for v in r.values()):.3f}" for m in pairs)))
    for layer in before["cut_counts"]:
        rows.append((f"{layer} cuts", *(m["cut_counts"][layer] for m in pairs)))
        rows.append((f"{layer} cuts per source (lower / upper)",
                     *(" / ".join(str(c[layer]) for c in m["source_counts"].values()) for m in pairs)))
    rows.extend([
        ("out_s1 to substrate / GND (fF)", *(f"{m['shunt']:.6f}" for m in pairs)),
        ("out_s1 to vdiode_n coupling (fF)", *(f"{m['coupling']['vdiode_n']:.6f}" for m in pairs)),
        ("out_s1 shunt + coupling (fF)", *(f"{m['total_cap']:.6f}" for m in pairs)),
    ])
    header = ["# NMOS mirror comparison", "", "| Measured quantity | First layout | Improved layout |",
              "| --- | ---: | ---: |"]
    notes = ["", "Metal lengths are the union of explicitly routed centerlines, excluding PCell and tap",
             "landing shapes and via pads. Cut counts come from exported GDS cut layers.",
             "Capacitance uses Magic's raw extraction for both runs. It excludes intrinsic MOS model",
             "capacitance and assumes the other node is held at AC ground when summing coupling.", ""]
    return "\n".join([*header, *("| " + " | ".join(map(str, row)) + " |" for row in rows), *notes])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("baseline", type=Path)
    parser.add_argument("improved", type=Path)
    args = parser.parse_args()
    tech = json.loads((args.improved / "technology.json").read_text())
    report = format_report(measure(args.baseline, tech), measure(args.improved, tech))
    (args.improved / "comparison.md").write_text(report)
    print(report)


if __name__ == "__main__":
    main()
