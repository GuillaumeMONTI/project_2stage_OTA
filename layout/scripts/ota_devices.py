"""PCell generation and terminal measurement for unified OTA placement."""

from collections import defaultdict

from eda_tools import execute_magic
from schematic_input import SCRIPTS


def rectangles(path):
    shapes = defaultdict(list)
    layer = None
    for line in path.read_text().splitlines():
        if line.startswith("magscale ") and line != "magscale 1 2":
            raise RuntimeError(f"Unexpected primitive grid in {path}")
        if line.startswith("<< "):
            layer = line.split()[1]
        if line.startswith("rect ") and layer not in {"checkpaint", "error_s", "error_p"}:
            shapes[layer].append(tuple(map(int, line.split()[1:])))
    return shapes


def make_devices(run, devices, pdk):
    names = ("NLOAD_0", "NLOAD_2", "PTAIL_0", "CMILLER", "RMILLER")
    commands = [f"source {{{SCRIPTS / 'mirror_magic.tcl'}}}"]
    for name in names:
        device = devices[name]
        props = device["parameters"]
        width = props.get("w", "0.35")
        options = f"w {width} l {props['l']} doports 0 guard 0"
        if name.startswith(("NLOAD", "PTAIL")):
            options += " m 1 nf 1 polycov 50 viagate 50"
        commands.extend([f"load unit_{name}", f"draw_device {device['model']} {{{options}}}",
                         "property FIXED_BBOX {}", f"save unit_{name}"])
    execute_magic(run, "devices", commands, pdk)
    return {name: rectangles(run / f"unit_{name}.mag") for name in names}


def center(rect):
    return ((rect[0]+rect[2])//2, (rect[1]+rect[3])//2)


def mos_access(shapes):
    points = [center(box) for box in shapes["viali"]]
    d, s = sorted(p for p in points if p[1] == 0)
    gate = max((p for p in points if p[0] == 0), key=lambda p: p[1])
    return d, gate, s
