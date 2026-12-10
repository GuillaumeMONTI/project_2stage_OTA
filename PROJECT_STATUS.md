# Two-stage OTA project status

## Start here

The current electrical comparison baseline is the designer-accepted
`route-16s5hakz` implementation of Reference B. The approved
Reference C revision has been implemented and has passed physical
verification and deterministic electrical requalification. Its
coupling-aware route is ready for designer review. The historical published pointer
`work/layout/ota_2stage_transistor/latest` still resolves to
`run-mnxpl1j6`. Use the explicit run ID for comparisons and wait
for designer approval before changing the schematic or layout.

Read [AGENTS.md](AGENTS.md) for operating instructions and the frozen device inventory, [LAYOUT_AUTOMATION.md](LAYOUT_AUTOMATION.md) for the architecture rationale, [LAYOUT_DESIGN_GUIDELINES.md](LAYOUT_DESIGN_GUIDELINES.md) for physical design and RC characterization methodology, and [layout/README.md](layout/README.md) for current workflows and the detailed decision record.

The [engineering decision log](ENGINEERING_DECISION_LOG.md) is the source for the final physical-design report subsections, rejected alternatives and evidence trail.

The electrical reference is [the frozen Xschem schematic](dfii/project_2stage_OTA/ota_2stage_transistor.sch). Its recorded SHA-256 is `7709b5a3edc17b87d150116a75cd227143f920bccd5b5de7b6222c5f69ef3ffb`. Preserve the schematic, established segmentation, and accepted coupon runs. Generated evidence lives under ignored `work/layout/`, so a fresh clone needs the retained artifacts or an authorized regeneration.

## Completed and verified milestones

| Milestone | Saved run and evidence |
|---|---|
| NMOS mirror qualification | [`run-3yzmwcc0`](work/layout/nmos_mirror/run-3yzmwcc0/verification.txt). Magic and KLayout DRC clean, unique LVS match, two expected raw units. [Saved GDS connectivity audit](work/layout/nmos_mirror/run-3yzmwcc0/audit/audit.txt) confirmed a continuous GND rail and one enclosing substrate tap ring. |
| PMOS common-centroid qualification | [`run-1oebo3e8`](work/layout/pmos_diffpair/run-1oebo3e8/verification.txt). Both decks clean, unique LVS, 24 expected raw channels. The 4×6 and transposed 6×4 arrangements both passed. The 4×6 was smaller and had lower `out_s1` capacitance. A separate poly-only perimeter trial extracted the same 24 MOS channels. |
| Unified placement checkpoint | [`run-2yptfwi0`](work/layout/ota_floorplan/run-2yptfwi0/checkpoint.txt). Direct-parent PDIFF placement passed both DRC checks. This checkpoint predates full routing and LVS. |
| Complete unified OTA | [`run-mnxpl1j6`](work/layout/ota_2stage_transistor/run-mnxpl1j6/verification.txt). Magic `drc(full)` reported zero errors, KLayout reported zero applicable markers, and Netgen matched uniquely. All 38 unmerged devices match the reference, including 36 raw MOS channels, one MIM and one resistor. GDS contains two separate N-wells and six physical ports. |

The chosen GDS footprint is **84 × 57 µm (4,788 µm²)**. All three configured placements passed. Candidate areas were 6,400, 5,046 and 4,788 µm². The result is the smallest of this finite search. PDIFF centroids coincide at (15, 24) µm, and the two inputs each have 195.39 µm of planned routing and 33 routing vias. Extracted input shunt-plus-coupling sums are 47.93 and 51.17 fF. The selected `out_s1` sum is 102.89 fF, down from 106.42 fF in the reference geometry, excluding intrinsic device capacitance. See the [measurements](work/layout/ota_2stage_transistor/latest/measurements.json), [routing checks](work/layout/ota_2stage_transistor/latest/routing.json), and [candidate ledger](work/layout/ota_2stage_transistor/latest/optimization.json).

## Height-constrained floorplan review

