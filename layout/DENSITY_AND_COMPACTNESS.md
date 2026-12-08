# Physical compactness and manufacturing density

Use DIFF, DIFF+POLY, DIFF+POLY+NWELL, TAP+NWELL, individual metals,
complete geometry and unused-area views directly from the exported GDS.
Functional DIFF includes source, drain and channel polygons belonging
to verified active MOS. Connected dummy device areas are separate.
TAP measures actual tap-purpose polygons. Passive footprints reserve
the qualified primitive outlines, including contact/access allowance.
The gross routing channel proxy is the union of painted LI and metals.
The disjoint routing figure excludes higher-priority occupied and
protected regions. Neither is a track-capacity calculation.
Reserve matching envelopes, wells, poly and screened metal clearance.
Open the remaining space with a 2 µm square to flag open areas; this
is a placement heuristic and neither a manufacturability check nor a
claim that the flagged area can be removed from the rectangle.
Report both gross reservations and a disjoint ledger. Never use fill
to improve these design occupancy metrics.

## Installed SKY130A audit

Sources are the installed Ciel SKY130A snapshot, in
`libs.tech/magic/{check_density.py,generate_fill.py,sky130A.tech}` and
`libs.tech/klayout/drc/{sky130A.lydrc,met_min_ca_density.lydrc}`.
The public [process rules](https://skywater-pdk.readthedocs.io/en/main/rules.html),
[mask descriptions](https://skywater-pdk.readthedocs.io/en/main/rules/masks.html),
and [open_pdks generator](https://github.com/fossi-foundation/open-pdks/blob/main/sky130/custom/scripts/generate_fill.py)
are supplementary. Recipe limits below are observed tool thresholds,
not an assertion that all foundry flow variants use the same targets.

| Material | Magic checker window and global thresholds | Generated fill purpose |
| --- | --- | --- |
| FOM (active including tap contributions) | 33–57% | 23/28 |
| Poly | Reports density; no limit comparison in this script | 28/28 |
| LI | 35–60% | 56/28 |
| M1, M2, M3, M4 | 35–60% each | 36/28, 41/28, 34/28, 51/28 |
| M5 | 45–76% | 59/28 |

`check_density.py` combines 70 × 70 µm tiles into 700 × 700 µm
windows with a 70 µm slide, and reports global results when it has
sufficient tiles. A 73.77 × 81.93 µm macro does not supply a full
window. The separately installed KLayout `met_min_ca_density.lydrc`
uses chip boundary 235/4 and global *complement* area for LI–M5, with
minimum complement 40% for LI–M4 and 24% for M5. This is equivalent to
maximum 60% and 76% conductor coverage under that deck's layer
accounting. It is not a sliding-window lower-bound metal check.
The historical `sky130A.lydrc` invocation did not run that separate
deck or the Magic density script. Its VPP-local rules are distinct.
Use the receiving chip and applicable foundry variant for final limits,
density exclusions and pass criteria.

The installed fill generator creates separate tiled waffle-fill GDS.
Its technology style uses layer-specific obstructions and supports
alternate obstruction purposes 65–72/98 and fill purposes 65–72/99.
Inspect import/export mapping and LVS treatment for the target deck
before selecting an alternate purpose. FOM fill excludes nearby
diffusion, poly, resistor and bipolar regions and a generated well
guardband. Poly uses its own obstruction and spacing construction.
LI fill excludes existing device diffusion/poly, and metal generation
uses per-layer obstruction, existing conductors, and block geometry.
The PDK generates mask-purpose fill rather than transistor diffusion,
gate, source/drain implants or wells. If a variant requires implants
or specific well coverage, verify that variant explicitly. Never
draw ordinary DIFF as a substitute for recognized manufacturing fill.

## Hierarchical flow

Verify each IP, integrate and route at top level, complete pre-fill
verification, analyze global density, insert qualified manufacturing
fill, repeat DRC/LVS and applicable density, antenna and reliability
checks, re-extract with fill effects wherever supported, then validate
electrically. Keep fill exclusions around high-impedance nodes,
matched devices and capacitors and verify matched fill symmetry.
Early local fill requires a PDK, delivery or precision-design reason.
Connected perimeter MOS dummies are electrical devices in the LVS
reference. Keep them independent of manufacturing fill. For the
standalone OTA, inspect layer occupancy and obstruction geometry only;
chip-level density and fill remain integration tasks.
