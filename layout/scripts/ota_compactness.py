"""Measure and render standalone OTA occupancy from exported GDS."""
import argparse
import json
from pathlib import Path

import klayout.db as db
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import PathPatch

from audit_mirror import polygon_path


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("route", type=Path)
    parser.add_argument("placement", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=True)
    policy_path = Path(__file__).resolve().parents[1] / "constraints/physical_review.json"
    screen = json.loads(policy_path.read_text())["compactness_screen"]
    layout = db.Layout()
    layout.read(str(args.route / "ota_2stage_transistor.gds"))
    top = layout.top_cell()
    scale = layout.dbu
    floorplan = json.loads((args.placement / "approved_floorplan.json").read_text())
    devices = json.loads((args.placement / "placement.json").read_text())["devices"]
    def units(v):
        return round(v / scale)
    def rect(b):
        x, y, w, h = b
        return db.Region(db.Box(units(x), units(y), units(x+w), units(y+h)))
    def layer(number, datatype=20):
        index = layout.find_layer(number, datatype)
        return db.Region(top.begin_shapes_rec(index)).merged() if index is not None else db.Region()
    def area(region):
        return round(region.area()*scale**2, 6)

    layers = {"DIFF":layer(65), "POLY":layer(66), "NWELL":layer(64), "TAP":layer(65,44),
              "LI":layer(67), **{f"M{i}":layer(67+i) for i in range(1,6)},
              "MIM":layer(89,44)}
    layers.update({name:layer(number,44) for name,number in
                   (("LICON",66),("MCON",67),("VIA1",68),("VIA2",69),("VIA3",70),("VIA4",71))})
    active = db.Region()
    dummy = db.Region()
    groups = {}
    dummy_groups = {}
    channels = layers["DIFF"] & layers["POLY"]
    unclassified = []
    for shape in layers["DIFF"].each():
        part = db.Region(shape)
        gates = part & channels
        b = shape.bbox()
        matches = [d for d in devices if b.contains(db.Point(
            *(units(value*.005) for value in d["center_grid"])))
            and any(g.bbox().contains(db.Point(*(units(value*.005) for value in d["center_grid"])))
                    for g in gates.each())]
        names = {d["instance"] for d in matches}
        if names and all(name.startswith("DU_") for name in names):
            dummy.insert(shape)
            key = next(iter(names)).split("_")[1]
            dummy_groups.setdefault(key, db.Region()).insert(shape)
        elif names and all(not name.startswith("DU_") for name in names):
            active.insert(shape)
            key = next(iter(names)).split("_")[0]
            groups.setdefault(key, db.Region()).insert(shape)
        else:
            unclassified.append(str(b))
    geom = floorplan["physical_geometry"]
    passive = db.Region()
    stage_regions = {}
    for block in floorplan["blocks"]:
        bx, by = block["origin"]
        bw, bh = block["option"]["size"]
        stage_regions[block["group"]] = rect((bx, by, bw, bh))
        if block["group"] == "MILLER":
            for x, y, w, h, role in block["option"]["sites"]:
                if role == "R":
                    passive |= rect((bx+x-w/2, by+y-h/2, w, h))
    protected = db.Region()
    for cap in geom["capacitors"]:
        passive |= rect(cap["footprint"])
        protected |= rect(cap["box"])
    envelope = db.Region(top.bbox())
    routes = db.Region()
    for name in ("LI","M1","M2","M3","M4","M5"):
        routes |= layers[name]
    reservations = db.Region()
    for name, region in stage_regions.items():
        if name != "MILLER":
            reservations |= region
    # The clearance screen is a review heuristic, not a PDK rule.
    # Preserve complete matching envelopes, metal access and narrow gaps.
    reserved = reservations | layers["NWELL"] | routes.sized(units(screen["metal_clearance_um"])) | layers["POLY"] | layers["DIFF"]
    remaining = envelope.dup()
    buckets = {}
    for name, region in (("functional_diffusion",active), ("dummy_diffusion",dummy),
                         ("tap_guard_diffusion",layers["TAP"]), ("passive_footprint",passive),
                         ("protected_keepout",protected), ("routing_projection",routes),
                         ("routing_clearance",routes.sized(units(screen["metal_clearance_um"]))),
                         ("other_reserved",reserved)):
        buckets[name] = region & remaining
        remaining -= region
    radius = units(screen["open_area_square_um"] / 2)
    recover = remaining.sized(-radius, 2).sized(radius, 2) & remaining
    buckets["potentially_recoverable"] = recover
    buckets["narrow_clearance_or_residual"] = remaining - recover
    report = {"area_um2": {"bbox":area(envelope), **{n:area(r) for n,r in buckets.items()}},
              "functional_diffusion_fraction":area(active)/area(envelope),
              "potentially_recoverable_fraction":area(recover)/area(envelope),
              "gross_area_um2":{"routing_projection":area(routes), "protected_keepout":area(protected)},
              "unclassified_diff_boxes_dbu":unclassified,
              "groups":{n:{"functional_um2":area(r),"dummy_um2":area(dummy_groups.get(n,db.Region())),
                           "planned_envelope_um2":area(stage_regions[n]),
                           "active_bounds_um":[v*scale for v in (r.bbox().left,r.bbox().bottom,r.bbox().right,r.bbox().top)]}
                        for n,r in groups.items()},
              "recoverable_regions":[{"area_um2":area(db.Region(r)),
                                     "bounds_um":[v*scale for v in (r.bbox().left,r.bbox().bottom,r.bbox().right,r.bbox().top)]}
                                     for r in sorted(recover.each(),key=lambda r:r.area(),reverse=True)],
              "screen":screen,
              "method":"Disjoint priority buckets; routing is projected painted metal/LI. Passive footprints come from qualified primitive placement outlines."}
    (args.output/"compactness.json").write_text(json.dumps(report,indent=2)+"\n")
    colors = dict(zip(layers, ("#78c583","#f39981","#688c73","#f4cd60","#c8c9cd",
                               "#518cff","#f5aa46","#e36ca9","#51d9b8","#a0b1ed","#d85caa")))
    colors.update({name:"#e7e8ee" for name in ("LICON","MCON","VIA1","VIA2","VIA3","VIA4")})
    variants = {"DIFF":["DIFF"],"DIFF-POLY":["DIFF","POLY"],"DIFF-POLY-NWELL":["NWELL","DIFF","POLY"],
                "TAP-NWELL":["NWELL","TAP"],"complete":list(layers),
                **{n:[n] for n in ("LI","M1","M2","M3","M4","M5")}}
    bounds = top.bbox()
    for view, names in {**variants,"unused-area":[]}.items():
        fig, ax = plt.subplots(figsize=(8,8))
        ax.set_facecolor("#202733")
        shown = [(n,layers[n],colors[n]) for n in names]
        if view == "unused-area":
            shown = [("Reserved / occupied",envelope-remaining,"#53667a"),
                     ("Narrow residual",buckets["narrow_clearance_or_residual"],"#8394a7"),
                     ("Potentially recoverable",recover,"#f2c65d")]
        for n,r,c in shown:
            for i, shape in enumerate(r.each()):
                ax.add_patch(PathPatch(polygon_path(shape,scale),facecolor=c,edgecolor=c,
                                       linewidth=.15,alpha=.72,label=n if i==0 else None))
        ax.set(xlim=(bounds.left*scale-.5,bounds.right*scale+.5),
               ylim=(bounds.bottom*scale-.5,bounds.top*scale+.5),aspect="equal",
               xlabel="X (µm)",ylabel="Y (µm)",title=f"{args.route.name} · {view}")
        if ax.get_legend_handles_labels()[0]:
            ax.legend(loc="upper left", bbox_to_anchor=(1,1),fontsize=8)
        fig.savefig(args.output/f"{view}.png",dpi=140,bbox_inches="tight")
        plt.close(fig)


if __name__ == "__main__":
    main()
