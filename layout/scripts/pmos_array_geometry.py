"""SKY130A PMOS unit measurement and array geometry."""

from eda_tools import execute_magic
from schematic_input import SCRIPTS


def primitive(run, device, tech, pdk):
    profile = tech["pmos_array"]
    options = dict(profile["device_options"], w=device.width, l=device.length, nf=device.fingers, m=1)
    options = " ".join(f"{key} {val}" for key, val in options.items())
    execute_magic(run, "primitive", [
        f"source {{{SCRIPTS / 'mirror_magic.tcl'}}}", "load pmos_unit",
        f"draw_device {device.model} {{{options}}}", "save pmos_unit",
    ], pdk)
    boxes = []
    contacts = []
    layer = None
    for line in (run / "pmos_unit.mag").read_text().splitlines():
        if line.startswith("magscale ") and line != "magscale 1 2":
            raise RuntimeError(f"Unexpected Magic primitive scale: {line}")
        if line.startswith("<< "):
            layer = line.split()[1]
        if line.startswith("rect ") and layer not in {"checkpaint", "error_s", "error_p"}:
            rect = tuple(map(int, line.split()[1:]))
            boxes.append(rect)
            if layer == tech["device_access_contact"]:
                contacts.append(((rect[0]+rect[2])//2, (rect[1]+rect[3])//2))
    diffusion = sorted(p for p in contacts if p[1] == 0)
    gate = sorted(p for p in contacts if p[0] == 0)
    if len(diffusion) != 2 or len(gate) != 2:
        raise RuntimeError(f"Unexpected PMOS access geometry: {contacts}")
    extent = (max(abs(b[i]) for b in boxes for i in (0, 2)),
              max(abs(b[i]) for b in boxes for i in (1, 3)))
    return extent, dict(zip(("D", "S", "GB", "GT"), diffusion + gate, strict=True))
