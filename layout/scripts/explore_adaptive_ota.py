"""Bounded placement screen and isolated passive qualification for frozen OTA C."""

import argparse
import csv
from itertools import product
import json
import os
from pathlib import Path
import re
from xml.etree import ElementTree

from eda_tools import execute_magic, verify_gds_drc
from ota_devices import rectangles
from passive_models import iso_length, mim
from qualify_passives import coefficients, geometry_bounds
from schematic_input import ROOT, SCRIPTS

BASE = ROOT / "work/layout/ota_approved_implementation/compensation-C-local1"
TECH = ROOT / "layout/technology/sky130A_magic.json"
TARGET = 885.09175
GRID = .01  # extracted native PCell parameter grid, qualified by coupon
EDGE = 1.65
CAP_CLEAR = 1.34
# Existing reservations between qualified group boundaries, in micrometres.
H_CHANNEL = 4.40
V_CHANNEL = 4.40
PASSIVE_CHANNEL = 1.60
TOLERANCE = .20


def write_json(path, data):
    path.write_text(json.dumps(data, indent=2) + "\n")


def grid_round(value):
    return round(round(value / GRID) * GRID, 3)


def shapes(partitions, coeff):
    for widths in product(range(4, 31, 2), repeat=len(partitions)):
        lengths = [grid_round(iso_length(w, c, coeff)) for w, c in zip(widths, partitions)]
        if not all(2 <= length <= 30 for length in lengths):
            continue
        caps = [dict(w_um=w, l_um=l, model_ff=mim(w, l, coeff)["model_ff"])
                for w, l in zip(widths, lengths)]
        # Choose the last segment on the installed grid using the actual others.
        last = caps[-1]
        ideal = iso_length(last["w_um"], TARGET - sum(c["model_ff"] for c in caps[:-1]), coeff)
        l = grid_round(ideal)
        if l > ideal:
            l = grid_round(l - GRID)
        if not 2 <= l <= 30:
            continue
        last.update(l_um=l, model_ff=mim(last["w_um"], l, coeff)["model_ff"])
        error = TARGET - sum(c["model_ff"] for c in caps)
        if not -1e-8 <= error <= TOLERANCE:
            continue
        for turns in product((False, True), repeat=len(caps)):
            yield [{**c, "orientation": "R90" if turn else "R0",
                    "size": list(reversed((c["w_um"] + 2.16 + 2 * CAP_CLEAR,
                                           c["l_um"] + .40 + 2 * CAP_CLEAR))) if turn else
                    [c["w_um"] + 2.16 + 2 * CAP_CLEAR, c["l_um"] + .40 + 2 * CAP_CLEAR]}
                   for c, turn in zip(caps, turns)]


def equal_shapes(coeff):
    for index in range(8, 121):
        w = index / 4
        ideal = iso_length(w, TARGET / 2, coeff)
        l = grid_round(ideal)
        if l > ideal:
            l = grid_round(l - GRID)
        if not 2 <= l <= 30:
            continue
        value = mim(w, l, coeff)["model_ff"]
        if not 0 <= TARGET - 2*value <= TOLERANCE:
            continue
        size = [w + 2.16 + 2*CAP_CLEAR, l + .40 + 2*CAP_CLEAR]
        for turns in product((False,True),repeat=2):
            yield [dict(w_um=w,l_um=l,model_ff=value,orientation="R90" if turn else "R0",
                        size=list(reversed(size)) if turn else size) for turn in turns]

