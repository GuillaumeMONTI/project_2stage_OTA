"""Summarize nominal OTA waveforms, margins and perturbation comparisons."""
import argparse
import csv
import json
from pathlib import Path
import re

import numpy as np

from run_ota_dual_reference_pvt import measures
from characterize_ota_layout import PEX, NETS, family


MAIN = ("A", "B", "B_dummy", "C", "D", "E", "F")
QUANTITIES = ("gain_dB","UGF_Hz","PM_min_deg","GM_min_dB","dc_gain_dB","gain_1kHz_dB","vout_V","supply_A",
              "bias_V","out_s1_V","vdiode_n_V","VCM_V","net1_V",
              "sr_rise_V_us","sr_fall_V_us","settle_rise_s","settle_fall_s",
              "psrr_1Hz_dB","psrr_1kHz_dB","psrr_100kHz_dB","psrr_1MHz_dB","psrr_10MHz_dB",
              "inoise_V","onoise_V","closed_bw_Hz")


def table(path):
    return np.loadtxt(path,skiprows=1,ndmin=2)


def crossing(t, y, level, up):
    i = np.flatnonzero((y[:-1] < level) & (y[1:] >= level) if up else
                       (y[:-1] > level) & (y[1:] <= level))
    if not len(i):
        return None
    i = i[0]
    return float(t[i] + (t[i+1]-t[i])*(level-y[i])/(y[i+1]-y[i]))


def settle(t, y, start, stop, tolerance=.00001):
    mask = (t >= start) & (t < stop)
    t,y = t[mask],y[mask]
    reference = float(np.median(y[t > stop-.5e-6]))
    out = np.flatnonzero(np.abs(y-reference) > tolerance)
    if len(out) and out[-1]+1 == len(y):
        return None, reference
    return (float(t[out[-1]+1]-start) if len(out) else 0), reference


def logged(path):
    return {k.lower():float(v) for k,v in re.findall(
        r"(?m)^(\S+)\s*=\s*([-+]?[\d.]+(?:e[-+]?\d+)?)\s*$",path.read_text(),re.I)}


def summarize(case):
    a = table(case/"open.dat")
    result = measures(a.tolist())
    result["gain_1kHz_dB"] = float(np.interp(3,np.log10(a[:,0]),a[:,1]))
    if not (case/"closed.dat").is_file():
        return result
    op = logged(case/"closed.log")
    retry = case/"closed_retry.log"
    if retry.is_file():
        op.update(logged(retry))
    fields = {"vout_V":"v(vout)", "supply_A":"-i(vdd)", "bias_V":"v(ibias_500na)",
              "out_s1_V":"v(x1.out_s1)", "vdiode_n_V":"v(x1.vdiode_n)",
              "VCM_V":"v(x1.vcm)", "net1_V":"v(x1.net1)",
              "inoise_V":"inoise_total", "onoise_V":"onoise_total"}
    result.update({k:op.get(label) for k,label in fields.items()})
    dc = case.parent.parent/"supplemental"/(case.name.rsplit("_",1)[0]+"_2p")/"dc_tf.log"
    if dc.is_file():
        values = logged(dc)
        result["supply_A"] = values.get("-i(vdd)",result["supply_A"])
        result["vout_V"] = values.get("v(vout)",result["vout_V"])
        if values.get("transfer_function"):
            result["bias_release_tf_gain_dB"] = 20*np.log10(abs(values["transfer_function"]))
        limit=dc.with_name("dc_asymptote.dat")
        if limit.exists():
            low=table(limit)
            if np.ptp(low[:,1]) < .02 and abs(low[0,1]-result["gain_dB"]) < .1:
                result["dc_gain_dB"] = float(low[0,1])

    mos = {}
    for key,v in op.items():
        name = re.fullmatch(r"@m\.x1\.([^\.]+)\.[^\[]+\[([^]]+)\]",key)
        if name:
            mos.setdefault(name[1],{})[name[2]]=v
    for m in mos.values():
        if all(k in m for k in ("vgs","vth","vds","vdsat")):
            # BSIM reports polarity-normalized vgs and vds. When vds
            # is negative the other diffusion is the effective source.
            m["effective_vgs_V"] = m["vgs"]-min(0,m["vds"])
            m["inversion_screen"] = "below_model_threshold" if m["effective_vgs_V"] < abs(m["vth"]) else "above_model_threshold"
            m["vds_minus_vdsat_V"] = abs(m["vds"])-abs(m["vdsat"])
            m["region_screen"] = "saturation_side" if m["vds_minus_vdsat_V"] >= 0 else "linear_side"
    for line in (case.parent.parent/(case.name.rsplit("_",1)[0]+".spice")).read_text().splitlines():
        words = line.lower().split()
        if not words or words[0] not in mos:
            continue
        drain, gate, source, body = (node.split(".")[0] for node in words[1:5])
        if drain == gate == source == body:
            role = "dummy"
        elif gate in {"vin_n", "vin_p"}:
            role = "PDIFF_" + gate[-1].upper()
        elif body == "vdd":
            terminals = {drain,source}
            role = ("PTAIL_0" if "ibias_500na" in terminals else
                    "PTAIL_1" if "vcm" in terminals else "PTAIL_2")
        else:
            role = ("NLOAD_2" if gate == "out_s1" else
                    "NLOAD_0" if "vdiode_n" in {drain,source} else "NLOAD_1")
        mos[words[0]]["role"] = role
    probe = case.parent.parent/"supplemental"/(case.name.rsplit("_",1)[0]+"_2p")/"node_dc.log"
    if probe.is_file():
        groups={}
        for node, value in logged(probe).items():
            match=re.fullmatch(r"v\(x1\.([^.)]+)(?:\.[^)]*)?\)",node)
            if match:
                groups.setdefault(match[1],[]).append(value)
        result["sensitive_node_DC_voltage_ranges"]={
            n:[min(values),max(values)] for n,values in groups.items()}
        for name, net in (("out_s1_V","out_s1"),("vdiode_n_V","vdiode_n"),("VCM_V","vcm"),("net1_V","net1")):
            if net in groups:
                result[name]=float(np.median(groups[net]))
    result["transistor_operating_points"] = mos
    if not all((case/f"{n}.dat").exists() for n in ("tran","settle","psrr")):
        return result
    t, _, y = table(case/"tran.dat").T
    for up, field, lo, hi in ((True,"rise",.51,.69),(False,"fall",.69,.51)):
        q1,q2 = crossing(t,y,lo,up),crossing(t,y,hi,up)
        result["sr_"+field+"_V_us"] = .18e-6/(q2-q1) if q1 is not None and q2 is not None else None
        q = crossing(t,y,.6,up)
        result[f"sr_{field}_mid_V_us"] = float(np.interp(q,t,np.gradient(y,t))*1e-6) if q else None
    t, _, y = table(case/"settle.dat").T
    for prefix,start,stop in (("rise",5e-6,15e-6),("fall",15e-6,25e-6)):
        duration, steady = settle(t,y,start,stop)
        result[f"settle_{prefix}_s"] = duration
        result[f"settle_{prefix}_final_V"] = steady
        result[f"settle_{prefix}_overshoot_V"] = float(max(0, np.max(
            (y[(t>=start)&(t<stop)]-steady)*(1 if prefix=="rise" else -1))))
    f, p = table(case/"psrr.dat").T
    for label,frequency in (("1Hz",1),("1kHz",1e3),("100kHz",1e5),("1MHz",1e6),("10MHz",1e7)):
        result[f"psrr_{label}_dB"] = float(np.interp(np.log10(frequency),np.log10(f),p))
    f, g, _ = table(case/"closed.dat").T
    x = crossing(np.log10(f),g,g[0]-3,False)
    result["closed_bw_Hz"] = 10**x if x is not None else None
    return result


