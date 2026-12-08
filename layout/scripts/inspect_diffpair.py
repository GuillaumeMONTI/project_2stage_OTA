"""Verify physical contacts and render a saved PMOS matching array."""

from collections import Counter
from decimal import Decimal
import json
from pathlib import Path
import xml.etree.ElementTree as ET

import klayout.db as db
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import Patch, PathPatch, Rectangle

from audit_mirror import polygon_path
from compare_mirror import extracted_capacitance
from trace_gds import PhysicalNets


ROOT = Path(__file__).resolve().parents[2]


def verify_trace(trace, devices, sites, access, scale):
    nets = {name: trace.trace(node) for name, (node, _) in trace.ports.items()}
    if set(nets) != {"GND", "VCM", *(net for d in devices.values() for net in d.nets[:2])}:
        raise RuntimeError("Unexpected GDS port list")
    if sum(map(len, nets.values())) != len(set().union(*nets.values())):
        raise RuntimeError("Shorted labeled nets in exported GDS")
    well = trace.regions["N-well"]
    if len(trace.parts["N-well"]) != 1 or not (trace.channels - well).is_empty():
        raise RuntimeError("Expected one continuous N-well containing all channels")
    if len(trace.parts["P+ tap"]) != 2 or any(p.holes() != 1 for p in trace.parts["P+ tap"]):
        raise RuntimeError("Expected two closed tap rings")
    for i, shape in enumerate(trace.parts["P+ tap"]):
        tap = db.Region(shape)
        inside = (tap - well).is_empty()
        implant = trace.regions["N+ implant" if inside else "P+ implant"]
        if (not inside and not (tap & well).is_empty()
                or not (tap - implant).is_empty()
                or ("P+ tap", i) not in nets["VCM" if inside else "GND"]
                or not (trace.channels - db.Region(db.Polygon(list(shape.each_point_hole(0))))).is_empty()):
            raise RuntimeError("Tap rings are misbiased, interrupted, or fail to enclose the array")
    for group, _, _, (x, y) in sites:
        device = devices[group]
        for key, net in (("GT", device.nets[1]), ("GB", device.nets[1]),
                         ("D", device.nets[0]), ("S", "VCM")):
            dx, dy = access[key]
            point = db.Point(round((x+dx)*scale/trace.dbu), round((y+dy)*scale/trace.dbu))
            found = trace.at("M1", point)
            if len(found) != 1 or found[0] not in nets[net]:
                raise RuntimeError(f"Incorrect physical {key} contact at {(x,y)}")
    counts = {name: Counter("Tap" if layer == "P+ tap" else layer for layer, _ in nodes)
              for name, nodes in nets.items()}
    if any(counts[a][cut] != counts[b][cut]
           for a, b in zip(devices["A"].nets[:2], devices["B"].nets[:2], strict=True)
           for cut in ("LICON", "MCON", "VIA1", "VIA2", "VIA3")):
        raise RuntimeError("Physical contact counts differ within a matched net pair")
    return nets, counts


def render(trace, nets, sites, devices, scale, tech, pdk, run):
    palette = {}
    for prop in ET.parse(pdk / tech["gds_layer_properties"]).iter("properties"):
        source = prop.findtext("source", "").split("@")[0]
        if color := prop.findtext("fill-color"):
            palette.setdefault(source, color)
    colors = {name: palette.get(f"{num}/{purpose}", "#aaaaaa")
              for name, (num, purpose) in trace.process["layers"].items()}
    for focus in (None, *nets):
        fig, ax = plt.subplots(figsize=(11, 12), layout="constrained")
        legend = []
        for layer, polygons in trace.parts.items():
            if not polygons or layer in {"N+ implant", "P+ implant"}:
                continue
            color = colors[layer]
            legend.append(Patch(color=color, label="Tap" if layer == "P+ tap" else layer))
            for i, polygon in enumerate(polygons):
                active = focus is None or (layer, i) in nets[focus]
                alpha = 0.62 if active else 0.09
                if layer == "N-well":
                    alpha = 0.17 if focus in (None, "VCM") else 0.04
                edge = "white" if focus and active else color
                ax.add_patch(PathPatch(polygon_path(polygon, trace.dbu), facecolor=color,
                                       edgecolor=edge, alpha=alpha, linewidth=0.65))
        for group, row, col, (x, y) in sites:
            dev = devices[group]
            w, h = float(dev.length), float(dev.width)
            x, y = x*scale, y*scale
            ax.add_patch(Rectangle((x-w/2, y-h/2), w, h, fill=False, linestyle="--",
                                   edgecolor="#e8e8e8", linewidth=0.5, alpha=0.8))
            ax.text(x, y, f"{group}{row+1}.{col+1}", ha="center", va="center", color="white",
                    fontsize=8, weight="bold", bbox={"facecolor": "#141922", "edgecolor": "none", "pad": 1})
        for name, (_, point) in trace.ports.items():
            if focus in (None, name):
                ax.annotate(name, (point.x*trace.dbu, point.y*trace.dbu),
                            xytext=(3 if point.x >= 0 else -3, 5), textcoords="offset points",
                            color="white", ha="left" if point.x >= 0 else "right", fontsize=9, weight="bold")
        for net, caption, f in (("VCM", "N+ well taps", 0.63), ("GND", "P+ ring", 0.36)):
            if focus in (None, net):
                tap = next(trace.parts[layer][i] for layer, i in nets[net] if layer == "P+ tap")
                box = tap.bbox()
                y = box.bottom + f * box.height()
                ax.annotate(caption, (box.right*trace.dbu, y*trace.dbu), xytext=(22, 10),
                            textcoords="offset points", color="white", fontsize=8,
                            arrowprops={"arrowstyle": "->", "color": "white", "lw": 0.7})
        ax.set_facecolor("#141922")
        ax.autoscale_view()
        ax.margins(0.17, 0.08)
        ax.set_aspect("equal")
        subtitle = "D left, S right · A = PDIFF_N · B = PDIFF_P"
        ax.set(xlabel="X (µm)", ylabel="Y (µm)",
               title=f"{focus or 'PMOS common-centroid array'}\n{subtitle}")
        ax.legend(handles=legend, loc="upper center", bbox_to_anchor=(0.5, -0.07), ncol=6)
        fig.savefig(run / f"{focus or 'overview'}.png", dpi=150)
        plt.close(fig)


