"""Assemble and verify a single-cell OTA from its schematic inventory."""

from collections import Counter, defaultdict
from copy import deepcopy
from decimal import Decimal
import json
import re
import shlex
import shutil

import klayout.db as db

from compare_mirror import extracted_capacitance
from eda_tools import execute_magic, verify_gds_drc, verify_magic_lvs
from ota_devices import make_devices
from ota_routes import plan_full
from schematic_input import SCRIPTS, parameters, statements
from verified_run import publish


def write_reference(run, cell, ports, devices):
    lines = [f".subckt {cell} {' '.join(ports)}"]
    for name, item in devices.items():
        spec = item["parameters"]
        count = int(spec.get("mult", spec.get("mf", "1")))
        props = {k: v for k,v in spec.items() if k in {"w", "l", "nf"}}
        fields = " ".join(f"{key}={value}" for key,value in props.items())
        nets = " ".join(item["nets"])
        lines.extend(f"X{name}_{i+1} {nets} {item['model']} {fields}" for i in range(count))
    (run / "reference.spice").write_text("\n".join([*lines, f".ends {cell}", ""]))


def verify_unit_properties(run, cell, ports, extracted="extracted.spice", canonicalize=lambda net: net,
                           reference="reference.spice"):
    def signature(path):
        counts = Counter()
        lines = statements(path)
        subckt = next(line.split() for line in lines if line.lower().startswith(".subckt "))
        if subckt[1:] != [cell, *ports]:
            raise RuntimeError(f"Pin order mismatch in {path}")
        for line in lines:
            if not line.startswith("X"):
                continue
            fields = line.split()
            i = next(i for i,f in enumerate(fields) if f.startswith("sky130_fd_pr__"))
            model = fields[i]
            nets = [canonicalize(n) for n in fields[1:i]] if path.name == extracted else fields[1:i]
            props = parameters(fields[i+1:])
            if any(Decimal(props.get(k, 1)) != 1 for k in ("nf", "mult", "m", "mf")):
                raise RuntimeError(f"Unexpected reduced or segmented device in {path}: {line}")
            if "fet_01v8" in model:
                nd, ng, ns, nb = nets
                nets = [*sorted((nd, ns)), ng, nb]
            elif "res_xhigh_po" in model:
                nets = [*sorted(nets[:2]), nets[2]]
                props.pop("w", None)  # The fixed width is encoded by the primitive class.
            counts[(model, tuple(nets), tuple((k, Decimal(props[k])) for k in ("w", "l") if k in props))] += 1
        return counts
    expected = signature(run / reference)
    actual = signature(run / extracted)
    if expected != actual:
        raise RuntimeError(f"Unmerged device properties differ. Expected {expected-actual}, found {actual-expected}")
    return sum(actual.values())


