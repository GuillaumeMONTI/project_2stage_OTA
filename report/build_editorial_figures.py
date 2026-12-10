"""Replot archived evidence for the pedagogical revision. No simulator calls."""
import csv
import json
from pathlib import Path
import re

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import Rectangle, Patch
import numpy as np

ROOT = Path(__file__).resolve().parents[1]
POST = ROOT / "work/post-layout"
RESULT = ROOT / "report/figures/final"
FINAL = POST / "final-statistical/analysis"
NOM = POST / "compensation-C/route-spacing-repair/nominal/cases"
ACCEPT = POST / "reference-C-acceptance"
BLUE, ORANGE = "#22688e", "#a04928"


def rows(path):
    with path.open() as stream:
        return list(csv.DictReader(stream))


def save(fig, name):
    fig.savefig(RESULT / ("editorial-" + name + ".pdf"))
    plt.close(fig)


def ac():
    fig, grid = plt.subplots(2, 2, figsize=(7.8, 5), sharex=True, layout="constrained")
    for col, load in enumerate((2, 4)):
        for path, label, color in [(POST/f"nominal-16s5hakz/cases/A_{load}p", "A schematic", "#676767"),
                                    (NOM/f"B_{load}p", "C schematic", BLUE), (NOM/f"E_{load}p", "C Magic RC", ORANGE)]:
            f, gain, phase = np.loadtxt(path/"open.dat", skiprows=1).T
            for ax, value in zip(grid[:, col], (gain, phase), strict=True):
                ax.semilogx(f, value, label=label, color=color)
        grid[0,col].set_title(f"{load} pF")
        grid[0,col].axhline(0, color=".7", lw=.6)
        grid[1,col].axhline(-180, color=".7", lw=.6)
        grid[1,col].set_xlabel("Frequency (Hz)")
        for ax in grid[:,col]:
            ax.grid(alpha=.22)
    grid[0,0].set_ylabel("Open-loop gain (dB)")
    grid[1,0].set_ylabel("Unwrapped phase (°)")
    grid[0,0].legend(fontsize=8)
    save(fig, "ac")


def pvt():
    data = rows(POST/"compensation-C/analysis/deterministic_405.csv")
    assert len(data) == 405
    loads = sorted({float(r["load_pF"]) for r in data})
    fig, axes = plt.subplots(1,2,figsize=(7.8,3.3),layout="constrained")
    for ax, field, target, label, color in zip(axes,("GM_min_dB","PM_min_deg"),(10,60),
            ("Gain margin (dB)","Phase margin (°)"),(BLUE,ORANGE),strict=True):
        bounds = []
        for cl in loads:
            group = [float(r[field]) for r in data if float(r["load_pF"]) == cl]
            assert len(group) == 45
            bounds.append((min(group), max(group)))
        lo, hi = np.array(bounds).T
        ax.fill_between(loads,lo,hi,color=color,alpha=.16)
        ax.plot(loads,lo,"o-",ms=3,color=color,label="Minimum")
        ax.plot(loads,hi,"s--",ms=3,color=color,label="Maximum")
        ax.axhline(target,color=".35",ls=":",label="Original threshold")
        ax.set(xlabel="Load capacitance (pF)",ylabel=label,xticks=(2,2.5,3,3.5,4))
        ax.grid(alpha=.2)
    axes[0].legend(fontsize=8)
    save(fig,"envelopes")


