#!/usr/bin/env python3
"""OTA entry point for the floorplan and direct-parent placement checkpoints."""

import argparse
from collections import Counter
from decimal import Decimal
import hashlib
import json
import os
from pathlib import Path
import tempfile

import klayout.db as db

from eda_tools import execute_magic, verify_gds_drc, verify_magic_drc
from magic_geometry import emit_primitives, grid
from matching_array import plan_array, peripheral_poly
from pmos_array_geometry import primitive
from schematic_input import ROOT, SCHEMATIC, SCRIPTS, export_ota, inventory, select_mos


def on_grid(value, scale):
    coord = Decimal(str(value)) / scale
    if coord != coord.to_integral_value():
        raise ValueError(f"{value} µm is off the technology grid")
    return int(coord)


def validate_floorplan(cfg, ports, devices, tech, scale):
    if cfg["cell"] != SCHEMATIC.stem or cfg["physical_hierarchy"] != "single_top_cell":
        raise ValueError("This checkpoint supports the frozen OTA and a single physical top cell")
    if cfg["array_objective"] != "minimize_pdiff_area" or cfg["target_aspect_ratio"] <= 0:
        raise ValueError("Specify a positive aspect-ratio target and the supported area objective")
    width, height = (on_grid(v, scale) for v in cfg["envelope_um"])
    if min(width, height) <= 0:
        raise ValueError("The IP envelope must be positive")
    assigned = Counter(d for group in cfg["groups"].values() for d in group["devices"])
    if assigned != Counter(devices.keys()):
        raise ValueError("Assign each schematic device to exactly one logical group")
    nets = {net for item in devices.values() for net in item["nets"]}
    route = cfg["routing_intent"]
    if (any(net not in nets for pair in route["symmetric_nets"] for net in pair)
            or set(route["sensitive_nodes"]) - nets
            or not route["allowed_layers"]
            or set(route["allowed_layers"]) - {f"metal{i}" for i in range(1, 6)}):
        raise ValueError("Routing intent names an unknown net or unsupported metal")
    for data in route["sensitive_nodes"].values():
        limit = data["max_added_capacitance_ff"]
        if limit is not None and limit <= 0:
            raise ValueError("Sensitive-node capacitance limits must be positive")
    if set(cfg["top_pin_access_um"]) != set(ports):
        raise ValueError("Top pin access must be specified for every schematic port")
    for name, point in cfg["top_pin_access_um"].items():
        x, y = (on_grid(v, scale) for v in point)
        if not (0 <= x <= width and 0 <= y <= height
                and (x in {0, width} or y in {0, height})):
            raise ValueError(f"Pin access for {name} must be on the envelope perimeter")
    regions = {}
    for name, group in cfg["groups"].items():
        xl, yl, xh, yh = (on_grid(v, scale) for v in group["region_um"])
        if not (0 <= xl < xh <= width and 0 <= yl < yh <= height):
            raise ValueError(f"{name} region is outside the IP envelope")
        for matched in group.get("matching", []):
            if not set(matched) <= set(group["devices"]):
                raise ValueError(f"{name} matching members must belong to their logical group")
        domain = group.get("well_domain")
        if domain is not None:
            if domain not in cfg["well_domains"] or any(
                devices[d]["nets"][-1] != domain for d in group["devices"]
            ):
                raise ValueError(f"{name} bulk domain differs from the schematic")
        for other, (oxl, oyl, oxh, oyh) in regions.items():
            dx, dy = max(xl-oxh, oxl-xh), max(yl-oyh, oyl-yh)
            if dx < 0 and dy < 0:
                raise ValueError(f"{name} and {other} overlap")
            other_domain = cfg["groups"][other].get("well_domain")
            if (other_domain != domain and domain is not None and other_domain is not None
                    and all(cfg["well_domains"][key]["type"] == "nwell" for key in (domain, other_domain))
                    and max(dx, dy) * scale < Decimal(str(tech["nwell_domain_space_um"]))):
                raise ValueError(f"Separate N-well envelopes {name} and {other} need more space")
        regions[name] = (xl, yl, xh, yh)
    return (width, height), regions