def place(family, caps, groups, template):
    def positioned(name, x, y, size, **meta):
        return dict(name=name, x=x, y=y, w=size[0], h=size[1], **meta)

    nw, nh = groups["NLOAD"]["size"]
    dw, dh = groups["PDIFF"]["size"]
    tw, th = groups["PTAIL"]["size"]
    left_extra = caps[-1] if template == "south-split" else None
    right_caps = caps[:-1] if left_extra else caps
    row_y = EDGE + nh + V_CHANNEL
    right_x = EDGE + dw + H_CHANNEL
    rotated_poly = template == "resistor-vertical"
    resistor_channel = 0 if rotated_poly else 2.12 + PASSIVE_CHANNEL
    out = [positioned("NLOAD", EDGE, EDGE, (nw, nh)),
           positioned("PDIFF", EDGE, row_y, (dw, dh))]
    if left_extra:
        cw, ch = left_extra["size"]
        # The extra south capacitor has its own keep-out and cross-region access.
        out.append(positioned("C" + str(len(caps)), EDGE + nw + H_CHANNEL, EDGE,
                              (cw, ch), cap=left_extra))
        if ch > nh:
            return None
    right_positions = []
    x, y = right_x + (2.12 + PASSIVE_CHANNEL if rotated_poly else 0), row_y + resistor_channel
    if template == "right-vertical":
        for cap in right_caps:
            right_positions.append((x, y))
            y += cap["size"][1] + PASSIVE_CHANNEL
    else:
        for cap in right_caps:
            right_positions.append((x, y))
            x += cap["size"][0] + PASSIVE_CHANNEL

    for index, (cap, (x, y)) in enumerate(zip(right_caps, right_positions), 1):
        out.append(positioned(f"C{index}", x, y, cap["size"], cap=cap))
    top = max(p["y"] + p["h"] for p in out if "cap" in p and p["y"] >= row_y)
    if template == "tail-over-diff":
        out.append(positioned("PTAIL", EDGE, row_y + dh + V_CHANNEL, (tw, th)))
    else:
        out.append(positioned("PTAIL", right_x, top + V_CHANNEL, (tw, th)))
    out.append(positioned("RMILLER", right_x, row_y,
                          (2.12,12.435) if rotated_poly else (12.435,2.12)))
    width = max(r["x"]+r["w"] for r in out) + EDGE
    height = max(r["y"]+r["h"] for r in out) + EDGE
    def point(name, entry):
        rect = next(r for r in out if r["name"] == name)
        x, y = groups[name]["access"][entry]
        return rect["x"]+x, rect["y"]+y
    resistor = ((right_x+1.06,row_y+12.435) if rotated_poly else (right_x+12.435,row_y+1.06))
    first_stage = point("PDIFF", "out_s1")
    load_gate = point("NLOAD", "out_s1")
    sense = [first_stage, load_gate]
    plate_bus = [resistor]
    for r in out:
        if "cap" not in r:
            continue
        if r["cap"]["orientation"] == "R0":
            sense.append((r["x"], r["y"]+r["h"]/2))
            plate_bus.append((r["x"]+r["w"], r["y"]+r["h"]/2))
        else:
            sense.append((r["x"]+r["w"]/2, r["y"]))
            plate_bus.append((r["x"]+r["w"]/2, r["y"]+r["h"]))
    def span(pins):
        return sum(max(axis)-min(axis) for axis in zip(*pins))

    paths = dict(out_s1_hpwl_um=span(sense), net1_hpwl_um=span(plate_bus),
                 Vout_hpwl_um=span([point("NLOAD", "Vout"), point("PTAIL", "Vout"), resistor]))
    return dict(family=family, template=template, w_um=width, h_um=height, area_um2=width*height,
                unassigned_um2=width*height-sum(p["w"]*p["h"] for p in out),
                aspect=max(width,height)/min(width,height), boxes=out, **paths)


def baseline_groups():
    data = json.loads((BASE / "local_floorplan.json").read_text())
    return {b["group"]: b["option"] for b in data["blocks"] if b["group"] != "MILLER"}


