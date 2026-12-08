"""Measure series-voltage loop return for the separate external feedback stress fixture."""
import argparse
import json
import os
from pathlib import Path
import re
from tempfile import mkdtemp

from requalify_ota_compensation import write
from run_ota_dual_reference_pvt import measures
from run_ota_post_layout_pvt import read_trace, simulate


def run(sample,out):
    saved=json.loads((sample/"result.json").read_text())
    text=(sample/saved["attempt"]/"bench.spice").read_text().split(".control\n")[0]
    text=re.sub(r"(?m)^Vp src 0 .*","Vp src 0 dc .6 ac 0",text)
    text=re.sub(r"(?m)^(Rf \S+ )Vin_N (\S+)$",r"\1fbreturn \2",text)
    text += """Vprobe Vin_N fbreturn dc 0 ac 1
.control
set num_threads=1
set wr_singlescale
set wr_vecnames
set numdgt=13
ac dec 200 1 100Meg
let loopvoltage=-v(fbreturn)/v(Vin_N)
wrdata loop.dat db(loopvoltage) (180/pi)*cph(loopvoltage)
quit
.endc
.end
"""
    out.mkdir(exist_ok=True,parents=True)
    attempt=Path(mkdtemp(prefix="attempt-",dir=out))
    (attempt/"bench.spice").write_text(text)
    os.environ.update(OMP_NUM_THREADS="1",OMP_THREAD_LIMIT="1",OMP_WAIT_POLICY="PASSIVE")
    simulate(attempt)
    trace=read_trace(attempt/"loop.dat")
    if len(trace)!=1601:
        raise ValueError(f"Invalid loop trace: {attempt}")
    write(out/"result.json",dict(attempt=attempt.name,original_GM_dB=saved["original_GM_dB"],
          boost=saved.get("loop_boost",1),**measures(trace)))


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("sample",type=Path)
    p.add_argument("out",type=Path)
    a=p.parse_args()
    run(a.sample,a.out)