def check_physical(run, cell, inventory, sites, tech):
    scale = Decimal(str(tech["grid_um"]))
    expected = {tuple(xy): inventory[name] for name, xy in sites}
    actual = set()
    report = []
    for line in statements(run / f"{cell}.ext"):
        if not line.startswith("device msubckt "):
            continue
        fields = shlex.split(line)
        p = parameters(fields[7:9])
        w, length = int(p["w"]), int(p["l"])
        xy = (int(fields[3])+length//2, int(fields[4])+w//2)
        item = expected.get(xy)
        if item is None or xy in actual:
            raise RuntimeError(f"Unexpected raw MOS center {xy}")
        d, g, s, b = item["nets"]
        if (fields[2] != item["model"] or sorted((fields[13],fields[16])) != sorted((d,s))
                or (fields[10],fields[9]) != (g,b)
                or (w*scale,length*scale) != tuple(Decimal(item["parameters"][k]) for k in ("w","l"))):
            raise RuntimeError(f"Raw MOS property/connection mismatch at {xy}: {line}")
        actual.add(xy)
        report.append(f"{fields[2]} W={w*scale} L={length*scale} µm (one raw channel) "
                      f"center={xy[0]*scale},{xy[1]*scale} µm D/G/S/B={d} {g} {s} {b}")
    if actual != set(expected):
        raise RuntimeError(f"Raw MOS count {len(actual)} differs from {len(expected)}")
    layout = db.Layout()
    layout.read(str(run / f"{cell}.gds"))
    top = layout.cell(cell)
    if list(top.each_inst()):
        raise RuntimeError("Unexpected physical subcells in unified OTA")
    wells = list(db.Region(top.begin_shapes_rec(layout.layer(64,20))).merged().each())
    if len(wells) != 2:
        raise RuntimeError("Expected two independent N-well regions")
    bias = {}
    factor = scale / Decimal(str(layout.dbu))
    for xy, item in expected.items():
        location = db.Point(*(int(v*factor) for v in xy))
        found = [i for i,w in enumerate(wells) if w.inside(location)]
        bulk = item["nets"][3]
        if bulk == "GND":
            if found:
                raise RuntimeError("NMOS center intersects an N-well")
        elif len(found) != 1 or bias.setdefault(found[0],bulk) != bulk:
            raise RuntimeError("Incorrect physical well allocation")
    if set(bias.values()) != {"VDD","VCM"}:
        raise RuntimeError("Missing electrically identified PMOS well")
    box = top.bbox()
    return report, (box.width()*layout.dbu,box.height()*layout.dbu)


def build_candidate(run, cfg, tech, pdk, inventory, ports, array, pm, primitives):
    cell = cfg["cell"]
    geometry, sites, metrics, matched, conflicts = plan_full(cfg, tech, inventory, ports, array, pm, primitives)
    (run / "routing.json").write_text(json.dumps({
        "sites_grid": sites, "global": metrics, "pdiff_local": matched,
        "predicted_m3_conflicts": conflicts,
    }, indent=2) + "\n")
    write_reference(run, cell, ports, inventory)
    commands = [f"source {{{SCRIPTS / 'mirror_magic.tcl'}}}", f"set grid_um {tech['grid_um']}", f"load {cell}"]
    execute_magic(run, "layout", [*commands, *geometry, f"verify_and_export {cell}"], pdk)
    failures = []
    for verify in (lambda: verify_gds_drc(run, cell, tech, pdk),
                   lambda: verify_magic_lvs(run, cell, pdk),
                   lambda: verify_unit_properties(run, cell, ports)):
        try:
            verify()
        except RuntimeError as err:
            failures.append(str(err))
    if failures:
        raise RuntimeError("\n".join(failures))
    if conflicts:
        raise RuntimeError(f"M3 channel reservations conflict: {conflicts}")
    raw, bounds = check_physical(run, cell, inventory, sites, tech)
    if any(v > limit + 1e-6 for v,limit in zip(bounds,cfg["envelope_um"],strict=True)):
        raise RuntimeError(f"GDS exceeds configured envelope: {bounds}")
    for a,b in cfg["routing_intent"]["symmetric_nets"]:
        if metrics[a] != metrics[b] or matched[a] != matched[b]:
            raise RuntimeError(f"Route length, width, or via imbalance on {a}/{b}")
    parasitics = {}
    for net in ("Vin_N","Vin_P","vdiode_n","out_s1","VCM","Vout"):
        shunt, coupling = extracted_capacitance(run / f"{cell}.ext", net)
        parasitics[net] = {"shunt_ff": float(shunt), "coupling_ff": {n:float(c) for n,c in coupling.items()},
                           "sum_ff": float(shunt+sum(coupling.values()))}
        limit = cfg["routing_intent"]["sensitive_nodes"].get(net, {}).get("max_added_capacitance_ff")
        if limit is not None and parasitics[net]["sum_ff"] > limit:
            raise RuntimeError(f"{net} exceeds capacitance budget {limit} fF")
    (run / "verification.txt").write_text("\n".join([
        "Magic drc(full): 0 errors", "KLayout SKY130A GDS DRC: 0 markers",
        "Netgen LVS: circuits match uniquely", "38 unmerged devices match the original topology and properties.",
        "36 raw MOS channels, two distinct N-wells, six physical ports.", *raw, "",
    ]))
    groups = defaultdict(list)
    for name, point in sites:
        groups[name].append(point)
    centroids = {name: [sum(v)/len(points) for v in zip(*points,strict=True)]
                 for name,points in groups.items()}
    if centroids["PDIFF_N"] != centroids["PDIFF_P"]:
        raise RuntimeError("The input device group centroids differ")
    if centroids["NLOAD_0"][0] != centroids["NLOAD_1"][0]:
        raise RuntimeError("The matched NMOS mirror devices are not column aligned")
    expected_tail = [(a+b)/2 for a,b in zip(centroids["PTAIL_0"],centroids["PTAIL_1"],strict=True)]
    if centroids["PTAIL_2"] != expected_tail:
        raise RuntimeError("PTAIL output units are not centered about the two reference units")
    centroid_um = {name: [v * tech["grid_um"] for v in point] for name,point in centroids.items()}
    summary = {"bounds_um": bounds, "area_um2": bounds[0]*bounds[1], "parasitics": parasitics,
               "centroids_um": centroid_um}
    (run / "measurements.json").write_text(json.dumps(summary,indent=2)+"\n")
    return summary


def compact_config(cfg, candidate):
    trial = deepcopy(cfg)
    w, h = trial["envelope_um"]
    new_w,new_h = candidate["envelope_um"]
    for pin in trial["top_pin_access_um"].values():
        if pin[0] == w:
            pin[0] = new_w
        if pin[1] == h:
            pin[1] = new_h
    trial["envelope_um"] = [new_w,new_h]
    rules = trial["implementation"]
    dn,dp,dc = candidate["x_shifts_um"]
    for site in rules["nload_sites_um"]:
        site[1] += dn
    rules["nload_ring_um"][0] += dn
    for key in ("ptail_center_um","ptail_ring_um"):
        rules[key][0] += dp
    for key in ("capacitor_center_um","resistor_center_um"):
        rules[key][0] += dc
    if dc:
        boundary = rules["capacitor_center_um"][0] - 11.5
        trial["groups"]["COMPENSATION"]["region_um"] = [boundary, 3, new_w-1, new_h-1]
        trial["groups"]["PTAIL"]["region_um"][2:] = [boundary,new_h-2]
        trial["groups"]["NLOAD"]["region_um"][2] = boundary
    return trial


def extract_rc(run, cell, pdk, settings):
    execute_magic(run, "distributed_rc", [
        f"load {cell}", "ext2spice lvs", "ext2spice merge none",
        f"extresist threshold {settings['threshold_milliohms']}",
        f"extresist minres {settings['minimum_milliohms']}",
        f"extresist mindelay {settings['minimum_delay_ps']}",
        "extract do coupling", "extract do resistance", "extract do unique", "extract all",
        "ext2spice extresist on", "ext2spice cthresh 0", "ext2spice -o distributed_rc.spice",
    ], pdk)
    lines = statements(run / "distributed_rc.spice")
    resistors = [line for line in lines if re.match(r"^R\S+\s", line, re.I)]
    coupling = [line for line in lines if re.match(r"^C\S+\s",line,re.I)
                and len(line.split()) >= 4 and line.split()[2] not in {"0","GND"}]
    if not resistors or not coupling:
        raise RuntimeError("Distributed RC output lacks actual resistance or coupling elements")
    split = sorted({n.split(".")[0] for line in resistors for n in line.split()[1:3]
                    if re.search(r"\.[nt]\d+$",n)})
    if not split:
        raise RuntimeError("Distributed RC output lacks split interconnect nodes")
    return {"series_resistors": len(resistors), "coupling_capacitors": len(coupling),
            "distributed_nets": split, **settings}


def verify_rc_connectivity(run, cell, ports, inventory):
    def base(node):
        return re.sub(r"\.[nt]\d+$","",node)

    parent = {}

    def root(node):
        while node in parent:
            node = parent[node]
        return node

    lines = statements(run / "distributed_rc.spice")
    for line in lines:
        if re.match(r"^R\S+\s",line,re.I):
            _,a,b,*_ = line.split()
            ra,rb = root(a),root(b)
            if ra != rb:
                parent[rb] = ra
    connections = defaultdict(set)
    for pin in ports:
        connections[pin].add(root(pin))
    for line in lines:
        if line.startswith("X"):
            fields = line.split()
            index = next(i for i,v in enumerate(fields) if v.startswith("sky130_fd_pr__"))
            for n in fields[1:index]:
                connections[base(n)].add(root(n))
    nets = {n for device in inventory.values() for n in device["nets"]}
    if (set(connections) != nets or any(len(c) != 1 for c in connections.values())
            or len(set().union(*connections.values())) != len(nets)):
        raise RuntimeError("RC resistor graph does not preserve the OTA electrical net partition")
    verify_unit_properties(run,cell,ports,"distributed_rc.spice",base)
    return nets


def generate(run, cfg, tech, pdk, inventory, ports, array, pm):
    from ota_floorplan import validate_floorplan
    from ota_report import preview

    cell = cfg["cell"]
    primitives = make_devices(run, inventory, pdk)
    ledger = []
    verified = []
    for candidate in cfg["implementation"]["packing_candidates"]:
        name = candidate["name"]
        if not re.fullmatch(r"[a-zA-Z0-9_-]+",name):
            raise ValueError(f"Invalid floorplan candidate name {name}")
        trial = compact_config(cfg,candidate)
        directory = run / "candidates" / name
        directory.mkdir(parents=True)
        for path in run.glob("*.mag"):
            shutil.copy2(path,directory / path.name)
        (directory / "constraints.json").write_text(json.dumps(trial,indent=2)+"\n")
        try:
            validate_floorplan(trial,ports,inventory,tech,Decimal(str(tech["grid_um"])))
            summary = build_candidate(directory,trial,tech,pdk,inventory,ports,array,pm,primitives)
        except (RuntimeError, ValueError) as err:
            ledger.append({"name": name, "status": "failed", "error": str(err)})
        else:
            ledger.append({"name": name, "status": "verified", **summary})
            verified.append((summary["area_um2"],summary["parasitics"]["out_s1"]["sum_ff"],directory,trial))
        print(f"Floorplan {name}: {ledger[-1]['status']}",flush=True)
    (run / "optimization.json").write_text(json.dumps(ledger,indent=2)+"\n")
    if not verified:
        raise RuntimeError(f"No floorplan passed. See {run / 'optimization.json'}")
    _,_,best,trial = min(verified,key=lambda item:(item[0],item[1]))
    for path in best.iterdir():
        if path.is_file():
            shutil.copy2(path,run / path.name)
    shutil.copy2(run / "extracted.spice",run / "device_only.spice")
    shutil.copy2(run / "parasitics.spice",run / "coupling_only.spice")
    pex_dir = run / "rc"
    pex_dir.mkdir()
    shutil.copy2(run / f"{cell}.mag",pex_dir / f"{cell}.mag")
    rc = extract_rc(pex_dir,cell,pdk,trial["implementation"]["rc_settings"])
    shutil.copy2(pex_dir / "distributed_rc.spice",run / "distributed_rc.spice")
    electrical_nets = verify_rc_connectivity(run,cell,ports,inventory)
    rc["nets_without_distributed_resistance"] = sorted(electrical_nets-set(rc["distributed_nets"]))
    rc["connectivity"] = "RC resistor graph and device properties match the frozen schematic"
    floorplan_path = run / "floorplan.json"
    floorplan = json.loads(floorplan_path.read_text())
    floorplan.update(full_ip_verified=True, selected_candidate=best.name, unplaced_groups=[],
                     pending=["post-layout characterization", "RC threshold convergence for circuit metrics",
                              "integration-dependent reliability checks"],
                     group_regions_grid=validate_floorplan(
                         trial,ports,inventory,tech,Decimal(str(tech["grid_um"])))[1],
                     envelope_aspect_ratio=trial["envelope_um"][0]/trial["envelope_um"][1])
    floorplan_path.write_text(json.dumps(floorplan,indent=2)+"\n")
    preview(run,cell,pdk,tech,trial,best.name,rc)
    publish(run,cell)
    print(f"Published {best.name}: {run}",flush=True)
