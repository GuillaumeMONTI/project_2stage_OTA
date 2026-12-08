"""Generate final critical-corner and diagnostic resistance comparisons."""
import argparse
import json
from pathlib import Path
from tempfile import mkdtemp

import characterize_ota_layout as nominal
from report_ota_layout_characterization import summarize
from requalify_ota_compensation import configure, write
import run_ota_post_layout_pvt as pvt
from run_ota_final_mc import PHYS

ELECTRICAL = Path("work/post-layout/compensation-C/route-spacing-repair")


def configure_views():
    configure(ELECTRICAL)
    nominal.ROUTE = (nominal.ROOT/PHYS/"route-spacing-repair").resolve()
    nominal.PEX = nominal.ROUTE/"pex-diagnostic"
    nominal.PLAN = (nominal.ROOT/PHYS/"placement").resolve()


def diagnostics(root, corner, temp, supply):
    configure_views()
    out = root/"diagnostic"/f"{corner}_{temp}_{supply:.2f}"
    out.mkdir(exist_ok=True,parents=True)
    if (out/"result.json").exists():
        return
    rows, network, mapping = nominal.diagnostic(pvt.core("E"))
    copy = out/"diagnostic_rc.spice"
    copy.write_text(f"* Geometry-based net1 and Vout model. Other parasitics from unchanged Magic RC.\n"
                    f"{network}\n.subckt {nominal.CELL} {nominal.PINS}\n"
                    + "\n".join(rows) + f"\n.ends {nominal.CELL}\n")
    pvt.CORE["F"] = copy.resolve()
    attempt = Path(mkdtemp(prefix="attempt-",dir=out))
    (attempt/"bench.spice").write_text(pvt.make_pvt(corner,temp,supply,("E","F")))
    pvt.simulate(attempt,timeout=420)
    write(out/"result.json",dict(attempt=attempt.name,rows=pvt.results(attempt,("E","F"),corner,temp,supply),
                                mesh_device_mapping=mapping))


def critical(root, view, corner, temp, supply, load, use_run_sources=False):
    if use_run_sources:
        configure(root)
    else:
        configure_views()
    base = (root/"critical"/f"{corner}_{temp}_{supply:.2f}").resolve()
    nominal.RUN = base
    out = base/"cases"/f"{view}_{load}p"
    out.mkdir(exist_ok=True,parents=True)
    if (out/"metrics.json").exists():
        return
    destination = base/f"{view}.spice"
    destination.write_text(f".subckt {nominal.CELL} {nominal.PINS}\n" +
                           "\n".join(pvt.core(view))+f"\n.ends {nominal.CELL}\n")
    for analysis, traces in (("open",("open",)),("closed",("closed","noise","psrr","tran","settle"))):
        if all((out/f"{name}.dat").is_file() for name in traces):
            continue
        attempt = Path(mkdtemp(prefix=analysis+"-",dir=out))
        text = nominal.bench(out,view,load,analysis)
        text = text.replace(f".lib {nominal.LIBRARY} tt","\n".join(pvt.model_include(pvt.MODEL_MAP[corner])))
        text = text.replace(".temp 27",f".temp {temp}").replace("Vdd VDD 0 dc 1.8",f"Vdd VDD 0 dc {supply}")
        (attempt/"bench.spice").write_text(text)
        pvt.simulate(attempt,timeout=420)
        for trace in traces:
            (out/f"{trace}.dat").write_bytes((attempt/f"{trace}.dat").read_bytes())
        (out/f"{analysis}.log").write_bytes((attempt/"ngspice.log").read_bytes())
    write(out/"metrics.json",summarize(out))


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("root",type=Path)
    p.add_argument("job",choices=("diagnostic","critical"))
    p.add_argument("corner")
    p.add_argument("temp",type=int)
    p.add_argument("supply",type=float)
    p.add_argument("--view",default="E")
    p.add_argument("--load",type=int,default=2)
    p.add_argument("--use-run-sources", action="store_true")
    a=p.parse_args()
    if a.job=="diagnostic":
        diagnostics(a.root,a.corner,a.temp,a.supply)
    else:
        critical(a.root,a.view,a.corner,a.temp,a.supply,a.load,a.use_run_sources)
