"""Audit MOS multiplicity semantics by comparing grouped and unit-expanded schematic."""
import argparse
import os
from pathlib import Path
import re
from tempfile import mkdtemp

from requalify_ota_compensation import write
from run_ota_final_mc import deck, result, body, ROOT
from run_ota_post_layout_pvt import simulate


def main(out):
    os.environ.update(OMP_NUM_THREADS="1",OMP_THREAD_LIMIT="1")
    out.mkdir(exist_ok=True,parents=True)
    evidence=[]
    view="C_schematic"
    rows,_=body(view)
    marker="inferred"
    for state in ("grouped","expanded"):
        text=deck(view,27,1.8,69501,"off",60,
                  model_cache=(ROOT/"work/post-layout/final-statistical/models"))
        if state=="expanded":
            for line in rows:
                if "fet_01v8" not in line:
                    continue
                params=dict(w.split("=",1) for w in line.split() if "=" in w)
                count=int(params.get("mult","1"))
                if int(params.get("m","1"))!=count:
                    raise ValueError(f"m and mult mismatch on {line}")
                if count==1:
                    continue
                head,rest=line.split(" ",1)
                rest=re.sub(r"(?i)\s+(?:mult|m)=\S+","",rest)
                expanded="\n".join(f"{head}_unit{i} {rest} mult=1" for i in range(count))
                text=text.replace(line,expanded,1)
        attempt=Path(mkdtemp(prefix=state+"-",dir=out))
        (attempt/"bench.spice").write_text(text)
        simulate(attempt,timeout=140)
        scalars,metrics=result(attempt,view,27,1.8,69501,"off",60)
        evidence.append(dict(state=state,attempt=attempt.name,scalars=scalars,metrics=metrics))
    ratios={k:max(abs(x[k]-y[k]) for x,y in zip(evidence[0]["metrics"],evidence[1]["metrics"]))
            for k in ("gain_dB","UGF_Hz","PM_min_deg","GM_min_dB","current_A","vos_uV")}
    write(out/"result.json",dict(comparison=evidence,max_difference=ratios))


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("out",type=Path)
    main(p.parse_args().out)
