# SKY130A analog layout automation

For the curated final release, see the [Reference C reproducibility guide](../release/REPRODUCIBILITY.md). The workflow below includes historical runs and local `work/` paths that are outside the public bundle.

For designer-authored Xschem matching groups, the OTA regression and the logical-to-physical device contract, see [matching and realization](MATCHING_AND_REALIZATION.md).

## Unified OTA generation

Run the top-level generator from the repository root.

```bash
iic-run python3 layout/scripts/ota_floorplan.py --stage full
run=work/layout/ota_2stage_transistor/latest
iic-run klayout "$run/ota_2stage_transistor.gds"
iic-run bash -c 'cd "$1" && exec magic -rcfile "$PDKPATH/libs.tech/magic/sky130A.magicrc" ota_2stage_transistor.mag' bash "$run"
```

In shells without `iic-run` on PATH, use `~/eda/bin/iic-run`. The command derives the reference from the frozen schematic, generates and compares the configured floorplan candidates, checks both DRC decks and Netgen LVS, audits the unmerged devices and physical wells, and selects the smallest verified GDS footprint. Ties use lower extracted `out_s1` capacitance. Every candidate and its verification outputs remain under the run's `candidates/` directory. The published run includes annotations, device-only and coupling-only decks, and a distributed-RC deck checked against the verified topology and device properties.

The current search evaluates three joint placements for the input array, mirrors, second stage, and passives. The selected footprint is 84 × 57 µm (4,788 µm²), versus 6,400 µm² and 5,046 µm² for the other passing candidates. The original maximum envelope and pin-edge assignments are retained as constraints. Edge-anchored pins on the north and east edges follow the candidate envelope. This is a finite search over the configured placement and channel-routing templates. An exhaustive area optimum, arbitrary obstacle-aware routing, and automatic changes to the fixed device segmentation are outside the current implementation.

### Layout decisions

| Decision | Classification and engineering rationale | Evidence or limitation |
|---|---|---|
| Keep the 4×6 PMOS input array and original units | Designer requirement. Common centroid and matched orientation and access reduce sensitivity to first-order gradients. | Identical centroids and M2–M4 route lengths and via counts. The extracted coupling remains asymmetric and awaits circuit-level assessment. |
| Keep the input pair and bias mirror in separate VCM and VDD N-wells | Schematic and PDK constraint. Keep source and bulk bias on their intended nets and provide nearby taps. | Two distinct GDS N-wells, embedded N+ tap rings, grounded substrate rings, and raw extraction with expected bulk assignments. |
| Align NLOAD mirror units and use a two-row PTAIL matrix | Matching preference. Set the six output units about the midpoint of the two single-unit references while retaining equal orientation. | Raw channel centers and named device checks. Branch routing follows the different loads and nets. |
| Retain isolated device diffusion and omit active dummies | Preserve device geometry and segmentation. Edge effects remain a matching consideration. | Raw counts and LVS include 36 MOS units and two passives. Peripheral poly-only fill is configurable for the input array. |
| Reserve M3 horizontal and M4 vertical route channels | Routing preference. Keep global M3 outside the input matrix's local tracks and the MIM keepout. Match the input channel geometry. | `routing.json` reports lengths, cuts and blockages. The capacitor bottom series connection uses a short M3 route. |
| Preserve the MIM and precision resistor electrical geometry | Schematic and PDK constraints. Copy the full MIM access geometry and widen the URPM mask using Magic's mask hint. | The original MIM dimensions, resistor class, and extracted 31.5 µm length pass both decks and LVS. |
| Size global rails using current and voltage-drop budgets | Engineering screening based on the configured nominal 4 µA supply current, 6 µA output allowance and 1 mV drop budget. | The 0.60 µm rail minimum and 0.44 µm signal minimum dominate the current estimates here. Via redundancy, EM, IR drop and reliability require separate evidence for sign-off. |

`optimization.json` retains tested candidates and failures, `measurements.json` gives the GDS footprint, centroids and capacitance breakdowns, and `verification.txt` records full-IP checks. `rc_summary.json` records extraction thresholds, counts and coverage. Magic distributes resistance on nine OTA nets. Its extracted `net1` compensation connection retains coupling and device connectivity but no distributed interconnect resistance. That coverage gap, convergence of extraction thresholds against circuit metrics, and post-layout characterization remain open. No EM or reliability sign-off is claimed.

## Height-constrained floorplan exploration

From the repository root, search the guarded placement options and write a separate
run of JSON results and scaled SVG previews.

```bash
PYTHONDONTWRITEBYTECODE=1 python3 layout/scripts/explore_floorplans.py \
    layout/constraints/ota_height_exploration.json
```

The explorer uses only the Python standard library. The OTA input records the
published baseline and frozen schematic hash. The option envelopes come from
the saved primitive geometry and qualified pitches, with allowances for tap
and substrate rings, local access and passive escape. The shared-access passive
option assumes the MIM escape and resistor access can fit in the reserved space.
Quarter-turn options require access qualification. The 100 µm baseline width
is evaluated separately from the height-only feasibility search.

