"""Electrical inventory from Xschem, independent of placement and routing."""

from dataclasses import dataclass
from decimal import Decimal
import os
from pathlib import Path
import re

from eda_tools import run


ROOT = Path(__file__).resolve().parents[2]
SCRIPTS = Path(__file__).resolve().parent
DESIGN = ROOT / "dfii/project_2stage_OTA"
SCHEMATIC = DESIGN / "ota_2stage_transistor.sch"


@dataclass(frozen=True)
class Mos:
    name: str
    nets: tuple[str, str, str, str]
    model: str
    width: Decimal
    length: Decimal
    fingers: int
    units: int


def statements(path):
    return re.sub(r"\n[ \t]*\+", " ", path.read_text()).splitlines()


def parameters(fields):
    return dict(field.lower().split("=", 1) for field in fields if "=" in field)


def export_ota(directory, schematic=SCHEMATIC):
    env = dict(os.environ, IP_PATH=str(ROOT), DESIGN_LIB=str(DESIGN),
               SIM_LIB=str(ROOT / "dfii/project_2stage_OTA_sim"))
    run(["xschem", "-n", "-q", "-x", "-s", "--rcfile", ROOT / "scripts/xschemrc",
         "-o", directory, schematic], directory, "xschem.log", env)
    return directory / (schematic.stem + ".spice")


def inventory(path):
    ports = None
    devices = {}
    for line in statements(path):
        fields = line.split()
        if not fields:
            continue
        if fields[0].lower() in {"**.subckt", ".subckt"}:
            if ports is not None:
                raise ValueError("Expected a single top-level schematic subcircuit")
            ports = tuple(fields[2:])
        if fields[0].startswith("X"):
            index = next(i for i, field in enumerate(fields) if field.startswith("sky130_fd_pr__"))
            name = fields[0][1:]
            if name in devices:
                raise ValueError(f"Duplicate schematic device {name}")
            devices[name] = {"model": fields[index], "nets": fields[1:index],
                             "parameters": parameters(fields[index + 1:])}
    if not ports or not devices:
        raise ValueError(f"No layout inventory in {path}")
    return ports, devices


def select_mos(devices, names, model):
    selected = []
    for name in names:
        item = devices[name]
        props = item["parameters"]
        units = int(props["mult"])
        if item["model"] != model or int(props.get("m", units)) != units or len(item["nets"]) != 4:
            raise ValueError(f"Unexpected model, terminals or multiplicity on {name}")
        selected.append(Mos(name, tuple(item["nets"]), model, Decimal(props["w"]),
                            Decimal(props["l"]), int(props["nf"]), units))
    return tuple(selected)


def export_mos_devices(directory, names, model):
    _, devices = inventory(export_ota(directory))
    return select_mos(devices, names, model)
