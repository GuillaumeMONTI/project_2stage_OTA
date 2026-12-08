# Analog Layout Design Guidelines and RC Extraction Plan

**Status:** Engineering methodology and planned full-OTA verification. Not a completed layout report or foundry sign-off checklist.

## 1. Purpose and scope

This document records the physical-design principles used to guide the AI-assisted layout of the SKY130A two-stage OTA and subsequent analog IPs. The schematic defines electrical intent; the designer defines physical intent; the automation implements and iterates; EDA tools verify; the designer approves. A layout passing DRC and LVS is necessary, but it does not by itself establish matching quality, electrical performance, reliability or manufacturability.

For compact IPs, generate logical device groups in a unified parent layout rather than imposing unnecessary physical subcells. For larger IPs, allocate sub-block dimensions, pin access and routing channels from the top-level floorplan before generating those blocks. Preserve useful PDK primitive hierarchy. Standalone coupons qualify reusable functions and serve as regression tests; they are not final IP layouts.

Rules are classified as (1) mandatory PDK/electrical constraints, (2) designer-imposed constraints, and (3) optimization preferences. Generic practices must be adapted to the technology and circuit. In particular, advanced-node practices are not evidence of qualification in those processes.


## Internal metals, protected capacitors and integration boundaries

Use LI for PDK device-level access. M1 and M2 are the default general
routing layers. Budget track pitch from wire and landing widths, adjacent
spacing and the number of routes and transitions. Reserve horizontal M3 for
true supply rails and vertical M4 for true supply distribution. Reserve
higher layers for declared top-level integration. A branch on VCM, a current
reference net, or a high-impedance signal does not acquire supply status by
feeding multiple loads. A routing exception records the net, layer, purpose,
window and geometry evidence. Typical exceptions include capacitor terminal
access, PDK-required metallization and a supply transition landing.

Generate the MIM or MOM keep-out from occupied primitive geometry, including
plates, terminal access and relevant process layers. Apply clearance and
protect both upper and lower routing where coupling or process rules warrant
it. Verify unrelated supplies and signals against that projection. Record
terminal connections and explicitly approved shielding with a capacitor ID
and bounded exception. The SKY130A MIM uses an M3 bottom plate, a dedicated
capacitor and contact structure, and M4 top access. Escape to M1/M2 outside
the footprint as soon as the terminal and via rules permit.

Declare free, maximum width and/or height, or fixed dimensions per IP.
For fixed integration, specify rail centers or edge offsets, widths,
boundary and guard clearances, guard termination, and pin locations along
the edges. Closed independent guards can be used with an agreed abutment
clearance. Any shared boundary termination needs an electrical and physical
integration contract, including chip-context verification. Do not infer a
common height across unrelated IPs.

The designer-policy audit consumes classified net and layer geometry,
capacitor geometry and exception windows. Treat unknown or over-scoped
exceptions and unrelated conductor overlap as failures. Feed observed
geometry from the exported design for the final audit. Placement reserves
establish capacity and intent. Continuity, cut counts, matching parasitics
and foundry applicability require implemented geometry and extraction.

## 2. Layout decision register

Use this table as a review checklist. Record the implemented geometry, rule source or engineering rationale, measured result, and any approved exception for each applicable entry. Unknown or unsupported checks remain explicitly unverified.