For another IP, provide a version-1 JSON with height limits, group options
(dimensions, placed sites and estimated net access), net ownership and pin
edges, channel pitches and clearances, and ranking weights. An optional
schematic path and SHA-256 bind the input to a frozen circuit. Review each
option’s matching, well and primitive access assumptions before including it.
The locator searches left/right and bottom/top partitions with edge-aligned
blocks. The result records cut-by-cut M3/M4 channel reserves and ranks by area,
aspect ratio, matching and access penalties, and weighted endpoint span. A
paired-input rule screens unequal pin access spans. The selected score and
minimum-area result are both reported per height.

The strips represent planning allowances. Detailed obstacle detours, via
enclosures, rail straps and equal input cut counts remain to be checked.
Endpoint spans are routing proxies and coupling depends on the eventual
geometry. The search covers only the supplied block options and slicing
arrangements. Review SVGs before detailed routing, then rerun full applicable
Magic and KLayout DRC, Netgen LVS and the unmerged device-property audit for the
selected implementation. Exploration uses its own run directories and leaves
the published full-IP pointer untouched.

### Historical dummy and guard exploration

The height sweep compares row-end and full-perimeter layouts for poly-only,
replica MOS and minimum-geometry MOS. Each group option expands at the parent
matrix pitch, including rotated row-end axes, and keeps the original functional
devices in place relative to one another. Each run has one results section and
preview directory per policy. The JSON reports active and padded matrix sizes,
dummy positions and sizes, guard and access area, and ring reach.

- Replica options copy the adjacent unit's W/L, model, orientation, pitch and
  primitive envelope. They reserve the best approximation of the active
  diffusion, poly and end conditions among these options. Using an unbiased
  replica still differs in electrical environment. Keep diffusion isolated
  and retain equal local contact loading where the detailed layout permits.
- Poly-only options reserve replica sites for poly with no active diffusion.
  The input-array coupon qualifies the non-electrical concept. The other
  groups still need layout-level verification. Poly-only addresses poly
  neighborhood and edge regularity. Diffusion, STI and well-proximity effects
  require separate assessment.
- The installed Magic 1.8 V NMOS and PMOS generators declare minimum W/L of
  0.42/0.15 µm. Minimum-geometry options keep the same site centers, pitch and
  orientations. They use smaller channel extents with the same conservative
  access allowance. They change active-edge distances and the poly/diffusion
  neighborhood. Their area is a sensitivity bound until a contacted primitive
  and matching behavior have been qualified. There is no demonstrated
  matching equivalence.
- Row-end treatments retain the existing space on the top and bottom of the
  native matrix. A full perimeter protects both axes and moves the shared
  guards farther from the functional devices. This can increase rail length,
  bulk resistance and route span. The row-end versus perimeter comparison
  uses the same policy across groups. Mixed policies remain available for
  later review based on each group's edge conditions.
- PDIFF and PTAIL each reserve a separate continuous N-well, a contacted N+
  ring tied to VCM or VDD respectively, and an outer GND P+ ring. NLOAD reserves
  a single shared GND P+ ring. The passive block reserves two additional local
  GND contact arrays for the resistor substrate. Ring overhead is the
  difference between the rectangular guarded and unguarded primitive
  envelopes. It includes ring clearance and enclosure. Local signal access
  is reported separately. Both are included in the IP box along with routing
  channels. The 1.5 µm inter-block clearance exceeds installed KLayout rule
  nwell.2a's 1.27 µm separation at the planning level.
- The 15 µm center-to-ring planning screen flags candidates for a closer
  bulk resistance, tap spacing and latch-up review.
  The planning boxes contain perimeter contacts and no internal taps. Check
  actual diffusion-to-tap paths, contact and rail resistance, rule applicability
  and integration latch-up. If internal taps are warranted, place them
  symmetrically, report access or pitch changes, and rerun the height sweep.
  SVG dashed lines locate ring centerlines. Yellow D sites show dummy
  footprints and green squares show local passive substrate-contact reserves.

#### Proposed dummy-aware LVS reference

The geometry sweep creates no dummy devices. For an approved extracted-MOS
option, review a versioned manifest with one independent ID per site, the
PDK model, W/L, nf=1, multiplicity=1, local coordinates, orientation and
ordered D/G/S/B. The proposal is to tie all four terminals to the local
body domain, PDIFF to VCM, PTAIL to VDD, and NLOAD to GND. This gives
nominal zero gate-to-source and drain-to-source bias, avoids floating
terminals and preserves the well split. Check transient well bias, local
leakage and parasitic loading in the implemented circuit.

Keep the fresh standalone Xschem export and normalized functional LVS
reference. On a derived copy append only the approved explicit dummy
instances inside the same top subcircuit. Freeze the manifest independently
of layout extraction, preserve pin order and all functional records, and
hash the schematic, manifest and derived deck. Run Netgen against that
deck with the installed setup. Independently audit the unmerged extraction
for functional units plus exactly the approved dummies, including physical
centers, model, geometry, unit counts and D/G/S/B ties. Require the functional
subset to match the frozen inventory. Additions, opens, wrong ties and
unexpected models fail verification. Poly-only layouts use the functional
reference and require zero extra extracted devices. The final implementation
also requires full applicable Magic and KLayout DRC and parasitic assessment.

