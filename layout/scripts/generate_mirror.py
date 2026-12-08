#!/usr/bin/env python3
"""Generate and verify a two-device mirror from a fresh Xschem export."""

import argparse
from decimal import Decimal
import json
import os
from pathlib import Path
import re
import shlex
import tempfile
import xml.etree.ElementTree as ET

from eda_tools import execute_magic, verify_gds_drc, verify_magic_lvs
from schematic_input import ROOT, SCRIPTS, export_mos_devices, parameters, statements
from magic_geometry import aligned_pair, emit_primitives, grid
from mirror_routes import route_mirror
from verified_run import publish


def schematic_devices(directory, names, model):
    diode, output = export_mos_devices(directory, names, model)
    drain, gate, source, bulk = diode.nets
    if (drain != gate or source != bulk or len({gate, source, output.nets[0]}) != 3
            or output.nets[1:] != diode.nets[1:]):
        raise ValueError("Expected a diode-connected mirror with a shared source and bulk")
    for device in (diode, output):
        if (device.width, device.length, device.fingers, device.units) != (
            diode.width, diode.length, 1, 1
        ):
            raise ValueError("This template requires identical one-finger, one-unit MOS devices")
    return diode, output


def write_reference(directory, cell, devices):
    diode, output = devices
    ports = (diode.nets[1], output.nets[0], diode.nets[2])
    lines = [f".subckt {cell} {' '.join(ports)}"]
    for mos in devices:
        lines.append(f"X{mos.name} {' '.join(mos.nets)} {mos.model} "
                     f"W={mos.width} L={mos.length} nf={mos.fingers} mult={mos.units}")
    (directory / "reference.spice").write_text("\n".join([*lines, f".ends {cell}", ""]))
    return ports


def draw_command(mos, tech, guard):
    options = dict(tech["device_options"], w=mos.width, l=mos.length,
                   nf=mos.fingers, m=mos.units, doports=0, guard=int(guard))
    options = " ".join(f"{name} {value}" for name, value in options.items())
    return f"draw_device {mos.model} {{{options}}}"


