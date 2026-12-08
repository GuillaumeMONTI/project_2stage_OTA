"""Placement-only OTA search using guarded blocks and terminal proximity."""

import argparse
from copy import deepcopy
from hashlib import sha256
import json
from pathlib import Path
from statistics import mean
from tempfile import mkdtemp

from explore_floorplans import evaluate, preview, search
from floorplan_structures import guarded_options
from matching_array import build_pattern


def input_option(pattern, pitch, turned):
    """Build a centered 24-site matrix from an explicitly checked pattern."""
    rows, cols = len(pattern), len(pattern[0])
    pattern = build_pattern({"rows": rows, "columns": cols, "pattern": pattern,
                             "dummy": {"style": "none", "rings": 0}})
    if sum(row.count("A") for row in pattern) != 12 or rows * cols != 24:
        raise ValueError("The OTA requires two twelve-unit banks")
    px, py = pitch
    width, height = (cols - 1)*px + 6.94, (rows - 1)*py + 14
    sites = [[round(width/2 + (c-(cols-1)/2)*px, 3),
              round(height/2 + ((rows-1)/2-r)*py, 3), 1.0, 7.4, role]
             for r, row in enumerate(pattern) for c, role in enumerate(row)]
    access = {"out_s1": [width-.8, 1.3], "vdiode_n": [width-.8, height-1.3],
              "Vin_N": [.8, height-1.3], "Vin_P": [.8, 1.3]}
    if turned:
        sites = [[round(height-y, 3), x, sy, sx, role] for x, y, sx, sy, role in sites]
        access = {net: [round(height-y, 3), x] for net, (x, y) in access.items()}
        width, height = height, width
    physical = [cols, rows] if turned else [rows, cols]
    return {"name": f"{physical[0]}x{physical[1]} {'R90' if turned else 'R0'}",
            "size": [width, height], "sites": sites, "access": access,
            "matrix": pattern, "native_shape": [rows, cols], "turned": turned,
            "access_penalty": int(turned), "matching_penalty": int(min(rows, cols) == 2)}


def prepare(base, intent, policy):
    config = deepcopy(base)
    config.pop("reference_width_um", None)
    config.pop("max_width_um", None)
    config["heights_um"] = intent["heights_um"]
    config["top_cut_alignments"] = intent["top_cut_alignments"]
    patterns = intent["patterns"]
    pitch = intent["input_pitch_um"]
    config["groups"]["PDIFF"] = [input_option(matrix, pitch, turned)
                                for pattern in patterns
                                for matrix in (pattern, ["".join(col) for col in zip(*pattern)])
                                for turned in (False, True)]
    config["groups"]["MILLER"].extend(intent["miller_alternatives"])
    config = guarded_options(config, policy)
    for option in config["groups"]["PDIFF"]:
        if option.get("turned"):
            dx, dy = intent["turned_input_reserve_um"]
            old_w, old_h = option["size"]
            option["size"] = [round(old_w + dx, 3), round(old_h + dy, 3)]
            option["sites"] = [[x+dx, y+dy, w, h, role] for x, y, w, h, role in option["sites"]]
            for ring in option["structure"]["rings"]:
                x, y, w, h = ring["box"]
                ring["box"] = [x+dx, y+dy, w, h]
            for dummy in option["structure"]["dummies"]:
                x, y = dummy["center_um"]
                dummy["center_um"] = [x+dx, y+dy]
            option["structure"]["access_area_um2"] += dx*old_h + dy*(old_w+dx)
            option["access"] = {net: [x+dx, y+dy] for net, (x, y) in option["access"].items()}
            # Bring both equalized input escapes to distinct west portals.
            # Charge the difference to the pre-equalization local span.
            access = option["access"]
            pairs = [(net, access[net]) for net in ("Vin_N", "Vin_P")]
            midpoint = max(2.8, mean(p[1] for _, p in pairs))
            relocated = []
            for (net, old), offset in zip(pairs, (2.0, -2.0)):
                new = [.8, midpoint + offset]
                relocated.append(distance(old, new))
                access[net] = new
            option["equalized_input_extension_um"] = round(max(relocated), 3)
    return config


def distance(a, b):
    return sum(abs(x-y) for x, y in zip(a, b))


def hpwl(points):
    return sum(max(axis)-min(axis) for axis in zip(*points))


