"""Measure contacted MOS primitives, repack the shortlist, and stage LVS intent."""

import argparse
from hashlib import sha256
from itertools import product
import json
import os
from pathlib import Path
from tempfile import mkdtemp

from eda_tools import execute_magic
from explore_floorplans import evaluate, preview, search
from explore_ota_adjacency import prepare, rank, terminal_objectives
from floorplan_structures import primitive_key
from ota_devices import mos_access, rectangles
from ota_full import write_reference
from schematic_input import SCHEMATIC, SCRIPTS, export_ota, inventory


def measure_primitives(out, base):
    """Emit isolated contacted MOS only and measure their non-well bounds."""
    tech = json.loads(Path(base["physical_structures"]["technology_adapter"]).read_text())
    minimum = tech["dummy_mos_01v8_minimum"]
    requests = set()
    for block, profile in base["physical_structures"]["groups"].items():
        model = profile["model"]
        for option in base["groups"][block]:
            turned = "R90" in option["name"]
            for _, _, sx, sy, _ in option["sites"]:
                w, l = (sx, sy) if turned else (sy, sx)
                requests.update((model, width, length) for width, length in
                                product((w, minimum["w_um"]), (l, minimum["l_um"])))
    units = {f"dummy_primitive_{i:02}": values for i, values in enumerate(sorted(requests), 1)}
    commands = [f"source {{{SCRIPTS / 'mirror_magic.tcl'}}}"]
    for name, (model, w, l) in units.items():
        commands.extend((f"load {name}", f"draw_device {model} "
                         f"{{w {w:g} l {l:g} doports 0 guard 0 m 1 nf 1 polycov 50 viagate 50}}",
                         "property FIXED_BBOX {}", f"save {name}"))
    execute_magic(out, "dummy_primitives", commands, Path(os.environ["PDKPATH"]))
    measured = {}
    geometry = {}
    grid = tech["grid_um"]
    for name, (model, w, l) in units.items():
        shapes = rectangles(out / f"{name}.mag")
        channel, = shapes["pmos" if "__pfet" in model else "nmos"]
        x0, y0, x1, y1 = channel
        if abs((x1-x0)*grid-l) > 1e-8 or abs((y1-y0)*grid-w) > 1e-8:
            raise ValueError(f"{name} channel differs from the requested W/L")
        if any((x0+x1, y0+y1)):
            raise ValueError(f"{name} channel is off center")
        access = mos_access(shapes)
        paint = [rect for layer, rects in shapes.items() if layer not in {"nwell", "pwell"}
                 for rect in rects]
        bounds = [round(max(abs(rect[i]) for rect in paint for i in (axis, axis+2))*grid, 3)
                  for axis in (0, 1)]
        key = primitive_key(model, w, l)
        measured[key] = bounds
        geometry[key] = {"cell": name, "exact_channel_wl_um": [w, l],
                         "contacted_half_extents_xy_um": bounds,
                         "local_m1_dgs_access_um": [[x*grid, y*grid] for x, y in access]}
    (out / "primitive_measurements.json").write_text(json.dumps(geometry, indent=2) + "\n")
    return measured


def augmented_reference(out, functional, config, candidate, circuit):
    lines = functional.read_text().splitlines()
    if not lines[0].lower().startswith(".subckt ") or lines[-1].lower().split()[0] != ".ends":
        raise ValueError("Expected the standalone normalized functional reference")
    functional_names = {line.split()[0].casefold() for line in lines[1:-1]}
    records = []
    for block in candidate["blocks"]:
        group = block["group"]
        structure = block["option"].get("structure")
        if structure is None:
            continue
        model, dgsb = structure["model"], structure["dummy_dgsb"]
        expected = [config["body_domains"][group]]*4
        if dgsb != expected:
            raise ValueError(f"Unexpected {group} dummy terminal assignment")
        if not any(item["model"] == model and item["nets"][-1] == dgsb[-1]
                   for item in circuit.values()):
            raise ValueError(f"Unknown dummy model and domain for {group}")
        for dummy in structure["dummies"]:
            name = f"XDU_{group}_{dummy['id']}"
            if not dummy["electrical"] or name.casefold() in functional_names:
                raise ValueError(f"Invalid dummy reference entry {name}")
            functional_names.add(name.casefold())
            center = [round(x+d, 3) for x, d in zip(block["origin"], dummy["center_um"])]
            records.append(dict(dummy, instance=name, group=group, model=model, dgsb=dgsb,
                                ip_center_um=center, nf=1, units=1))
    inserted = [f"{d['instance']} {' '.join(d['dgsb'])} {d['model']} "
                f"l={d['l_um']:g} w={d['w_um']:g} nf=1" for d in records]
    path = out / "reference_with_dummies.spice"
    path.write_text("\n".join([*lines[:-1], *inserted, lines[-1], ""]))
    manifest = {"version": 1, "dummy_approval": config["policy"]["approval"],
                "functional_reference_sha256": sha256(functional.read_bytes()).hexdigest(),
                "schematic_sha256": sha256(SCHEMATIC.read_bytes()).hexdigest(),
                "augmented_reference_sha256": sha256(path.read_bytes()).hexdigest(),
                "dummies": records}
    (out / "dummy_manifest.json").write_text(json.dumps(manifest, indent=2) + "\n")
    assert len(records) == candidate["extracted_dummy_count"]


