"""Probe Magic RC resistance coverage with independent scratch port variants."""
import argparse
import json
import os
from pathlib import Path
import re

from diagnose_approved_ota import CELL
from eda_tools import execute_magic


def probe(route):
    original = (route / f"{CELL}.mag").read_text()
    pdk = Path(os.environ["PDKPATH"])
    trials = {
        "forced_both": original,
        "promote_net1": re.sub(r"(rlabel [^\n]* net1\n)", r"\g<1>port 7 nsew\n", original, count=1),
        "demote_Vout": re.sub(r"(rlabel [^\n]* Vout\n)port 3 nsew\n", r"\1", original, count=1),
    }
    result = {}
    for trial, geometry in trials.items():
        out = route / "pex-port-probes" / trial
        out.mkdir(parents=True, exist_ok=True)
        if trial != "forced_both" and geometry == original:
            raise ValueError(f"{trial} did not change scratch port metadata")
        (out / f"{CELL}.mag").write_text(geometry)
        execute_magic(out, "probe", [
            f"load {CELL}", "extract do coupling", "extract do resistance", "extract all",
            "ext2spice lvs", "ext2spice merge none", "ext2spice cthresh 0",
            "extresist include Vout", "extresist include net1", "extresist simplify off",
            "extresist threshold 0", "extresist minres 0", "extresist mindelay 0",
            "extresist all", "ext2spice extresist on", "ext2spice -o probe.spice"], pdk)
        rows = (out / "probe.spice").read_text().splitlines()
        resistors = [line.split()[1:3] for line in rows if re.match(r"^R\S+ ", line, re.I)]
        result[trial] = {"all_resistors": len(resistors),
                         "branches_named": {net: sum(any(v.lower().split(".")[0] == net.lower() for v in nodes)
                                                       for nodes in resistors)
                                            for net in ("net1", "Vout")}}
    (route / "pex-port-probes/summary.json").write_text(json.dumps(result, indent=2)+"\n")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("route", type=Path)
    probe(parser.parse_args().route)
