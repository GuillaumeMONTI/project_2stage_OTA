"""Rebase the saved C placement for one bounded, single-MIM compact trial."""

import argparse
import json
from pathlib import Path

from explore_adaptive_ota import BASE, write_json

DX = 3.0
DY = 1.0
CAP_X = 1.0


def shift(box, dx=0, dy=0, dw=0, dh=0):
    return [round(a+b, 3) for a,b in zip(box, (dx,dy,dw,dh), strict=True)]


def compact():
    row = json.loads((BASE/"local_floorplan.json").read_text())
    width, height = row["width_um"]-DX, row["height_um"]-DY
    row.update(width_um=width,height_um=height,area_um2=width*height)
    for block in row["blocks"]:
        group, option = block["group"], block["option"]
        if group != "NLOAD":
            block["origin"][1] -= DY
        if group == "MILLER":
            block["origin"][0] -= CAP_X
            continue
        if group == "PDIFF":
            continue
        tail = group == "PTAIL"
        axis, delta, threshold = (0, DX, 16) if tail else (1, DY, 12)
        option["size"][axis] -= delta
        for site in option["sites"]:
            if site[axis] > threshold:
                site[axis] = round(site[axis]-delta, 3)
        struct = option["structure"]
        for dummy in struct["dummies"]:
            center = dummy["center_um"]
            if center[axis] > threshold:
                center[axis] = round(center[axis]-delta, 3)
        for ring in struct["rings"]:
            ring["box"][axis+2] -= delta
        if tail:
            struct["shared_nwell"]["box"][2] -= delta
        for pin in option["access"].values():
            if tail and pin[0] > threshold or not tail and pin[1] > threshold:
                pin[axis] -= delta
    geometry = row["physical_geometry"]
    geometry["envelope"] = [0,0,width,height]
    updates = {
        "GND-M3-south": (0,0,-DX,0),
        "VDD-M3-north": (0,-DY,-DX,0),
        "GND-M4-west": (0,0,0,-DY),
        "VDD-M4-east": (-DX,0,0,-DY),
        "VDD-VIA3-array-M3": (-DX,-DY,0,0),
        "VDD-VIA3-array-M4": (-DX,-DY,0,0),
    }
    for shape in geometry["shapes"]:
        if params := updates.get(shape["id"]):
            shape["box"] = shift(shape["box"],*params)
    for exception in geometry["exceptions"]:
        if exception["id"] == "VDD-VIA3-array":
            exception["window"] = shift(exception["window"],-DX,-DY)
        if exception.get("capacitor") == "CMILLER":
            exception["window"] = shift(exception["window"],-CAP_X,-DY)
    for cap in geometry["capacitors"]:
        for name in ("box","footprint"):
            cap[name] = shift(cap[name],-CAP_X,-DY)
        cap["occupied_geometry"] = {
            layer: [shift(box, -CAP_X, -DY) for box in boxes]
            for layer, boxes in cap["occupied_geometry"].items()
        }
    for region in geometry["restricted_regions"]:
        region["box"][3] -= DY/2
    for name in ("Vin_N","Vin_P","ibias_500nA","VDD","Vout"):
        row["pins"][name][1] -= DY
    row["pins"]["VDD"][0] -= DX/2
    row["pins"]["Vout"][0] -= DX
    row["input_template_y_shift_um"] = -DY
    row["status"] = "experimental compact placement; routing and all full-IP qualification pending"
    return row


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output",type=Path)
    write_json(parser.parse_args().output,compact())
