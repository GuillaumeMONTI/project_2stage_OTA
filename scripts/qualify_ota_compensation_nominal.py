"""Run finite nominal performance probes on saved diagnostic Miller candidates."""
import argparse
import json
from pathlib import Path
from tempfile import mkdtemp

import characterize_ota_layout as nominal
from explore_ota_compensation import diagnostic_body, dimensions
from report_ota_layout_characterization import summarize
from run_ota_post_layout_pvt import simulate


def main(root,c,r,load):
    variant=f"c{c:g}_r{r:g}"
    nominal.RUN=root.resolve()
    out=(nominal.RUN/"cases"/f"{variant}_{load}p")
    out.mkdir(parents=True,exist_ok=True)
    if (out/"metrics.json").is_file():
        return
    w,l,lr=dimensions(c,r)
    rows=[row.replace("{mc_w}",str(w)).replace("{mc_l}",str(l)).replace("{mr_l}",str(lr))
          for row in diagnostic_body()]
    include=nominal.RUN/f"{variant}.spice"
    include.write_text(f"* {variant} diagnostic geometry, fixed layout parasitics\n"
                       f".subckt {nominal.CELL} {nominal.PINS}\n"
                       +"\n".join(rows)+f"\n.ends {nominal.CELL}\n")
    # Keep unsuccessful attempts and rerun only a missing analysis.
    for analysis,expected in (("open",("open",)),("closed",("closed","noise","psrr","tran","settle"))):
        if all((out/f"{name}.dat").is_file() for name in expected):
            continue
        attempt=Path(mkdtemp(prefix=analysis+"-", dir=out))
        (attempt/"bench.spice").write_text(nominal.bench(out,variant,load,analysis))
        simulate(attempt,timeout=420)
        for name in expected:
            source=attempt/f"{name}.dat"
            if not source.is_file():
                raise RuntimeError(f"Missing completed trace: {source}")
            (out/source.name).write_bytes(source.read_bytes())
        (out/f"{analysis}.log").write_bytes((attempt/"ngspice.log").read_bytes())
    result=summarize(out)
    (out/"metrics.json").write_text(json.dumps(result,indent=2,allow_nan=False)+"\n")


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("root",type=Path)
    p.add_argument("c_ff",type=float)
    p.add_argument("r_kohm",type=float)
    p.add_argument("load",type=int)
    a=p.parse_args()
    main(a.root,a.c_ff,a.r_kohm,a.load)