def generate_primitive(directory, device, tech, pdk, individual_guard):
    execute_magic(directory, "primitive", [
        f"source {{{SCRIPTS / 'mirror_magic.tcl'}}}", "load nmos_unit",
        draw_command(device, tech, individual_guard), "save nmos_unit",
    ], pdk)
    contacts = []
    boxes = []
    layer = None
    for line in (directory / "nmos_unit.mag").read_text().splitlines():
        if line.startswith("magscale "):
            if line != "magscale 1 2":
                raise ValueError(f"Unexpected Magic scale: {line}")
        if line.startswith("<< "):
            layer = line.split()[1]
        if line.startswith("rect ") and layer not in {"checkpaint", "error_s", "error_p"}:
            rect = tuple(map(int, line.split()[1:]))
            boxes.append(rect)
            if layer == tech["device_access_contact"]:
                contacts.append(rect)
    centers = [((x1 + x2) // 2, (y1 + y2) // 2) for x1, y1, x2, y2 in contacts]
    # This generator produces a left drain, right source and right guard tap,
    # along with two centered accesses to the same gate.
    horizontal = sorted((x, y) for x, y in centers if y == 0)
    vertical = sorted((x, y) for x, y in centers if x == 0)
    if len(horizontal) != 2 + individual_guard or len(vertical) != 2:
        raise ValueError(f"Unexpected PCell contact geometry: {contacts}")
    bounds = (min(b[0] for b in boxes), min(b[1] for b in boxes),
              max(b[2] for b in boxes), max(b[3] for b in boxes))
    access = dict(zip(("D", "S", "B"), horizontal))
    access.update(zip(("G_bottom", "G_top"), vertical))
    gate_span = max(x2 - x1 for x1, _, x2, _ in contacts if x1 == -x2)
    return bounds, access, gate_span + 2 * grid(tech["mcon_enclosure_along_array_um"], tech)


def place_mirror(constraints, tech, bounds):
    if constraints["axis"] != "y":
        raise ValueError("The mirror route template requires a vertical stack")
    rules = tech["placement"]
    gap = grid(constraints["edge_gap_um"], tech)
    if gap < grid(rules["minimum_edge_gap_um"], tech):
        raise ValueError("The requested edge gap is below the adapter minimum")
    orient = constraints["orientation"]
    centers = aligned_pair(bounds, orient, constraints["alignment"], gap)
    sign = -1 if orient == "R180" else 1
    half_width = max(abs(bounds[0]), abs(bounds[2]))
    x = centers[0][0]
    if constraints["guard_ring"] == "individual":
        return centers, None, x - sign * half_width, []
    clearance = grid(rules["ring_clearance_um"], tech)
    tap = grid(2 * Decimal(str(rules["ring_half_tap_um"])), tech) // 2
    half_width += clearance + tap
    half_height = max(abs(bounds[1]), abs(bounds[3])) + centers[1][1] + clearance + tap
    ring_x = x + sign * half_width
    length = grid(tech["ring_tie_array_length_um"], tech)
    commands = [f"substrate_ring {x} 0 {2 * half_width} {2 * half_height}"]
    commands.extend(f"substrate_tie {ring_x} {cy} {tap} {length}" for _, cy in centers)
    return centers, ring_x, x - sign * (half_width + tap), commands


def verify_layout(directory, cell, devices, ports, centers, tech, pdk):
    verify_magic_lvs(directory, cell, pdk)
    # Netgen allows parallel reductions and drops nf/mult. Check the raw
    # physical devices as well as the SPICE deck used for LVS.
    extracted = [shlex.split(line) for line in statements(directory / f"{cell}.ext")
                 if line.startswith("device ")]
    spice = [line.split() for line in statements(directory / "extracted.spice")
             if line.lower().startswith("x")]
    if len(extracted) != len(devices) or len(spice) != len(devices):
        raise RuntimeError("Unexpected extracted MOS count")
    if f".subckt {cell} {' '.join(ports)}" not in statements(directory / "extracted.spice"):
        raise RuntimeError("Extracted port names or order differ from the reference")
    geom = sorted(extracted, key=lambda fields: int(fields[4]))
    scale = Decimal(str(tech["grid_um"]))
    by_drain = {}
    for fields in spice:
        # Magic may exchange D/S on this symmetric primitive. The intended
        # drain is the non-ground diffusion terminal.
        drain, gate, source, bulk, model = fields[1:6]
        if drain == ports[2]:
            drain, source = source, drain
        if drain in by_drain:
            raise RuntimeError("Duplicate extracted drain")
        by_drain[drain] = ((drain, gate, source, bulk), model, parameters(fields[6:]))

    report = []
    for device, raw, (cx, cy) in zip(devices, geom, centers, strict=True):
        nets, model, props = by_drain[device.nets[0]]
        raw_dims = parameters(raw[7:9])
        raw_bulk, raw_gate, raw_diff_a, raw_diff_b = (raw[i] for i in (9, 10, 13, 16))
        width, length = (Decimal(raw_dims[key]) * scale for key in ("w", "l"))
        # Magic's raw device anchor is the lower-left corner of the channel.
        center = (Decimal(raw[3]) * scale + length / 2,
                  Decimal(raw[4]) * scale + width / 2)
        if (raw[1:3] != ["msubckt", device.model] or model != device.model
                or nets != device.nets or (width, length) != (device.width, device.length)
                or (raw_gate, raw_bulk) != (nets[1], nets[3])
                or sorted((raw_diff_a, raw_diff_b)) != sorted((nets[0], nets[2]))
                or (Decimal(props["w"]), Decimal(props["l"])) != (width, length)
                or center != (cx * scale, cy * scale)
                or any(Decimal(props.get(key, "1")) != 1 for key in ("nf", "m", "mult"))):
            raise RuntimeError(f"Extracted property or terminal mismatch on {device.name}")
        report.append(f"{device.name} {model} W={width.normalize()} L={length.normalize()} µm "
                      f"nf=1 mult=1 (one raw channel) center=({center[0]}, {center[1]}) µm "
                      f"D/G/S/B={' '.join(nets)}")
    return report


def render_gds(directory, cell, ports, tech, pdk):
    import klayout.db as db
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from matplotlib.patches import Patch, PathPatch
    from matplotlib.path import Path as PlotPath

    layout = db.Layout()
    layout.read(str(directory / f"{cell}.gds"))
    top = layout.cell(cell)
    fig, ax = plt.subplots(figsize=(10, 7), layout="constrained")
    legend = []
    properties = ET.parse(pdk / tech["gds_layer_properties"])
    colors = {}
    for prop in properties.iter("properties"):
        source = prop.findtext("source", "").split("@")[0]
        color = prop.findtext("fill-color")
        if color:
            colors.setdefault(source, color)
    for layer, datatype, name in tech["preview_layers"]:
        color = colors.get(f"{layer}/{datatype}")
        if color is None:
            raise RuntimeError(f"Missing SKY130A display properties for {layer}/{datatype}")
        index = layout.find_layer(layer, datatype)
        if index is None:
            continue
        legend.append(Patch(color=color, label=name))
        for shape in top.shapes(index).each():
            if shape.is_box():
                polygon = db.Polygon(shape.box)
            elif shape.is_polygon():
                polygon = shape.polygon
            else:
                continue
            contours = [polygon.each_point_hull()]
            contours.extend(polygon.each_point_hole(i) for i in range(polygon.holes()))
            paths = [PlotPath([(p.x * layout.dbu, p.y * layout.dbu) for p in contour], closed=False)
                     for contour in contours]
            path = PlotPath.make_compound_path(*paths)
            ax.add_patch(PathPatch(path, facecolor=color, edgecolor=color, alpha=0.6, linewidth=0.55))

    labels = []
    for rules in tech["routing_layers"].values():
        label_layer = layout.find_layer(*rules["gds_label"])
        if label_layer is not None:
            pin_layer = layout.find_layer(*rules["gds_pin"])
            if pin_layer is None:
                raise RuntimeError("Missing GDS pin geometry")
            for shape in top.shapes(label_layer).each():
                if shape.is_text():
                    if not any(pin.bbox().contains(shape.text.trans.disp)
                               for pin in top.shapes(pin_layer).each()):
                        raise RuntimeError(f"GDS pin label is off its pin geometry: {shape.text.string}")
                    labels.append(shape.text)
    if sorted(label.string for label in labels) != sorted(ports):
        raise RuntimeError("GDS pin labels differ from the reference")
    for label in labels:
        ax.annotate(label.string, (label.x * layout.dbu, label.y * layout.dbu),
                    xytext=(0, 8), textcoords="offset points", ha="center",
                    color="white", weight="bold", fontsize=10)
    ax.set_facecolor("#141922")
    ax.autoscale_view()
    ax.margins(0.12)
    ax.set_aspect("equal")
    ax.set(xlabel="X (µm)", ylabel="Y (µm)", title=cell)
    ax.legend(handles=legend, loc="upper center", bbox_to_anchor=(0.5, -0.12), ncol=4)
    fig.savefig(directory / f"{cell}.png", dpi=160)
    plt.close(fig)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--constraints", type=Path, default=ROOT / "layout/constraints/nmos_mirror.json")
    args = parser.parse_args()
    constraints = json.loads(args.constraints.read_text())
    tech_path = ROOT / "layout/technology/sky130A_magic.json"
    tech = json.loads(tech_path.read_text())
    if os.environ.get("PDK") != tech["pdk"]:
        raise RuntimeError("Run through iic-run with SKY130A selected")
    pdk = Path(os.environ["PDKPATH"])
    cell = constraints["cell"]
    if (not re.fullmatch(r"[A-Za-z_][A-Za-z_0-9]*", cell)
            or cell in {"nmos_unit", "mirror_placement"}):
        raise ValueError("Invalid or reserved cell name")
    work = ROOT / "work/layout" / cell
    work.mkdir(parents=True, exist_ok=True)
    directory = Path(tempfile.mkdtemp(prefix="run-", dir=work))
    print(f"Run directory: {directory}", flush=True)
    (directory / "constraints.json").write_text(json.dumps(constraints, indent=2) + "\n")
    (directory / "technology.json").write_text(json.dumps(tech, indent=2) + "\n")
    devices = schematic_devices(directory, constraints["instances_bottom_to_top"], tech["model"])
    ports = write_reference(directory, cell, devices)
    placement = constraints["placement"]
    strategy = placement["guard_ring"]
    if strategy not in {"shared", "individual"}:
        raise ValueError("Guard ring strategy must be shared or individual")
    bounds, access, gate_width = generate_primitive(directory, devices[0], tech, pdk,
                                                    strategy == "individual")
    centers, ring_x, drain_edge, guard_commands = place_mirror(placement, tech, bounds)
    orientation = placement["orientation"]
    commands = [f"source {{{SCRIPTS / 'mirror_magic.tcl'}}}", f"set grid_um {tech['grid_um']}",
                "load mirror_placement"]
    commands.extend(emit_primitives("nmos_unit", centers, orientation=orientation, direct=False))
    commands.extend([f"flatten {cell}", f"load {cell}"])
    commands.extend(guard_commands)
    commands.extend(route_mirror(constraints["routing"], tech, centers, access, ports,
                                 orientation, ring_x, drain_edge, gate_width))
    commands.append(f"verify_and_export {cell}")
    execute_magic(directory, "layout", commands, pdk)
    properties = verify_layout(directory, cell, devices, ports, centers, tech, pdk)
    verify_gds_drc(directory, cell, tech, pdk)
    render_gds(directory, cell, ports, tech, pdk)
    summary = "\n".join(["Magic drc(full): 0 errors",
                         "Netgen LVS: circuits match uniquely", *properties,
                         "KLayout SKY130A GDS DRC (FEOL, BEOL, off-grid, floating metal): 0 markers",
                         "GDS pin labels: " + " ".join(ports)])
    (directory / "verification.txt").write_text(summary + "\n")
    publish(directory, cell)
    print(summary)


if __name__ == "__main__":
    main()