def screen(output, compact=False, from_screen=None):
    coeff, _, _ = coefficients(Path(os.environ["PDKPATH"]))
    groups = baseline_groups()
    if compact:
        from prepare_adaptive_ota_trial import compact as trial
        groups = {b["group"]: b["option"] for b in trial()["blocks"] if b["group"]!="MILLER"}
    fractions = {
        "one": [(1,)],
        "two-equal": [(.5,.5)],
        "two-unequal": [(v,1-v) for v in (.55,.60,.65,.70,.75,.80,.85,.90)],
        "three": [(.5,.3,.2), (.4,.35,.25), (1/3,1/3,1/3)],
    }
    # Keep one compactness and one sensitive-span winner per topology.
    results = {}
    counts = {}
    if from_screen:
        previous = json.loads((from_screen/"screen.json").read_text())
        results = {k: (None,v) for k,v in previous["candidates"].items() if not k.startswith("two-equal-")}
        counts = {k:v for k,v in previous["counts"].items() if not k.startswith("two-equal-")}
        fractions = {"two-equal": [(.5,.5)]}
    for family, options in fractions.items():
        templates = ["right-row", "resistor-vertical", "tail-over-diff"] if family == "one" else [
            "right-row", "right-vertical", "south-split", "tail-over-diff"]
        for option in options:
            proposals = equal_shapes(coeff) if family == "two-equal" else shapes([TARGET * v for v in option], coeff)
            for caps in proposals:
                for template in templates:
                    result = place(family, caps, groups, template)
                    if result is None:
                        continue
                    key = f"{family}-{template}"
                    counts[key] = counts.get(key, 0) + 1
                    span = result["out_s1_hpwl_um"] + result["net1_hpwl_um"] + result["Vout_hpwl_um"]
                    objectives = (("area", (result["area_um2"], span, result["aspect"])),
                                  ("joint", (result["area_um2"] + 4 * span, result["aspect"])))
                    for metric, score in objectives:
                        name = f"{key}-{metric}"
                        if name not in results or score < results[name][0]:
                            results[name] = score, result
    winners = {k: v[1] for k, v in results.items()}
    write_json(output / "screen.json", dict(model=coeff, screening_tolerance_ff=TOLERANCE,
                                            counts=counts, candidates=winners))
    fields = ("candidate", "family", "template", "w_um", "h_um", "area_um2", "aspect",
              "unassigned_um2", "out_s1_hpwl_um", "net1_hpwl_um", "Vout_hpwl_um")
    with (output / "floorplans.csv").open("w") as stream:
        writer = csv.DictWriter(stream, fieldnames=fields, extrasaction="ignore")
        writer.writeheader()
        writer.writerows(dict(candidate=k, **v) for k,v in sorted(winners.items(),key=lambda kv:kv[1]["area_um2"]))


def qualify(output, reuse=None):
    pdk = Path(os.environ["PDKPATH"])
    coeff, _, _ = coefficients(pdk)
    tech = json.loads(TECH.read_text())
    source = pdk / "libs.tech/magic/sky130A.tcl"
    default = source.read_text().split("proc sky130::sky130_fd_pr__cap_mim_m3_1_defaults",1)[1].split("\n}",1)[0]
    bounds = {key:float(re.search(rf"\b{key} ([\d.]+)",default)[1])
              for key in ("wmin","lmin","wmax","lmax")}
    entries = json.loads((output / "screen.json").read_text())["candidates"]
    selected = [min((k for k in entries if k.startswith(family + "-") and k.endswith("-area")),
                    key=lambda k: entries[k]["area_um2"]) for family in ("one","two-equal","two-unequal","three")]
    geometries = sorted({(24,18.15)} | {(r["cap"]["w_um"],r["cap"]["l_um"])
                                              for key in selected for r in entries[key]["boxes"] if "cap" in r})
    results = []
    reused = {}
    if reuse:
        reused = {tuple(r["effective"][key] for key in ("w","l")):r
                  for r in json.loads((reuse/"coupon_results.json").read_text())["results"]
                  if r["magic_drc"]==r["klayout_drc"]==0 and set(r["effective"])=={"w","l"}}
    for index, (w,l) in enumerate(geometries):
        if prior := reused.get((w,l)):
            results.append(dict(prior,requested=[w,l],approved_geometry=True,grid_ok=True,
                                reused_from=prior.get("reused_from", str((reuse/prior["cell"]).relative_to(ROOT)))))
            continue
        cell = f"cap_{index:02d}"
        folder = output / cell
        folder.mkdir(exist_ok=True)
        assert bounds["wmin"] <= w <= bounds["wmax"] and bounds["lmin"] <= l <= bounds["lmax"]
        commands = [f"source {{{SCRIPTS/'mirror_magic.tcl'}}}", f"load {cell}",
                    f"draw_device sky130_fd_pr__cap_mim_m3_1 {{w {w} l {l} doports 0 guard 0}}",
                    "property FIXED_BBOX {}", f"save {cell}", f"check_and_export {cell}",
                    "extract all", "ext2spice lvs", "ext2spice merge none", "ext2spice cthresh 0",
                    "ext2spice -o parasitics.spice"]
        execute_magic(folder, "coupon", commands, pdk)
        raw = rectangles(folder / f"{cell}.mag")
        try:
            verify_gds_drc(folder, cell, tech, pdk)
        except RuntimeError:
            if not (folder/"klayout-drc.lyrdb").exists():
                raise
        drc = int(re.search(r"Total DRC errors found:\s*(\d+)",(folder/"coupon.log").read_text())[1])
        klayout = len(ElementTree.parse(folder/"klayout-drc.lyrdb").findall(".//item"))
        extracted = [line for line in (folder/"parasitics.spice").read_text().splitlines()
                     if line.startswith("X") and "cap_mim_m3_1" in line]
        ext = (folder/f"{cell}.ext").read_text().splitlines()
        effective = {k:float(v) for k,v in re.findall(r"\b([wl])=([\d.]+)",extracted[0])} if len(extracted)==1 else {}
        bbox = geometry_bounds(raw, tech["grid_um"])
        terminals = [line for line in ext if line.startswith(("device ", "node ", "cap "))]
        results.append(dict(cell=cell, requested=[w,l], spice=extracted, effective=effective, bbox_um=bbox,
                            magic_drc=drc, klayout_drc=klayout, ext_terminals=terminals,
                            grid_ok=all(abs(x-grid_round(x))<1e-8 for x in (w,l)),
                            approved_geometry=drc==klayout==0 and effective==dict(w=w,l=l),
                            model=mim(effective.get("w",w),effective.get("l",l),coeff)))
    write_json(output/"coupon_results.json",dict(selected=selected,bounds_um=bounds, results=results))