### Placement proximity search

Run from the repository root.

```bash
PYTHONDONTWRITEBYTECODE=1 python3 layout/scripts/explore_ota_adjacency.py \
    layout/constraints/ota_adjacency_exploration.json
```

The targeted search uses the 35, 40 and 50 µm height caps without a width
filter. It reuses the guarded matrix and channel model, adds centered and
far-edge alignment at the top packing cut, and compares saved and tighter
Miller access arrangements. The search compares 2×12, 3×8 and 4×6
patterns, native transposes, and quarter turns. The 3×8 middle row is
`ABABBABA`, with mutually reversed outside rows. Each bank has 12 sites
and is invariant under a half-turn, which gives coincident centroids.
The odd middle row has a repeated central role and a different side-edge
population. Review those local conditions and guard proximity with the
selected dummy strategy. Quarter turns reserve extra access around the
west and south sides. Their planned equal-input escape length charges
both inputs the longer of the two portal relocation distances.

The previous half-perimeter wirelength (HPWL) was the range of endpoint
X coordinates plus the range of Y coordinates, using one estimated portal
per participating group. Vout additionally included an east-edge pin at the
median endpoint Y. The targeted search keeps that calculation in the JSON
as a legacy proxy and ranks on terminal-aware estimates. Its out_s1 HPWL
uses the PDIFF header portal, NLOAD_1 drain, both NLOAD_2 gates and MIM
top access. Vout uses both NLOAD_2 drains, the centroid of the six
PTAIL_2 drain access points, RMILLER's output contact and the east pin.
Local MOS access offsets come from the saved primitive viali centers.
The model uses Miller landings and Manhattan distances to score local
proximity, including the bottom plate to resistor connection. It estimates
a few terminal branches independently to reward adjacency. These branch
distances overlap and should not be summed as wire length.

The score is a weighted sum in area-equivalent units. It includes IP area,
aspect ratio minus one, unreserved internal area, matching and access
penalties, additional paired-input escape, estimated unrelated-block
crossings, tap-screen flags and selected terminal distances. Internal
unused area is the bounding box minus all guarded block envelopes and
net-carrying channel strips. A crossing flag means both simple Manhattan
elbows cross another group's interior. It is a detour indicator. The
weights and exact definitions are reviewable in the constraints and
script. Candidates share channels when the packing cut and endpoint
owners allow it. The model omits detailed track continuity and via counts.
The finite search preserves old sweeps and the verified run for
comparison. Human approval precedes detailed routing and verification.

### Connected peripheral MOS and shared wells

The OTA designer approved contacted peripheral MOS dummies with the frozen
active circuit. The [connected-dummy constraints](constraints/ota_connected_dummies.json)
apply the default full perimeter to all three matching groups. Reevaluate the
archived shortlist from the repository root with:

```bash
/home/guillaume/eda/bin/iic-run python3 -B layout/scripts/review_connected_dummies.py \
    layout/constraints/ota_connected_dummies.json
```

The flow generates standalone contacted Magic primitive cells in a new run,
checks their actual channel dimensions and local D/G/S access, and measures
the union bounds conservatively about the channel center. It budgets common
wells separately. These measurement cells supply geometry to the floorplan.
The flow generates no routed OTA geometry. The search repacks each shortlisted
matrix and orientation using the terminal-aware score, alternative passive
locations and channel allowances. It reports the best at the 50 µm review
target and any better-scoring taller alternative up to the configured search
ceiling. There is no width limit.

For R0, side dummies keep W and normally reduce L. Top and bottom dummies
keep L and reduce W. The physical axes swap under R90. Corners normally
reduce both. SKY130A's 1.8 V contacted primitive minima used here are
W = 0.42 µm and L = 0.15 µm. Keep gate pitch on the native column axis.
Across native rows, move the narrow dummies inward by the change in
contacted half-extent to retain the modeled inter-row envelope gap.
Dimension changes along the gate-pitch axis increase the nearest edge gap.
The two long-channel NLOAD side dummies retain L = 12 µm to preserve the
mirror diffusion neighborhood at the existing gate pitch. Maintain the
same contact topology, with cut count and diffusion/STI and lithographic
equivalence checked against the implemented geometry. The comparison uses
every perimeter slot and reports the footprint increase over the same
guarded group without dummies, plus the equivalent replica envelope.

PDIFF and PTAIL each have one continuous N-well containing active and dummy
regions, contacted by a continuous N+ ring on VCM and VDD respectively.
Their outer GND substrate guards and the NLOAD shared GND P+ ring are
included, as are the local passive substrate contacts and access margins.
The preview shows well reserves in green, ring centerlines as dashed
outlines, and contacted dummy bounds behind the channel markers. Ties are
intent only at this stage. No internal taps are reserved. The 15 µm
center-to-ring screen flags candidates for rule, bulk-resistance and latch-up
review. Check exact contacted tap paths and the integration context before
fixing tap count. If internal taps are needed, place them symmetrically and
repeat floorplanning with their access space.

