"""Measure shortlist nominal performance and isolated passive feasibility."""
import argparse
import json
import os
from pathlib import Path

from sweep_ota_miller_resistance import geometry, ELECTRICAL
from requalify_ota_compensation import configure, write


def coupon(root,c,r):
    from compensation_geometry import coupon as draw
    from optimize_ota_passives import cap_variant, resistor_variants, join_options, extract_parasitics
    from characterize_ota_layout import ROOT
    pdk=Path(os.environ["PDKPATH"])
    tech=json.loads((ROOT/"layout/technology/sky130A_magic.json").read_text())
    out=(root/"geometry"/f"c{c:g}_r{r:g}").resolve()
    out.mkdir(exist_ok=True,parents=True)
    if (out/"result.json").exists():
        return
    w,l,l_res=geometry(c,r)
    cap=draw(out,"cap","C",w,l,1,pdk,tech)
    segment=round((l_res-1.33)/2,2)
    res=draw(out,"res","R",.35,segment,2,pdk,tech)
    if not cap["eligible"] or not res["eligible"] or abs(res["effective_spice_geometry_um"]["l"]-l_res)>.06:
        raise ValueError(f"Unqualified passive geometry: {out}")
    for item in (cap,res):
        item["electrical"].update(extract_parasitics(item,out))
    policy=json.loads((ROOT/"work/layout/ota_approved_implementation/compensation-C-local1/placement/approved_floorplan.json").read_text())
    existing=policy["physical_geometry"]["capacitors"][0]
    rules={"clearance_um":existing["footprint"][0]-existing["box"][0],"protected_layers":existing["protected_layers"]}
    grid=tech["grid_um"]
    options=[]
    for o in ("R0","R90"):
        cap_layout=cap_variant(cap,o,out,grid,rules)
        for res_layout in resistor_variants(res,out,grid,("R0","R90")):
            options.extend(join_options(cap_layout,res_layout))
    options.sort(key=lambda x:x["size"][0]*x["size"][1])
    write(out/"result.json",dict(capacitor=cap,resistor=res,options=options))


def nominal(root,c,r,load):
    import qualify_ota_compensation_nominal as measure
    from run_ota_post_layout_pvt import model_include
    os.environ.update(OMP_NUM_THREADS="1",OMP_THREAD_LIMIT="1",OMP_WAIT_POLICY="PASSIVE")
    configure(ELECTRICAL)
    measure.dimensions=geometry
    bench=measure.nominal.bench
    def selected_models(*args):
        return bench(*args).replace(f".lib {measure.nominal.LIBRARY} tt","\n".join(model_include("tt")))
    measure.nominal.bench=selected_models
    path=root/"nominal"
    path.mkdir(exist_ok=True,parents=True)
    measure.main(path,c,r,load)


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("root",type=Path)
    p.add_argument("stage",choices=("coupon","nominal"))
    p.add_argument("c",type=float)
    p.add_argument("r",type=float)
    p.add_argument("load",type=int,nargs="?")
    a=p.parse_args()
    if a.stage=="coupon":
        coupon(a.root,a.c,a.r)
    else:
        nominal(a.root,a.c,a.r,a.load)
