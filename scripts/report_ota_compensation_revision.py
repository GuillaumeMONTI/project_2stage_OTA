"""Generate review tables and plots for the routed Reference C revision."""
import argparse
from collections import Counter
import csv
import json
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

from characterize_ota_layout import family
from requalify_ota_compensation import LIMITS, NAMES, failed
from run_ota_post_layout_pvt import load_checkpoints, read_trace


LAYOUT = Path("work/layout/ota_approved_implementation")
PHYSICAL = LAYOUT/"compensation-C-local1"
ELECTRICAL = Path("work/post-layout/compensation-C")
BASE_PVT = Path("work/post-layout/ac-pvt-16s5hakz")
PREDICTION = Path("work/post-layout/compensation-16s5hakz")


def load(path):
    return json.loads(path.read_text())


def csv_read(path):
    with path.open() as stream:
        return list(csv.DictReader(stream))


def csv_write(path, rows):
    if not rows:
        return
    with path.open("w") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)


def capacitance(record):
    value = record.lower()
    multipliers = {"f":1, "p":1e3, "n":1e6, "u":1e9}
    tail = value[-1]
    return float(value[:-1])*multipliers[tail] if tail in multipliers else float(value)*1e15


def parasitics(out, layouts):
    inventory, coupling, nodes = [], [], []
    sources = {"baseline":LAYOUT/"route-16s5hakz", **layouts}
    sensitive = {"vin_p", "vin_n","out_s1","vcm","net1","vout","ibias_500na","vdd","gnd","vdiode_n"}
    for view, p in sources.items():
        deck = p/"pex-diagnostic/distributed_rc.spice"
        paired = Counter()
        resistors = Counter()
        resistance = Counter()
        for line in deck.read_text().splitlines():
            tokens = line.split()
            if len(tokens)<4 or line[:1] not in {"C","R"}:
                continue
            label,a,b,val,*_ = tokens
            pair = tuple(sorted((family(a),family(b))))
            if label.startswith("C"):
                value = capacitance(val)
                paired[pair] += value
                inventory.append(dict(view=view, element=label, node_a=a, node_b=b, capacitance_fF=value))
            elif pair[0]==pair[1]:
                resistors[pair[0]] += 1
                resistance[pair[0]] += float(val)
        coupling.extend(dict(view=view,node_a=a,node_b=b,capacitance_fF=value)
                        for (a,b),value in sorted(paired.items()))
        nodes.extend(dict(view=view, node=node, incident_cap_fF=sum(c for k,c in paired.items() if node in k),
                         same_family_resistors=resistors[node], sum_element_resistance_ohm=resistance[node])
                     for node in sorted(sensitive))
    csv_write(out/"capacitor_elements.csv",inventory)
    csv_write(out/"coupling_comparison.csv",coupling)
    csv_write(out/"sensitive_nodes.csv",nodes)
    paths = [("out_s1","vcm"),("out_s1","vin_p"),("out_s1","vin_n"),("out_s1","net1"),
             ("ibias_500na","gnd"),("ibias_500na","vout"),("ibias_500na","vcm"),("vdd","vout")]
    lookup = {(r["view"],frozenset((r["node_a"],r["node_b"]))):r["capacitance_fF"] for r in coupling}
    fig,ax = plt.subplots(figsize=(12,5),layout="constrained")
    for j,view in enumerate(sources):
        ax.bar([i + (j-1)*.27 for i in range(len(paths))],
               [lookup.get((view,frozenset(pair)),0) for pair in paths],.26,label=view)
    ax.set_xticks(range(len(paths)), [a+" / "+b for a,b in paths],rotation=25,ha="right")
    ax.set(ylabel="Extracted coupling capacitance (fF)", title="Reference B layout and two Reference C routing options")
    ax.legend()
    fig.savefig(out/"sensitive_couplings.png", dpi=150)
    plt.close(fig)