def repack(base, intent, policy, source, settings):
    planned = prepare(base, intent, policy)
    old_options = {b["group"]: b["option"]["name"] for b in source["blocks"]}
    for group in ("PDIFF", "NLOAD", "PTAIL"):
        target = old_options[group].replace(" physical", "")
        planned["groups"][group] = [o for o in planned["groups"][group]
                                    if o["name"].replace(" physical", "") == target]
        if len(planned["groups"][group]) != 1:
            raise ValueError(f"Ambiguous source block {group}: {target}")
    winners = {}
    for plan in search(planned):
        row = evaluate(plan, planned)
        if row is None:
            continue
        row = terminal_objectives(row, intent)
        row["score"] = rank(row, intent["ranking"])
        for limit in (settings["height_review_target_um"], settings["maximum_search_height_um"]):
            if row["height_um"] <= limit and (limit not in winners or row["score"] < winners[limit]["score"]):
                winners[limit] = row
    return winners


def geometry_record(row):
    return {item["group"]: item["option"]["size"] for item in row["blocks"]}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("constraints", type=Path)
    args = parser.parse_args()
    settings = json.loads(args.constraints.read_bytes())
    intent = json.loads(Path(settings["historical_intent"]).read_bytes())
    base = json.loads(Path(intent["base_constraints"]).read_bytes())
    if sha256(SCHEMATIC.read_bytes()).hexdigest() != base["schematic_sha256"]:
        raise ValueError("Frozen schematic hash mismatch")
    old = json.loads(Path(settings["shortlist"]).read_bytes())["recommended"]
    limit = settings["height_review_target_um"]
    maximum = settings["maximum_search_height_um"]
    intent["heights_um"] = [limit, maximum]
    root = Path("work/layout/floorplan-exploration").resolve()
    root.mkdir(exist_ok=True, parents=True)
    out = Path(mkdtemp(prefix="connected-mos-", dir=root))
    primitives = measure_primitives(out, base)
    ports, devices = inventory(export_ota(out))
    write_reference(out, base["cell"], ports, devices)
    functional = out / "reference.spice"
    policy = dict(settings["policy"], primitive_extents_um=primitives)
    reviewed = []
    for i, source in enumerate(old, 1):
        estimates = repack(base, intent, policy, source, settings)
        row = estimates.get(limit, estimates.get(maximum))
        if row is None:
            raise RuntimeError(f"No candidate {i} fit under the search ceiling {maximum} µm")
        baseline = repack(base, intent, dict(policy, placement="none"), source, settings)[maximum]
        replicas = repack(base, intent, dict(policy, replica=True), source, settings)[maximum]
        # Compare group envelopes independently of where the global packing moved them.
        blocks = geometry_record(row)
        row["same_group_dummy_envelope_increase_um2"] = {
            group: round(w*h - bw*bh, 3) for group, (w,h) in blocks.items() if group != "MILLER"
            for bw,bh in [geometry_record(baseline)[group]]}
        row["replica_group_envelopes_um"] = geometry_record(replicas)
        row["no_dummy_group_envelopes_um"] = geometry_record(baseline)
        row["archived_shortlist_index"] = i
        row["fits_height_review_target"] = limit in estimates
        row["best_under_search_ceiling"] = {k: estimates[maximum][k] for k in
                                              ("width_um", "height_um", "area_um2", "score")}
        target = out / f"candidate-{i}"
        target.mkdir()
        preview(row, target / "floorplan.svg", f"OTA candidate {i} · {row['pdiff_matrix']} · contacted perimeter MOS")
        if estimates[maximum] is not row:
            taller = target / "taller-alternative"
            taller.mkdir()
            preview(estimates[maximum], taller / "floorplan.svg", f"OTA candidate {i} · taller alternative")
            augmented_reference(taller, functional, settings, estimates[maximum], devices)
        augmented_reference(target, functional, settings, row, devices)
        reviewed.append(row)
    report = {"constraints_sha256": sha256(args.constraints.read_bytes()).hexdigest(),
              "baseline_shortlist_sha256": sha256(Path(settings["shortlist"]).read_bytes()).hexdigest(),
              "status": "placement review; no integrated extraction or LVS", "candidates": reviewed}
    (out / "results.json").write_text(json.dumps(report, indent=2) + "\n")
    (out / "constraints.json").write_bytes(args.constraints.read_bytes())
    print(out)


if __name__ == "__main__":
    main()
