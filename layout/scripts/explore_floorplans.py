"""Enumerate slicing floorplans from guarded block options and net endpoints."""

import argparse
import csv
from dataclasses import dataclass
from functools import lru_cache
from hashlib import sha256
from html import escape
from itertools import combinations, product
import json
from pathlib import Path
from statistics import median
from tempfile import mkdtemp

from floorplan_structures import guarded_options


@dataclass(frozen=True)
class Plan:
    width: float
    height: float
    blocks: tuple
    channels: tuple = ()


def translated(plan, dx, dy):
    return (
        tuple((name, option, x + dx, y + dy) for name, option, x, y in plan.blocks),
        tuple((axis, x + dx, y + dy, w, h, nets)
              for axis, x, y, w, h, nets in plan.channels),
    )


def search(config):
    groups, nets = config["groups"], config["nets"]
    routing = config["routing"]
    clearance = routing["block_clearance_um"]
    edge = routing["edge_margin_um"]

    def crossings(first, second, axis):
        result = []
        for net, spec in nets.items():
            owners = set(spec["blocks"])
            if owners.intersection(first) and owners.intersection(second):
                result.append(net)
            elif owners.intersection(second if spec.get("edge") == ("west" if axis == 0 else "south")
                                     else first) and spec.get("edge") in (
                                         ("west", "east") if axis == 0 else ("south", "north")):
                result.append(net)
        return tuple(sorted(result))

    @lru_cache(maxsize=None)
    def pack(names):
        if len(names) == 1:
            name = names[0]
            return tuple(Plan(*option["size"], ((name, index, 0, 0),))
                         for index, option in enumerate(groups[name]))
        plans = []
        for count in range(1, len(names)):
            for first in combinations(names, count):
                second = tuple(name for name in names if name not in first)
                for axis in (0, 1):
                    tracks = crossings(first, second, axis)
                    gap = max(clearance, 2 * routing["channel_margin_um"] +
                              sum(routing["rail_track_pitch_um"] if nets[net].get("rail")
                                  else routing["signal_track_pitch_um"] for net in tracks))
                    for a, b in product(pack(first), pack(second)):
                        w = a.width + gap + b.width if axis == 0 else max(a.width, b.width)
                        h = a.height + gap + b.height if axis == 1 else max(a.height, b.height)
                        if (h + 2 * edge > max(config["heights_um"]) or
                                w + 2 * edge > config.get("max_width_um", float("inf"))):
                            continue
                        delta = w - b.width if axis == 0 else h - b.height
                        channel = ((axis, a.width, 0, gap, h, tracks) if axis == 0 else
                                   (axis, 0, a.height, w, gap, tracks))
                        alignments = config.get("top_cut_alignments", [0]) if names == all_names else [0]
                        cross_a = h - a.height if axis == 0 else w - a.width
                        cross_b = h - b.height if axis == 0 else w - b.width
                        for fraction in alignments if cross_a or cross_b else [0]:
                            da, db = cross_a * fraction, cross_b * fraction
                            ab, ac = translated(a, 0 if axis == 0 else da, da if axis == 0 else 0)
                            bb, bc = translated(b, delta if axis == 0 else db, db if axis == 0 else delta)
                            plans.append(Plan(w, h, ab + bb, ac + bc + (channel,)))
        return tuple(plans)

    all_names = tuple(sorted(groups))
    return pack(all_names)


