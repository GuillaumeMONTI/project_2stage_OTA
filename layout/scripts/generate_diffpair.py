#!/usr/bin/env python3
"""Generate and independently verify the OTA PMOS matching array."""

import argparse
from collections import Counter
from decimal import Decimal
import json
import os
from pathlib import Path
import re
import shlex
import tempfile

from eda_tools import execute_magic, verify_gds_drc, verify_magic_lvs
from pmos_array_geometry import primitive
from schematic_input import ROOT, SCRIPTS, export_mos_devices, parameters, statements
from magic_geometry import emit_primitives, grid
from matching_array import peripheral_poly, plan_array
from pmos_array_routes import plan_routes
from verified_run import publish


def write_reference(run, cell, ports, devices):
    lines = [f".subckt {cell} {' '.join(ports)}", "* GND is a physical substrate guard port."]
    logical = list(lines)
    for d in devices.values():
        prefix = f"{' '.join(d.nets)} {d.model} W={d.width} L={d.length} nf={d.fingers}"
        logical.append(f"X{d.name} {prefix} mult={d.units} m={d.units}")
        lines.extend(f"X{d.name}_{i+1} {prefix} mult=1" for i in range(d.units))
    for name, body in (("reference.spice", lines), ("logical_reference.spice", logical)):
        (run / name).write_text("\n".join([*body, f".ends {cell}", ""]))


def verify_devices(run, cell, devices, sites, tech):
    def normalized(d, g, s, b):
        return (s, g, d, b) if d == "VCM" else (d, g, s, b)

    scale = Decimal(str(tech["grid_um"]))
    expected = {xy: devices[group] for group, _, _, xy in sites}
    seen = set()
    report = []
    raw_counts = Counter()
    for line in statements(run / f"{cell}.ext"):
        if not line.startswith("device "):
            continue
        fields = shlex.split(line)
        p = parameters(fields[7:9])
        w, length = int(p["w"]), int(p["l"])
        xy = (int(fields[3]) + length//2, int(fields[4]) + w//2)
        dev = expected.get(xy)
        nets = normalized(fields[13], fields[10], fields[16], fields[9])
        if (dev is None or xy in seen or fields[1:3] != ["msubckt", dev.model]
                or nets != dev.nets or (w * scale, length * scale) != (dev.width, dev.length)):
            raise RuntimeError(f"Invalid raw extracted channel at {xy}: {line}")
        seen.add(xy)
        raw_counts[(nets, fields[2], w * scale, length * scale)] += 1
        report.append(f"{dev.name} W={w*scale} L={length*scale} µm nf=1 mult=1 (one raw channel) "
                      f"center=({xy[0]*scale}, {xy[1]*scale}) µm D/G/S/B={' '.join(nets)}")
    spice_counts = Counter()
    for line in statements(run / "extracted.spice"):
        if line.lower().startswith("x"):
            _, d, g, s, b, model, *rest = line.split()
            p = parameters(rest)
            if any(Decimal(p.get(key, "1")) != 1 for key in ("nf", "mult", "m")):
                raise RuntimeError(f"Unexpected extraction reduction: {line}")
            spice_counts[(normalized(d, g, s, b), model, Decimal(p["w"]), Decimal(p["l"]))] += 1
    if seen != set(expected) or raw_counts != spice_counts:
        raise RuntimeError("Raw and LVS extraction disagree with planned unit count/properties")
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--constraints", type=Path, default=ROOT / "layout/constraints/pmos_diffpair.json")
    parser.add_argument("--transpose", action="store_true", help="build the transposed pattern in a separate cell")
    args = parser.parse_args()
    cfg = json.loads(args.constraints.read_text())
    if args.transpose:
        cfg["placement"]["transpose"] = True
        cfg["cell"] += "_transposed"
    tech = json.loads((ROOT / "layout/technology/sky130A_magic.json").read_text())
    profile = tech["pmos_array"]
    pdk = Path(os.environ["PDKPATH"])
    cell = cfg["cell"]
    if not re.fullmatch(r"[a-zA-Z][a-zA-Z0-9_]*", cell) or cell in {"pmos_unit", "array_placement", "nmos_mirror"}:
        raise ValueError("Invalid or reserved cell name")
    work = ROOT / "work/layout" / cell
    work.mkdir(parents=True, exist_ok=True)
    run = Path(tempfile.mkdtemp(prefix="run-", dir=work))
    print(f"Run directory: {run}", flush=True)
    for name, data in (("constraints", cfg), ("technology", tech)):
        (run / f"{name}.json").write_text(json.dumps(data, indent=2) + "\n")
    devices = dict(zip("AB", export_mos_devices(run, [cfg["devices"][g] for g in "AB"], profile["model"]),
                       strict=True))
    if any((d.width, d.length, d.fingers, d.units, d.nets[2:]) !=
           (Decimal("7.4"), Decimal("1"), 1, 12, ("VCM", "VCM")) for d in devices.values()):
        raise ValueError("Unexpected frozen differential pair device parameters")
    placement = cfg["placement"]
    unit_extent, access = primitive(run, devices["A"], tech, pdk)
    pattern, sites, (px, py), extents = plan_array(
        placement, devices, unit_extent, profile["column_min_um"], profile["row_clearance_um"], tech)
    routes, ports, metrics = plan_routes(sites, access, devices, extents, cfg["routing"], tech)
    scale = Decimal(str(tech["grid_um"]))
    for first, second in zip(devices["A"].nets[:2], devices["B"].nets[:2], strict=True):
        for layer in ("metal2", "metal3", "metal4"):
            delta = abs(metrics[first][layer] - metrics[second][layer]) * scale
            if delta > Decimal(str(cfg["routing"]["maximum_matched_length_delta_um"])):
                raise RuntimeError(f"Matched length delta {delta} µm on {layer} for {first}/{second}")
        if any(metrics[first][via] != metrics[second][via] for via in ("VIA1", "VIA2", "VIA3")):
            raise RuntimeError(f"Matched via counts differ for {first}/{second}")
    write_reference(run, cell, ports, devices)
    commands = [f"source {{{SCRIPTS / 'mirror_magic.tcl'}}}", f"set grid_um {tech['grid_um']}", "load array_placement"]
    commands.extend(emit_primitives("pmos_unit", (xy for *_, xy in sites), direct=False))
    commands.extend([f"flatten {cell}", f"load {cell}", *routes])
    if placement["dummy"]["style"] == "poly":
        commands.extend(peripheral_poly(pattern, px, py, grid(devices["A"].length, tech),
                                        grid(devices["A"].width, tech)))
    commands.append(f"verify_and_export {cell}")
    execute_magic(run, "layout", commands, pdk)
    verify_magic_lvs(run, cell, pdk)
    raw = verify_devices(run, cell, devices, sites, tech)
    verify_gds_drc(run, cell, tech, pdk)
    from inspect_diffpair import document
    document(run, cell, tech=tech, pdk=pdk, pattern=pattern, sites=sites,
             pitch=(px, py), access=access, metrics=metrics, devices=devices)
    summary = ["Magic drc(full): 0 errors", "Netgen LVS: circuits match uniquely",
               "KLayout SKY130A GDS DRC: 0 markers", *raw]
    (run / "verification.txt").write_text("\n".join(summary) + "\n")
    publish(run, cell)
    print(f"Verified {len(raw)} units. See {run / 'verification.txt'}")


if __name__ == "__main__":
    main()