| ID | Design practice | Physical/electrical rationale | Evidence / acceptance method |
|---|---|---|---|
| FP-01 | Floorplan the complete IP before locking matrix dimensions; optimize area, compactness, matching and parasitics within the declared envelope mode. | Independent block optimization can waste routing area and produce long sensitive routes. | Bounding box, aspect ratio, routing channels and pin accessibility. |
| FP-02 | Keep the input pair in a regular, quiet region of its own well, near its active load; place noisy/high-current blocks away when practical. | Reduces differential environmental gradients, coupling and sensitive-node length. Geometric center of the whole IP is not a universal requirement. | Device positions, well domains, proximity and extracted coupling. |
| MA-01 | Use equal unit geometry, orientation, pitch and local surroundings for matched devices; choose common-centroid or interdigitation where justified. | Coincident weighted centroids cancel first-order linear spatial gradients under the matching assumptions. Larger active area reduces random mismatch; centroid placement alone does not. | Counts, area-weighted centroids, orientation, pitch, environment; verify extracted dimensions. |
| MA-02 | Use peripheral dummies where edge effects warrant them; decide dummy connectivity and LVS representation before generation. | Reduces systematic differences from edge patterning, stress and etch effects; active dummy MOS can change leakage, parasitics and LVS. | Geometry, device accounting, legal bias and extracted parasitics. |
| MA-03 | Balance distances to well edges, active boundaries, neighboring devices and relevant contacts. | Well proximity and STI/length-of-diffusion effects can perturb threshold voltage and mobility; significance is model/PDK dependent. | Well-edge/active distances; check available layout-dependent model parameters. |
| MA-04 | Match routing geometry, layer stack, bends, contact/via counts and electrical loading for paired nets when relevant. | Unequal series resistance or coupling can create offset, dynamic asymmetry and degraded CMRR. | Compare endpoint resistance, shunt and coupling capacitance; route length alone is insufficient. |
| RT-01 | Keep unrelated lower-metal routes out of sensitive matching arrays where practical; permit intentional local access and symmetric routing. | Avoids asymmetric capacitive coupling, routing congestion and environmental differences. | Route-over-active area, layer usage, paired-net coupling differences. |
| RT-02 | Consider upper-metal supply straps over arrays only when justified; keep geometry symmetric and check supply coupling. | Higher separation often reduces direct coupling, but does not eliminate area/fringe capacitance or interactions with underlying conductors. A supply strap can inject AC supply disturbances. | Extract coupling to gates, drains, sources and sensitive nodes; verify PSRR and matching. |
| RT-03 | Minimize routing capacitance on high-impedance nodes; avoid gratuitous metal area, shielding and detours. | Added capacitance alters pole/zero locations, settling and stability. A shield can reduce unwanted coupling while increasing shunt capacitance. | Capacitance breakdown by coupled net, AC and transient response. |
| RT-04 | Size metal using actual branch current, resistance budget, PDK rules and reliability limits; choose via/contact count using current and redundancy needs. | Electromigration, local voltage drops, current crowding and single-defect susceptibility. | Current budget across conditions, segment geometry, IR drop, applicable EM data and via capacity. |
| RT-05 | Prefer metal for long routes, local interconnect/poly for short device access where appropriate. | Sheet and contact resistance affect bias error, source degeneration, settling and thermal noise. | Extract endpoint resistance; compare alternative layers and contacts. |
| WB-01 | Preserve electrically distinct well/bulk domains; use suitable well/substrate ties and guard rings. | Limits body-voltage variation, substrate coupling and latch-up susceptibility. For this OTA, input-pair bulk = VCM; bias PMOS bulk = VDD. | Raw extraction, net tracing, well continuity, applicable latch-up/tap rules. |
| WB-02 | Determine interior tap needs from PDK tap-distance rules, well/substrate resistance, array size, injection and symmetry; do not impose an arbitrary universal distance. | Peripheral-only taps may suffice for small arrays; large arrays may require distributed taps. Asymmetric insertion can degrade matching. | Maximum tap distance, distribution, bulk connectivity and available substrate/well extraction. |
| DF-01 | Merge/share diffusion only when connectivity, device orientation, electrical geometry and matching permit; compare with isolated devices. | Saves area and junction capacitance but changes diffusion geometry, contact access, stress environment and source/drain parasitics. | Raw device count, W/L, AD/AS/PD/PS, terminal mapping, DRC/LVS, PEX and simulations. |
| PV-01 | Verify applicable DRC and LVS including properties after full-IP integration, even if coupons passed. | Integration introduces new spacing, connections, parasitics and context-dependent rules. | Magic and KLayout DRC, Netgen LVS, raw device accounting; flag unsupported checks. |
| PV-02 | Check antenna, density/fill, latch-up, EM/IR and other reliability/manufacturing rules at the appropriate integration level. | DRC/LVS alone does not guarantee reliability or sign-off. | Applicable rule decks and data; distinguish measured/checked from pending or unavailable. |

