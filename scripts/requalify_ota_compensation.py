"""Simulate the verified Reference C layout and its fresh extraction views."""
import argparse
from hashlib import sha256
from itertools import product
import json
from pathlib import Path
from tempfile import mkdtemp

import characterize_ota_layout as nominal
from explore_ota_compensation import loaded_traces
import run_ota_post_layout_pvt as pvt
from report_ota_layout_characterization import summarize
from pvt_config import PROCESS_CORNERS, TEMPERATURES_C, SUPPLIES_V
from run_ota_dual_reference_pvt import measures


QUICK = (("TT", 27, 1.8), ("SNFP", -40, 1.98), ("SS", 125, 1.8),
         ("SNFP", -40, 1.62), ("FNSP", 125, 1.62))
NAMES = {"B":"Reference_C", "C":"devices_only", "D":"coupling_only", "E":"distributed_rc"}
LIMITS = {"gain_dB": 80, "PM_min_deg": 60, "GM_min_dB": 10}


def write(path, data):
    temporary = path.with_suffix(".tmp")
    temporary.write_text(json.dumps(data, indent=2, allow_nan=False)+"\n")
    temporary.replace(path)


def setup(root, layout, reference):
    status = json.loads((layout/"qualification.json").read_text())
    if status["magic_drc"] or status["klayout_drc"] or "uniquely" not in status["netgen"]:
        raise ValueError(f"Unverified candidate {layout}")
    root.mkdir(exist_ok=True, parents=True)
    sources = {"B":reference, **{key: layout/"pex-diagnostic"/(name+".spice")
                                for key,name in NAMES.items() if key!="B"}}
    payload = {name: {"path":str(path.resolve().relative_to(nominal.ROOT)),
                     "sha256":sha256(path.read_bytes()).hexdigest()} for name,path in sources.items()}
    manifest = root/"sources.json"
    if manifest.exists() and json.loads(manifest.read_text()) != payload:
        raise ValueError("Source provenance changed within an existing simulation run")
    write(manifest, payload)


def configure(root):
    sources = json.loads((root/"sources.json").read_text())
    for name, record in sources.items():
        path = nominal.ROOT/record["path"]
        if sha256(path.read_bytes()).hexdigest() != record["sha256"]:
            raise ValueError(f"Modified characterization source: {path}")
        pvt.CORE[name] = path


def prepare(root, batch, stage, views):
    configure(root)
    if stage=="quick":
        jobs = [("ac", *(str(x) for x in case)) for case in QUICK]
    elif stage=="nominal":
        jobs = [("nominal", v, str(load)) for v,load in product(views, (2,4))]
    else:
        samples = pvt.load_checkpoints(root,"matrix")
        if len(samples) != len(QUICK)*8 or any(
                failed(row) for row in samples if row["reference"] == "E"):
            raise ValueError("Initial extracted stability verification must pass before the 405-condition run")
        jobs = [("full", corner,str(t),str(v)) for (corner,_),t,v in
                product(PROCESS_CORNERS,TEMPERATURES_C,SUPPLIES_V)]
    tasks = []
    reused = []
    for mode,*args in jobs:
        path = (root/"nominal/cases"/f"{args[0]}_{args[1]}p"/"metrics.json" if mode=="nominal"
                else root/("matrix" if mode=="ac" else "full")/
                f"{args[0]}_{args[1]}_{float(args[2]):.2f}"/"result.json")
        if path.is_file():
            reused.append(str(path))
            continue
        tasks.append(dict(stage=f"Reference C {stage}",activity=" ".join(args),command=[
            "/home/guillaume/eda/bin/iic-run","python3","scripts/requalify_ota_compensation.py",
            str(root),mode,*args]))
    batch.mkdir(exist_ok=True, parents=True)
    write(batch/"tasks.json", tasks)
    write(batch/"reused_checkpoints.json", reused)


def failed(row):
    return [k for k,v in LIMITS.items() if row[k] is None or row[k]<v]


def initial(root, corner, temp, supply):
    pvt.run_case(root, "matrix", corner, temp, supply)