def mode_results(case):
    results = []
    for r in (100,10_000,100_000):
        diff = case/f"modes_{r}_diff.dat"
        common = case/f"modes_{r}_common.dat"
        if not diff.exists() or not common.exists():
            continue
        def data(path):
            rows = table(path)
            return rows[:,0], rows[:,1::2]+1j*rows[:,2::2]
        f,d = data(diff)
        ff,c = data(common)
        assert np.array_equal(f,ff)
        v_diff = d[:,1]-d[:,2]
        i_diff = (-d[:,3]-d[:,4])/2
        y = i_diff/v_diff
        cmrr = 20*np.log10(abs(d[:,0]/(2*c[:,0])))
        ratio = abs(v_diff)
        c_eff = y.imag/(2*np.pi*f)
        bw = crossing(np.log10(f),20*np.log10(ratio),20*np.log10(ratio[0])-3,False)
        for hz in (1000,100000,1000000,10000000):
            idx = np.argmin(abs(f-hz))
            results.append(dict(source_R_ohm=r,frequency_Hz=float(f[idx]),
                diff_pin_gain=float(ratio[idx]),differential_loading_bw_Hz=10**bw if bw is not None else None,
                diff_input_Z_ohm=float(1/abs(y[idx])),diff_effective_cap_F=float(c_eff[idx]),
                differential_gain_dB=float(20*np.log10(abs(d[idx,0]))),
                common_gain_dB=float(20*np.log10(abs(2*c[idx,0]))),CMRR_dB=float(cmrr[idx])))
    return results


def write_csv(path, rows):
    if not rows:
        return
    with path.open("w") as stream:
        writer=csv.DictWriter(stream, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)