def terminal_objectives(row, intent, honor_vout_pin=False):
    blocks = {item["group"]: item for item in row["blocks"]}

    def global_point(group, local):
        return tuple(v + d for v, d in zip(local, blocks[group]["origin"]))

    def portal(group, net):
        return global_point(group, blocks[group]["option"]["access"][net])

    def sites(group, role):
        return [s[:4] for s in blocks[group]["option"]["sites"] if s[4] == role]

    def mos(group, role, terminal):
        turned = "R90" in blocks[group]["option"]["name"]
        offset = intent["mos_access_offsets_um"][group][role][terminal]
        dx, dy = (-offset[1], offset[0]) if turned else offset
        return [global_point(group, (x+dx, y+dy)) for x, y, _, _ in sites(group, role)]

    pair_out = portal("PDIFF", "out_s1")
    pair_ref = portal("PDIFF", "vdiode_n")
    n0, = mos("NLOAD", "0", "D")
    n1, = mos("NLOAD", "1", "D")
    n2_gate = mos("NLOAD", "2", "G")
    n2_drain = mos("NLOAD", "2", "D")
    gates = mos("NLOAD", "0", "G") + mos("NLOAD", "1", "G")
    tail = tuple(map(mean, zip(*mos("PTAIL", "2", "D"))))
    cap_top = portal("MILLER", "out_s1")
    cx, cy, cw, ch = sites("MILLER", "C")[0]
    rx, ry, rw, rh = sites("MILLER", "R")[0]
    res_ends = ((rx, ry-rh/2+1.15), (rx, ry+rh/2-1.15)) if rh > rw else (
        (rx-rw/2+1.15, ry), (rx+rw/2-1.15, ry))
    # MIM bottom access is a vertical landing along the right side.
    cap_bottom_x = cx + cw/2 - .8
    res_out, res_net1 = res_ends
    cap_bottom = (cap_bottom_x, min(max(res_net1[1], cy-ch/2+.8), cy+ch/2-.8))
    passive = blocks["MILLER"]["option"].get("optimized_passives")
    if passive:
        ox,oy = passive["res_output_offset_um"]
        res_out = (rx+ox,ry+oy)
    R_out = global_point("MILLER", res_out)
    vout_pin = row["pins"]["Vout"] if honor_vout_pin else (
        row["width_um"], mean(p[1] for p in [*n2_drain, tail, R_out]))
    row["pins"]["Vout"] = vout_pin
    links = {
        "pair_to_mirror_out": distance(pair_out, n1),
        "pair_to_mirror_diode": distance(pair_ref, n0),
        "mirror_to_second_stage": max(distance(n1, point) for point in n2_gate),
        "mirror_to_miller": distance(n1, cap_top),
        "second_stage_to_miller": min(distance(point, R_out) for point in n2_drain),
        "net1": passive["net1_span_um"] if passive else distance(cap_bottom, res_net1),
        "out_s1_hpwl": hpwl([pair_out, n1, *n2_gate, cap_top]),
        "vdiode_n_hpwl": hpwl([pair_ref, n0, *gates]),
        "vout_hpwl": hpwl([*n2_drain, tail, R_out, vout_pin]),
    }
    # Count unavoidable unrelated-block crossings among the two single-elbow paths.
    boxes = {g: (*b["origin"], *b["option"]["size"]) for g, b in blocks.items()}

    def crossing(a, b, owners):
        def blocked(p, q):
            for name, (x, y, w, h) in boxes.items():
                if name in owners:
                    continue
                if p[0] == q[0] and x < p[0] < x+w and min(p[1], q[1]) < y+h and max(p[1], q[1]) > y:
                    return True
                if p[1] == q[1] and y < p[1] < y+h and min(p[0], q[0]) < x+w and max(p[0], q[0]) > x:
                    return True
            return False
        return all(blocked(a, elbow) or blocked(elbow, b)
                   for elbow in ((a[0], b[1]), (b[0], a[1])))

    row["blocked_critical_links"] = sum(
        crossing(a, b, owners) for a, b, owners in (
            (pair_out, n1, {"PDIFF", "NLOAD"}), (pair_ref, n0, {"PDIFF", "NLOAD"}),
            (n1, cap_top, {"NLOAD", "MILLER"}), (n2_drain[0], R_out, {"NLOAD", "MILLER"})))
    row["terminal_estimates_um"] = {key: round(value, 3) for key, value in links.items()}
    row["input_escape_um_per_input"] = blocks["PDIFF"]["option"].get("equalized_input_extension_um", 0)
    row["unused_area_um2"] = round(max(0, row["area_um2"] -
        sum(w*h for _, _, w, h in boxes.values()) -
        sum(c["box"][2]*c["box"][3] for c in row["channels"] if c["nets"])), 3)
    row["pdiff_matrix"] = blocks["PDIFF"]["option"]["name"]
    row["edge_for_pdiff"] = "west" if blocks["PDIFF"]["origin"][0] < 1 else "interior"
    row["tap_review_groups"] = [g for g, b in blocks.items()
                               if b["option"].get("structure", {}).get("tap_screen") == "review"]
    return row