def full(root, corner, temp, supply):
    base = root/"full"/f"{corner}_{temp}_{supply:.2f}"
    base.mkdir(exist_ok=True, parents=True)
    checkpoint = base/"result.json"
    if checkpoint.exists():
        return
    directory = Path(mkdtemp(prefix="attempt-", dir=base))
    text = ["Reference C extracted multi-load stability",*pvt.model_include(pvt.MODEL_MAP[corner]),
            f".temp {temp}", f".subckt {nominal.CELL} {nominal.PINS}", *pvt.core("E"),
            f".ends {nominal.CELL}", f"X1 VDD ibias_500nA Vout Vin_P Vin_N 0 {nominal.CELL}",
            f"Vdd VDD 0 {supply}","IBIAS ibias_500nA 0 500n","Vin Vin_P 0 DC .6 AC 1",
            "LFB Vin_N Vout 1G","CFB Vin_N 0 1","Cload Vout 0 2p","Iload_test 0 Vout DC 0 AC 0",
            ".control","set wr_singlescale","set wr_vecnames","set numdgt=12",
            "ac dec 200 1 100Meg", "wrdata drive_0.dat v(Vout) v(Vin_N)",
            "alter @Vin[acmag] = 0","alter @Iload_test[acmag] = 1",
            "ac dec 200 1 100Meg","wrdata impedance_0.dat v(Vout) v(Vin_N)","quit",".endc",".end",""]
    (directory/"bench.spice").write_text("\n".join(text))
    pvt.simulate(directory, timeout=360)
    loads = tuple(2+i*.25 for i in range(9))
    traces = loaded_traces(directory, 0, loads)
    if any(len(x)!=1601 or abs(x[-1][0]-1e8)>1 for x in traces.values()):
        raise ValueError("Incomplete load-basis traces")
    rows = [dict(corner=corner, temperature_C=temp, vdd_V=supply, load_pF=load, **measures(traces[load]))
            for load in loads]
    write(checkpoint, {"attempt":directory.name, "rows":rows})


def nominal_case(root, view, load):
    nominal.RUN = (root/"nominal").resolve()
    nominal.RUN.mkdir(exist_ok=True)
    out = nominal.RUN/"cases"/f"{view}_{load}p"
    out.mkdir(exist_ok=True, parents=True)
    if (out/"metrics.json").exists():
        return
    rows = pvt.core(view)
    path = nominal.RUN/f"{view}.spice"
    text = f"* {NAMES[view]} Reference C characterization copy\n.subckt {nominal.CELL} {nominal.PINS}\n"
    text += "\n".join(rows)+f"\n.ends {nominal.CELL}\n"
    if not path.exists():
        from tempfile import NamedTemporaryFile
        with NamedTemporaryFile(dir=path.parent, delete=False, mode="w") as stream:
            stream.write(text)
        Path(stream.name).replace(path)
    for analysis, traces in (("open",("open",)),("closed",("closed","noise","psrr","tran","settle"))):
        if all((out/f"{name}.dat").is_file() for name in traces):
            continue
        attempt = Path(mkdtemp(prefix=analysis+"-", dir=out))
        deck = nominal.bench(out,view,load,analysis)
        lib = f".lib {nominal.LIBRARY} tt"
        deck = deck.replace(lib,"\n".join(pvt.model_include("tt")))
        (attempt/"bench.spice").write_text(deck)
        pvt.simulate(attempt,timeout=420)
        for trace in traces:
            (out/f"{trace}.dat").write_bytes((attempt/f"{trace}.dat").read_bytes())
        (out/f"{analysis}.log").write_bytes((attempt/"ngspice.log").read_bytes())
    write(out/"metrics.json", summarize(out))


def bias_psrr(root):
    from ota_compensation_psrr import run
    data = root/"matrix/TT_27_1.80/result.json"
    records = json.loads(data.read_text())["rows"]
    bias = next(row["bias_V"] for row in records if row["reference"]=="E")
    destination = root/"bias-psrr"
    if not (destination/"bias_psrr.csv").is_file():
        run(destination,bias_dc=bias)


if __name__=="__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("root",type=Path)
    subs = p.add_subparsers(dest="action",required=True)
    p0 = subs.add_parser("setup")
    p0.add_argument("layout",type=Path)
    p0.add_argument("schematic",type=Path)
    pp = subs.add_parser("prepare")
    pp.add_argument("batch",type=Path)
    pp.add_argument("stage",choices=("quick","nominal","full"))
    pp.add_argument("--views",default="BCDE")
    for action in ("ac","full"):
        pc = subs.add_parser(action)
        pc.add_argument("corner")
        pc.add_argument("temp",type=int)
        pc.add_argument("voltage",type=float)
    pn = subs.add_parser("nominal")
    pn.add_argument("view",choices=NAMES)
    pn.add_argument("load",type=int,choices=(2,4))
    subs.add_parser("bias-psrr")
    a = p.parse_args()
    if a.action=="setup":
        setup(a.root,a.layout,a.schematic)
    elif a.action=="prepare":
        prepare(a.root,a.batch,a.stage,a.views)
    else:
        configure(a.root)
        if a.action=="nominal":
            nominal_case(a.root,a.view,a.load)
        elif a.action=="bias-psrr":
            bias_psrr(a.root)
        else:
            (initial if a.action=="ac" else full)(a.root,a.corner,a.temp,a.voltage)
