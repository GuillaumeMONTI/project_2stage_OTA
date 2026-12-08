"""Publish a verified run using an atomic relative symlink."""

import argparse
import os
from pathlib import Path
import tempfile
import xml.etree.ElementTree as ET


def publish(directory, cell):
    directory = directory.resolve(strict=True)
    if not directory.name.startswith("run-") or directory.parent.name != cell:
        raise ValueError("Expected a run directory directly under the cell directory")
    for name in (f"{cell}.mag", f"{cell}.gds", "reference.spice", "extracted.spice"):
        if not (directory / name).stat().st_size:
            raise ValueError(f"Empty run artifact: {name}")
    summary = (directory / "verification.txt").read_text()
    lvs = (directory / "lvs.log").read_text()
    markers = ET.parse(directory / "klayout-drc.lyrdb").find("items")
    drc = (directory / "layout.log").read_text()
    if ("Magic drc(full): 0 errors" not in summary
            or "Total DRC errors found: 0" not in drc
            or "Final result: Circuits match uniquely." not in lvs
            or "property errors" in lvs.lower()
            or "treated as black boxes" in lvs
            or "one raw channel" not in summary
            or markers is None or len(markers)):
        raise ValueError(f"Run lacks successful verification evidence: {directory}")
    with tempfile.TemporaryDirectory(prefix=".publish-", dir=directory.parent) as temp:
        link = Path(temp) / "latest"
        link.symlink_to(directory.name, target_is_directory=True)
        os.replace(link, directory.parent / "latest")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path)
    args = parser.parse_args()
    directory = args.directory.resolve()
    publish(directory, directory.parent.name)
    print(directory.parent / "latest")