Each candidate has a fresh functional reference, explicit dummy intent
manifest and separate augmented LVS reference. All four terminals use the
group body potential. The functional records and pin order are copied
unchanged. Retain all shorted-terminal dummy MOS in the raw extraction and
check the whole deck against the manifest and functional geometry audit.
The Netgen match is accompanied by an independent unmerged inventory and
orientation-aware physical channel audit so reductions cannot hide incorrect
units. Final verification must also trace contacted ring and well connectivity
in GDS and run applicable Magic and KLayout DRC. None of these integrated
checks can be claimed from a placement preview.

### Lower-metal and supply-aware floorplanning

The current OTA methodology is defined by the
[reusable physical policy](constraints/analog_physical_policy.json) and
[OTA planning inputs](constraints/ota_power_floorplan.json). The older full
layout recipe reproduces historical upper-metal routing for comparison.
Run the current placement-only exploration from the repository root:

```bash
/home/guillaume/eda/bin/iic-run python3 -B layout/scripts/plan_ota_power.py \
    layout/constraints/ota_power_floorplan.json
```

The planner supports free dimensions, maximum width and/or height, or fixed
width and height. In fixed mode set rail positions with `center_um` or
`offset_um` from the named boundary, specify widths, boundary and guard
clearance, and set each pin's edge and optional exact position along it.
Closed guards are supported for abutment subject to matching neighbor
clearances. A shared guard termination requires separate integration work.
The current OTA uses free dimensions with no 50 µm limit.

M1 horizontal and M2 vertical reservations use a 0.65 µm signal pitch
and 0.80 µm local supply pitch, including space for VIA1 access.
Every occupied cut has one spare signal track. PDIFF reserves five M2
column tracks per 3.40 µm column pitch and three M1 headers at each
end. The array budget assumes symmetric M2 over-device access where
necessary. Verify actual jogs, via counts, obstacle detours, gate symmetry,
well ties and coupling in detailed implementation. Only VDD and GND have
horizontal M3 perimeter rails and vertical M4 side straps. The rails and
straps run around the protected capacitor projection. VCM, bias, Vout and
the input and high-impedance paths stay on M1/M2 except documented MIM
terminal escapes. Match the M1/M2 access of NLOAD_0/NLOAD_1. Reserve a
precision zone for those units and their dummies, and keep output paths
and their crossings outside that zone. A grounded substrate guard may be
shared by both rows.

The MIM protected projection derives from the saved primitive's M3, VIA3,
capacitor, capacitor contact and M4 geometry. The projection includes a
1.34 µm planning clearance over LI and M1–M5, with bounded top and bottom
terminal escape windows. This applies to unrelated supply metal as well
as signals. The reusable projector also accepts a MOM primitive layer
map. No shield is assumed.

Run the independent designer-policy checker on the saved reserve geometry
with:

```bash
python3 -B layout/scripts/physical_policy.py \
    layout/constraints/analog_physical_policy.json PATH_TO_RUN/policy_geometry.json
```

For final verification, supply observed net-tagged conductor rectangles
in that format from the exported layout and independent connectivity
trace, with device metal and vias classified by observed layers. The
checker enforces LI scope, M3/M4 net and orientation, bounded exceptions,
protected capacitor intersections and restricted matching zones. Review
exceptions against actual geometry and via connectivity. Foundry DRC,
Netgen LVS, independent device-property checks and PEX remain required.
The reserve audit does not establish detailed routability or sign-off.

### Passive and electrical co-optimization

The [OTA co-optimization constraints](constraints/ota_passive_cooptimization.json)
declare frozen electrical targets, frozen MOS/dummy geometry and passive
variables. Use the coupon and placement flow from the repository root:

```bash
/home/guillaume/eda/bin/iic-run python3 -B layout/scripts/optimize_ota_passives.py \
    layout/constraints/ota_passive_cooptimization.json
```

The flow evaluates the installed `cap_mim_m3_1` area and perimeter terms,
effective dimensions and M3/via model resistance. It compares with the
installed-model capacitance of the characterized 19 × 19 µm device.
It records the symbol capacitance separately. Magic and KLayout coupon DRC,
raw device extraction, measured bounds and scoped terminal escapes screen
the alternatives before placement. Isolated substrate and coupling estimates
identify trends. They need complete-IP extraction, with model capacitance
counted once. For high-poly folds, use the SPICE-extracted effective length
for resistance screening. Save the generator segment length, fold count and
physical dimensions separately.

The comparison repacks the unchanged 4×6 input matrix and mirror
environments with candidate passive footprints, terminal projections and
M1/M2 channel allowances. The previous floorplan stays archived. Power
screening calculates M3 and M4 widths and via cut counts from path length,
current, split IR budgets, installed corner resistance and temperature
coefficients, geometry and redundancy. Applicable EM/cut limits and mission
inputs are explicit configuration fields. Missing values prevent reliability
sign-off. Local enlarged landing reservations remain subject to actual cut
and enclosure checks.

