"""Plot mutually comparable baseline and experimental floorplan reservations."""

import argparse
import json
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import Rectangle

from explore_adaptive_ota import BASE


def reference_boxes(data):
    return [dict(name=b["group"], x=b["origin"][0], y=b["origin"][1],
                 w=b["option"]["size"][0], h=b["option"]["size"][1]) for b in data["blocks"]]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("screen",type=Path)
    parser.add_argument("trial",type=Path)
    args = parser.parse_args()
    base = json.loads((BASE/"local_floorplan.json").read_text())
    trial = json.loads((args.trial/"floorplan.json").read_text())
    screen = json.loads((args.screen/"screen.json").read_text())["candidates"]
    pairs = [("C · original reservations", base["width_um"], base["height_um"], reference_boxes(base)),
             ("C · compact single-MIM route trial", trial["width_um"], trial["height_um"], reference_boxes(trial))]
    for family in ("one","two-equal","two-unequal","three"):
        candidate = min((v for k,v in screen.items() if k.endswith("-area") and v["family"]==family),
                        key=lambda r:r["area_um2"])
        pairs.append((f'{family} · {candidate["template"]}',candidate["w_um"],candidate["h_um"],candidate["boxes"]))
    palette = dict(PDIFF="#8ecae6",PTAIL="#a8d5a2",NLOAD="#e8b3c5",MILLER="#f6ce82",RMILLER="#e49d63")
    fig,axes = plt.subplots(2,3,figsize=(13,9),layout="constrained")
    for ax, (title,w,h,boxes) in zip(axes.flat,pairs,strict=True):
        ax.add_patch(Rectangle((0,0),w,h,facecolor="#fbf8eb",edgecolor="#283846",lw=1.5))
        for b in boxes:
            x,y,bw,bh=(b[k] for k in ("x","y","w","h"))
            name=b["name"]
            ax.add_patch(Rectangle((x,y),bw,bh,facecolor=palette.get(name,palette["MILLER"]),
                                   edgecolor="#415265",lw=.8))
            text=name
            if "cap" in b:
                c=b["cap"]
                text += f'\n{c["model_ff"]:.1f} fF'
            ax.text(x+bw/2,y+bh/2,text,ha="center",va="center",fontsize=7.5)
        ax.set(title=f"{title}\n{w:.2f} × {h:.2f} µm (planning)",xlim=(-2,80),ylim=(-2,92),
               aspect="equal",xlabel="µm",ylabel="µm")
    fig.suptitle("Adaptive OTA floorplan screen · yellow background is unassigned, including required clearance and routing")
    fig.savefig(args.screen/"floorplan-comparison.png",dpi=180)
    fig.savefig(args.screen/"floorplan-comparison.pdf")


if __name__ == "__main__":
    main()
