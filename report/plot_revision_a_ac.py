"""Replot selection Figure 6 from four saved Revision A AC traces."""

import argparse
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archive", type=Path, help="directory containing the four original AC .dat files")
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    plt.rcParams.update({"font.family": "DejaVu Sans", "pdf.fonttype": 42})
    fig, (magnitude, phase) = plt.subplots(2, 1, sharex=True, figsize=(7.1, 5.2),
                                         layout="constrained")
    for (name, resistance), color in zip(
        (("SHORT", "0"), ("19k", "19k"), ("110k", "110k"), ("180k", "180k")),
        ("#276495", "#ac491f", "#397443", "#7d4d8c"),
    ):
        f, db, raw = np.loadtxt(args.archive / f"ac_CL4pF_CM736p44fF_RZ{name}.dat",
                               skiprows=1, unpack=True)
        deg = np.rad2deg(np.unwrap(np.deg2rad(raw)))
        crossings = np.flatnonzero((db[:-1] >= 0) & (db[1:] < 0))
        if len(crossings) != 1:
            raise ValueError(f"{name}: audit multiple or missing descending crossings")
        i = crossings[0]
        part = db[i] / (db[i] - db[i + 1])
        unity = np.exp(np.log(f[i]) + part * np.log(f[i+1] / f[i]))
        p = deg[i] + part * (deg[i+1] - deg[i])
        print(f"{name}: {unity/1e3:.3f} kHz, PM {180+p:.3f}°")
        magnitude.semilogx(f, db, color=color, label=f"{resistance}Ω  |  PM {180+p:.2f}°")
        phase.semilogx(f, deg, color=color)
        for ax in (magnitude, phase):
            ax.axvline(unity, color=color, alpha=.42, lw=.7, ls=":")
        magnitude.plot(unity, 0, "o", ms=3, color=color)
        phase.plot(unity, p, "o", ms=3, color=color)
        phase.annotate("", (unity, p), (unity, -180),
                       arrowprops={"arrowstyle": "|-|", "color": color, "lw": 1})
    magnitude.axhline(0, color=".3", lw=.65, ls="--")
    phase.axhline(-180, color=".3", lw=.65, ls="--")
    magnitude.set_ylabel("Magnitude (dB)")
    phase.set_ylabel("Unwrapped phase (°)")
    phase.set_xlabel("Frequency (Hz)")
    magnitude.legend(title="RMILLER | Margin at unity", fontsize=8, loc="upper right")
    for ax in (magnitude, phase):
        ax.grid(True, which="major", color=".86")
        ax.set_xlim(1e1, 1e8)
    fig.savefig(args.output)


if __name__ == "__main__":
    main()