def resistance():
    rows_all = rows(POST/"miller-robustness/analysis/deterministic_sweep.csv")
    fig, axes = plt.subplots(1,3,figsize=(8,3.3),layout="constrained")
    panels = [
        ("GM_min_dB", "Cold SNFP, 2 pF", "GM (dB)", lambda r:r["corner"] == "SNFP" and float(r["vdd_V"]) == 1.98 and float(r["load_pF"]) == 2,1,10),
        ("PM_min_deg", "Hot SS, 4 pF", "PM (°)", lambda r:r["corner"] == "SS" and float(r["vdd_V"]) == 1.8 and float(r["load_pF"]) == 4,1,60),
        ("UGF_Hz", "Nominal TT, 4 pF", "UGF (MHz)", lambda r:r["corner"] == "TT" and float(r["load_pF"]) == 4,1e-6,None)]
    for ax, (metric,title,label,select,scale,target) in zip(axes,panels,strict=True):
        for cap,color in ((735,BLUE),(885,ORANGE)):
            rr = sorted((r for r in rows_all if float(r["c_ff"]) == cap and select(r)),key=lambda r:float(r["r_kohm"]))
            assert rr
            ax.plot([float(r["r_kohm"]) for r in rr],[scale*float(r[metric]) for r in rr],"o-",ms=2.5,color=color,label=f"{cap} fF")
        if target: ax.axhline(target,color=".35",ls=":")
        ax.set(title=title,xlabel="Miller resistance (kΩ)",ylabel=label)
        ax.grid(alpha=.2)
    axes[0].legend(fontsize=8)
    save(fig,"resistance")


def histograms():
    all_samples = rows(FINAL/"samples.csv")
    fig, axes = plt.subplots(2,2,figsize=(7.8,5.6),layout="constrained")
    for ax, (field,label,scale) in zip(axes.flat, (("vos_uV","Offset (mV)",.001),("UGF_Hz","UGF (MHz)",1e-6),
               ("PM_min_deg","Phase margin (°)",1),("GM_min_dB","Gain margin (dB)",1)),strict=True):
        series = [[scale*float(r[field]) for r in all_samples if r["view"] == name and r["temp_C"] == "27"
                   and float(r["vdd_V"]) == 1.8 and r["load_pF"] == "4"] for name in ("C_schematic","C_magic_rc")]
        assert all(len(s)==300 for s in series)
        bins = np.histogram_bin_edges(np.concatenate(series),bins=20)
        for values,color,name in zip(series,(BLUE,ORANGE),("C schematic","C Magic RC"),strict=True):
            ax.hist(values,bins=bins,histtype="step",lw=1.6,color=color,label=name)
        ax.set(xlabel=label,ylabel="Samples")
        ax.grid(alpha=.16)
    axes[0,0].legend(fontsize=8)
    save(fig,"histograms")


def transient():
    def case(suffix):
        folder = ACCEPT/"cases"/("812018_2p_100_0.001_10ns"+suffix)
        record = json.loads((folder/"result.json").read_text())
        data = np.loadtxt(folder/record["attempt"]/"small.dat",skiprows=1)
        return data, record["small"][0]
    fig, axes = plt.subplots(1,2,figsize=(7.8,3.3),sharey=True,layout="constrained")
    for ax,suffix,title,color in zip(axes,("","_beta3.9837"),("Unity follower","External feedback stress"),(BLUE,ORANGE),strict=True):
        data, edge = case(suffix)
        t, _, output = data.T
        mask = (t>=4.9e-6)&(t<11e-6)
        amp = edge["final_V"] - edge["initial_V"]
        ax.plot(t[mask]*1e6-5,100*(output[mask]-edge["initial_V"])/amp,color=color)
        ax.axhline(100,color=".4",lw=.7)
        ax.set(title=f"{title}\n{amp*1e3:.2f} mV completed output step",
               xlabel="Time after rising edge (µs)",ylim=(-5,185))
        ax.grid(alpha=.2)
    axes[0].set_ylabel("Completed output step (%)")
    save(fig,"replays-normalized")


