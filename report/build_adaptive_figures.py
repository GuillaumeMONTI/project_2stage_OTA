"""Generate the report comparison panels from saved floorplan and GDS evidence."""

from pathlib import Path
import json
import sys

import klayout.db as db
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import PathPatch, Rectangle
from matplotlib.lines import Line2D

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "layout/scripts"))
from audit_mirror import polygon_path

RESULTS = ROOT / "work/layout/ota_approved_implementation"
BASE = RESULTS / "compensation-C-local1"
TRIAL = RESULTS / "adaptive-C-trial"
OUTPUT = ROOT / "report/figures/final"
NAMES = ("Reference C", "Compact experimental trial")
LAYERS = [
    ("NWELL", 64, 20, "#688c73"), ("DIFF", 65, 20, "#78c583"),
    ("TAP", 65, 44, "#f4cd60"), ("POLY", 66, 20, "#f39981"),
    ("LI", 67, 20, "#c8c9cd"), ("M1", 68, 20, "#518cff"),
    ("M2", 69, 20, "#f5aa46"), ("M3", 70, 20, "#e36ca9"),
    ("M4", 71, 20, "#51d9b8"), ("M5", 72, 20, "#a0b1ed"),
    ("MIM", 89, 44, "#d85caa"),
    ("LICON", 66, 44, "#e7e8ee"), ("MCON", 67, 44, "#e7e8ee"),
    ("VIA1", 68, 44, "#e7e8ee"), ("VIA2", 69, 44, "#e7e8ee"),
    ("VIA3", 70, 44, "#e7e8ee"), ("VIA4", 71, 44, "#e7e8ee"),
]


def axes_style(ax):
    ax.set(xlim=(-1, 76), ylim=(-1, 84), aspect="equal",
           xticks=(0, 20, 40, 60), yticks=(0, 20, 40, 60, 80))
    ax.tick_params(labelsize=8, length=2)


def gds_comparison():
    fig, grid = plt.subplots(2, 2, figsize=(7.1, 7.1), layout="constrained")
    for col, route in enumerate((BASE/"route-spacing-repair", TRIAL/"route-strip-repair")):
        layout = db.Layout()
        layout.read(str(route/"ota_2stage_transistor.gds"))
        cell = layout.top_cell()
        bounds = cell.bbox()
        width, height = (v * layout.dbu for v in (bounds.width(), bounds.height()))
        for row, ax in enumerate(grid[:, col]):
            axes_style(ax)
            ax.set_facecolor("#202733")
            ax.add_patch(Rectangle((0, 0), width, height, fill=False, lw=.5, ec="#b8c5d0", ls=":"))
            ax.set_title(f"{NAMES[col]} · {'complete' if row == 0 else 'DIFF only'}", fontsize=9)
            if col == 0:
                ax.set_ylabel("Y (µm)", fontsize=8)
            if row == 1:
                ax.set_xlabel("X (µm)", fontsize=8)
            for name, layer, purpose, color in LAYERS:
                if row and name != "DIFF":
                    continue
                index = layout.find_layer(layer, purpose)
                if index is None:
                    continue
                geometry = db.Region(cell.begin_shapes_rec(index)).merged()
                geometry.move(-bounds.left, -bounds.bottom)
                for polygon in geometry.each():
                    ax.add_patch(PathPatch(polygon_path(polygon, layout.dbu),
                                           facecolor=color, edgecolor=color, lw=.12, alpha=.72))
    fig.legend(handles=[Line2D([], [], lw=3, color=c, label=n) for n,_,_,c in LAYERS[:11]],
               loc="outside lower center", ncols=11, fontsize=6, handlelength=1, columnspacing=.7)
    fig.savefig(OUTPUT/"adaptive-exported-layouts.pdf")
    plt.close(fig)


def floorplan_comparison():
    fig, axes = plt.subplots(1, 2, figsize=(7, 3.75), layout="constrained")
    colors = dict(PDIFF="#8ecae6", PTAIL="#a8d5a2", NLOAD="#e8b3c5", MILLER="#f6ce82")
    for index,(ax, source) in enumerate(zip(axes,(BASE/"local_floorplan.json",TRIAL/"floorplan.json"),strict=True)):
        intent = json.loads(source.read_text())
        w, h = intent["width_um"], intent["height_um"]
        ax.add_patch(Rectangle((0,0),w,h,fc="#fbf8eb",ec="#283846",lw=.8))
        for b in intent["blocks"]:
            x, y = b["origin"]
            bw,bh = b["option"]["size"]
            group = b["group"]
            ax.add_patch(Rectangle((x,y),bw,bh,fc=colors[group],ec="#415265",lw=.7))
            ax.text(x+bw/2,y+bh/2,group,ha="center",va="center",fontsize=8)
        axes_style(ax)
        ax.set_title(f"{NAMES[index]}\n{w:.2f} × {h:.2f} µm planned",fontsize=9)
        ax.set_xlabel("X (µm)",fontsize=8)
    axes[0].set_ylabel("Y (µm)",fontsize=8)
    fig.savefig(OUTPUT/"adaptive-floorplans.pdf")
    plt.close(fig)


if __name__ == "__main__":
    gds_comparison()
    floorplan_comparison()