def plots(run, results):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    for load in (2,4):
        for kind, labels in (("open",("Gain (dB)","Phase (°)")),
                             ("tran",("Input (V)","Output (V)")),
                             ("settle",("Input (V)","Output (V)")),
                             ("psrr",("PSRR+ (dB)",)),
                             ("noise",("Output (V/√Hz)","Input (V/√Hz)"))):
            fig, axes=plt.subplots(len(labels),1,sharex=True,figsize=(8,5.5),squeeze=False)
            for name in MAIN:
                case=f"{name}_{load}p"
                path=run/"cases"/case/f"{kind}.dat"
                if case not in results or not path.exists():
                    continue
                values=table(path)
                for i,(ax,label) in enumerate(zip(axes[:,0],labels,strict=True)):
                    ax.plot(values[:,0],values[:,i+1],label=name,linewidth=1)
                    ax.set(ylabel=label)
                    ax.grid(alpha=.25)
                    if kind not in {"tran","settle"}:
                        ax.set_xscale("log")
                    if kind=="noise":
                        ax.set_yscale("log")
            if axes[0,0].get_legend_handles_labels()[0]:
                axes[0,0].legend(ncol=4,fontsize=8)
            axes[-1,0].set_xlabel("Time (s)" if kind in {"tran","settle"} else "Frequency (Hz)")
            fig.suptitle(f"{kind} · TT, 27 °C, 1.8 V · {load} pF")
            fig.tight_layout()
            fig.savefig(run/f"{kind}_{load}p.png",dpi=140)
            plt.close(fig)


def feedback_results(run):
    result=[]
    for case in sorted((run/"supplemental").glob("*")):
        for path in sorted(case.glob("feedback_*.dat")):
            if "tran" in path.stem:
                continue
            r = path.stem.rsplit("_",1)[1]
            f,g,phase = table(path).T
            bw = crossing(np.log10(f),g,g[0]-3,False)
            transient = case/f"feedback_tran_{r}.dat"
            if not transient.exists():
                continue
            t,_,y = table(transient).T
            duration, final = settle(t,y,5e-6,13e-6)
            result.append(dict(case=case.name,source_and_feedback_R_ohm=int(r),
                               bandwidth_Hz=10**bw if bw is not None else None,
                               peaking_dB=float(np.max(g)-g[0]),settle_rise_s=duration,
                               overshoot_V=float(max(0,np.max(y[t>=5e-6]-final)))))
    return result



def parasitic_tables(run):
    records, couplings = [], {}
    for view, path in (("D", PEX/"coupling_only.spice"),("E", PEX/"distributed_rc.spice")):
        elements=[]
        for line in path.read_text().splitlines():
            if line.startswith(("R","C")):
                name,a,b,value,*_ = line.split()
                if name.startswith("C"):
                    number = float(value[:-1])*{"f":1,"p":1e3}[value[-1]] if value[-1].isalpha() else float(value)*1e15
                    pair = tuple(sorted((family(a),family(b))))
                    key = (view,*pair)
                    couplings[key] = couplings.get(key,0)+number
                else:
                    number=float(value)
                elements.append((name,family(a),family(b),number))
        for net in NETS:
            n=net.lower()
            capacitance=[(a,b,value) for name,a,b,value in elements if name.startswith("C") and n in (a,b)]
            resistors=[value for name,a,b,value in elements if name.startswith("R") and n in (a,b)]
            records.append(dict(view=view,net=net,incident_C_fF=sum(v for _,_,v in capacitance),
                                to_ground_C_fF=sum(v for a,b,v in capacitance if n!="gnd" and "gnd" in (a,b)),
                                R_branches=len(resistors),Rmin_ohm=min(resistors,default=None),
                                Rmax_ohm=max(resistors,default=None),R_total_branch_sum_ohm=sum(resistors)))
    write_csv(run/"sensitive_parasitics.csv",records)
    write_csv(run/"coupling_pairs.csv",[dict(view=v,net_a=a,net_b=b,C_fF=c)
              for (v,a,b),c in sorted(couplings.items())])



def report(run):
    result, errors, modes = {},{},[]
    for case in sorted((run/"cases").glob("*")):
        try:
            result[case.name]=summarize(case)
            modes.extend(dict(case=case.name,**x) for x in mode_results(case))
        except (OSError,ValueError,AssertionError) as err:
            errors[case.name]=str(err)
    (run/"metrics.json").write_text(json.dumps(result,indent=2,allow_nan=False)+"\n")
    (run/"analysis_errors.json").write_text(json.dumps(errors,indent=2)+"\n")
    flat = [dict(case=k,**{q:v.get(q) for q in QUANTITIES}) for k,v in result.items()]
    write_csv(run/"nominal.csv",flat)
    write_csv(run/"source_impedance.csv",modes)
    write_csv(run/"finite_feedback.csv",feedback_results(run))
    deltas=[]
    for case, values in result.items():
        load=case.rsplit("_",1)[1]
        for base in ("A","B","E"):
            reference=result.get(f"{base}_{load}",{})
            for metric in QUANTITIES:
                x,y=values.get(metric),reference.get(metric)
                if x is not None and y is not None:
                    deltas.append(dict(case=case,reference=base,metric=metric,value=x,baseline=y,
                                       signed_delta=x-y,absolute_difference=abs(x-y),
                                       relative_percent=100*(x-y)/abs(y) if y and not metric.endswith("_dB") else None,
                                       linear_amplitude_relative_percent=100*(10**((x-y)/20)-1)
                                         if metric.endswith("_dB") else None))
    write_csv(run/"comparisons.csv",deltas)
    parasitic_tables(run)
    plots(run,result)


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("run",type=Path)
    report(parser.parse_args().run)