def rank(row, weights):
    return round(
        weights["area"] * row["area_um2"] + weights["aspect"] * (row["aspect_ratio"] - 1) +
        weights["unused"] * row["unused_area_um2"] + weights["matching"] * row["matching_penalty"] +
        weights["access"] * row["access_penalty"] + weights["input_escape"] * row["input_escape_um_per_input"] +
        weights["blocked"] * row["blocked_critical_links"] + weights["tap_review"] * len(row["tap_review_groups"]) +
        sum(weights["terminals"][name] * length for name, length in row["terminal_estimates_um"].items()), 3)


def review_candidates(rows, families):
    chosen = []
    for family in families:
        candidates = [row for row in rows
                      if row["pdiff_matrix"] in family and row["policy"].endswith("poly")]
        if candidates:
            # Prefer a ring-only candidate, but preserve an explicit
            # conditional review option when the family triggers tap review.
            chosen.append(min(candidates, key=lambda row: (bool(row["tap_review_groups"]), row["score"])))
    return sorted(chosen, key=lambda row: row["score"])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("intent", type=Path)
    args = parser.parse_args()
    source = args.intent.read_bytes()
    intent = json.loads(source)
    base_source = Path(intent["base_constraints"]).read_bytes()
    base = json.loads(base_source)
    if sha256(Path(base["schematic"]).read_bytes()).hexdigest() != base["schematic_sha256"]:
        raise ValueError("Frozen schematic hash mismatch")
    root = Path("work/layout/floorplan-exploration")
    root.mkdir(parents=True, exist_ok=True)
    out = Path(mkdtemp(prefix="adjacency-", dir=root))
    report = {"intent_sha256": sha256(source).hexdigest(),
              "base_sha256": sha256(base_source).hexdigest(), "policies": {}}
    cases = {}
    alternatives = {}
    for policy in intent["policies"]:
        config = prepare(base, intent, policy)
        minima = {}
        matrices = sorted({option["name"] for option in config["groups"]["PDIFF"]})
        for plan in search(config):
            result = evaluate(plan, config)
            if result is None:
                continue
            row = terminal_objectives(result, intent)
            row["policy"] = policy["name"]
            row["score"] = rank(row, intent["ranking"])
            for height in intent["heights_um"]:
                if row["height_um"] > height:
                    continue
                key = (height, row["pdiff_matrix"])
                if key not in minima or row["score"] < minima[key]["score"]:
                    minima[key] = row
                mode = (height, row["pdiff_matrix"], row["edge_for_pdiff"], policy["name"])
                if mode not in alternatives or row["score"] < alternatives[mode]["score"]:
                    alternatives[mode] = row
                if height not in cases or row["score"] < cases[height]["score"]:
                    cases[height] = row
        report["policies"][policy["name"]] = [
            {"height_cap_um": h, "matrix": matrix, "candidate": minima.get((h, matrix))}
            for h in intent["heights_um"] for matrix in matrices]
    report["best_by_height"] = cases
    ranked = sorted(alternatives.values(), key=lambda row: row["score"])
    distinct = {}
    for row in ranked:
        fingerprint = (row["policy"], row["pdiff_matrix"], row["width_um"], row["height_um"],
                       tuple((b["group"], b["option"]["name"], tuple(b["origin"])) for b in row["blocks"]))
        distinct.setdefault(fingerprint, row)
    report["ranked_distinct"] = list(distinct.values())
    chosen = review_candidates(distinct.values(), intent["review_families"])
    report["recommended"] = chosen
    for i, row in enumerate(chosen, 1):
        preview(row, out / f"review-{i}.svg", f"OTA placement · {row['pdiff_matrix']} · {row['policy']}")
    for height, row in cases.items():
        preview(row, out / f"height-{height}.svg", f"OTA placement · {height} µm height cap")
    (out / "results.json").write_text(json.dumps(report, indent=2) + "\n")
    (out / "intent.json").write_bytes(source)
    (out / "base_constraints.json").write_bytes(base_source)
    print(out)


if __name__ == "__main__":
    main()