def segmentation_intent(output):
    """Emit the measured-unit record for a future segmentation-aware reference."""
    candidates = json.loads((output/"screen.json").read_text())["candidates"]
    coupons = json.loads((output/"coupon_results.json").read_text())
    measured = {tuple(r["requested"]): r for r in coupons["results"]}
    plans = {}
    for key in coupons["selected"]:
        units = []
        for box in candidates[key]["boxes"]:
            if not (cap := box.get("cap")):
                continue
            coupon = measured[(cap["w_um"],cap["l_um"])]
            if not coupon["approved_geometry"]:
                raise ValueError(f"Unqualified segment for {key}: {coupon['requested']}")
            top, bottom = coupon["spice"][0].split()[1:3]
            if not top.startswith("c1_") or not bottom.startswith("m3_"):
                raise ValueError("Unexpected extracted MIM terminal order")
            shunt = {}
            for line in coupon["ext_terminals"]:
                if line.startswith("node "):
                    _, node, _, value, *_ = line.split()
                    shunt[node.strip('"')] = float(value) / 1000
            units.append(dict(
                name=box["name"], device="sky130_fd_pr__cap_mim_m3_1",
                W_um=cap["w_um"], L_um=cap["l_um"], orient=cap["orientation"],
                model_fF=coupon["model"]["model_ff"], protected_reserved_um=cap["size"],
                raw_bbox_um=coupon["bbox_um"][2:],
                coupon=coupon.get("reused_from",str((output/coupon["cell"]).relative_to(ROOT))),
                extracted_terminal_anchors=[top,bottom],
                top_substrate_coupon_fF=shunt[top], bottom_substrate_coupon_fF=shunt[bottom],
                ordered_terminals=["out_s1","net1"],
            ))
        totals = {metric:sum(unit[metric] for unit in units)
                  for metric in ("model_fF","top_substrate_coupon_fF","bottom_substrate_coupon_fF")}
        if not -1e-8 <= TARGET-totals["model_fF"] <= TOLERANCE:
            raise ValueError(f"Aggregate electrical screen failed for {key}")
        plans[key] = dict(segments=units, totals=totals, common_resistor=dict(
            terminals=["Vout","net1","GND"], W_um=.35, L_effective_um=20.03,
            model_ohm=115044.94742857))
    write_json(output/"segmentation-intent.json",plans)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("stage",choices=("screen","qualify","manifest"))
    parser.add_argument("output",type=Path)
    parser.add_argument("--compact",action="store_true")
    parser.add_argument("--reuse",type=Path)
    parser.add_argument("--from-screen",type=Path)
    args = parser.parse_args()
    args.output.mkdir(parents=True,exist_ok=True)
    if args.stage=="screen":
        screen(args.output.resolve(),args.compact,args.from_screen)
    elif args.stage=="qualify":
        qualify(args.output.resolve(),args.reuse.resolve() if args.reuse else None)
        segmentation_intent(args.output.resolve())
    else:
        segmentation_intent(args.output.resolve())
