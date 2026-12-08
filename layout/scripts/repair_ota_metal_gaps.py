"""Repair narrow gaps within a single connected lower-metal polygon."""
import argparse
import json
import os
from pathlib import Path
from shutil import copy2
from tempfile import mkdtemp

import klayout.db as db

from audit_ota_spacing import audit
from eda_tools import execute_magic, run, verify_gds_drc
from route_approved_ota import CELL, Q
from schematic_input import ROOT, SCRIPTS


def repair(route, placement):
    layout = db.Layout()
    layout.read(str(route / f"{CELL}.gds"))
    top = layout.cell(CELL)
    step = round(Q / layout.dbu)
    def units(um):
        return round(um / layout.dbu)
    intent = json.loads((placement / "approved_floorplan.json").read_text())
    protected = db.Region()
    for cap in intent["physical_geometry"]["capacitors"]:
        x, y, w, h = cap["box"]
        protected.insert(db.Box(*map(units, (x-.14, y-.14, x+w+.14, y+h+.14))))

    spacing = audit(route, placement)
    commands = []
    for metal, layer in enumerate((68, 69), 1):
        region = db.Region(top.begin_shapes_rec(layout.layer(layer, 20))).merged()
        polygons = list(region.each())
        groups = [((i,), db.Region(p)) for i, p in enumerate(polygons)]
        # A gap between different polygons is eligible only when an
        # exported VIA1 trace attributes both to the same named net.
        pairs = set()
        for marker in spacing["markers"]:
            if marker["layer"] != f"M{metal}":
                continue
            left, right = marker["sides"]
            if (len(left["nets"]) == 1 and left["nets"] == right["nets"]
                    and len(left["components"]) == len(right["components"]) == 1):
                indices = tuple(sorted((left["components"][0], right["components"][0])))
                if indices[0] != indices[1]:
                    pairs.add(indices)
        for indices in sorted(pairs):
            groups.append((indices, db.Region(polygons[indices[0]]) | db.Region(polygons[indices[1]])))
        for indices, conductor in groups:
            # Close gaps strictly below the 0.14 µm spacing requirement.
            radius = units(.07) - step
            additions = conductor.sized(radius, 2).merged().sized(-radius, 2) - conductor
            if len(indices) == 1:
                polygon = polygons[indices[0]]
                for i in range(polygon.holes()):
                    hole = db.Polygon(list(polygon.each_point_hole(i)))
                    if hole.area() * layout.dbu**2 < .14:
                        additions.insert(hole)
            additions.merge()
            avoid = (region - conductor).sized(units(.14)) | protected
            for addition in additions.each():
                if not (db.Region(addition) & avoid).is_empty():
                    continue
                boxes = list(db.Region(addition).decompose_trapezoids_to_region().each())
                emitted = []
                for box_polygon in boxes:
                    box = box_polygon.bbox()
                    coords = (box.left, box.bottom, box.right, box.top)
                    if box.area() != box_polygon.area() or any(v % step for v in coords):
                        break
                    emitted.append(f"rectangle metal{metal} " + " ".join(str(v//step) for v in coords))
                else:
                    commands.extend(emitted)
    return commands


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("route", type=Path)
    parser.add_argument("placement", type=Path)
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    out = args.output.resolve() if args.output else Path(mkdtemp(prefix="route-", dir=args.route.resolve().parent))
    if args.output:
        out.mkdir()
    print(out, flush=True)
    for name in (f"{CELL}.mag", "access.json", "reference.spice", "reference_with_dummies.spice"):
        copy2(args.route / name, out / name)
    patches = repair(args.route, args.placement)
    print(f"Emitting {len(patches)} grid-aligned rectangles", flush=True)
    pdk = Path(os.environ["PDKPATH"])
    execute_magic(out, "layout", [f"source {{{SCRIPTS/'mirror_magic.tcl'}}}",
                  f"set grid_um {Q}", f"load {CELL}", *patches, f"verify_and_export {CELL}"], pdk)
    tech = json.loads((ROOT / "layout/technology/sky130A_magic.json").read_text())
    try:
        verify_gds_drc(out, CELL, tech, pdk)
    except RuntimeError as err:
        print(err)
    run(["netgen", "-batch", "lvs", f"extracted.spice {CELL}", f"reference_with_dummies.spice {CELL}",
         pdk / "libs.tech/netgen/sky130A_setup.tcl", "lvs.log"], out, "netgen.log")


if __name__ == "__main__":
    main()
