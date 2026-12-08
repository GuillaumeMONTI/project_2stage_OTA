"""Stage evidence used by the final report without changing archived simulations."""
import csv
from hashlib import sha256
import json
from pathlib import Path
import shutil

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

ROOT=Path(__file__).resolve().parents[1]
WORK=ROOT/"work"
REPORT=ROOT/"report"
DEST=REPORT/"figures/final"
LAY=WORK/"layout/ota_approved_implementation/compensation-C-local1/route-spacing-repair"
POST=WORK/"post-layout"
FINAL=POST/"final-statistical"
MILLER=POST/"miller-robustness"
COMP=POST/"compensation-C/analysis"
EXPLORE=POST/"compensation-16s5hakz/analysis"
ACCEPT=POST/"reference-C-acceptance/analysis"
PLOT=LAY/"compactness"
ASSETS={
    "complete.png":PLOT/"complete.png",
    "diff.png":PLOT/"DIFF.png",
    "metal1.png":PLOT/"M1.png",
    "metal2.png":PLOT/"M2.png",
    "supply-metals.png":LAY/"M3-M4.png",
    "unused-area.png":PLOT/"unused-area.png",
    "matching.png":FINAL/"physical-previews/matching-matrices.png",
    "miller-routing.png":FINAL/"physical-previews/miller-network.png",
    "bias-routing.png":FINAL/"physical-previews/bias-network.png",
    "psrr-comparison.png":COMP/"psrr_comparison.png",
    "mc-corners.pdf":FINAL/"analysis/voltage_temperature.pdf",
    "input-routes.png":LAY/"input-routing-annotated.png",
    "nominal-ac.pdf":FINAL/"analysis/nominal_open_loop.pdf",
    "nominal-mc.pdf":FINAL/"analysis/nominal_distributions.pdf",
    "psrr-paths.pdf":MILLER/"analysis/psrr_paths.pdf",
    "coupling-matrix.pdf":MILLER/"inventory/route-spacing-repair/distributed_rc/coupling_heatmap.pdf",
    "coupling-anchors.pdf":MILLER/"analysis/gds_coupling_anchors.pdf",
    "compensation-contours.png":EXPLORE/"refine_design_space.png",
    "pareto.png":EXPLORE/"refine_pareto.png",
    "prediction-vs-extracted.png":COMP/"diagnostic_vs_extracted.png",
    "resistance-only.pdf":MILLER/"analysis/independent_resistance.pdf",
    "gm-waivers.pdf":ACCEPT/"gain_margin_waivers.pdf",
    "follower-replay.pdf":ACCEPT/"worst_draw_transient.pdf",
}
VECTOR={
    "reference-c-schematic.pdf":WORK/"report-final-review/reference-c-report.svg",
    "floorplan-height.pdf":WORK/"layout/floorplan-exploration/adjacency-5gqf0aiu/review-1.svg",
    "floorplan-cooptimized.pdf":WORK/"layout/floorplan-exploration/cooptimized-npqji87a/floorplan.svg",
}


def rows(path):
    with path.open() as stream:
        return list(csv.DictReader(stream))


def tt(s):
    return r"\texttt{"+s.replace("_",r"\_")+"}"


def parasitic_tables():
    folder=MILLER/"inventory/route-spacing-repair/distributed_rc"
    for filename,suffix,column in (("top_capacitors","cap","value_fF"),("top_resistors","res","value_ohm")):
        text=[]
        for r in rows(folder/f"{filename}.csv"):
            net=tt(r["net_a"])
            if r["net_a"]!=r["net_b"]:
                net+=r"\,/\, "+tt(r["net_b"])
            value=float(r[column])
            text.append(f'{r["rank"]} & {tt(r["element"])} & {net} & {value:,.3f} \\\\')
        (REPORT/"generated"/f"final_top_{suffix}.tex").write_text("\n".join(text)+"\n"+r"\bottomrule" + "\n")


def pvt():
    data=rows(COMP/"deterministic_405.csv")
    assert len(data)==405
    keys=(("GM_min_dB","Gain margin (dB)",10,1),("PM_min_deg","Phase margin (°)",60,1),
          ("UGF_Hz","Unity-gain frequency (MHz)",None,1e-6),
          ("gain_dB","Low-frequency gain (dB)",80,1))
    colors={-40:"#21629b",27:"#328872",125:"#b95832"}
    fig,axes=plt.subplots(2,2,figsize=(9,5.6),layout="constrained")
    for ax,(key,label,target,scale) in zip(axes.flat,keys,strict=True):
        for t,color in colors.items():
            group=[r for r in data if int(r["temperature_C"])==t]
            ax.scatter([float(r["load_pF"]) for r in group],[scale*float(r[key]) for r in group],
                        color=color,s=8,alpha=.55,label=f"{t} °C")
        ax.set(xlabel="Load capacitance (pF)",ylabel=label)
        if target: ax.axhline(target,color="#777777",linestyle="--",lw=.8)
        ax.grid(alpha=.2)
    axes.flat[0].legend(fontsize=8,loc="best")
    fig.savefig(DEST/"final-pvt.pdf")
    plt.close(fig)


def main():
    DEST.mkdir(exist_ok=True,parents=True)
    manifest={}
    for name,p in ASSETS.items():
        shutil.copyfile(p,DEST/name)
        manifest[name]={"source":str(p.relative_to(ROOT)),"sha256":sha256(p.read_bytes()).hexdigest()}
    parasitic_tables()
    pvt()
    manifest["final-pvt.pdf"]={"source":str((COMP/"deterministic_405.csv").relative_to(ROOT)),
                              "sha256":sha256((COMP/"deterministic_405.csv").read_bytes()).hexdigest()}
    for name,p in VECTOR.items():
        manifest[name]={"source":str(p.relative_to(ROOT)),"sha256":sha256(p.read_bytes()).hexdigest(),"conversion":"CairoSVG SVG to PDF"}
    for name,record in manifest.items():
        artifact=DEST/name
        if artifact.is_file():
            record["artifact_sha256"]=sha256(artifact.read_bytes()).hexdigest()
    (REPORT/"generated/final_asset_manifest.json").write_text(json.dumps(manifest,indent=2)+"\n")


if __name__=="__main__":
    main()