Approval identifies the exact passive revision. Keep a versioned delta with
cell model, schematic W/L and units, layout orientation, fold dimensions
and extracted W/L. After approval derive a fresh standalone LVS reference
and append the approved connected dummy inventory. Retain the original
characterized schematic and testbenches for comparison. Full Magic and
KLayout DRC, Netgen LVS, independent device-property and terminal audits,
designer routing checks, RC extraction and consistent electrical
requalification remain mandatory. The comparison flow creates coupons and
floorplan proposals only.

## OTA floorplan and placement checkpoints

From the repository root, validate the fixed floorplan and generate the PDIFF placement checkpoint in the OTA parent cell.

```bash
iic-run python3 layout/scripts/ota_floorplan.py
```

Use `--stage floorplan` to validate and write the plan without exporting a top-cell layout. The command prints a scratch directory under `work/layout/ota_floorplan/`. The `floorplan.json` records the Xschem device inventory, regions, candidate footprints, chosen sites, per-unit access points, and pending work. The placement stage writes MAG and GDS, checks physical bounds and channel geometry, and runs standalone placement DRC in Magic and KLayout. Its checkpoint report distinguishes those checks from completed-IP verification.

### Physical hierarchy and floorplan policy

For the compact OTA, PDIFF, PTAIL, NLOAD and compensation are logical groups. The physical geometry belongs in the OTA top cell. Internal nets and shared wells are planned across groups, and the top-level pins come from the schematic. A PDK primitive may remain hierarchical when the backend and the IP hierarchy policy permit it. The direct placement and full flow paint primitives into the parent without physical group subcells or coupon ports.

For a larger IP, selectively allocate physical sub-blocks if useful. Derive their dimensions, permissible orientations, well interfaces and pins from the top-level floorplan before implementing them. Verify the resulting top-level design in context.

The [OTA floorplan constraints](constraints/ota_floorplan.json) contain an exploratory 100 × 64 µm envelope, 1.5 target aspect ratio, manual group regions, matrix and area policy, independent VCM/VDD well domains, and guard, routing, symmetry, sensitive-net and pin-access intent. The current checkpoint validates allocation, device coverage, pin access, schematic well ownership and separation of the two N-well envelopes. It picks the smallest fitting PDIFF active-plus-well footprint among enabled candidates. The aspect target is recorded for review. Routing policy, guard sharing and parasitic budgets are inputs for subsequent stages. The case uses a 4×6 array, a shared N-well and N+ tap ring. Electrical VCM straps, the outer substrate network, all other group geometry, top pins, local and global routes and full-IP LVS/PEX are pending. The checkpoint does not publish an IP `latest` pointer.

### Repository and reuse

| Location | Role |
|---|---|
| `dfii/`, `scripts/`, `report/` | Frozen schematic, simulation infrastructure and design record |
| `layout/constraints/` | IP and coupon constraints and logical grouping |
| `layout/technology/` | PDK device profiles, spacing, layers, conductor and cut maps |
| `layout/scripts/` | Shared tools, top-level checkpoint, route policies and coupon drivers |
| `layout/magic/` | Preserved initial experiments |
| `work/layout/` | Scratch artifacts and published verified coupon runs |

The NMOS review identified the reusable pieces in its implementation. `schematic_input.py` and `eda_tools.py` now own schematic import and batch execution. `magic_geometry.py` and the Tcl backend own current-cell emission, placement, conductor, via, tap and label primitives. The mirror's diode connection, branch ordering, standalone guard and port policy remain in `mirror_routes.py` and its coupon driver. Future OTA routing can call the generic primitives with parent-level net and well ownership.

`matching_array.py` computes patterns, pitch, site ownership, centroids and extents before cell emission. `pmos_array_geometry.py` measures the PDK unit. Both the PMOS coupon and the OTA checkpoint use this plan. The coupon still uses its own routing profile and remains a verification regression. It is not imported as a physical OTA cell.

The full OTA flow reuses these modules with configurable candidate placement and channel routing. Selective hierarchical IP generation, general-purpose analog floorplanning and unrestricted obstacle-aware routing remain future work.

### Full-IP acceptance

Require actual results from applicable Magic and KLayout DRC and Netgen LVS on the integrated layout. Independently check raw extracted dimensions, multiplicities and terminal associations, bulk and well connectivity, matching and route symmetry, and sensitive-node parasitics. Run integration-specific checks and PEX on the complete hierarchy. Preserve schematic connectivity, rule applicability and LVS tolerances throughout. Standalone coupon verification remains qualification evidence.

### Engineering decision record

For each significant decision, record the affected devices or nets, the technology and operating conditions, the physical rationale, expected electrical impact, and implementation constraints. Identify the applicable PDK rule or designer requirement and distinguish it from optimization preferences. Specify the verification method and acceptance metric before comparing candidates, and retain the numerical results, evidence, limitations, and reason for each accepted or rejected iteration.

Assess matching and systematic gradients, device orientation, dummies, diffusion sharing, well proximity and STI, well and substrate contacts, route symmetry, contact and via redundancy, wire and contact resistance, coupling capacitance, and electromigration and IR drop. Evaluate each mechanism against the circuit, operating conditions, and available PDK models or rule decks. Document why a mechanism is inapplicable or what remains unverified. Claim EM or reliability sign-off only with applicable PDK data and actual tool evidence. Label hand calculations and unqualified estimates as screening. [Layout decision register and reliability methodology](../LAYOUT_DESIGN_GUIDELINES.md)

