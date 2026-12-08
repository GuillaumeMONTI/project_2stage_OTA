"""Recheck curated Reference C artifacts from an initialized SKY130A container."""

import argparse
import json
import os
from pathlib import Path
import shutil
import sys
from tempfile import mkdtemp

BUNDLE = Path(__file__).resolve().parent
PROJECT = BUNDLE.parents[1]
sys.path.insert(0, str(PROJECT / "layout/scripts"))
from eda_tools import execute_magic, run, verify_gds_drc, verify_magic_drc

CELL = "ota_2stage_transistor"
PINS = "VDD ibias_500nA Vout Vin_P Vin_N GND"


def physical(out, pdk):
    for suffix in ("mag", "gds"):
        shutil.copyfile(BUNDLE / "layout" / f"{CELL}.{suffix}", out / f"{CELL}.{suffix}")
    shutil.copyfile(BUNDLE / "verification/reference_with_dummies.spice", out / "reference.spice")
    execute_magic(out, "layout", [
        f"load {CELL}", "drc style drc(full)", "select top cell", "drc check",
        "drc catchup", "drc count total", "puts [drc listall why]",
        "extract all", "ext2spice lvs", "ext2spice merge none",
        "ext2spice -o extracted.spice",
    ], pdk)
    verify_magic_drc(out)
    tech = json.loads((PROJECT / "layout/technology/sky130A_magic.json").read_text())
    verify_gds_drc(out, CELL, tech, pdk)
    run(["netgen", "-batch", "lvs", f"extracted.spice {CELL}", f"reference.spice {CELL}",
         pdk / "libs.tech/netgen/sky130A_setup.tcl", "lvs.log"], out, "netgen.log")
    if "Final result: Circuits match uniquely." not in (out / "lvs.log").read_text():
        raise RuntimeError(f"LVS did not report a unique match in {out}")
    for name in ("access.json",):
        shutil.copyfile(BUNDLE / "layout" / name, out / name)
    from audit_ota_policy import audit
    from verify_ota_compensation_revision import device_audit
    placed = out / "pre-route"
    placed.mkdir()
    shutil.copyfile(BUNDLE / "layout/pre-route" / f"{CELL}.gds", placed / f"{CELL}.gds")
    shutil.copyfile(BUNDLE / "layout/approved_floorplan.json", placed / "approved_floorplan.json")
    audit_result = audit(out, placed)
    (out / "physical_policy_audit.json").write_text(json.dumps(audit_result, indent=2) + "\n")
    if audit_result["findings"]:
        raise RuntimeError(f"Designer policy check found violations in {out}")
    shutil.copyfile(out / "reference.spice", out / "reference_with_dummies.spice")
    raw = device_audit(out, BUNDLE / "layout" / "pre-route")
    (out / "raw_device_audit.json").write_text(json.dumps(raw, indent=2) + "\n")
    shutil.copyfile(BUNDLE / "extraction/pex.tcl", out / "pex.tcl")
    run(["magic", "-dnull", "-noconsole", "-rcfile", pdk / "libs.tech/magic/sky130A.magicrc",
         "pex.tcl"], out, "pex.log")
    for view in ("devices_only", "coupling_only", "distributed_rc"):
        if f".subckt {CELL} {PINS}" not in (out / f"{view}.spice").read_text():
            raise RuntimeError(f"Missing or unexpected pins for {view}")
    print("Physical checks passed. Fresh PEX decks saved for comparison.")


def ac_bench(out, pdk, view):
    # Use the same device include selection as the archived deterministic runner.
    sys.path.insert(0, str(PROJECT / "scripts"))
    import run_ota_post_layout_pvt as pvt
    pvt.LIBRARY = str(pdk / "libs.tech/ngspice/sky130.lib.spice")
    pvt.CORE["B"] = BUNDLE / "schematic" / f"{CELL}.spice"
    pvt.CORE["E"] = BUNDLE / "extraction/distributed_rc.spice"
    text = pvt.make_pvt("TT", 27, 1.8, (view,))
    (out / "bench.spice").write_text(text)
    print("Bench prepared. Inside the container, change to the run directory and run ngspice -b bench.spice.")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("physical", "schematic-bench", "rc-bench"))
    args = parser.parse_args()
    pdk = Path(os.environ["PDKPATH"]).resolve()
    work = PROJECT / "work"
    work.mkdir(exist_ok=True)
    out = Path(mkdtemp(prefix="reference-c-", dir=work))
    print(out, flush=True)
    if args.action == "physical":
        physical(out, pdk)
    else:
        ac_bench(out, pdk, "B" if args.action == "schematic-bench" else "E")


if __name__ == "__main__":
    main()
