#!/usr/bin/env python3
"""Recheck a saved mirror and annotate its physical net components."""

import argparse
from collections import Counter
from decimal import Decimal
import hashlib
import json
import os
from pathlib import Path
import shutil
import xml.etree.ElementTree as ET

import klayout.db as db
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import Patch, Rectangle, PathPatch
from matplotlib.path import Path as PlotPath

from eda_tools import execute_magic, verify_gds_drc
from generate_mirror import verify_layout
from schematic_input import Mos, parameters, statements
from trace_gds import PhysicalNets


ROOT = Path(__file__).resolve().parents[2]


def recheck(directory, output, cell, tech, pdk, centers):
    scratch = output / "recheck"
    scratch.mkdir(exist_ok=True)
    hashes = {}
    for name in (f"{cell}.mag", f"{cell}.gds", "reference.spice"):
        source = directory / name
        hashes[name] = hashlib.sha256(source.read_bytes()).hexdigest()
        shutil.copyfile(source, scratch / name)
    execute_magic(scratch, "layout", [
        f"load {cell}", "drc style drc(full)", "select top cell", "drc check",
        "drc catchup", "drc count total", "puts [drc listall why]", "select clear",
        "extract all", "ext2spice lvs", "ext2spice merge none", "ext2spice -o extracted.spice",
    ], pdk)
    lines = statements(scratch / "reference.spice")
    ports = tuple(next(line.split()[2:] for line in lines if line.lower().startswith(".subckt ")))
    devices = []
    for line in lines:
        if line.startswith("X"):
            name, d, g, s, b, model, *fields = line.split()
            props = parameters(fields)
            devices.append(Mos(name[1:], (d, g, s, b), model, Decimal(props["w"]),
                               Decimal(props["l"]), int(props["nf"]), int(props["mult"])))
    report = verify_layout(scratch, cell, devices, ports, centers, tech, pdk)
    verify_gds_drc(scratch, cell, tech, pdk)
    if any(hashlib.sha256((directory / name).read_bytes()).hexdigest() != value
           for name, value in hashes.items()):
        raise RuntimeError("Saved run changed during audit")
    return report, hashes