def historical_offset(archive=ROOT / "work"):
    data = rows(archive/"montecarlo/iterations/final_CC736_RZ180/mc_results.csv")
    samples = np.array([float(r["vos_uv"])/1000 for r in data if r["status"]=="PASS"
                        and float(r["vdd"])==1.8 and float(r["temp_c"])==27])
    assert len(samples)==300
    mean, spread = samples.mean(), 3*samples.std(ddof=1)
    assert round(mean,2)==.04 and round(spread,2)==3.33
    fig, ax = plt.subplots(figsize=(6.4,4.2),layout="constrained")
    ax.hist(samples,bins=25,edgecolor="#263b4a",color="#69a2c2")
    ax.axvline(mean,ls="--",color=BLUE,label=f"Mean {mean:+.2f} mV")
    ax.axvline(mean-spread,ls=":",color=ORANGE,
               label=f"Mean ± 3σ endpoints: {mean-spread:+.2f}, {mean+spread:+.2f} mV")
    ax.axvline(mean+spread,ls=":",color=ORANGE)
    ax.set(title=f"Revision A · 1.80 V, 27 °C · 3σ = {spread:.2f} mV",
           xlabel="Input-referred offset (mV)",ylabel="Samples")
    ax.legend(loc="upper right",fontsize=8)
    ax.grid(alpha=.2)
    save(fig,"historical-offset")



def matching():
    intent = json.loads((ROOT/"work/layout/ota_approved_implementation/compensation-C-local1/local_floorplan.json").read_text())
    fig, axes = plt.subplots(1,3,figsize=(8,4.0),layout="constrained")
    colors = {"A":BLUE,"B":"#75acc4","0":"#458260","1":"#89af73","2":"#be7546","D":"#d4d8dd"}
    for ax,group,bulk in zip(axes,("PDIFF","PTAIL","NLOAD"),("VCM shared N-well","VDD shared N-well","GND substrate"),strict=True):
        option = next(b["option"] for b in intent["blocks"] if b["group"] == group)
        xs = sorted({s[0] for s in option["sites"]})
        ys = sorted({s[1] for s in option["sites"]})
        for x,y,_,_,role in option["sites"]:
            ix,iy=xs.index(x),ys.index(y)
            ax.add_patch(Rectangle((ix-.40,iy-.40),.8,.8,fc=colors[role],ec=".3",lw=.5))
            ax.text(ix,iy,role,ha="center",va="center",fontsize=8,color="white" if role in ("A","0","2") else "black")
        ax.set(xlim=(-.6,len(xs)-.4),ylim=(-.6,len(ys)-.4),aspect="equal",title=f"{group}\n{bulk}")
        ax.axis("off")
    fig.legend(handles=[Patch(fc=colors["D"],ec=".3",label="D = contacted dummy"),
                        Patch(fc=colors["A"],label="A/B = active PDIFF branches"),
                        Patch(fc=colors["2"],label="0/1/2 = active branch index")],
               loc="lower center",ncols=3,fontsize=8)
    save(fig,"matching")


def clean_schematic():
    work = ROOT/"work/report-final-review"
    lines = (work/"reference-c-report.svg").read_text().splitlines()
    # Keep electrical symbol text and annotated outlines. The prose annotations
    # are described in the report margin-free caption and matching figure.
    lines = [line for line in lines if not (line.startswith("<text") and
             ('font-size="9.21045"' in line and ('fill="#cccccc"' in line)))]
    (work/"reference-c-editorial.svg").write_text("\n".join(lines)+"\n")

def large_floorplans():
    work = ROOT / "work/report-final-review"
    sources = {"height": "adjacency-5gqf0aiu/review-1.svg",
               "cooptimized": "cooptimized-npqji87a/floorplan.svg"}
    for kind, source in sources.items():
        svg = (ROOT / "work/layout/floorplan-exploration" / source).read_text()
        match = re.search(r'viewBox="[-.\d]+ [-.\d]+ ([.\d]+) ([.\d]+)"', svg)
        width, height = (float(value) for value in match.groups())
        svg = svg.replace('width="1000"', f'width="1000" height="{1000*height/width:.3f}"', 1)
        (work / f"editorial-floorplan-{kind}.svg").write_text(svg)


if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--final-corrections", action="store_true")
    args = parser.parse_args()
    jobs = ((historical_offset, transient) if args.final_corrections else
            (ac, pvt, resistance, histograms, transient, historical_offset, matching, clean_schematic, large_floorplans))
    for job in jobs:
        job()