def evaluate(plan, config):
    edge = config["routing"]["edge_margin_um"]
    w, h = round(plan.width + 2 * edge, 3), round(plan.height + 2 * edge, 3)
    blocks, channels = translated(plan, edge, edge)
    placed = {name: (config["groups"][name][i], x, y) for name, i, x, y in blocks}
    spans = {}
    pins = {}
    for net, spec in config["nets"].items():
        points = []
        for name in spec["blocks"]:
            option, x, y = placed[name]
            dx, dy = option.get("access", {}).get(net, [d / 2 for d in option["size"]])
            points.append((x + dx, y + dy))
        if "edge" in spec:
            side = spec["edge"]
            mx, my = map(median, zip(*points))
            pins[net] = {"west": (0, my), "east": (w, my),
                         "south": (mx, 0), "north": (mx, h)}[side]
            points.append(pins[net])
        xs, ys = zip(*points)
        bounds = min(xs), min(ys), max(xs), max(ys)
        spans[net] = round(bounds[2] - bounds[0] + bounds[3] - bounds[1], 3)
    for option, _, _ in placed.values():
        spans.update(option.get("local_net_span_um", {}))
    for constraint in config.get("matched_routes", []):
        first, second = constraint["nets"]
        if abs(spans[first] - spans[second]) > constraint["max_span_difference_um"]:
            return None
        if first in pins and second in pins:
            if sum(abs(a - b) for a, b in zip(pins[first], pins[second])) < constraint["min_pin_separation_um"]:
                return None
    sensitive = sum(spans[net] * weight for net, weight in config["sensitive_weights"].items())
    matching = sum(option.get("matching_penalty", 0) for option, _, _ in placed.values())
    risk = sum(option.get("access_penalty", 0) for option, _, _ in placed.values())
    structures = [option["structure"] for option, _, _ in placed.values() if "structure" in option]
    contacts = [option["local_substrate_contacts"] for option, _, _ in placed.values()
                if "local_substrate_contacts" in option]
    return {
        "local_substrate_contacts": sum(len(spec["boxes"]) for spec in contacts),
        "dummy_count": sum(spec["dummy_count"] for spec in structures),
        "extracted_dummy_count": sum(dummy["electrical"] for spec in structures for dummy in spec["dummies"]),
        "guard_area_um2": round(sum(spec["guard_area_um2"] for spec in structures), 3),
        "access_area_um2": round(sum(spec["access_area_um2"] for spec in structures + contacts), 3),
        "width_um": w, "height_um": h, "area_um2": round(w * h, 3),
        "aspect_ratio": round(max(w, h) / min(w, h), 3),
        "matching_penalty": matching, "access_penalty": risk,
        "weighted_sensitive_span_um": round(sensitive, 3), "hpwl_um": spans, "pins": pins,
        "blocks": [{"group": name, "option": option, "origin": [x, y]}
                   for name, (option, x, y) in sorted(placed.items())],
        "channels": [{"layer": config["routing"]["layers"][axis], "box": [x, y, cw, ch],
                      "nets": list(nets)} for axis, x, y, cw, ch, nets in channels],
    }