### Final OTA extraction and performance comparison

Generate the extracted views from one verified, unified OTA layout revision and retain them together with the frozen schematic reference.

| View | Purpose |
|---|---|
| Frozen schematic | Baseline with the same models and testbench conditions |
| Extracted devices, where supported | Isolate changes in extracted device and junction properties with interconnect RC disabled |
| C-only | Retain shunt and coupling capacitances with distributed interconnect resistance disabled |
| Full distributed RC, required | Include distributed interconnect resistance, shunt capacitance, and coupling capacitance |

1. Record the layout revision or hash, tool and PDK versions, model deck, extraction commands and settings, R/C thresholds, reduction options, and limitations. Check device properties, pin order, and connectivity. Inspect the full-RC deck for actual parasitic resistors, split net nodes, and coupling capacitors. Vary thresholds and reduction until the metrics used for acceptance converge.
2. Compare the views using the same pin mapping, testbenches, bias, loads, stimuli, PVT conditions, and metric definitions. Report DC operating points and gain, unity-gain bandwidth and phase/gain margins, PSRR and noise over frequency, and slew, settling and overshoot under the same transient conditions. Retain absolute values, changes from schematic, and specification margins.
3. Rank sensitive endpoint resistances and net-to-net capacitances. Start with `out_s1`, `vdiode_n`, the input pair, VCM, supplies, output and compensation access. Use schematic versus extracted-device results to probe device-property effects where supported, device-only versus C-only to probe capacitance, and C-only versus RC to probe resistance and its interaction with capacitance. Test suspected causes by changing one parasitic contribution at a time on diagnostic copies. Check DC gain degradation against bias and resistive drops, and use frequency and transient response to test pole shifts, coupling paths and time constants.
4. Record the hypothesis, diagnostic result, layout change, and measured outcome for each iteration. Rerun DRC, LVS and RC extraction after significant geometry changes and compare against the original baseline. Keep the final extracted deck intact for verification.

The existing coupon reports demonstrate standalone verification and capacitance extraction. The full OTA run adds distributed RC extraction with the coverage reported above. Post-layout performance comparison remains a separate milestone. [Detailed extraction and performance attribution plan](../LAYOUT_DESIGN_GUIDELINES.md)

## NMOS current mirror

From the repository root, regenerate the mirror and run its verification.

```bash
iic-run python3 layout/scripts/generate_mirror.py
```

In shells without the launcher on `PATH`, use `~/eda/bin/iic-run`. The command prints a fresh run directory under `work/layout/nmos_mirror/`. A successful run contains the Magic cell, GDSII, PNG, reference and extracted SPICE, a capacitance-inclusive SPICE deck, Magic and Netgen logs, the KLayout marker database, and `verification.txt`. A failed run retains the tool logs and exits nonzero.

Use `latest` to open the most recently published verified run. The generator updates this relative symlink atomically after DRC, LVS, device-property checks and export complete. A failed generation leaves it pointing to the preceding successful run. Use the resolved directory to pin an exact revision.

```bash
run=work/layout/nmos_mirror/latest
readlink -f "$run"
iic-run klayout "$run/nmos_mirror.gds"
iic-run bash -c 'cd "$1" && exec magic -rcfile "$PDKPATH/libs.tech/magic/sky130A.magicrc" nmos_mirror.mag' bash "$run"
```

Audit the saved layout and generate the overview and separate net previews in its `audit/` directory.

```bash
iic-run python3 layout/scripts/audit_mirror.py "$run"
```

The audit reruns verification on copies of the saved artifacts and traces GDS conductors through the applicable contact and via layers. It displays the device channel boundaries, D/G/S access, grounded guard-ring ties, and full labeled net components. The shared-ring assertion and terminal annotations are specific to this mirror. [The GDS tracer](scripts/trace_gds.py) and [SKY130A conductor map](technology/sky130A_inspection.json) can be reused with other annotation scripts. For older runs, `verified_run.py` can publish an explicit run directory containing the required passing reports.

Compare with the preserved first run. The command records the comparison in the improved run directory.

```bash
iic-run python3 layout/scripts/compare_mirror.py work/layout/nmos_mirror/run-hsaacbpg "$run"
```

### Flow

1. Xschem exports the frozen OTA into the run directory. Python reads the two selected MOS instances and writes a three-port reference deck with their original dimensions and terminal assignments.
2. The SKY130A Magic generator draws the single-finger NMOS with short local gate contacts. Python measures the generated access points and bounds. Magic places two same-orientation copies in an aligned stack and flattens the scratch cell. The default uses one external P+ substrate ring with two equal MCON tie arrays to the source-side ground rail.
3. The mirror topology selects the access points and paths. Shared placement, wire, landing and port primitives turn that plan into Magic geometry. The default routes on metal1, joins the inward-facing gates, uses identical source branches to a single GND rail, and gives the output drain a short direct exit. The diode drain carries the extra gate connection.
4. Magic runs `drc(full)` and extracts without SPICE merging. Netgen checks the standalone reference using the installed SKY130A setup. The Python check independently asserts the physical device count, exact W/L, centers, and terminal topology, allowing extraction to exchange source and drain on the symmetric primitive. KLayout runs the installed SKY130A `sky130A_mr.drc` on GDS with FEOL, BEOL, grid, and floating-metal checks enabled. The PNG uses the PDK's KLayout layer colors and the GDS pin labels.

