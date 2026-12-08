"""Measure compensation and coupling sensitivity on the identical saved MC draw."""
import argparse
import json
from pathlib import Path
from tempfile import mkdtemp

from requalify_ota_compensation import write
from run_ota_dual_reference_pvt import measures
from run_ota_post_layout_pvt import read_trace, simulate


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("sample",type=Path)
    parser.add_argument("out",type=Path)
    a=parser.parse_args()
    saved=json.loads((a.sample/"result.json").read_text())
    old=(a.sample/saved["attempt"]/"bench.spice").read_text()
    out=a.out
    out.mkdir(exist_ok=True,parents=True)
    if (out/"result.json").exists():
        return
    window=old.split(".control\n",1)[0]
    # The final Magic Cap terms at the MIM terminal share out_s1.t14 and net1.
    window=window.replace(".ends ota_2stage_transistor",
                          "Ctrial out_s1.t14 net1 0f\nRtrial Vout net1 1e15\n.ends ota_2stage_transistor")
    controls=[".control","set wr_singlescale","set wr_vecnames","set numdgt=13"]
    cases=(("nominal",0,1e15),("miller_plus_35f",35,1e15),("miller_minus_35f",-35,1e15),
           ("R_parallel_2p2M",0,2.2e6),("intersection_plus_C_drop_R",35,2.2e6))
    for tag,c,r in cases:
        controls += [f"alter @c.x1.ctrial[capacitance] = {c}f",
                     f"alter @r.x1.rtrial[resistance] = {r:g}"]
        for load in (2,4):
            controls += [f"alter Cload {load}p","ac dec 200 1 100Meg",
                         "let aol=v(Vout)/(v(Vin_P)-v(Vin_N))",
                         f"wrdata {tag}_{load}.dat db(aol) (180/pi)*cph(aol)"]
    attempt=Path(mkdtemp(prefix="attempt-",dir=out))
    (attempt/"bench.spice").write_text(window+"\n".join([*controls,"quit",".endc",".end",""]))
    simulate(attempt,timeout=420)
    result=[]
    for tag,c,r in cases:
        for load in (2,4):
            trace=read_trace(attempt/f"{tag}_{load}.dat")
            if len(trace)!=1601:
                raise ValueError(f"Incomplete response for {tag} {load}p")
            values=measures(trace)
            if tag=="nominal":
                expected=next(row for row in saved["rows"] if row["load_pF"]==load)
                if abs(values["GM_min_dB"]-expected["GM_min_dB"])>.025:
                    raise ValueError("Unperturbed replay did not match statistical draw")
            result.append(dict(trial=tag,added_cap_fF=c,parallel_R_ohm=r,load_pF=load,**values))
    write(out/"result.json",dict(attempt=attempt.name,seed=saved["rows"][0]["seed"],rows=result))


if __name__=="__main__":
    main()