def select_array(run, matrix, devices, region, tech, pdk):
    profile = tech["pmos_array"]
    unit_extent, access = primitive(run, devices["A"], tech, pdk)
    guard_gap = grid(profile["well_ring_clearance_um"], tech)
    enclosure = grid(profile["well_enclosure_um"], tech)
    xl, yl, xh, yh = region
    candidates = []
    summary = []
    preferred = matrix.get("transpose", False)
    for transpose in (preferred, not preferred) if matrix.get("consider_transpose") else (preferred,):
        plan = plan_array(dict(matrix, transpose=transpose), devices, unit_extent,
                          profile["column_min_um"], profile["row_clearance_um"], tech)
        pattern, _, _, extents = plan
        width, height = (2 * (e + guard_gap + enclosure) for e in extents)
        fits = width <= xh - xl and height <= yh - yl
        summary.append({"rows": len(pattern), "columns": len(pattern[0]),
                        "footprint_grid": [width, height], "fits": fits})
        if fits:
            candidates.append((width * height, plan))
    if not candidates:
        raise ValueError(f"No PDIFF pattern fits allocated region {region}: {summary}")
    _, plan = min(candidates, key=lambda x: x[0])
    return plan, access, ((xl+xh)//2, (yl+yh)//2), guard_gap, enclosure, summary


def check_gds(path, cell, centers, size, footprint, scale):
    layout = db.Layout()
    layout.read(str(path))
    top = layout.cell(cell)
    if top is None or list(top.each_inst()):
        raise RuntimeError("The placement checkpoint must contain no physical group instances")
    for info in layout.layer_infos():
        if info.datatype == 5 and not top.shapes(layout.layer(info)).is_empty():
            raise RuntimeError("Found a label in the placement checkpoint before top pin assignment")

    def region(layer, datatype):
        return db.Region(top.begin_shapes_rec(layout.layer(layer, datatype)))

    channels = (region(65, 20) & region(66, 20)).merged()
    well = region(64, 20).merged()
    tap = region(65, 44).merged()
    if (well.count() != 1 or tap.count() != 1 or not (tap - well).is_empty()
            or not (channels - well).is_empty() or not (tap - region(93, 44)).is_empty()):
        raise RuntimeError("PDIFF requires one enclosing N-well and N+ tap ring")
    ring = next(tap.each())
    if ring.holes() != 1 or not (
        channels - db.Region(db.Polygon(list(ring.each_point_hole(0))))
    ).is_empty():
        raise RuntimeError("The continuous N+ tap ring must surround the PDIFF channels")
    to_dbu = scale / Decimal(str(layout.dbu))
    measured = {(p.bbox().center().x, p.bbox().center().y,
                 p.bbox().width(), p.bbox().height()) for p in channels.each()}
    expected = {tuple(int(v * to_dbu) for v in (*xy, *size)) for xy in centers}
    if measured != expected:
        raise RuntimeError(f"Placed GDS channels differ from planned unit geometry ({len(measured)}/{len(expected)})")
    bbox = db.Box(*(int(v * to_dbu) for v in footprint))
    if not bbox.contains(top.bbox().p1) or not bbox.contains(top.bbox().p2):
        raise RuntimeError("Placed geometry exceeds its allocated footprint")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--constraints", type=Path, default=ROOT / "layout/constraints/ota_floorplan.json")
    parser.add_argument("--stage", choices=("floorplan", "placement", "full"), default="placement")
    args = parser.parse_args()
    cfg = json.loads(args.constraints.read_text())
    tech = json.loads((ROOT / "layout/technology/sky130A_magic.json").read_text())
    scale = Decimal(str(tech["grid_um"]))
    pdk = Path(os.environ["PDKPATH"])
    workspace = ROOT / "work/layout" / ("ota_2stage_transistor" if args.stage == "full" else "ota_floorplan")
    workspace.mkdir(parents=True, exist_ok=True)
    run = Path(tempfile.mkdtemp(prefix="run-", dir=workspace))
    print(f"Checkpoint directory: {run}", flush=True)
    ports, devices = inventory(export_ota(run))
    (width, height), regions = validate_floorplan(cfg, ports, devices, tech, scale)
    group = cfg["groups"]["PDIFF"]
    well = cfg["well_domains"].get("VCM", {})
    if group["well_domain"] != "VCM" or well.get("type") != "nwell" or well.get("tap_ring") is not True:
        raise ValueError("The PDIFF placement checkpoint requires the VCM N-well tap ring")
    pm = dict(zip("AB", select_mos(devices, group["devices"], tech["pmos_array"]["model"]), strict=True))
    if (pm["A"].width, pm["A"].length, pm["A"].fingers) != (pm["B"].width, pm["B"].length, pm["B"].fingers):
        raise ValueError("The shared primitive requires identical device geometry")
    array = select_array(run, group["matrix"], pm, regions["PDIFF"], tech, pdk)
    plan, access, origin, gap, enclosure, candidates = array
    pattern, sites, pitch, extents = plan
    x, y = origin
    hx, hy = (e + gap for e in extents)
    footprint = [x-hx-enclosure, y-hy-enclosure, x+hx+enclosure, y+hy+enclosure]
    placed = [(tag, row, col, (x+dx, y+dy)) for tag, row, col, (dx, dy) in sites]
    terminals = [
        {"device": pm[tag].name, "row": row, "column": col, "center_grid": (cx, cy),
         "metal1_access_grid": {pin: (cx+dx, cy+dy) for pin, (dx, dy) in access.items()},
         "nets_dgsb": pm[tag].nets}
        for tag, row, col, (cx, cy) in placed
    ]
    report = {
        "stage": args.stage, "full_ip_verified": False, "grid_um": float(scale),
        "schematic_sha256": hashlib.sha256(SCHEMATIC.read_bytes()).hexdigest(),
        "pdk_path": str(pdk.resolve()), "ports_in_schematic_order": ports, "devices": devices,
        "envelope_aspect_ratio": width / height, "target_aspect_ratio": cfg["target_aspect_ratio"],
        "group_regions_grid": regions, "pdiff_candidates": candidates, "pdiff_pattern": pattern,
        "pdiff_centroid_grid": origin, "pdiff_pitch_grid": pitch, "pdiff_footprint_grid": footprint,
        "terminal_access": terminals, "unplaced_groups": ["NLOAD", "PTAIL", "COMPENSATION"],
        "pending": ["well and source bias straps", "substrate guard network", "local and global routing",
                    "physical top pins", "sensitive-net budgets", "full-IP LVS and PEX"],
    }
    for name, data in (("constraints", cfg), ("floorplan", report)):
        (run / f"{name}.json").write_text(json.dumps(data, indent=2) + "\n")
    if args.stage == "full":
        from ota_full import generate
        generate(run, cfg, tech, pdk, devices, ports, array, pm)
        return
    if args.stage == "placement":
        cell = cfg["cell"]
        centers = [xy for *_, xy in placed]
        commands = [f"source {{{SCRIPTS / 'mirror_magic.tcl'}}}", f"set grid_um {scale}", f"load {cell}"]
        commands.extend(emit_primitives("pmos_unit", centers))
        commands.extend([f"rectangle nwell {' '.join(map(str, footprint))}",
                         f"tap_ring {x} {y} {2*hx} {2*hy} nwell"])
        if group["matrix"]["dummy"]["style"] == "poly":
            # Translate the local array coordinates into the edit cell.
            for command in peripheral_poly(pattern, *pitch, grid(pm["A"].length, tech),
                                           grid(pm["A"].width, tech)):
                _, layer, xl, yl, xh, yh = command.split()
                commands.append(f"rectangle {layer} {int(xl)+x} {int(yl)+y} {int(xh)+x} {int(yh)+y}")
        commands.append(f"check_and_export {cell}")
        execute_magic(run, "layout", commands, pdk)
        size = (on_grid(pm["A"].length, scale), on_grid(pm["A"].width, scale))
        check_gds(run / f"{cell}.gds", cell, centers, size, footprint, scale)
        verify_magic_drc(run)
        verify_gds_drc(run, cell, tech, pdk)
        (run / "checkpoint.txt").write_text(
            f"{len(centers)} PDIFF channels in the OTA parent, one N-well and one tap ring.\n"
            "Placement-only Magic DRC: 0 errors. KLayout GDS DRC: 0 markers.\n"
            "Full-IP LVS and PEX pending. No verified-IP pointer published.\n"
        )
    print(f"{args.stage.capitalize()} checkpoint only. See floorplan.json for pending integration steps.")


if __name__ == "__main__":
    main()