The [mirror constraints](constraints/nmos_mirror.json) specify stack order, a common `R0` or `R180` orientation, center/left/right alignment to the X datum, edge gap, and a shared or individual guard strategy. Routing settings specify the layer for each branch, routing order, and whether the output port is at the device contact or outside the ring. A different file can be supplied with `--constraints`. Each combination is subject to DRC and LVS.

The [SKY130A adapter](technology/sky130A_magic.json) defines the manufacturing grid, qualified placement clearances, route widths, cut layers, enclosure values, and generator options. Review compactness and device environments in the PNG in addition to passing the decks. The comparison measures painted GDS bounds, explicit route centerlines by net and layer, physical cuts, and the same Magic-extracted shunt and coupling terms for both versions. Those capacitances exclude intrinsic MOS capacitance.

This is a fixed-topology two-device template with no dummy devices or segmentation. Chip-level fill/density, seal ring, and antenna and latch-up checks that require surrounding geometry or complete routed nets belong to integration verification. The standalone flow includes local geometry checks and does not run post-layout circuit simulation.

## PMOS common-centroid differential pair

Generate and open the verified standalone block from the repository root.

```bash
iic-run python3 layout/scripts/generate_diffpair.py
run=work/layout/pmos_diffpair/latest
iic-run klayout "$run/pmos_diffpair.gds"
iic-run bash -c 'cd "$1" && exec magic -rcfile "$PDKPATH/libs.tech/magic/sky130A.magicrc" pmos_diffpair.mag' bash "$run"
```

The [array constraints](constraints/pmos_diffpair.json) define the row and column counts, pattern and route matching tolerance. Omit the pattern to generate a checkerboard. Optional row and column pitches must meet the adapter limits. The placement checker enforces multiplicity, coincident centroids and 180° rotational symmetry. The current routing profile uses uniformly oriented R0 units, metal2 local access, metal3 column tracks and metal4 headers. Shared sources use metal1 columns and dual metal2 rails. Configure `dummy` as `none` with zero rings, or use one `reserve` or `poly` ring. Poly-only dummies omit active diffusion. Electrically extracted dummy devices require explicit approval.

The block reuses standalone Xschem export, the SKY130A Magic primitive, wire and contact helpers, both DRC checks, Netgen, GDS tracing and successful-run publication. The LVS reference independently expands the schematic's two multipliers into 24 instances before placement. A separate raw extraction check verifies physical channel count, size, coordinates and all terminal assignments. The physical GND pin is used by the outer P+ substrate ring and is unused by either PMOS device. The GDS trace checks it separately from the VCM-biased inner N+ ring and shared continuous N-well.

Run `iic-run python3 layout/scripts/generate_diffpair.py --transpose` to verify the transposed candidate in a separate run. Under the same pitch and routing rules, the requested 4×6 arrangement occupied 949.471 µm² and the 6×4 arrangement occupied 975.860 µm². The 4×6 version also had shorter drain routes and lower extracted `out_s1` coupling to `vdiode_n`, so it remains the default. The run's `measurements.md` records route lengths and physical cut counts by net, the centroid calculations and Magic shunt/coupling capacitances. Its PNGs show the array and each GDS-traced net separately.

Keep the VCM well distinct from all VDD wells when integrating the OTA. Full-chip fill, antenna, integration latch-up and verification of resistance and parasitic effects in circuit simulation require the assembled design.

## Terminal progress and compactness review

`layout/scripts/workflow_progress.py run RUN_DIR TASKS.json` executes
a finite manifest of commands with per-stage logs, wall-clock heartbeats
and an atomic `progress.json`. Each task describes `stage`, `activity`,
`command` (argument array), and optionally `artifacts` (paths). Wrap
independent sweep batches, routing experiments or verification runs.
Run `python3 layout/scripts/workflow_progress.py monitor RUN_DIR/progress.json`
from a second terminal. Heartbeats older than 45 seconds indicate stale
records and cannot confirm the process state. Use `record-iteration` to
append measured iteration outcomes to `convergence.jsonl`. No iteration
completion estimate is inferred. The runner uses Python's standard
library even when Rich or tqdm is installed.

For OTA occupancy, use `ota_compactness.py ROUTE PLACEMENT OUTPUT` via
`iic-run`. See [compactness and manufacturing density](DENSITY_AND_COMPACTNESS.md)
for the layer suite, metric definitions, fill exclusions and verification
coverage.

For an open-ended search, use record-iteration RUN_DIR MEASUREMENT.json
to append a checkpoint and atomically update RUN_DIR/iterations.json.
Supply measured iteration, stage, activity, current and best
verification, metrics, and running or final status. Watch
iterations.json with the same monitor. Operation counts and
exit codes in progress.json measure execution. Candidate acceptance,
including DRC and LVS, is recorded separately.

