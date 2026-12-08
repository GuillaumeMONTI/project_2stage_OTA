"""Check whether a deterministic DC seed can accelerate unchanged MC draws."""
import argparse
import json
import os
from pathlib import Path
import re
from tempfile import mkdtemp
import time

from requalify_ota_compensation import write
from run_ota_final_mc import result
from run_ota_post_layout_pvt import simulate


def hint(text, supply):
    low = text.lower()
    nets = {n for line in low.splitlines() if line.startswith("x")
            for n in line.split()[1:5]}
    def guesses(name, value):
        candidates=sorted(n for n in nets if n==name or re.fullmatch(re.escape(name)+r"\.t\d+",n))
        return [f"v(x1.{n})={value:.5g}" for n in candidates[:4]]
    points=["v(Vout)=.6", "v(Vin_N)=.6", f"v(ibias_500nA)={supply-1.03:.5g}",
            *guesses("vcm",supply-.4), *guesses("out_s1",.62), *guesses("vdiode_n",.62),*guesses("net1",.6)]
    return text.replace(".control\n",".nodeset "+" ".join(points)+"\n.control\n",1)


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("sample",type=Path)
    parser.add_argument("out",type=Path)
    parser.add_argument("--tight",action="store_true")
    parser.add_argument("--threads",action="store_true")
    a=parser.parse_args()
    saved=json.loads((a.sample/"result.json").read_text())
    bench=(a.sample/saved["attempt"]/"bench.spice").read_text()
    row=saved["rows"][0]
    a.out.mkdir(exist_ok=True,parents=True)
    records=[]
    variants=("tight","tight_nodeset") if a.tight else (("original","single_thread") if a.threads else ("original","nodeset"))
    for mode in variants:
        out=Path(mkdtemp(prefix=mode+"-",dir=a.out))
        candidate=hint(bench,row["vdd_V"]) if "nodeset" in mode else bench
        if a.tight:
            candidate=candidate.replace(".control\n",".options reltol=1e-5 vntol=1e-8 abstol=1e-14\n.control\n",1)
        if mode=="single_thread":
            os.environ["OMP_NUM_THREADS"]="1"
            os.environ["OMP_THREAD_LIMIT"]="1"
            os.environ["OMP_WAIT_POLICY"]="PASSIVE"
            candidate=candidate.replace(".control\n",".control\nset num_threads=1\n",1)
        (out/"bench.spice").write_text(candidate)
        start=time.monotonic()
        simulate(out,timeout=140)
        scalars, rows = result(out,row["view"],row["temp_C"],row["vdd_V"],row["seed"],row["mode"],60)
        records.append(dict(variant=mode,duration_s=time.monotonic()-start,scalars=scalars,rows=rows))
    write(a.out/"comparison.json",records)


if __name__=="__main__":
    main()