def inspect(trace, orientation):
    nets = {name: trace.trace(node) for name, (node, _) in trace.ports.items()}
    if set(nets) != {"GND", "out_s1", "vdiode_n"} or any(
        nets[a] & nets[b] for a, b in (("GND", "out_s1"), ("GND", "vdiode_n"), ("out_s1", "vdiode_n"))
    ):
        raise ValueError("Unexpected ports or physically shorted labeled components")
    channels = sorted(trace.channels.each(), key=lambda p: p.bbox().center().y)
    ground, _ = trace.ports["GND"]
    taps = trace.parts["P+ tap"]
    if len(channels) != 2 or len(taps) != 1 or taps[0].holes() != 1:
        raise ValueError("Expected two channels and one continuous tap polygon with a hole")
    enclosure = db.Region(db.Polygon(list(taps[0].each_point_hole(0))))
    if ("P+ tap", 0) not in nets["GND"] or not (trace.channels - enclosure).is_empty():
        raise ValueError("The continuous grounded guard ring must enclose both channels")
    tap_li = {target for cut in trace.links["P+ tap", 0] for target in trace.links[cut]
              if target[0] == "LI"}
    ties = [trace.parts["MCON"][i].bbox().center()
            for layer, i in nets["GND"] if layer == "MCON"
            and trace.links[layer, i] & tap_li and ground in trace.links[layer, i]]
    annotations = []
    sign = 1 if orientation == "R0" else -1
    for index, channel in enumerate(channels):
        bounds = channel.bbox()
        y = bounds.center().y
        contacts = {}
        for role, edge, step, net in (
            ("D", bounds.left if sign == 1 else bounds.right, -sign,
             "vdiode_n" if index == 0 else "out_s1"),
            ("S", bounds.right if sign == 1 else bounds.left, sign, "GND"),
        ):
            nodes = trace.at("Active", db.Point(edge + step, y))
            if len(nodes) != 1 or nodes[0] not in nets[net]:
                raise ValueError(f"{role} diffusion does not reach {net}")
            point = trace.parts[nodes[0][0]][nodes[0][1]].bbox().center()
            if role == "S" and ground not in trace.at("M1", point):
                raise ValueError("Source access does not overlap the same continuous M1 as the GND port")
            contacts[role] = point
        gate = trace.at("Poly", bounds.center())
        if len(gate) != 1 or gate[0] not in nets["vdiode_n"]:
            raise ValueError("Gate is missing from vdiode_n")
        for side, choose in (("G north", max), ("G south", min)):
            cuts = [trace.parts[layer][i].bbox().center() for layer, i in trace.links[gate[0]]
                    if layer == "LICON"]
            contacts[side] = choose(cuts, key=lambda p: p.y)
        bank = [p for p in ties if (p.y < 0) == (index == 0)]
        if not bank:
            raise ValueError("Missing GND MCON tie bank on the ring")
        contacts["B tie"] = db.Point(bank[0].x, sum(p.y for p in bank) // len(bank))
        annotations.append((bounds, contacts, len(bank)))
    return nets, annotations, taps[0].bbox()


def polygon_path(polygon, scale):
    contours = [polygon.each_point_hull()]
    contours.extend(polygon.each_point_hole(i) for i in range(polygon.holes()))
    paths = []
    for contour in contours:
        points = [(p.x * scale, p.y * scale) for p in contour]
        paths.append(PlotPath([*points, points[0]], closed=True))
    return PlotPath.make_compound_path(*paths)


def render(trace, nets, annotations, ring, names, orientation, colors, output, focus=None):
    fig, ax = plt.subplots(figsize=(12, 8), layout="constrained")
    scale = trace.dbu
    highlighted = nets.get(focus, set())
    legend = []
    for layer, polygons in trace.parts.items():
        if not polygons:
            continue
        color = colors.get(layer, "#aaaaaa")
        legend.append(Patch(color=color, label=layer))
        for i, polygon in enumerate(polygons):
            active = focus is None or (layer, i) in highlighted
            ax.add_patch(PathPatch(polygon_path(polygon, scale), facecolor=color,
                                   edgecolor=color, alpha=0.78 if active else 0.13, linewidth=0.7))
            if focus and active:
                ax.add_patch(PathPatch(polygon_path(polygon, scale), facecolor="none",
                                       edgecolor="white", alpha=0.8, linewidth=0.45))
    for channel, name in zip(annotations, names, strict=True):
        bounds, contacts, _ = channel
        x, y = bounds.left * scale, bounds.bottom * scale
        w, h = bounds.width() * scale, bounds.height() * scale
        ax.add_patch(Rectangle((x, y), w, h, fill=False, linestyle="--", edgecolor="white", linewidth=1.1))
        direction = "D left, S right" if orientation == "R0" else "S left, D right"
        ax.text(x + w * .5, y + h * .5, f"{name} · {orientation}\n{direction}",
                ha="center", va="center", color="white", fontsize=11, weight="bold")
        for role, p in contacts.items():
            net = {"S": "GND", "B tie": "GND", "D": "vdiode_n" if name == names[0] else "out_s1"}.get(
                role, "vdiode_n")
            if focus is not None and focus != net:
                continue
            offsets = {"D": (27, -16), "S": (-39, -16), "B tie": (26, -16),
                       "G north": (23, 12 if name == names[1] else -19),
                       "G south": (23, -13 if name == names[0] else 16)}
            dx, dy = offsets[role]
            if orientation == "R180" and role in {"D", "S", "B tie"}:
                dx = -dx
            ax.annotate(role, (p.x * scale, p.y * scale), xytext=(dx, dy),
                        textcoords="offset points", color="white", fontsize=9, weight="bold",
                        arrowprops={"arrowstyle": "->", "color": "white", "lw": 0.8})
    for net, (_, point) in trace.ports.items():
        if focus is None or net == focus:
            ax.annotate(net, (point.x * scale, point.y * scale), xytext=(0, 11),
                        textcoords="offset points", ha="center", weight="bold", color="white")
    if focus in (None, "GND"):
        ax.annotate("Shared grounded P+ tap ring", ((ring.left + ring.right) * scale / 2, ring.top * scale),
                    xytext=(0, 20), textcoords="offset points", ha="center", color="white",
                    arrowprops={"arrowstyle": "->", "color": "white"})
    ax.set_facecolor("#141922")
    ax.autoscale_view()
    ax.margins(0.13)
    ax.set_aspect("equal")
    ax.set(xlabel="X (µm)", ylabel="Y (µm)",
           title=f"{focus} · traced GDS conductors and cuts" if focus else "NMOS mirror · channel boundaries and contacts")
    ax.legend(handles=legend, loc="upper center", bbox_to_anchor=(0.5, -0.10), ncol=8)
    fig.savefig(output, dpi=160)
    plt.close(fig)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("run", nargs="?", type=Path, default=ROOT / "work/layout/nmos_mirror/latest")
    args = parser.parse_args()
    directory = args.run.resolve(strict=True)
    config = json.loads((directory / "constraints.json").read_text())
    tech = json.loads((directory / "technology.json").read_text())
    process = json.loads((ROOT / "layout/technology/sky130A_inspection.json").read_text())
    cell = config["cell"]
    pdk = Path(os.environ["PDKPATH"])
    output = directory / "audit"
    output.mkdir(exist_ok=True)
    plan = (directory / "layout.tcl").read_text().splitlines()
    centers = [tuple(map(int, line.split()[2:4])) for line in plan if line.startswith("place_device ")]
    properties, hashes = recheck(directory, output, cell, tech, pdk, centers)
    trace = PhysicalNets(directory / f"{cell}.gds", cell, process)
    orientation = config["placement"]["orientation"]
    nets, annotations, ring = inspect(trace, orientation)
    palette = {}
    for prop in ET.parse(pdk / tech["gds_layer_properties"]).iter("properties"):
        source = prop.findtext("source", "").split("@")[0]
        color = prop.findtext("fill-color")
        if color:
            palette.setdefault(source, color)
    colors = {name: palette.get(f"{layer}/{purpose}", "#aaaaaa")
              for name, (layer, purpose) in process["layers"].items()}
    for focus in (None, *nets):
        render(trace, nets, annotations, ring, config["instances_bottom_to_top"], orientation, colors,
               output / f"{focus or 'overview'}.png", focus)
    report = [
        f"Saved run: {directory}", "Magic drc(full): 0 errors",
        "Netgen LVS: unique match with no property errors", "KLayout GDS DRC: 0 markers",
        *properties, "", "Both source contacts land on the same continuous M1 GND conductor.",
        "One continuous grounded P+ tap polygon with one opening encloses both channels.",
        f"Lower/upper ring tie banks have {annotations[0][2]}/{annotations[1][2]} MCON cuts.",
        "The three labeled nets are distinct in the traced GDS connectivity.", "",
        *(f"{name}: {dict(sorted(Counter(layer for layer, _ in nodes).items()))}"
          for name, nodes in nets.items()), "", "Unchanged saved artifact SHA-256:",
        *(f"{value}  {name}" for name, value in hashes.items()),
    ]
    (output / "audit.txt").write_text("\n".join(report) + "\n")
    print(output)


if __name__ == "__main__":
    main()
