"""Reproduce selected Monte Carlo draws with device operating-point probes."""
import argparse
import json
from pathlib import Path
from tempfile import mkdtemp

from characterize_ota_layout import family
from requalify_ota_compensation import write
from run_ota_final_mc import body, deck, result
from run_ota_post_layout_pvt import simulate


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("root",type=Path)
    parser.add_argument("view")
    parser.add_argument("temperature",type=int)
    parser.add_argument("supply",type=float)
    parser.add_argument("seed",type=int)
    parser.add_argument("mode",default="combined",nargs="?")
    parser.add_argument("--exact",action="store_true")
    a=parser.parse_args()
    folder="exact-probes" if a.exact else "probes"
    base=a.root/folder/f"{a.view}_{a.temperature}_{a.supply:.2f}_{a.seed}_{a.mode}"
    base.mkdir(exist_ok=True,parents=True)
    if (base/"result.json").exists():
        return
    _,transistors=body(a.view)
    model_names=[]
    for device in transistors:
        model=next(s for s in device if "fet_01v8" in s)
        terminal_families=[family(x) for x in device[1:5]]
        model_names.append((f"@m.x1.{device[0]}.m{model}",terminal_families))
    lines=[f"print {name}[{k}]" for name,_ in model_names
           for k in ("id","gm","gds","vgs","vds","vdsat","vth","cgg","cgd","cgs","cdd")]
    text=deck(a.view,a.temperature,a.supply,a.seed,a.mode,60,model_cache=(a.root/"models").resolve())
    if not a.exact:
        text=text.replace(".control\n","Vcdw mim_dw 0 {sw_cap_mim_dw}\nVcca mim_ca 0 {sw_cap_mim_ca}\n.control\n",1)
    anchor="print v(ibias_500nA)"
    text=text.replace(anchor,anchor+("" if a.exact else " v(mim_dw) v(mim_ca)")+"\n"+"\n".join(lines))
    attempt=Path(mkdtemp(prefix="attempt-",dir=base))
    (attempt/"bench.spice").write_text(text)
    simulate(attempt,timeout=140)
    scalars,rows=result(attempt,a.view,a.temperature,a.supply,a.seed,a.mode,60)
    if not all(name+"[vth]" in scalars for name,_ in model_names):
        raise ValueError("Incomplete per-device operating-point probes")
    write(base/"result.json",dict(attempt=attempt.name,scalars=scalars,rows=rows,
                                 device_terminal_families=dict(model_names)))


if __name__=="__main__":
    main()