def preview(candidate, output, title):
    w, h = candidate["width_um"], candidate["height_um"]
    colors = ["#9ad6c9", "#f7cd94", "#adc6f0", "#dfa9ce", "#c5d6a0"]
    elements = []

    def rect(x, y, bw, bh, color):
        elements.append(f'<rect x="{x}" y="{h-y-bh}" width="{bw}" height="{bh}" '
                        f'fill="{color}" stroke="#435363" stroke-width=".15"/>')

    def label(x, y, value, size=1.5):
        elements.append(f'<text x="{x}" y="{h-y}" font-size="{size}">{escape(value)}</text>')

    rect(0, 0, w, h, "#ffffff")
    for channel in candidate["channels"]:
        x, y, cw, ch = channel["box"]
        rect(x, y, cw, ch, "#edf0f4")
        label(x + .2, y + .5, channel["layer"], 1)
    for index, item in enumerate(candidate["blocks"]):
        option = item["option"]
        x, y = item["origin"]
        bw, bh = option["size"]
        rect(x, y, bw, bh, colors[index % len(colors)])
        well = option.get("structure", {}).get("shared_nwell")
        if well:
            wx, wy, ww, wh = well["box"]
            rect(x+wx, y+wy, ww, wh, "#dce9bd")
        for ring in option.get("structure", {}).get("rings", []):
            rx, ry, rw, rh = ring["box"]
            elements.append(f'<rect x="{x+rx}" y="{h-y-ry-rh}" width="{rw}" height="{rh}" '
                            'fill="none" stroke="#1b6557" stroke-width=".28" stroke-dasharray=".65 .35"/>')
        for cx, cy, cw, ch in option.get("local_substrate_contacts", {}).get("boxes", []):
            rect(x + cx - cw/2, y + cy - ch/2, cw, ch, "#43806f")
        label(x + .3, y + bh - 1.8, item["group"] + " " + option["name"])
        for dummy in option.get("structure", {}).get("dummies", []):
            if "contacted_size_xy_um" in dummy:
                sx, sy = dummy["center_um"]
                sw, sh = dummy["contacted_size_xy_um"]
                rect(x+sx-sw/2, y+sy-sh/2, sw, sh, "#eebd68")
        for site in option.get("sites", []):
            sx, sy, sw, sh, name = site
            rect(x + sx - sw/2, y + sy - sh/2, sw, sh, "#ffe88f" if name == "D" else "#ffffff")
            label(x + sx - min(sw/3, .6), y + sy - .35, name, 1.05)
    physical = candidate.get("physical_geometry")
    if physical:
        for shape in physical["shapes"]:
            x, y, sw, sh = shape["box"]
            rect(x, y, sw, sh, "#bb5142" if shape["net"] == "VDD" else "#3b76ae")
            if shape["layer"] == "M3":
                label(x+sw/2, y+1.2 if shape["net"] == "GND" else y-1.6,
                      f'{shape["net"]} M3', 1.1)
        for cap in physical["capacitors"]:
            x,y,cw,ch = cap["box"]
            elements.append(f'<rect x="{x}" y="{h-y-ch}" width="{cw}" height="{ch}" fill="#f3bd75" '
                            'fill-opacity=".24" stroke="#ad510d" stroke-width=".27" stroke-dasharray=".8 .4"/>')
            label(x+.5,y+ch-1.6,f'{cap["id"]} keep-out',1.25)
        for region in physical.get("restricted_regions", []):
            x,y,mw,mh = region["box"]
            elements.append(f'<rect x="{x}" y="{h-y-mh}" width="{mw}" height="{mh}" fill="none" '
                            'stroke="#6d3681" stroke-width=".29" stroke-dasharray=".8 .4"/>')
            label(x+.5,y+mh-1.4,"NLOAD precision mirror",1.3)
    for net, (x, y) in candidate["pins"].items():
        rect(x - .22, y - .22, .44, .44, "#172c40")
        lx = x - len(net) * .68 - .5 if x == w else x + .5
        label(lx, y + (.7 if y < h else -.9), net, 1.1)
    label(0, h + 1.5, title, 1.8)
    label(0, -2.6, f"{w:g} × {h:g} µm   |   shaded strips are routing reserves", 1.45)
    output.write_text(f'<svg xmlns="http://www.w3.org/2000/svg" width="1000" '
                      f'viewBox="-2 -5 {w+4} {h+10}" font-family="sans-serif" fill="#172c40">'
                      + "".join(elements) + "</svg>\n")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("constraints", type=Path)
    parser.add_argument("--out-root", type=Path, default=Path("work/layout/floorplan-exploration"))
    args = parser.parse_args()
    source = args.constraints.read_bytes()
    config = json.loads(source)
    if config["version"] != 1:
        raise ValueError("Unsupported exploration constraint version")
    if "schematic" in config:
        schematic = Path(config["schematic"])
        if sha256(schematic.read_bytes()).hexdigest() != config["schematic_sha256"]:
            raise ValueError(f"{schematic} changed. Review the block library against its new geometry.")
    policies = config.get("physical_structures", {}).get("policies", [])
    args.out_root.mkdir(parents=True, exist_ok=True)
    out = Path(mkdtemp(prefix="run-", dir=args.out_root))
    reports = {}
    for policy in policies or [None]:
        planned = guarded_options(config, policy) if policy else config
        target = out / policy["name"] if policy else out
        target.mkdir(exist_ok=True)
        reports[policy["name"] if policy else "baseline"] = run_case(planned, target)
    report = next(iter(reports.values())) if not policies else {"policies": reports}
    if policies:
        write_comparison(out, reports)
    report["constraints_sha256"] = sha256(source).hexdigest()
    (out / "results.json").write_text(json.dumps(report, indent=2) + "\n")
    (out / "constraints.json").write_bytes(source)
    print(out)


