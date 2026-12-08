"""Generate the approved Reference C and a local Miller placement manifest."""
import argparse
from copy import deepcopy
from hashlib import sha256
import json
from pathlib import Path
import shutil

from compare_ota_passive_revision import (MATCHING, ROOT, canonical_export, check_and_write,
                                          export_ota, inventory, replace_once)
from optimize_ota_passives import cap_variant, resistor_variants
from physical_policy import capacitor_keepout

LAYOUT = ROOT / "work/layout/ota_approved_implementation"
BASE = LAYOUT / "placement-3do6t1iz"
REFERENCE = ROOT / "work/ota-passive-evaluation/run-rf2hom6x/revised"
COUPONS = ROOT / "work/post-layout/compensation-16s5hakz/geometry/c885_r115"


def read(path):
    return json.loads(path.read_text())


def write(path, data):
    path.write_text(json.dumps(data, indent=2) + "\n")


def schematic(directory):
    directory.mkdir()
    source = REFERENCE / "ota_2stage_transistor.sch"
    target = directory / source.name
    original = source.read_text()
    revised = replace_once(original, r"(name=CMILLER[^\n]*?)W=21\.00 L=17\.19", r"\g<1>W=24.00 L=18.15")
    revised = replace_once(revised, r"(name=RMILLER\s+L=)31\.49\b", r"\g<1>20.03")
    revised = replace_once(revised, r"RMILLER evaluation: native 2-leg fold, W=0.35 um, generator legs 15.08 um, effective extracted L=31.49 um",
                           "RMILLER Reference C: native 2-leg fold, W=0.35 um, generator legs 9.35 um, effective extracted L=20.03 um")
    target.write_text(revised)
    shutil.copy2(source.with_suffix(".sym"), target.with_suffix(".sym"))
    deck = export_ota(directory, target)
    before = source.with_suffix(".spice")
    ports, old_devices = inventory(before)
    new_ports, new_devices = inventory(deck)
    expected = deepcopy(old_devices)
    expected["CMILLER"]["parameters"].update(w="24", l="18.15")
    expected["RMILLER"]["parameters"]["l"] = "20.03"
    new_devices["CMILLER"]["parameters"]["w"] = f'{float(new_devices["CMILLER"]["parameters"]["w"]):g}'
    expected["CMILLER"]["parameters"]["w"] = "24"
    if ports != new_ports or expected != new_devices:
        raise ValueError(f"Unapproved reference delta: {[(n, expected[n], d) for n,d in new_devices.items() if expected[n]!=d]}")
    normalized = replace_once(canonical_export(deck), r"^(XCMILLER .*?\bW=)24(?:\.0+)? (L=)18\.15\b", r"\g<1>21.00 \g<2>17.19")
    normalized = replace_once(normalized, r"^(XRMILLER .*?\bL=)20\.03\b", r"\g<1>31.49")
    original_netlist = replace_once(canonical_export(before), r"^(XCMILLER .*?\bW=)21(?:\.0+)? (L=)17\.19\b", r"\g<1>21.00 \g<2>17.19")
    if normalized != original_netlist:
        raise ValueError("Functional export differs beyond approved passive parameters")
    check_and_write(target, deck, read(MATCHING), directory / "matching_manifest.json")
    return target, deck, ports


def plan(directory):
    floorplan = read(BASE / "approved_floorplan.json")
    passive = read(COUPONS / "geometry.json")
    entry_c = next(x for x in passive["capacitor_coupons"] if x["cell"] == "cap_24")
    entry_r = next(x for x in passive["resistor_coupons"] if x["cell"] == "res_2_0")
    assert entry_c["eligible"] and entry_r["eligible"] and entry_r["effective_spice_geometry_um"]["l"] == 20.03
    geometry = floorplan["physical_geometry"]
    existing = geometry["capacitors"][0]
    padding = round(existing["footprint"][0] - existing["box"][0], 3)
    rules = {"clearance_um": padding, "protected_layers": existing["protected_layers"]}
    c = cap_variant(entry_c, "R0", COUPONS, .005, rules)
    r, = resistor_variants(entry_r, COUPONS, .005, ("R90",))
    block = next(b for b in floorplan["blocks"] if b["group"] == "MILLER")
    option = block["option"]
    ox, oy = block["origin"]
    cx, cy = 16.67, 13.405
    rx, ry = 23.00, 1.66
    for site in option["sites"]:
        if site[-1] == "C":
            site[:4] = cx, cy, *c["footprint"][2:]
        else:
            site[:4] = rx, ry, *r["box"][2:]
    option["name"] = "24x18.15 MIM R0, local south two-leg R90"
    m = option["optimized_passives"]
    m.update(capacitor_cell=entry_c["cell"], capacitor_wl_um=[24, 18.15], capacitor_electrical=entry_c["electrical"],
             resistor_cell=entry_r["cell"], resistor_generator_segment_um=9.35,
             resistor_effective_geometry_um={"l": 20.03}, resistor_electrical=entry_r["electrical"],
             resistor_orientation="R90", cap_shapes=c["shapes"], exceptions=c["exceptions"])
    def shift(box):
        x,y,w,h = box
        return [round(ox+cx+x,3), round(oy+cy+y,3), w,h]
    cap = capacitor_keepout("CMILLER", "MIM", c["shapes"], (ox+cx,oy+cy), padding, rules["protected_layers"])
    cap["terminal_nets"] = {"top":"out_s1","bottom":"net1"}
    geometry["capacitors"] = [cap]
    geometry["exceptions"] = [x for x in geometry["exceptions"] if x.get("capacitor") != "CMILLER"] + [
        dict(x, window=shift(x["window"])) for x in c["exceptions"]]
    option.pop("local_net_span_um", None)
    m.pop("net1_span_um", None)
    write(directory/"local_floorplan.json", floorplan)
    return entry_c, entry_r


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("out", type=Path)
    args = parser.parse_args()
    out = args.out.resolve()
    out.mkdir()
    target, deck, ports = schematic(out/"reference-C")
    cap, res = plan(out)
    write(target.parent/"passive_realization.json", {
        "revision": "Reference C", "ordered_ports": ports,
        "schematic_sha256": sha256(target.read_bytes()).hexdigest(),
        "spice_sha256": sha256(deck.read_bytes()).hexdigest(),
        "characterized_baseline": str(REFERENCE.relative_to(ROOT)),
        "CMILLER": cap, "RMILLER": res,
        "nominal_UGF_objective_Hz": 1e6,
    })


if __name__ == "__main__":
    main()