def document(run, cell, tech, pdk, pattern, sites, pitch, access, metrics, devices):
    process = json.loads((ROOT / "layout/technology/sky130A_inspection.json").read_text())
    process["layers"].update({"N-well": [64, 20], "N+ implant": [93, 44], "P+ implant": [94, 20]})
    trace = PhysicalNets(run / f"{cell}.gds", cell, process)
    scale = Decimal(str(tech["grid_um"]))
    nets, counts = verify_trace(trace, devices, sites, access, float(scale))
    for name in nets:
        for via in ("VIA1", "VIA2", "VIA3"):
            if counts[name][via] != metrics[name][via]:
                raise RuntimeError(f"GDS cut count for {name} {via} differs from routing plan")
    render(trace, nets, sites, devices, float(scale), tech, pdk, run)
    bbox = trace.layout.cell(cell).bbox()
    width, height = bbox.width()*trace.dbu, bbox.height()*trace.dbu
    lines = ["# PMOS array measurements", "", f"GDS bounding box {width:.3f} × {height:.3f} µm.",
             f"Bounding-box area {width*height:.3f} µm².",
             f"Column / row pitch {pitch[0]*scale} / {pitch[1]*scale} µm.",
             "All units are R0. N+ guard ring and shared N-well are at VCM. The external P+ ring is at GND.",
             "", "```text", *(" ".join(row) for row in pattern), "```", ""]
    for g, d in devices.items():
        selected = [(x, y) for group, _, _, (x, y) in sites if group == g]
        n = len(selected)
        sx, sy = [sum(x) * scale for x in zip(*selected, strict=True)]
        lines.append(f"- {d.name} centroid = ({sx} / {n}, {sy} / {n}) µm = ({sx/n}, {sy/n}) µm.")
    lines.extend(["", "Each group maps onto itself under 180° rotation about (0, 0).",
                  "", "| Net | M1 µm | M2 µm | M3 µm | M4 µm | LICON | MCON | VIA1 | VIA2 | VIA3 |",
                  "| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |"])
    for net in nets:
        values = [f"{metrics[net][f'metal{i}']*scale:.3f}" for i in range(1, 5)]
        values.extend(str(counts[net][cut]) for cut in ("LICON", "MCON", "VIA1", "VIA2", "VIA3"))
        lines.append("| " + " | ".join([net, *values]) + " |")
    lines.extend(["", "Lengths are explicit wire centerlines. Physical cut counts include all labeled-net contacts.",
                  "", "## Magic parasitic capacitance", "",
                  "Extracted shunt and coupling exclude intrinsic MOS model capacitance.", ""])
    for d in devices.values():
        for net in d.nets[:2]:
            shunt, coupling = extracted_capacitance(run / f"{cell}.ext", net)
            pairs = ", ".join(f"{n} {cap:.4f} fF" for n, cap in sorted(coupling.items()))
            lines.append(f"- {net} shunt {shunt:.4f} fF. Coupling to {pairs}.")
    (run / "measurements.md").write_text("\n".join(lines) + "\n")
    (run / "placement.json").write_text(json.dumps(sites, indent=2) + "\n")
