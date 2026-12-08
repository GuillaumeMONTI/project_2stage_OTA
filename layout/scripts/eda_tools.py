"""Batch EDA execution shared by qualification and IP flows."""

import re
import subprocess
import xml.etree.ElementTree as ET


def run(command, directory, log, env=None):
    print(f"EDA tool {command[0]} | {log} | cwd {directory}", flush=True)
    with (directory / log).open("w") as output:
        result = subprocess.run(
            [str(arg) for arg in command], cwd=directory, env=env,
            stdin=subprocess.DEVNULL, stdout=output, stderr=subprocess.STDOUT,
            timeout=120, check=False,
        )
    if result.returncode:
        raise RuntimeError(f"{command[0]} failed ({result.returncode}). See {directory / log}")


def execute_magic(directory, name, commands, pdk):
    script = directory / f"{name}.tcl"
    script.write_text(
        "if {[catch {\n" + "\n".join(commands)
        + "\n} message options]} {\n"
        + '    puts stderr [dict get $options -errorinfo]\n    exit 1\n}\nquit -noprompt\n'
    )
    run(["magic", "-dnull", "-noconsole", "-rcfile", pdk / "libs.tech/magic/sky130A.magicrc",
         script.name], directory, f"{name}.log")


def verify_magic_drc(directory, log="layout.log"):
    path = directory / log
    log_text = path.read_text()
    counts = re.findall(r"Total DRC errors found:\s*(\d+)", log_text)
    if counts != ["0"] or "No errors found." not in log_text:
        raise RuntimeError(f"Magic DRC failed or did not complete. See {path}")


def verify_magic_lvs(directory, cell, pdk):
    verify_magic_drc(directory)
    run(["netgen", "-batch", "lvs", f"extracted.spice {cell}", f"reference.spice {cell}",
         pdk / "libs.tech/netgen/sky130A_setup.tcl", "lvs.log"], directory, "netgen.log")
    lvs_log = (directory / "lvs.log").read_text()
    if ("Final result: Circuits match uniquely." not in lvs_log
            or re.search(r"property (errors?|mismatches?)", lvs_log, re.IGNORECASE)
            or "treated as black boxes" in lvs_log):
        raise RuntimeError(f"Netgen LVS failed or did not complete. See {directory / 'lvs.log'}")


def verify_gds_drc(directory, cell, tech, pdk):
    report = directory / "klayout-drc.lyrdb"
    run(["klayout", "-b", "-r", pdk / tech["klayout_drc"],
         "-rd", f"input={cell}.gds", "-rd", f"top_cell={cell}", "-rd", f"report={report}",
         "-rd", "feol=true", "-rd", "beol=true", "-rd", "offgrid=true",
         "-rd", "floating_met=true", "-rd", "seal=false"],
        directory, "klayout-drc.log")
    items = ET.parse(report).find("items")
    if items is None:
        raise RuntimeError(f"No marker section in {report}")
    if len(items):
        raise RuntimeError(f"KLayout reported {len(items)} DRC markers. See {report}")