### Technology-specific limitations

For advanced planar CMOS, investigate STI stress, well proximity, length-of-diffusion, pattern density and interconnect coupling using the installed PDK. For FinFET/GAA technologies, additional constraints may include quantized device widths, allowed orientations, gate/cut patterns, local interconnect restrictions, complex patterning, via reliability, self-heating and process-specific layout-dependent effects. Their relevance and quantitative limits must come from the target PDK. SKY130A results cannot validate these advanced-node effects. No proprietary process rules or work-derived numerical limits should be published.

## Electrical and physical co-optimization

Declare frozen device models and connectivity, active geometries and units,
and candidate passive parameters with explicit electrical acceptance bounds.
Use installed corner model equations and the characterized geometry as a
numerical reference. For MIM caps, account for process dimension bias and
area and perimeter capacitance. A layout with the same drawn area can change
fringing capacitance and sheet-resistance path. Measure each candidate
primitive, verify its extracted W/L, inspect landing geometry and coupling,
and reserve its projected footprint throughout the layer stack. Rank
placement with real bounding boxes and terminal escapes. Characterize
substrate and cross-terminal parasitics separately from designed C and
model-internal ESR.

For precision resistors, distinguish the nominal sheet-based target from
the model's end resistance, voltage, temperature, process and substrate
terms. Test orientations with unchanged device properties. Qualify folds
against DRC and raw extraction and derive the effective resistance from
the extracted model length. Keep fold-dependent coupling and corner effects
visible even when the effective length matches. Approve an exact geometry
and reference delta before revising the functional schematic. Compare the
approved fresh export and extracted views to the archived characterized
baseline using the same PVT and loads. For a Miller network include DC/AC,
stability and transient metrics and distributed compensation-path resistance.

Size supply widths and cut arrays per segment. Use peak, average and RMS
currents as applicable to IR drop, current-direction stress and heating.
Use PDK sheet and via resistance with applicable temperature coefficients,
minimum geometry and integration widths. Use applicable foundry EM and cut
limits for the required operating temperature, waveform duty and lifetime.
Review split-drop budgets, actual cut enclosure, redundancy, crowding and
neighbor power continuity. A computed IR-only result is screening evidence.
Record unavailable current waveforms, thermal conditions, reliability limits
and mission lifetime before asserting reliability compliance.

## Matching intent and realization review