The dummy and guard sweep is saved in
[`run-44qyue45`](work/layout/floorplan-exploration/run-44qyue45/comparison.csv).
The row-end poly and replica envelopes first fit the 100 µm width budget
at the 50 µm height cap. The leading footprint is 96.54 × 49.26 µm,
including independent VCM/VDD well rings, GND substrate rings, two local
passive substrate contacts and access. The mixed full-PDIFF-perimeter
alternative estimates 121.90 × 43.82 µm and requires a width relaxation
and a PDIFF substrate tap-reach review. The previous sweep used smaller
guard and dummy allowances. These results are placement estimates.
The published complete-run pointer still resolves to `run-mnxpl1j6`.
Human floorplan review precedes detailed routing. See the
[dummy-aware comparison and reference method](layout/README.md#dummy-and-guard-exploration).

The follow-up [terminal-aware sweep](work/layout/floorplan-exploration/adjacency-5gqf0aiu/results.json)
removes the width screen and evaluates the 35, 40 and 50 µm caps with
additional input matrices and Miller arrangements. Review the
[4×6](work/layout/floorplan-exploration/adjacency-5gqf0aiu/review-1.svg),
[2×12](work/layout/floorplan-exploration/adjacency-5gqf0aiu/review-2.svg)
and [3×8](work/layout/floorplan-exploration/adjacency-5gqf0aiu/review-3.svg)
placements. The 3×8 option is conditional on a substrate tap-reach review.
Follow the [placement scoring methodology](layout/README.md#placement-proximity-search)
before implementing a selected option.

The designer then approved connected peripheral MOS with the functional
schematic frozen. The
[connected-dummy review](work/layout/floorplan-exploration/connected-mos-c6i6_tra/results.json)
repacked the same three matrix families using measured contacted Magic
primitive bounds. The preferred 4×6 R0 option is 129.01 × 49.25 µm at the
50 µm review target, with 52 dummy MOS. Its alternative at 115.58 × 50.42 µm
has a smaller estimated area. Both await human floorplan approval. The
[methodology](layout/README.md#connected-peripheral-mos-and-shared-wells)
defines edge-specific sizing, continuous wells, tap checks and augmented
LVS references. No new integrated layout, extraction, DRC or LVS has run.

The current [lower-metal floorplan](work/layout/floorplan-exploration/lower-metal-cztzsygy/floorplan.svg)
reuses the 4×6 R0 input matrix and its 52 connected MOS dummies. The
free-dimension estimate is 119.38 × 54.97 µm. It budgets M1/M2 signal
channels, M3 horizontal and M4 vertical supply reserves, and a projected
MIM keep-out. It includes a dedicated NLOAD_0/NLOAD_1 matching zone.
The [saved reserve audit](work/layout/floorplan-exploration/lower-metal-cztzsygy/policy_geometry.json)
and negative geometry checks passed at planning level. Detailed routing
awaits human approval. The prior 50 µm height studies are retained for
comparison. The published routed layout is historical.

The [passive co-optimization proposal](work/layout/floorplan-exploration/cooptimized-npqji87a/proposal.json)
explores PDK-based capacitance contours and extracted resistor folds. Its
best-scoring layout is 74.18 × 82.43 µm, with a 21 × 17.19 µm MIM and
an 0.35 µm two-leg folded resistor extracting L = 31.49 µm. A second
preview trades area for shorter net1 access. The characterized schematic
and lower-metal floorplan remain preserved. Passive geometry approval
precedes any source update or detailed implementation.

The [designer annotation regression](work/layout/matching/ota-vjq5tlvw/matching_manifest.json)
qualifies a separate Xschem copy and corroborates the three OTA matching
groups using conservative topology proposals. The schematic and layout
release remain frozen pending their independent approval gates.

## Current release gate

The designer accepted the matching annotation and engineering documentation
milestones. Generalized automation is paused for this OTA and the remaining
capabilities stay in the roadmap. The approved passive evaluation is limited
to CMILLER 21.00 × 17.19 µm and the RMILLER native two-leg fold represented
electrically by its 0.35 µm width and 31.49 µm extracted effective length.
The [annotated schematic candidate](work/ota-passive-evaluation/run-rf2hom6x/revised/ota_2stage_transistor.sch)
is a separate electrical evaluation view. Its fresh standalone export was
checked against the frozen baseline for exact ordered pins and identical
functional topology and active-device properties. The approved changes
are the only two device records with property differences.
The [schematic comparison](work/ota-passive-evaluation/run-rf2hom6x/comparison.md)
is complete for TT nominal and the three published critical gain, UGF, phase
margin and gain margin conditions, each at 2 pF and 4 pF. The largest
passive-induced changes were 0.000117 dB in gain, 0.787 kHz in UGF,
0.00624° in phase margin and 0.00351 dB in gain margin. The 4 pF frozen
baseline reproduced the archived PVT numbers within their measurement
precision. The separate 2 pF check at SNFP, −40 °C and 1.98 V found
8.766 dB baseline and 8.770 dB revised gain margin, both below the 10 dB
criterion used in the earlier 4 pF study. Review the intended load range
and margin criterion before routing. This is a schematic-only comparison,
with the native fold represented by effective model length and without
layout parasitics. Detailed routing awaits comparison and floorplan review.

## Approved Reference B and implementation review

The designer approved CMILLER 21.00 × 17.19 µm and the native two-leg
RMILLER at W = 0.35 µm and effective L = 31.49 µm for physical
implementation. The characterized schematic remains Reference A. The
[separate annotated schematic](work/ota-passive-evaluation/run-rf2hom6x/revised/ota_2stage_transistor.sch)
is Reference B. The approved starting floorplan is 74.18 × 82.43 µm.

The [180 schematic AC sweeps](work/ota-passive-evaluation/ac-pvt-dbd6hmvt/results.csv)
cover both references, all 45 PVT points and both loads. Each trace had
one sampled unity crossing and one phase crossing. Both references have
the same [12 GM violations](work/ota-passive-evaluation/ac-pvt-dbd6hmvt/violations.csv)
at 2 pF and −40 °C, spanning SS, SNFP, TT and FF at all three supplies.
The lowest GM is at SNFP/1.98 V, with 8.766 dB for A and 8.770 dB for B.
All sampled 4 pF gain and margin criteria pass. The light-load criterion
needs designer review. No compensation retuning was applied.

The [latest diagnostic routed checkpoint](work/layout/ota_approved_implementation/route-t69vzm1s/overview.png)
measures 73.77 × 81.93 µm (6043.98 µm²). The alternate Vin_P and GND
accesses closed the two opens in the preceding attempt.
[Netgen](work/layout/ota_approved_implementation/route-t69vzm1s/lvs.log)
matches uniquely against the dummy-aware reference. The
[independent audit](work/layout/ota_approved_implementation/route-t69vzm1s/raw_device_audit.json)
matches all 90 unmerged devices and 88 GDS transistor channels, with
two distinct N-well components and coincident PDIFF bank centroids.
The [observed lower-metal trace](work/layout/ota_approved_implementation/route-t69vzm1s/observed_geometry_diagnostic.json)
finds continuous nets and no scoped keep-out intersections.
Magic full DRC has 78 errors. KLayout has 40 spacing markers (35 on M1,
five on M2). Input-route matching and complete exported-geometry policy
verification remain pending. The checkpoint remains unpublished.

The [diagnostic parasitic summary](work/layout/ota_approved_implementation/route-t69vzm1s/PEX_SUMMARY.md)
covers the device-only, coupling-only and distributed-RC views.
Neither net1 nor Vout has distributed resistance in the RC view.
Final routing and verified-layout extraction remain pending.
No post-layout characterization was run.

### Differential input and spacing optimization

The designer accepted `route-t69vzm1s` as the intermediate reference.
The [spacing attribution](work/layout/ota_approved_implementation/optimization/reference-spacing.json)
identifies 35 of 40 KLayout markers within individual M1/M2 polygons.
The remaining five involve separate polygons. The first repeated-input
trial exposed a VCM routing order dependency. Reserving bulk and supply
channels first restored a unique LVS match. The [first gap-closed paired
checkpoint](work/layout/ota_approved_implementation/route-uzg4e8gd/overview.png)
has 27 Magic findings and 14 KLayout markers. It has equal physical
input VIA1 counts (18 each), and 24 input MCON and LICON cuts per bank.
Its incident input capacitance differs by 0.75 fF, down from 11.68 fF,
while mutual input coupling increased from 6.79 fF to 13.09 fF.
Placement and raw device properties were preserved. Physical release
checks and extraction-completeness work remain pending.

### Physically verified Reference B candidate for human review

[route-16s5hakz](work/layout/ota_approved_implementation/route-16s5hakz/REVIEW.md)
passes full Magic and KLayout DRC with zero findings, matches uniquely
against the dummy-aware Reference B in Netgen and independently verifies
all 90 devices and 88 exact channel boxes. Exported guard, well,
routing-layer and capacitor protection checks pass. The GDS envelope
remains 73.77 × 81.93 µm (6043.98 µm²). The input networks have 18 VIA1
cuts each, 5.50 µm confirmed centerline delta, 0.36 Ω mean pin-to-gate
resistance delta and 0.74 fF incident-capacitance delta. The template
increases mutual input coupling to 13.12 fF. Input pin positions moved
to the repeated feed corridors.

The unmodified distributed extraction includes 433 R and 349 C
elements. Magic leaves net1 and Vout unsplit under forced inclusion,
zero thresholds and port metadata probes. Separately identified
mesh-based nominal estimates are available for both nets. The
handoff is for human review before circuit characterization.
The 180 schematic sweeps, the 12 violations per reference and the
previously published layout pointer remain preserved.

### Accepted route-16s5hakz baseline and compactness review

The designer accepted the zero-DRC, unique-LVS, independently verified
Reference B as an intermediate baseline. Its original artifacts remain
in place and a separate checksum manifest records their identities.
The [active-layer views and disjoint area ledger](work/layout/ota_approved_implementation/compactness-review-16s5hakz/compactness.json)
measure 412.01 µm² functional MOS DIFF and flag 1142.98 µm² with the
2 µm open-region screen. The geometry screen does not imply an
equivalent reduction in rectangular footprint. The
[density audit](layout/DENSITY_AND_COMPACTNESS.md) documents installed
rule coverage and why chip-level density remains an integration task.
No manufacturing fill was inserted.

The standard-library progress monitor was exercised on the preview
and optimization batches. The 0.70 µm two-spine experiments reduced
mutual input coupling from 13.12 to 11.06 fF but left open
vdiode_n branches, introduced Magic findings and degraded input
balance. Both are rejected. The verified baseline remains the
comparison and review candidate.

The 0.60 µm follow-up recovered zero DRC and gate-resistance balance
but left one vdiode_n open and increased input incident-capacitance
imbalance to 3.71 fF. No variant reduced the physical footprint.
Retain route-16s5hakz as the verified intermediate baseline. See the
[physical review](work/layout/ota_approved_implementation/compactness-review-16s5hakz/PHYSICAL_REVIEW.md)
and [convergence history](work/layout/ota_approved_implementation/compactness-review-16s5hakz/convergence.jsonl).
No compensation changes, fill or post-layout characterization were run.

### Nominal post-layout electrical review

The designer froze physical optimization and accepted route-16s5hakz
for electrical characterization. The source manifest verifies the
schematic pin order, functional multiplicities, device properties
and the extracted 90-device inventories. The reference B continuation
parser was corrected before the final comparison used its results.
The nominal batches and retry logs are retained separately.

The [nominal review](work/post-layout/review-16s5hakz/REVIEW.md) covers
TT, 27 °C, 1.8 V, 500 nA bias and 2/4 pF for A/B, dummy-aware B,
device-only, C-only, unmodified distributed RC and diagnostic RC.
Magic E gain margin is 10.621 dB at 2 pF and 15.615 dB at 4 pF.
Capacitance dominates the observed nominal margin change. The
net1/Vout estimated resistance variants cause small changes
relative to that capacitance effect. The extraction gap remains.
The 180 schematic sweeps and cold light-load limitation are
preserved. Full post-layout PVT and Monte Carlo remain gated on
human review. No compensation retuning was applied.

### Post-layout AC PVT and causal analysis

The designer accepted the nominal electrical review and dashboard.
The monitored AC-only matrix now checkpoints each validated PVT
condition. Original Reference B AC measurements are re-used with a
cross-check, and B operating points are recorded with three paired
extracted representations. The first 14 attempts hit an ngspice
expression parser token conflict. Corrected attempts preserve the
failed logs and skip saved successful results. The original verified
geometry and extracted decks are preserved. The analysis scope is
AC PVT, node capacitance, PSRR and selected time-step convergence.

The full B/C/D/E AC comparison is now complete at both loads, with
seven F diagnostic conditions. D and E add six gain-margin failures
to the 12 pre-existing B failures. All are at 2 pF. E reaches its
worst gain margin of 7.053 dB at SNFP/−40 °C/1.98 V. The 4 pF
matrix passes gain, PM and GM criteria. The PSRR probes implicate
bias-net parasitic loading and the 0.05–0.15 Hz plateau confirms
the ground-family origin of the apparent DC gain increase.
The [electrical review and ranked proposals](work/post-layout/ac-pvt-16s5hakz/analysis/REVIEW.md)
are ready for designer review. Further optimization remains paused.

### Joint Miller compensation and bias-source PSRR

The designer accepted the complete post-layout AC PVT analysis and
authorized a diagnostic compensation search. Reference B and
`route-16s5hakz` remain the electrical and physical baselines. The
saved coarse and refined batches were reused. The follow-up review
compares three shortlisted compensation pairs, with intermediate
loads and full PVT coverage, and separates finite-bias PSRR
sensitivity from verified layout results. See the [compensation
review and artifacts](work/post-layout/compensation-16s5hakz/analysis/REVIEW.md)
and [decision PD-29](ENGINEERING_DECISION_LOG.md#pd-29--joint-miller-compensation-and-bias-source-psrr).
All 1,215 qualified PVT/load points passed the specified gain,
PM and GM limits. The recommendation for review is 885 fF and
115 kΩ, with 11.328 dB minimum GM, 61.469° minimum PM and
0.769 MHz nominal 4 pF UGF. The 825 fF/125 kΩ option fits the
existing Miller reservation and trades margin for bandwidth.
The 950 fF/105 kΩ option trades bandwidth for more margin.
Any change to design sources or routed geometry requires designer
approval. Final Monte Carlo remains gated on a reverified revision.

### Approved Reference C physical implementation

The designer approved the 885 fF / 115 kΩ pair for implementation.
The [separate annotated Reference C](work/layout/ota_approved_implementation/compensation-C-local1/reference-C/ota_2stage_transistor.sch)
has a fresh Xschem export and the qualified matching manifest. The
export delta is limited to the approved passive properties. The PDK
coupon models give 885.092 fF and 115.045 kΩ for the 24.00/18.15 µm
MIM and 0.35/20.03 µm effective folded poly resistor. The nominal
1 MHz UGF objective remains in force with a provisional bandwidth
trade-off.

The two local routed trials retain the 73.77 × 81.93 µm baseline
footprint. Both pass Magic and KLayout DRC, unique Netgen LVS, all
90 independent device-property checks and all 88 expected GDS
channel checks. Both pass well, guard and routing-policy audits.
Fresh extraction and diagnostic resistance networks are saved
with each candidate. The original verified implementation remains
available under its explicit route ID. Electrical selection and
requalification are complete at the designer-review checkpoint.
The [coupling-aware route](work/layout/ota_approved_implementation/compensation-C-local1/route-spacing-repair/overview.png)
is recommended for review. Its distributed RC deck passes all
405 deterministic PVT/load points with 11.455 dB minimum GM,
61.678° minimum PM and 87.944 dB minimum gain. TT 4 pF UGF is
0.764 MHz. Nominal 1 MHz PSRR is 44.89 dB at 4 pF, up 0.92 dB
from the Miller-only route and down 1.61 dB from route-16s5hakz.
The unresolved extraction coverage on net1 and Vout remains
explicit. The previous published pointer is preserved. Final
Monte Carlo and any release decision remain gated.
[Reference C review, plots and inspection commands](work/post-layout/compensation-C/analysis/REFERENCE_C_REVIEW.md).

### Final statistical qualification

The designer accepted `compensation-C-local1/route-spacing-repair`
as the final physical candidate and froze further geometry and
compensation optimization. Use `C_schematic`, `C_device_only`,
`C_coupling_only`, `C_magic_rc`, and `C_diagnostic_mesh` in the
final comparison. `A_schematic`, `B_schematic`, and
`B_magic_rc` denote the three earlier electrical baselines.

The statistical pilot verified the installed PDK process and
mismatch switches, same-seed replay, inclusion of the connected
dummies, and load-paired measurements. The two representations
use independent random sequences. The completed full run saved
all 5,400 realizations and 10,800 load measurements, with zero
simulator failures. The final Magic RC view has 133 gain-margin
violations, all at −40 °C and 2 pF. The observed counts are 36/300,
43/300 and 54/300 at 1.62, 1.80 and 1.98 V, respectively. Worst
GM is 8.850 dB. There are no gain or PM violations, and no
schematic GM violations. Statistical stability remains open for
designer disposition. Layout, schematic and compensation are frozen.
[Final designer review](work/post-layout/final-statistical/FINAL_REVIEW.md).

### Post-statistical compensation and parasitic audit

Reference C remains physically verified and is held from electrical
release. Preserve the 5,400 statistical realizations and both verified
layouts. A read-only diagnosis is saved under
`work/post-layout/miller-robustness/`. The two independent R-only
sweeps show that raising resistance recovers UGF and hot phase
margin but loses cold gain margin at both fixed capacitances.
Automated net ownership, coupling, substrate and effective resistance
reports are generated for both layouts. The paired statistical
screen and independent shortlisted checks use diagnostic model
edits on copies of the final Magic RC deck.

The review is complete. 1000 fF/100 kΩ missed GM on two
independent cold draws. 1100 fF/95 kΩ had zero misses in the
bounded independent screen and a minimum GM of 10.087 dB,
with nominal 4 pF UGF of 0.632 MHz. It is the next qualification
candidate, with release and geometry changes still on hold.
[Miller and parasitic review](work/post-layout/miller-robustness/REVIEW.md).

### Reference C specification-waiver review

The designer froze compensation, transistor sizing and physical
optimization and retained Reference C as the preferred implementation.
Preserve the 10 dB gain-margin benchmark and 1 MHz nominal UGF
objective. The waiver review counts every saved statistical result
against 6, 8, 9 and 10 dB, and uses separate closed-loop and external
feedback stress decks. Reference C remains a physically verified
candidate pending explicit designer disposition of the waivers.
The complete 10,800-measurement review found 133 extracted GM
misses at 10 dB, seven at 9 dB, and none at 8 or 6 dB. All 61
primary closed-loop configurations completed. Conditional
acceptance is recommended for the characterized follower with
an 8 dB archived-GM waiver and approximately 750 kHz nominal UGF
allowance, retaining ≥60° PM and the original PVT coverage.
[Specification Trade-offs and Design Acceptance](work/post-layout/reference-C-acceptance/REVIEW.md).

## Architecture and engineering decisions

- `dfii/` contains the schematic and testbenches. `scripts/` and `report/` contain the established characterization workflow and design record. `layout/constraints/` holds circuit intent and the [OTA floorplan](layout/constraints/ota_floorplan.json). `layout/technology/` holds SKY130A geometry, layer and extraction-related adapter data.
- [`ota_floorplan.py`](layout/scripts/ota_floorplan.py) provides `floorplan`, `placement` and `full` stages. Schematic import, PDK primitive emission, matching-array planning and tool execution are shared. [`ota_full.py`](layout/scripts/ota_full.py), [`ota_devices.py`](layout/scripts/ota_devices.py) and [`ota_routes.py`](layout/scripts/ota_routes.py) implement the current OTA-specific assembly and verify candidate results. The coupon drivers remain usable qualification regressions.
- PDIFF, PTAIL, NLOAD and compensation are logical groups in one physical cell. Common-centroid PDIFF, the aligned NMOS mirror, and the two-row PTAIL arrangement preserve the original units. The shared input N-well is biased at VCM and kept distinct from the VDD bias-mirror well. The layout retains isolated diffusion and adds no electrically extracted dummy MOS.
- The OTA uses M3 horizontal and M4 vertical global channels and reserves clearance around the MIM bottom plate and local input tracks. The 0.60 µm rail and 0.44 µm signal minima dominate the configured current/drop estimates. These estimates are screening evidence. EM and reliability qualification require applicable PDK data and actual verification.

## Rejected approaches and lessons

- Standalone coupon boundaries and artificial ports were kept out of the unified IP. Reuse the generation functions and derive final placement and access from the parent floorplan.
- The first mirror was superseded by a shared-ring, metal1 redesign. The first verification iterations also showed that clean DRC can coexist with missing devices or opens. Check raw unit geometry, connectivity and properties alongside DRC.
- The transposed PMOS array passed verification but lost on area and `out_s1` capacitance. Matching route lengths and cuts still left a measurable input capacitance imbalance.
- The first full-OTA routes exposed M3 spacing errors and shorts. The fixes separated channel access tracks and kept global routing clear of the capacitor plate. Magic's direct copy clipped the MIM access when its fixed boundary was retained. Removing that boundary before copying restored the full access. A legal URPM mask hint fixed the resistor marker width while preserving its electrical geometry. Recheck both decks and extracted properties after such changes.
- Scratch attempts to force distributed resistance on passive-only `net1`, including probe-port trials, did not extend Magic's resistance coverage. The published netlist retains the compensation connectivity and capacitance. Treat its missing `net1` series resistance as an explicit extraction limit.

## Latest artifacts and commands

The exact preserved full run is `work/layout/ota_2stage_transistor/run-mnxpl1j6/`. Follow `latest` for subsequent verified generations.

| Artifact | Files under the full run |
|---|---|
| Layout and previews | [MAG](work/layout/ota_2stage_transistor/latest/ota_2stage_transistor.mag), [GDSII](work/layout/ota_2stage_transistor/latest/ota_2stage_transistor.gds), [overview](work/layout/ota_2stage_transistor/latest/overview.png), [PDIFF detail](work/layout/ota_2stage_transistor/latest/pdiff_detail.png) |
| Verification | [Magic DRC](work/layout/ota_2stage_transistor/latest/layout.log), [KLayout marker database](work/layout/ota_2stage_transistor/latest/klayout-drc.lyrdb), [Netgen LVS](work/layout/ota_2stage_transistor/latest/lvs.log), [raw device audit](work/layout/ota_2stage_transistor/latest/verification.txt) |
| Electrical decks | [Reference](work/layout/ota_2stage_transistor/latest/reference.spice), [device-only](work/layout/ota_2stage_transistor/latest/device_only.spice), [coupling-only](work/layout/ota_2stage_transistor/latest/coupling_only.spice), [distributed RC](work/layout/ota_2stage_transistor/latest/distributed_rc.spice), [RC coverage](work/layout/ota_2stage_transistor/latest/rc_summary.json) |

From the repository root, inspect the saved result and its recorded verification.

```bash
launcher=/home/guillaume/eda/bin/iic-run
run=work/layout/ota_2stage_transistor/latest
readlink -f "$run"
cat "$run/verification.txt" "$run/rc_summary.json"
rg 'Total DRC errors|Final result' "$run/layout.log" "$run/lvs.log"
"$launcher" bash -c 'cd "$1" && exec magic -rcfile "$PDKPATH/libs.tech/magic/sky130A.magicrc" ota_2stage_transistor.mag' bash "$run"
"$launcher" klayout "$run/ota_2stage_transistor.gds"
```

For regeneration and fresh full-IP verification, run:

```bash
/home/guillaume/eda/bin/iic-run python3 layout/scripts/ota_floorplan.py --stage full
```

This runs the three configured candidates through Magic DRC, independent KLayout GDS DRC, Netgen LVS and raw device checks. It extracts and checks the selected result and publishes the successful run. Use `--stage floorplan` or `--stage placement` for intermediate checkpoints. Inspect the saved run for routine reviews.

## Remaining work, in order

1. Establish the post-layout comparison harness from the saved reference and three extracted decks. Confirm the six-pin mapping, model deck, load and bias conditions against the frozen schematic testbenches. Begin with a nominal DC and AC smoke comparison before expanding the campaign.
2. Resolve or bound passive-only `net1` resistance using a qualified extraction method or a documented diagnostic bound. Magic's current deck contains 307 series resistors and 27 coupling capacitors across the extracted network, with resistance distributed on nine OTA nets. Its resistor graph and device properties passed the connectivity audit. Sweep the extraction thresholds and check convergence against circuit metrics.
3. Use controlled perturbations on diagnostic copies to investigate input capacitance imbalance and `out_s1` loading. Compare gain, bandwidth and stability, PSRR, noise and transient response across schematic, device-only, C-only and RC views under consistent conditions. The existing physical verification did not include this characterization campaign.
4. Evaluate integration-dependent reliability, tap and isolation context, fill/density, antenna, via redundancy and EM/IR with the applicable rule decks and current data. Record screening separately from tool-backed qualification. Preserve run evidence and repeat full-IP verification after any geometry change.

### Independent execution dashboard

The existing atomic progress and convergence records now have an
independent curses dashboard with automatic run discovery, historical
selection and optional psutil resource sampling. The plain monitor
remains available. Terminal behavior was qualified with synthetic
idle/discovery/staleness and key tests plus a monitored IIC ngspice
RC fixture. The fixture continued to completion after the dashboard
quit. No OTA design or characterization artifacts were modified for
this milestone. See the [launcher and controls](layout/README.md#independent-terminal-dashboard).

## Final standalone acceptance and report review

The designer accepted the physically verified Reference C route at
`compensation-C-local1/route-spacing-repair` with the application-dependent
waivers recorded in [Final engineering acceptance](FINAL_ACCEPTANCE.md).
This supersedes historical pending-review entries. The frozen compensation
is approximately 885 fF and 115 kΩ. The 80 dB gain and 60° phase-margin
requirements remain. The original 10 dB GM target and approximately 1 MHz
nominal UGF objective remain in the history. The accepted GM minimum is
8 dB for the archived measurement and supported application, with approximately
750 kHz accepted as a nominal UGF objective. The complete envelope and all
realizations remain archived, including 133 original GM violations. The
external feedback counterexample, extraction gaps, fixed-parasitic statistics,
density applicability and outstanding reliability qualification constrain
the acceptance scope. Further design optimization is closed.

The revised LaTeX source is under `report/`. The standalone local review build
is under `work/report-final-review/`. Publication awaits designer review.

### Bounded adaptive compactness investigation

Reference C and its standalone acceptance remain frozen. The adaptive
study is a separate checkpoint. Native MIM coupon extraction exposed
5 nm input geometry snapping to a 10 nm effective parameter grid.
The corrected search evaluates only measured-grid candidates with
no increase to modeled aggregate compensation. The promising routed
trial retains the exact approved MIM and resistor and tests narrower
PTAIL pitch and a reduced NLOAD row corridor. All exploratory runs
are under `work/layout/ota_approved_implementation/adaptive-C-*`.

The adaptive study is complete at the designer-review checkpoint. The
best experimental layout is 70.69 × 80.93 µm (5720.94 µm²), 5.34% smaller
than Reference C. It has zero Magic/KLayout DRC findings, a unique
Netgen match and passing independent device and policy checks. The
new extraction and four preliminary nominal/limiting simulations
are complete. The trial keeps the exact approved compensation devices.
The existing full deterministic, statistical and conditional acceptance
results belong to Reference C. Keep Reference C as the accepted
implementation and preserve the separate [compact candidate review](work/layout/ota_approved_implementation/adaptive-C-trial/REVIEW.md).

## Revision B input audit complete

The affected nominal B and dummy-aware B files remain archived. The
complete Xschem export and the existing corrected nominal runs at
both loads are the comparison reference. The public nominal table
already used the corrected results. The legacy plot generator now
uses the same archive. The final C deterministic, Monte Carlo and
functional replay circuit bodies passed the audit. Reference C remains
conditionally accepted. The experimental compact trial remains
separate. No new simulation or design change was needed.
See the [netlist impact audit](release/targeted-review/NETLIST_IMPACT_AUDIT.md).
The rebuilt report is pending designer review.