def performance(out, roots):
    old_rows = csv_read(BASE_PVT/"analysis/pvt_metrics.csv")
    old = {(r["corner"],int(r["temperature_C"]),float(r["vdd_V"]),float(r["load_pF"])):r
           for r in old_rows if r["reference"]=="E"}
    diagnostic_rows = csv_read(PREDICTION/"analysis/qualified_points.csv")
    diagnostic = {(r["corner"],int(r["temp_C"]),float(r["vdd_V"]),float(r["load_pF"])):r
                  for r in diagnostic_rows if float(r["c_ff"])==885 and float(r["r_kohm"])==115}
    metrics = ("gain_dB","UGF_Hz","PM_min_deg","GM_min_dB")
    initial, full = [], []
    for name,p in roots.items():
        for r in load_checkpoints(p,"matrix"):
            record = {k:r[k] for k in ("corner","temperature_C","vdd_V","load_pF",*metrics,"current_A","vout_V")}
            initial.append(dict(candidate=name,view=NAMES[r["reference"]],**record,violations="|".join(failed(r))))
        for r in load_checkpoints(p,"full"):
            identity = tuple(r[k] for k in ("corner","temperature_C","vdd_V","load_pF"))
            predicted, baseline = diagnostic[identity], old.get(identity,{})
            record = {k:r[k] for k in ("corner","temperature_C","vdd_V","load_pF",*metrics)}
            compared = {}
            for k in metrics:
                compared[f"{k}_diagnostic"] = float(predicted[k])
                compared[f"{k}_delta_from_diagnostic"] = r[k]-float(predicted[k])
                compared[f"{k}_baseline"] = float(baseline[k]) if baseline else None
            full.append(dict(candidate=name,**record,**compared,violations="|".join(failed(r))))
    csv_write(out/"initial_AC.csv",initial)
    csv_write(out/"deterministic_405.csv",full)
    nominal = []
    baseline_nom = load(BASE_PVT.parent/"review-16s5hakz/metrics.json")
    for name,p in roots.items():
        for path in sorted((p/"nominal/cases").glob("*/metrics.json")):
            r = load(path)
            internal, cl = path.parent.name.rsplit("_",1)
            base = baseline_nom[f"E_{cl}"]
            keys=("gain_dB","supply_A","UGF_Hz","PM_min_deg","GM_min_dB","closed_bw_Hz","sr_rise_V_us",
                  "sr_fall_V_us","settle_rise_s","settle_fall_s","psrr_1MHz_dB","inoise_V","onoise_V")
            nominal.extend(dict(candidate=name,view=NAMES[internal],load_pF=int(cl[:-1]),metric=k,value=r[k],
                                baseline=base[k],delta=r[k]-base[k]) for k in keys)
    csv_write(out/"nominal_comparison.csv",nominal)
    if full:
        fig,axes = plt.subplots(1,3,figsize=(13,4),layout="constrained")
        for ax,k in zip(axes,("GM_min_dB","PM_min_deg","UGF_Hz")):
            x=[r[f"{k}_diagnostic"] for r in full]
            y=[r[k] for r in full]
            if k=="UGF_Hz":
                x=[v/1e6 for v in x]
                y=[v/1e6 for v in y]
            ax.scatter(x,y,s=8,c=[r["load_pF"] for r in full],alpha=.6)
            low=min(x+y)
            high=max(x+y)
            ax.plot([low,high],[low,high],color="#4a535e",linewidth=.8)
            if k in LIMITS:
                ax.axhline(LIMITS[k],linestyle="--",color="#a64825")
            ax.set(title=k if k!="UGF_Hz" else "UGF (MHz)",xlabel="Fixed-parasitic diagnostic",ylabel="Fresh extraction")
        fig.suptitle("Reference C stability across sampled PVT and load")
        fig.savefig(out/"diagnostic_vs_extracted.png",dpi=150)
        plt.close(fig)


def psrr(out, roots):
    paths={"baseline":PREDICTION/"bias-psrr", **{name:path/"bias-psrr" for name,path in roots.items()}}
    rows = []
    fig,axes=plt.subplots(1,2,figsize=(11,4),layout="constrained")
    for name,p in paths.items():
        csv_path=p/"bias_psrr.csv"
        if not csv_path.is_file():
            continue
        rows.extend({"candidate":name,**r} for r in csv_read(csv_path))
        for ax,tag in zip(axes,("ideal","1e+06_1")):
            f,rejection=zip(*read_trace(p/f"base_{tag}.dat"))
            ax.semilogx(f,rejection,label=name)
    for ax,title in zip(axes,("Ideal current source","1 MΩ supply-tracking source")):
        ax.set(title=title,xlabel="Frequency (Hz)",ylabel="PSRR (dB)")
        ax.grid(alpha=.22)
        ax.legend()
    csv_write(out/"finite_source_psrr.csv",rows)
    fig.savefig(out/"psrr_comparison.png",dpi=150)
    plt.close(fig)


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--out",type=Path,default=ELECTRICAL/"analysis")
    args=p.parse_args()
    args.out.mkdir(exist_ok=True,parents=True)
    layout_paths={"Miller only":PHYSICAL/"route-repair","Coupling-aware":PHYSICAL/"route-spacing-repair"}
    electrical_paths={name:ELECTRICAL/path.name for name,path in layout_paths.items()}
    parasitics(args.out,layout_paths)
    performance(args.out,electrical_paths)
    psrr(args.out,electrical_paths)