def write_comparison(out, reports):
    fields = ("policy", "max_height_um", "selection", "width_um", "height_um", "area_um2",
              "dummy_count", "extracted_dummy_count", "guard_area_um2", "access_area_um2",
              "matrices_active_to_outer", "tap_review_groups", "preview")
    with (out / "comparison.csv").open("w", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=fields)
        writer.writeheader()
        for policy, report in reports.items():
            for case in report["cases"]:
                height = case["max_height_um"]
                context = {"policy": policy, "max_height_um": height}
                if not case["best"]:
                    writer.writerow(dict(context, selection="infeasible in this search"))
                    continue
                alternatives = [("best height-only", case["best"][0], f"height-{height}.svg")]
                if "best_within_reference_width" in case:
                    alternatives.append(("best within reference width", case["best_within_reference_width"],
                                         f"height-{height}-reference-width.svg"))
                for selection, candidate, filename in alternatives:
                    matrices = []
                    tap_review = []
                    for block in candidate["blocks"]:
                        structure = block["option"].get("structure")
                        if structure is None:
                            continue
                        group = block["group"]
                        active, outer = ("x".join(map(str, structure[key]))
                                         for key in ("active_matrix", "outer_matrix"))
                        matrices.append(f"{group} {active} to {outer} ({structure['dummy_count']} D)")
                        if structure["tap_screen"] == "review":
                            tap_review.append(group)
                    writer.writerow(dict(context, selection=selection,
                                         matrices_active_to_outer=" | ".join(matrices),
                                         tap_review_groups=" | ".join(tap_review),
                                         preview=f"{policy}/{filename}",
                                         **{key: candidate[key] for key in fields if key in candidate}))


def run_case(config, out):
    plans = search(config)
    results = [row for plan in plans if (row := evaluate(plan, config)) is not None]

    def score(row):
        m = config["ranking"]
        return (row["area_um2"] + m["aspect"] * (row["aspect_ratio"] - 1) +
                m["matching"] * row["matching_penalty"] + m["access"] * row["access_penalty"] +
                m["sensitive_span"] * row["weighted_sensitive_span_um"])

    for row in results:
        row["score"] = round(score(row), 4)
    results.sort(key=lambda row: (row["score"], row["area_um2"], row["height_um"]))
    cases = []
    finalists = []
    width_finalists = []
    for height in config["heights_um"]:
        fits = [row for row in results if row["height_um"] <= height]
        case = {"max_height_um": height, "feasible_count": len(fits), "best": fits[:1]}
        if fits:
            if fits[0] not in finalists:
                finalists.append(fits[0])
            reference_width = config.get("reference_width_um")
            if reference_width:
                within_width = [row for row in fits if row["width_um"] <= reference_width]
                case["within_reference_width_count"] = len(within_width)
                if within_width and within_width[0] not in width_finalists:
                    width_finalists.append(within_width[0])
                if within_width and within_width[0] != fits[0]:
                    case["best_within_reference_width"] = within_width[0]
                    preview(within_width[0], out / f"height-{height}-reference-width.svg",
                            f"{config['cell']} · {height} µm height / {reference_width} µm width")
            case["minimum_area"] = min(fits, key=lambda row: row["area_um2"])
            preview(fits[0], out / f"height-{height}.svg", f"{config['cell']} · {height} µm height limit")
        cases.append(case)
    finalists.sort(key=lambda row: row["score"])
    width_finalists.sort(key=lambda row: row["score"])
    review = (width_finalists or finalists)[:2]
    for index, row in enumerate(review, 1):
        preview(row, out / f"review-{index}.svg", f"{config['cell']} · review option {index}")
    return {"physical_policy": config.get("physical_policy"), "raw_candidate_count": len(plans), "candidate_count": len(results),
              "cases": cases, "ranked_height_winners": finalists,
              "ranked_reference_width_winners": width_finalists, "recommended": review}


if __name__ == "__main__":
    main()