## Nominal electrical characterization

Use the audited route-16s5hakz baseline for preliminary nominal
characterization. The generator is scripts/characterize_ota_layout.py.
It retains separate schematic, device-only, coupling-only, distributed
RC and diagnostic RC identities. It validates continuation lines,
transistor multiplicity and device connectivity against the accepted
Reference B inventory. Use its prepare subcommand in a new run
directory selected by OTA_NOMINAL_RUN, then execute its task
manifest with the progress runner. Each ngspice invocation retains
its bench, waveforms and log. The reporting script
scripts/report_ota_layout_characterization.py summarizes AC crossings,
DC models, noise, transient settling and individual parasitic probes.
See the nominal review report for the exact load, bias, tolerance,
frequency and model manifests.

## Independent terminal dashboard

Run the repository launcher directly from an Ubuntu terminal. It
finds atomic progress and iteration records under the project's
`work/` tree and stays open when no workflow is running. It refreshes
the screen about once per second and scans for new runs every three
seconds. Automatic mode follows the most recently started run with
a fresh running record. Scroll or pin an entry to inspect a completed,
failed, interrupted or stale run. If a heartbeat stops, the monitor
marks the record stale and leaves the process state unconfirmed.

```bash
cd /home/guillaume/eda/designs/project_2stage_OTA
layout/scripts/eda-monitor
```

To install the host-side command for the current user, link the launcher
from the repository. No Python packages are required for the dashboard.

```bash
cd /home/guillaume/eda/designs/project_2stage_OTA
mkdir -p "$HOME/.local/bin"
ln -s "$PWD/layout/scripts/eda-monitor" "$HOME/.local/bin/eda-monitor"
export PATH="$HOME/.local/bin:$PATH"

eda-monitor
eda-monitor --project /path/to/another/analog-ip
eda-monitor --project "$PWD" --run nominal-16s5hakz
eda-monitor --project "$PWD" --run work/post-layout/nominal-16s5hakz/progress.json --once
```

The launcher also works inside the tools container with an interactive
TTY. Run it in the Ubuntu terminal for the intended independent monitor.
With redirected output, a dumb terminal, or `--plain`, it reports
changes as text. Use `--once` for one snapshot. The existing
`python3 layout/scripts/workflow_progress.py monitor PATH --once`
command remains available.

| Key | Action |
| --- | --- |
| ↑ / ↓ | Select and pin a run |
| a | Resume automatic following |
| o | Overview, progress, milestones and recent events |
| l | Follow the latest log |
| m | Detailed metrics, pending work and relevant process samples |
| c | Recent convergence checkpoints |
| PgUp / PgDn, End | Scroll, or resume following the newest log lines |
| ? / h | Help |
| q | Exit the monitor |

The dashboard only reads records and logs. It does not own, signal
or stop the producer. With `psutil`, the header shows Ubuntu/Linux
CPU, RAM and swap totals and the metrics view samples relevant tools.
Those are OS totals and per-process samples. A sample may be in a
separate PID namespace and may belong to another simultaneous run
in the same project. The display does not present them as aggregate
container usage. A dashboard started inside a container labels the
OS totals visible there. Disk space refers to the project filesystem.
Windows host telemetry is outside this interface. Without `psutil`,
progress, logs, convergence and disk space remain available.

## AC post-layout PVT and resumable diagnostics

The AC PVT generator groups independent B/C/D/E replicas in each
process/voltage/temperature job. Mirror load capacitance and servo
settings match the archived 180-sweep reference campaign. B's
archived 90 AC measurements are authoritative after an agreement
cross-check. The B replica supplies DC and operating-point data.
C/D/E use preserved device bodies. F is a separate metal-model
diagnostic at measured limiting conditions. Each corner has a
validated result checkpoint and separate attempt logs.

```bash
cd /home/guillaume/eda/designs/project_2stage_OTA
pvt=work/post-layout/ac-pvt-16s5hakz
layout/scripts/eda-monitor
```

From another terminal, generate a fresh attempt manifest against
the existing campaign directory. Completed corners are detected
and omitted. Use a new attempt directory for each invocation.

```bash
pvt=work/post-layout/ac-pvt-16s5hakz
python3 scripts/run_ota_post_layout_pvt.py prepare "$pvt" matrix "$pvt/next-matrix-attempt"
python3 scripts/run_ota_nominal_jobs.py "$pvt/next-matrix-attempt" --jobs 4
python3 scripts/run_ota_post_layout_pvt.py prepare "$pvt" limits "$pvt/next-limits-attempt"
python3 scripts/run_ota_nominal_jobs.py "$pvt/next-limits-attempt" --jobs 4
python3 scripts/report_ota_post_layout_pvt.py "$pvt"
```

Use the analysis directory for tables, marker anchors and plots.
The separate capacitance, power-supply, and timestep decks are in
the probe and transient subdirectories. Keep diagnostic removals
and lumped metal models separate from source extraction.