Use the [Xschem annotation convention and persistent membership](layout/MATCHING_AND_REALIZATION.md#phase-i--designer-authored-xschem-matching-annotations) before choosing physical matching geometry. A logical resistor may map to a straight or folded native primitive, a series/parallel unit network or another qualified multi-segment implementation. Check the mapping, terminal graph, raw models and dimensions and the value and ratio across specified operating conditions. Keep functional and approved realization references separate.

Phase II graph and LLM review may propose additional matching intent; it cannot change the approved register. Joint segmentation of related branches and MOS repartitioning are proposal-only until supported by device-model and electrical comparisons. Scope and release gates are in the [development roadmap](layout/MATCHING_AND_REALIZATION.md#segmentation-co-optimization-roadmap).

## 3. Wire and via sizing

Use current extracted from schematic/transient simulations for each net segment, including branches after splits. Estimate metal resistance as R = R_sheet L/W and voltage drop as I R. For a uniform conductor with thickness t, J = I/(W t). If the PDK specifies allowable current per width (A/um), use that convention instead. For each metal segment, width must meet the maximum of the applicable DRC minimum, EM requirement and IR-drop requirement (plus any required manufacturing margin). Via count depends on qualified per-cut current limits, sharing/crowding, temperature, duty cycle and redundancy rules. Do not equate ideal equal current sharing with sign-off.

Use peak/average/RMS or directional-current limits only as specified by the PDK reliability methodology; inspect worst PVT and transient operating conditions. If qualified EM data are unavailable, report the calculation as a preliminary screening estimate, not EM sign-off.

For this OTA, the nominal schematic design uses a 500 nA reference, approximately 500 nA first-stage bias (250 nA per balanced branch), 3 uA second-stage bias, and approximately 4 uA total supply current. These are nominal starting values, not verified per-segment maximum currents. The output also carries dynamic load current: I_C = C_L dV/dt. At 4 pF and the measured nominal slew rates 0.549/0.469 V/us, the corresponding capacitor current magnitudes are about 2.20/1.88 uA. Actual pass-device, compensation and supply-wire currents must be measured independently. The 500 nA ideal source stays outside the physical OTA, and its generator variation is excluded from the characterization scope.

## 4. Post-layout extraction and performance attribution

Perform **distributed full RC extraction, including coupling capacitance**, not only capacitance extraction. Retain the C-only run as a diagnostic control. Use the same frozen layout, same model deck and PVT conditions, same bench and pin mapping for each comparison. Record tool versions, PDK revision where available, extraction mode, capacitance and resistance thresholds, reduction options, and any known unsupported device or interconnect effects.

Recommended variants:

| Variant | Content | Purpose |
|---|---|---|
| Schematic | Frozen electrical reference | Baseline in the updated toolchain |
| Extracted devices | Extracted device geometry/properties with interconnect RC disabled, where supported | Isolate changes in junction geometry, device representation and model parameters |
| C-coupled | Extracted devices and shunt/coupling capacitance, without distributed interconnect resistance | Identify capacitance-related effects |
| Full RC | Same extracted geometry, coupling capacitances and distributed parasitic resistance | Evaluate actual extracted network and incremental resistance effects |

The extraction settings must be validated for the installed release. IIC-OSIC-TOOLS `sak-pex.sh` and Magic `extresist` support full RC extraction; check local command help/source and explicitly verify that parasitic resistors and split net nodes are present. Sweep thresholds until the performance metrics of interest converge. Do not accept a file named `rc` as proof that resistance was extracted. Check subcircuit pin order, electrical continuity, physical device properties, and avoid double-counting device-internal parasitics already modeled by the compact models. Full-RC extraction does not automatically include all substrate/well resistance, layout-dependent effects, EM/IR sign-off or statistical interconnect variation.

### OTA sensitive-node review

| Node or path | What to extract | Possible performance impact |
|---|---|---|
| out_s1 | Total/shunt/coupling C, route resistance to NLOAD2 gate and compensation access | Dominant/non-dominant poles, UGF, phase margin, settling, feedthrough |
| vdiode_n | Gate/drain route R and C, coupling to out_s1 | Current-mirror dynamics and additional poles |
| Vin_P/Vin_N | Paired path resistance, capacitance and coupling imbalance | Input loading, dynamic mismatch, CMRR, susceptibility to interference |
| VCM | Source and well path resistances, coupling | Common-mode behavior, differential asymmetry, body bias |
| PMOS bias node | Route resistance, coupling capacitances | Bias dynamics, noise/supply feedthrough |
| Vout | Output route R, added C and coupling to out_s1 | Output impedance, load response, stability, settling |
| Miller network | Access resistance and plate coupling, effective network changes | Pole-zero compensation and stability |
| VDD/GND | Branch resistances and local voltage drops | Operating point, bias accuracy, PSRR and asymmetry |

First-order checks: R_wire = R_sheet L/W; tau = R_eq C for a simple dominant node; f_p approximately 1/(2 pi R_eq C). For distributed or coupled networks, these are screening estimates only. Do not calculate a pole using an arbitrary sum of coupling capacitors without considering the other terminal's AC behavior. For an unloaded simple common-source stage with an unbypassed source resistance, gm_eff is approximately gm/(1+gm R_S) under simplifying assumptions. Pure capacitance does not alter the true DC gain of an otherwise identical DC network; it can change finite-frequency gain. Resistance can change DC bias and effective gain, and creates additional RC time constants. Interactions can be nonlinear; differences between extracted variants are diagnostic, not strictly additive decomposition.

### Simulation and iteration

1. Re-establish the nominal schematic baseline with the current container/PDK before comparison to avoid confusing tool/model changes with layout effects.
2. Compare nominal DC operating points, gain, UGF, PM, GM, PSRR, noise, slew and settling for all extraction variants. Check both nominal 2 pF and maximum 4 pF loads where applicable.
3. Rank sensitive parasitics by net and endpoint; use controlled removal/scaling of selected parasitic groups on diagnostic copies to test causality. Do not modify the sign-off candidate to manufacture a passing result.
4. Change geometry based on the identified dominant mechanisms; repeat DRC, LVS and RC extraction after each meaningful revision.
5. Re-run the 45 PVT cases and the established 2700-sample process/mismatch campaign on the selected final extracted circuit where supported. Explicitly document any interconnect variation or spatial correlation not modeled. Add relevant CMRR or dynamic tests if needed to quantify matching/routing consequences.
6. Report schematic versus post-layout values and specification margins, the final extraction settings, observed changes, and unresolved limitations.

## 5. Reporting and AI-assisted engineering

For every significant decision preserve the physical problem, electrical and physical mechanisms, equations with assumptions, available alternatives, selection rationale, quantitative comparison, verification results and remaining limitations. Identify the source of each rule or requirement. Label analytical approximations, tool estimates, verified geometry and electrical simulation results separately. Record rejected choices, designer approvals, AI-assisted work and experiment provenance.

Use the [equation register](EQUATION_REGISTER.md) and [BibTeX library](report/backmatter/analog_references.bib) for source and assumption review. Audit the existing schematic formulas when the final report is revised. Carry the reasoning into dedicated report subsections with analytical equations, physical illustrations, actual geometry and design parameters, and comparative results. Use the repository decision log as the handoff so the rationale survives revisions. Include the exact implementation and extraction scope in each comparison. The [OTA engineering decision log](ENGINEERING_DECISION_LOG.md) tracks the verified historical layout, the unimplemented proposals and the remaining post-layout characterization.

## References for further study

- SkyWater SKY130 process design rules: https://skywater-pdk.readthedocs.io/en/main/rules.html
- Analog Layout, The Art of Analog IC Design: https://www.skillsurf.org/art_of_aicd/chapters/15-layout/
- Design of Complex Integrated Circuits, JKU: https://iic-jku.github.io/design-complex-ic/dcic.html
- Magic distributed resistance extraction: https://www.opencircuitdesign.com/~tim/programs/magic/commandref/extresist.html
- Magic extraction workflow: https://www.opencircuitdesign.com/magic/howto.html
- IIC-OSIC-TOOLS release notes: https://github.com/iic-jku/IIC-OSIC-TOOLS/blob/main/RELEASE_NOTES.md
- KPEX: https://iic-jku.github.io/kpex-website/

## Exported compactness, fill and execution review

Use the active-layer views and disjoint area ledger in
[physical compactness and density](layout/DENSITY_AND_COMPACTNESS.md).
Inspect safe abutment and graded clearances before resizing a matrix.
Judge paired-net route resistance, capacitance and mutual coupling
together with area. Keep manufacturing density separate from painted
occupancy and follow the hierarchical post-fill verification sequence.
Use the workflow monitor in the layout README before substantial
runs and retain manifests, status and convergence measurements.
## Parasitic inventory after extraction

Archive the device-only, coupling-only and distributed RC input
decks and their sidecar metadata. Run the Magic topology inventory
as the next stage on the verified netlists. Choose the grid from
the qualified technology adapter and provide net functions in a
JSON map. Review unresolved ownership and resistance coverage
before interpreting circuit behavior.

```bash
python3 layout/scripts/parasite_inventory.py "$run/pex-diagnostic" \
  "$review/inventory" --grid-um .005 --functions "$net_function_map"
```

For Magic, validate ports and preserved instance IDs, models, dimensions
and terminal ordinals against the unreduced device-only view. Confirm
literal resistance edges against the resistance metadata and propagate
net ownership by connectivity. Keep zero emitted elements visible.
Distinguish substrate shunts from explicit inter-net capacitors using
the extraction records. A substrate sink attached to the GND SPICE
node does not locate the return conductor in the GDS. Sum each
capacitor once globally. Effective resistance comes from a two-terminal
network solve with the remaining terminals open. Disconnected or
unsplit nets require an explicit coverage flag.

The flat Magic decks act as substitute DUT representations. A
Virtuoso `av_extracted` cellview can instead be selected by a
hierarchy configuration and supports schematic-to-layout probing
with the installed extractor's mapping. DSPF packages the distributed
device/network data and may include explicit net, instance, terminal
and coordinate records. The Magic sidecars provide analogous evidence
for this audit, with less geometry provenance per capacitor.
[Cadence DSPF guidance](https://community.cadence.com/cadence_blogs_8/b/cic/posts/spectre-tech-tips-using-dspf-post-layout-netlists-in-spectre-circuit-simulator)
· [Cadence extracted-view discussion](https://community.cadence.com/cadence_blogs_8/b/cic/posts/virtuosity-post-layout-enhancements).


## Adaptive component realization and floorplanning

Represent each logical component with a set of allowed physical
realizations and a frozen electrical intent. For each option vary
unit geometry, count, orientation, partition and placement jointly
with matching-group pitch, routing channels and IP bounds. A passive
with no precision ratio requirement may use unequal units. A
precision array must retain its approved identical-unit basis,
ratio, edge environment and gradient-cancellation properties.
Segmentation never authorizes resizing active devices or changing
the logical circuit.

Use the installed model, effective dimensions and actual PCell
quantization, and reject a candidate if extraction snaps the geometry
outside its electrical bounds. Qualify shortlisted PCells with
exported dimensions, terminal order and both DRC decks. Model
perimeter terms, plate and end resistance, substrate capacitance
and additional contacts separately from intentional aggregate
value. Include the union of per-segment keep-outs and scoped
access windows, all branches, the complete routing corridor
and power distribution. Apply the same conventions to resistor
folds and native orientation changes.

Measure intra-group occupancy using functional and dummy DIFF,
ring and well extents and actual access geometry. Keep planned
unassigned area separate from the disjoint unused-area screen on
exported geometry. Abut only compatible terminal nets with verified
electrical properties and matching environment. Read-only placement
scores and Manhattan terminal spans prioritize the bounded search.
They do not certify legal route length, coupling or DRC. Gate routing
on credible footprint and access gains, and retain the best verified
baseline independently of the best placement-only or routed trial.

For a realized segmentation, derive an explicit reference by expanding
the approved logical device into named physical units with ordered
terminal roles. Keep the approved functional schematic frozen. Keep
the existing dummy-aware reference semantics and record each segment,
model, extracted properties and aggregate electrical equivalence.
Require full Magic and KLayout DRC, Netgen LVS, independent
per-segment and policy checks, fresh PEX and parasitic inventory.
Characterize the changed physical geometry at representative and
limiting conditions. Preserve all discarded trials and scope any
statistical evidence to the geometry that produced it.
