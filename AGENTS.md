# Two-stage OTA layout automation

## Scope and design authority

- The frozen design is `dfii/project_2stage_OTA/ota_2stage_transistor.sch`. Use a fresh standalone Xschem export for electrical reference and reconcile it with `report/sections/05_transistor_design.tex` and the characterization in section 06. Testbenches are in `dfii/project_2stage_OTA_sim/`.
- Preserve device models, W/L, finger count, unit multiplicity, pin order, terminal connectivity, and every well and substrate tie. Obtain approval before changing the schematic, device dimensions, segmentation, or introducing electrically active dummies. Raise source discrepancies before proceeding.
- Keep three reviewable categories in co-optimization constraints: frozen electrical intent, frozen device geometries, and geometry variables with electrical bounds and allowed models. Explore passive aspect, orientation or folding only where the actual PDK model and measured primitives preserve the required electrical intent. Evaluate area and perimeter capacitance, plate and access resistance, parasitics, terminal access and projected keep-outs jointly with floorplanning.
- Preserve the characterized schematic as a baseline. Obtain approval for an exact proposed passive geometry before changing design sources or implementing it. Validate an approved revision with a fresh standalone export, explicit passive geometry and terminal checks, full DRC/LVS, and like-for-like electrical requalification including extracted parasitics. For a fold record requested dimensions and extracted effective model geometry separately.
- Size rails, straps, branches and landing arrays per net and segment using geometry rules, sheet and cut resistance, current and drop budgets, temperature and integration constraints. Use applicable EM and cut-current limits and average, RMS and peak currents when available. Budget redundancy and verify physical cuts. Record missing temperature-dependent reliability data, lifetime and workload inputs separately from analytical screening.
- Obtain approval before installing packages, changing the Docker image, committing, or pushing.
- Keep generator code, constraint inputs, PDK adapter mappings, and batch verification recipes reviewable and reproducible. Keep generated decks, layouts, logs, and manifests in per-run directories under ignored `work/`. Preserve the existing untracked Magic experiment.

## Matching intent, realization and scientific evidence

- Distinguish logical devices from physical realization. Prefer qualified native PDK geometry where available. Record explicit mappings for folds or segment arrays, device properties, terminal associations and extracted equivalents. Verify the approved realization and retain every raw extracted unit. Unexpected devices fail verification.
- Treat designer-authored matching intent as authoritative. Keep unique Xschem rectangle and comment IDs synchronized with persistent ordered membership, priority, ratios and requirements. Fail on ambiguity or discrepancy, including symbols moved across group boundaries. Netlist a separate annotated copy with its companion symbol and verify pin order and electrical identity before annotation adoption.
- Use deterministic topology analysis and optional LLM reasoning to propose matching intent with evidence, confidence and unresolved alternatives. Never impose uncertain constraints. Permit a designer-reviewed metadata patch only after netlist comparison. Keep advanced recognition and segmentation proposals outside the OTA completion gate.
- Co-optimize related resistor branches jointly and propose alternate MOS segmentation only with model-based electrical and physical comparisons. Require designer approval before functional resizing or segmentation. Keep source versions, complete mapping, PDK models, checks and requalification evidence.
- Every report equation needs an authoritative source or an explicit application derivation with cited starting model, verified bibliographic locator where available, physical meaning, assumptions, limits and exact PDK coefficient provenance. Maintain the [BibTeX library](report/backmatter/analog_references.bib) and [equation register](EQUATION_REGISTER.md). Audit schematic-level equations at final report revision. See the [matching and realization methodology](layout/MATCHING_AND_REALIZATION.md).

## Host and container

Run commands from the project using `iic-run` or its absolute path `/home/guillaume/eda/bin/iic-run` in noninteractive shells. The launcher uses `docker exec` against `iic-osic-tools_2026_11` and maps the current directory under `~/eda/designs` into `/foss/designs`. The image is `docker.io/hpretl/iic-osic-tools:2026.11`. Host and container used UID/GID 1000:1000. The bind mount was read/write, the schematic SHA-256 matched on both sides, and the host read back and removed a temporary file created by the container under `work/`.

`PDK=sky130A`, `PDK_ROOT=/foss/pdks`, and `PDKPATH=/foss/pdks/sky130A`. The latter resolved to Ciel SKY130 revision `1689ac3f2dc763876eaf967227c7dfe831b031ae`. Installed versions observed in the audit were Magic 8.3.706, Netgen 1.5.332, KLayout and its Python package 0.30.14, Xschem 3.4.8RC, ngspice 47, Python 3.12.3, GDSFactory 9.51.0, and kfactory 3.0.4. Both `klayout.db` and `gdsfactory` imported successfully.

Use the project Xschem rc file with explicit paths for headless export. The interactive `.setup` starts Xschem and changes directory.

```bash
mkdir -p work/layout-reference
iic-run bash -c '
  set -eu
  export IP_PATH="$PWD" DESIGN_LIB="$PWD/dfii/project_2stage_OTA"
  export SIM_LIB="$PWD/dfii/project_2stage_OTA_sim"
  xschem -n -q -x -s --rcfile "$PWD/scripts/xschemrc" \
    -o "$PWD/work/layout-reference" "$DESIGN_LIB/ota_2stage_transistor.sch"
'
```

Xschem audit output used commented top-level subcircuit markers and `.GLOBAL VDD`. Derive an explicit named subcircuit for LVS, preserving the pin order and supply mapping. Keep the original export and record the transformation. Validate the export contents before using it. The older `work/ota_2stage_transistor.spice` has a historical 19.25 µm RMILLER. Fresh export, frozen schematic, report and the prior `work/layout/` export agree on 31.5 µm.

## Frozen device inventory

Top-level pin order is `VDD ibias_500nA Vout Vin_P Vin_N GND`. Model names below omit the `sky130_fd_pr__` prefix. W and L are in µm. Each MOS unit has `nf=1`. Xschem emits `mult` and also emits `m` for MOS multiplicities greater than one. These encode the same parallel count.

| Instance | Model | Unit W/L | Units | Terminals in netlist order |
| --- | --- | --- | --- | --- |
| NLOAD_0 | nfet_01v8 | 3.6 / 12 | 1 | vdiode_n, vdiode_n, GND, GND |
| NLOAD_1 | nfet_01v8 | 3.6 / 12 | 1 | out_s1, vdiode_n, GND, GND |
| NLOAD_2 | nfet_01v8 | 3.6 / 2 | 2 | Vout, out_s1, GND, GND |
| PDIFF_N | pfet_01v8 | 7.4 / 1 | 12 | vdiode_n, Vin_N, VCM, VCM |
| PDIFF_P | pfet_01v8 | 7.4 / 1 | 12 | out_s1, Vin_P, VCM, VCM |
| PTAIL_0 | pfet_01v8 | 1.76 / 1 | 1 | ibias_500nA, ibias_500nA, VDD, VDD |
| PTAIL_1 | pfet_01v8 | 1.76 / 1 | 1 | VCM, ibias_500nA, VDD, VDD |
| PTAIL_2 | pfet_01v8 | 1.76 / 1 | 6 | Vout, ibias_500nA, VDD, VDD |
| CMILLER | cap_mim_m3_1 | 19 / 19 | MF=1 | out_s1, net1 |
| RMILLER | res_xhigh_po_0p35 | 0.35 / 31.5 | 1 | Vout, net1, GND |

MOS terminal order is drain, gate, source, bulk. Use `VCM` for the differential pair n-well, as confirmed by the wiring and fresh export. The PMOS symbols also carry a `body=VDD` attribute, so use the explicit exported bulk terminal. The tail mirror n-well is at VDD and needs physical separation from the VCM n-well. Preserve the resistor bulk and the physical MIM plate order. The inventory has 36 one-finger MOS units across eight logical MOS instances, plus two passives.

## Backend and existing experiment

- Magic/Tcl is the implemented geometry backend. KLayout provides independent GDS DRC and GDS analysis. The routed NMOS and PMOS coupons qualify specific device and route templates. Use their source functions as building blocks for an IP floorplan.

- GDSFactory electrical routing remains a candidate for constrained connections. Qualify its ports, metal widths, waypoints, obstacle handling, layer transitions and SKY130A via geometry before adopting it. Use reusable route templates for sensitive nets.
- The PDK provides Magic Tcl generators for both MOS types, the MIM, and the high-poly resistor in `libs.tech/magic/sky130A.tcl`. It also provides KLayout PCell code for MOS, MIM, poly resistors, vias, guard rings, and a SPICE importer under `libs.tech/klayout/`. Qualify each target PCell at the requested dimensions with terminal and extraction checks before use. The installed KLayout import templates require explicit `m` on the MOS and MIM matches. This export omits `m` for unit MOS and uses `MF` for the MIM. Use a validated adapter with explicit pin mapping and unit handling.
- `layout/magic/import_test/ota_2stage_transistor.mag` has ten device references, six metal1 port stubs, and Magic error markers. The referenced child cells were absent from the project tree. Treat it as a placement/import experiment with unresolved geometry and connectivity.
- Consider IIC-RALF as a candidate router for fixed, manually constrained placements when a dependency and integration trial is authorized. Compare supported models, pin access, fixed placed macros, allowed layers, hard symmetry, and verification results. RALF, cicpy, ALIGN, laygo2 and Glayout were not found in the audited tool or package locations. See [IIC-RALF](https://github.com/iic-jku/IIC-RALF), [cicpy](https://github.com/wulffern/cicpy), [ALIGN SKY130](https://github.com/ALIGN-analoglayout/ALIGN-pdk-sky130), [Glayout](https://github.com/idea-fasoc/OpenFASOC/tree/main/openfasoc/generators/glayout) and [laygo2](https://laygo2.github.io/).

## Top-level physical architecture

- In compact analog IPs such as this OTA, emit the geometry for PDIFF, PTAIL, NLOAD and the compensation network into one physical top cell. Treat these names as logical placement, matching and routing groups. Keep shared nets and well domains editable at IP scope. Use physical instances only under the declared hierarchy policy, including optional PDK primitive instances where the backend supports them.
- Treat standalone coupon boundaries, guards, routing headers and test ports as qualification geometry. The top-level budget and schematic pins determine the physical boundaries and ports of the completed IP.
- For a larger IP with intentional hierarchy, allocate each physical sub-block its dimensions, permitted orientations, well interfaces, route access and pin budget from the top floorplan before generating it. Verify its implementation in top-level context.
- Keep top-level width, height, aspect and area targets, group regions and matrix constraints, well ownership and guards, layer assignments and symmetry, parasitic limits, pin access and physical hierarchy in reviewed circuit constraints. Enforce supported hard constraints and report infeasible cases. Keep pending budgets and objectives visible as the implementation grows.
- The OTA flow reads the schematic once, validates allocations and well domains, and generates the device groups and interconnect directly in the parent. The full stage compares the configured candidate floorplans against physical and electrical checks. The floorplan and placement checkpoints remain available. See `layout/README.md` for regeneration, extraction coverage and remaining characterization.

## End-to-end flow

1. Export and normalize the frozen Xschem deck into a typed circuit model with ordered ports and device terminals, models, dimensional units, finger counts and parallel counts. Expand declared multiplicity into traceable one-finger unit IDs for placement. Keep the logical-to-physical mapping and reject ambiguous model or terminal semantics.
2. Translate natural-language requests into a versioned JSON constraint file suitable for review and repeatable execution. Validate names, dimensions and constraints before generation. Keep circuit intent independent of PDK layers and generators. Record fixed placements, matching groups and axes, region/well assignments, orientations, adjacency, dummy policy, pin access, keepouts, allowed layers/widths/vias, route ordering, symmetry tolerances and parasitic limits. Distinguish hard requirements from optimization targets. Report infeasible requirements and unresolved numeric limits.
3. Place matched blocks with deterministic templates and verify orientation, centroid, symmetry, tap reach, spacing and pin access. Route from the typed connectivity and explicit terminal geometry. Export hierarchy, GDS, per-unit device maps, and per-net metrics. Record schematic and constraint hashes, tool and PDK versions, script revision, and any solver seed.
4. Run verification and use marked violations, terminal/geometry mismatches and PEX metrics to drive bounded placement and routing retries. Preserve the frozen circuit and hard constraints across retries. Save error locations, measured quantities and candidate changes for review.

### OTA placement and routing constraints

- Place the two 12-unit input banks as one 24-unit common-centroid, interdigitated block. Require coincident unit centroids, equivalent orientation and edge environment, balanced VCM source access, local VCM taps and symmetric gate routing. Include connected perimeter MOS dummies with explicit geometry, tie and extraction semantics.
- Keep the two one-unit NLOAD mirror transistors close with equivalent orientation, edge environment, and GND access. More elaborate interdigitation needs approval if it requires splitting either unit. Use the existing 1:1:6 PTAIL units, with matched PTAIL_0/PTAIL_1 surroundings and the six PTAIL_2 units distributed symmetrically where possible. Check branch centroid and rail-access balance against output-stage proximity.
- Reserve distinct VCM and VDD well regions and keepout for isolation. Place NLOAD_2 gate access and the CMILLER terminal near the first-stage output. Keep `out_s1` short with controlled conductor area, vias and coupling to Vout or supplies. Measure the designed Miller capacitance separately from added shunt and coupling parasitics. Use extracted capacitance and stability results to set quantitative limits before layout acceptance.
- Route Vin_N and Vin_P with balanced geometry, layers, via count and local environment. Match first-stage access geometry where feasible and track the intentional loading difference between `vdiode_n` and `out_s1`. Provide robust supply and bulk connections and keep the Vout route away from input gates and the sensitive first-stage node except at intended compensation connectivity.

### Physical layout quality

- Record every significant physical-design decision with its engineering justification, expected electrical impact, implementation constraints, and verification method. Classify each constraint as a mandatory PDK rule, a designer-imposed requirement, or an optimization preference. Record the rule source or budget, acceptance metric, measured result, and any remaining uncertainty.
- Assess applicability to the specific technology, circuit, bias, loading, and operating conditions. Cover matching and systematic gradients, orientation, dummies, diffusion sharing, well proximity and STI, substrate and well contacts, routing symmetry, via/contact redundancy, interconnect resistance and coupling capacitance, and EM/IR. Explain omissions and distinguish unavailable model effects from measured effects.
- Limit EM and reliability sign-off claims to checks supported by applicable PDK reliability data and actual verification tool results. Report resistance, current-density, and voltage-drop estimates as screening with their assumptions and coverage.

- Place matched devices on a regular grid with equivalent orientation, local environment, and contact access. Share guards among devices with compatible bulk bias and isolation requirements. Check the ring ties and keep ample access to each signal port.
- Use contacted peripheral MOS dummies of the neighboring PDK device type as the default around matching matrices. Budget the complete perimeter, corner sites, shared guards, well and substrate contacts, and local routing access. Quantify area and justify each omitted position. Treat poly-only structures as an explicitly justified exception.
- Preserve the active dimension tangent to the facing edge, and reduce the perpendicular dimension to a supported contacted minimum when poly pitch, diffusion spacing, implant boundaries, contacts and local edge conditions permit. Evaluate both dimensions at corners. Map physical axes to W and L after orientation. Retain replica dimensions where reduction would materially change the relevant neighbor environment. Measure contacted geometry and account for its true extent rather than reserving a full-size replica outline.
- Generate one continuous N-well per same-bulk PMOS matrix, encompassing active and dummy devices, with a continuous contacted N+ perimeter ring on the same net. Use shared guards and keep independent well domains physically and electrically isolated. For the OTA use VCM for PDIFF, VDD for PTAIL, and a shared GND P+ substrate guard for NLOAD. Evaluate internal taps against applicable PDK rules, estimated well and substrate resistance, integration latch-up and matching symmetry. Include the geometry and access of any required taps before claiming feasibility.
- Obtain designer approval before adding extracted dummy MOS to an IP. The OTA designer has approved connected peripheral MOS with unchanged functional devices. Tie D/G/S/B to VCM for PDIFF, VDD for PTAIL, and GND for NLOAD. Keep the functional schematic and fresh export frozen. Write a versioned per-site dummy manifest with exact model, W/L, fingers, units, orientation, location and D/G/S/B. Derive and hash a separate reference by adding only approved instances to the normalized functional deck. Audit every functional and dummy device in the unmerged extraction, including exact multiplicities, geometry and ties. Unexpected devices are a verification failure.
- After human selection and detailed implementation, run full applicable Magic DRC, KLayout DRC and Netgen LVS, plus independent unmerged device-property, physical count, contact and well-domain checks. Record PEX and circuit-level matching evidence separately from geometric screening.

- Use local interconnect for PDK device access and M1/M2 for general internal routing. Reserve horizontal M3 for supply rails and vertical M4 for supply distribution and straps. Internal bias and high-impedance nets stay on general routing layers. Keep higher layers for configurable top-level integration. Every exception requires a net, layer, purpose, bounded geometry and verification evidence. Do not use upper metals to recover ordinary signal routing capacity.
- Generate capacitor keep-outs from actual MIM or MOM geometry and occupied layers, including required clearance and the projection on relevant lower and upper metals. Route unrelated signals and power around the projection. Permit required terminal access and explicitly approved shields through scoped exceptions. For the SKY130A MIM include the M3 bottom plate, dedicated capacitor and landing layers, and M4 access.
- Declare each IP envelope as free, maximum width and/or height, or fixed dimensions. For fixed integration specify horizontal supply-rail positions and widths, compatible boundary clearance and guard termination, and standardized pin access. Independently validate layer use, rail orientation and capacitor protection on exported observed routing geometry alongside foundry verification.
- In the next OTA revision use free dimensions and start from the 4×6 R0 connected-dummy PDIFF. The exploratory 50 µm height target is historical. Keep NLOAD_0/NLOAD_1 in a dedicated matching environment with shared substrate protection and symmetric dummy, contact and routing access. Isolate that environment from NLOAD_2 output routing and audit it explicitly.
- Minimize unused space, route length, and layer transitions. Prefer metal for inter-device routing, use poly and local interconnect for device access, and use regular supply rails. Match the geometry and cut counts of equivalent source branches. Record deliberate differences between diode-connected and output drain routes.
- Keep orientation, alignment, spacing, guard strategy, and route priorities reviewable in circuit constraints. Keep process grids, width and clearance rules, and layer and cut maps in the technology adapter. Keep electrical topology separate from placement and paint primitives.
- Inspect the exported preview as well as running the verification decks. For a layout revision, preserve the baseline and compare footprint, routed lengths by net and layer, contact/via counts, and parasitics on sensitive nets using a consistent extraction method. Identify validation that requires chip context separately.
- Publish `work/layout/<cell>/latest` only after a successful verified generation. For visual or connectivity audits, resolve that pointer, verify copies of the saved artifacts, and trace the exported GDS by technology layer and cut. Keep annotations and reports alongside the run and preserve the original layout bytes.

## Verification and acceptance

- Run Magic batch DRC with the installed `libs.tech/magic/sky130A.magicrc` and extraction to produce a device LVS deck and a separate parasitic deck. Netgen uses `libs.tech/netgen/sky130A_setup.tcl`. Installed KLayout batch DRC and LVS decks include `drc/sky130A.lydrc` and `lvs/sky130.lylvs` under `libs.tech/klayout/`. Record enabled rule scope and deck paths, exit status and report contents.
- Require LVS against the fresh reference and independently audit extracted models, D/G/S/B mapping, passive terminals, unit W/L, physical count and total width, MIM area/dimensions and resistor geometry. Parallel reduction and ignored properties can mask segmentation differences. Preserve an unreduced extraction or correlate extracted devices and geometry before merging. Report discrepancies at the instance/unit level.
- Verify measured matching and routing constraints, then run ngspice with the parasitic deck using the existing characterization conditions. Compare AC gain, unity-gain frequency, phase margin and sensitive-node parasitics, then extend to the relevant PVT and load cases.
- A verification pass requires actual tool output on the candidate layout. Record blocked, skipped, failed and passed checks distinctly.
- Run applicable Magic DRC, KLayout GDS DRC and Netgen LVS on the completed IP even when the generation templates have passed standalone verification. Check raw unit geometry and multiplicity, connectivity, well and bulk bias, quantitative matching, and sensitive-node parasitic limits. Preserve the schematic and the decks' applicability and tolerances. Publish a verified-IP pointer only after full-IP checks pass.
- Require distributed interconnect RC extraction **with coupling capacitance** for the final OTA. Retain a C-only deck with shunt and coupling capacitances and, where supported, an extracted-device-only reference. Generate the extracted views from the same verified layout. Check pin order, connectivity, dimensions and multiplicities, and confirm the RC deck contains coupling capacitors, parasitic resistors and split net nodes. Record thresholds and reduction settings and check convergence against the metrics used for acceptance.
- Run the frozen schematic and extracted views with the same testbenches, model decks, bias, loads, PVT cases, and measurement definitions. Compare DC operating points and gain, stability, bandwidth, PSRR, noise and transient response. Use controlled extraction variants and targeted parasitic perturbations on diagnostic copies to test causes. Re-extract the revised layout and repeat verification after geometry changes.
- Immediately after verified extraction, generate a machine-readable parasitic inventory and ranked reports. Establish logical ownership from resistor connectivity, extraction metadata and verified device/terminal correspondence. Reject ambiguous ownership. Separate substrate shunts, inter-net coupling, modeled device elements and explicitly estimated diagnostics. Count each physical capacitor once for totals and solve effective resistance between named terminals. Preserve endpoint anchors and distinguish them from identified coupling polygons. Compare verified revisions using the same metric definitions.
- Maintain a repository-source engineering decision log for every analog IP. For each significant decision record the original problem, electrical and physical mechanisms, theoretical equations and assumptions, alternatives, selection rationale, quantitative comparison, verification evidence and remaining trade-offs. Retain rejected choices and document why they were rejected. Link exact runs, inputs, artifacts, scope, tool versions and approval history. Distinguish mandatory PDK rules, designer requirements, analytical approximations, tool estimates, verified physical results and electrical simulation results.
- Transfer the full engineering reasoning into the final LaTeX report. Include dedicated physical-design subsections, equations, annotated physical illustrations, actual design parameters, comparative tables, extraction coverage and independently checked results as appropriate. Record AI assistance and human decisions. Preserve the published report until its revision is authorized. Use [the OTA engineering decision log](ENGINEERING_DECISION_LOG.md) as the current report handoff.
- Preserve the decision register and optimization history with run IDs or layout hashes, tool and PDK versions, commands, extraction settings, numerical results, limitations, and the rationale for accepting or rejecting each revision. Follow the detailed methodology in `LAYOUT_DESIGN_GUIDELINES.md`.

The standalone NLOAD NMOS mirror and PDIFF PMOS matching array are verified building blocks. Preserve their published runs. Reuse the matching-array placement checks and verify equal route lengths and physical cut counts separately from capacitance extraction. Provide the PDIFF pair with its own VCM-biased continuous N-well and N+ ring, separated from VDD wells and surrounded by a grounded P+ substrate ring. Use the approved connected dummy methodology for the next OTA revision. See `layout/README.md` for regeneration and inspection. Qualify the remaining primitive models before assembling the full OTA.

## Physical compactness, fill and workflow continuity

- Preserve accepted MAG, GDS and extracted views independently of experiments. Inspect exported DIFF, DIFF+POLY, DIFF+POLY+NWELL, TAP+NWELL, each metal, full layout and an unused-area map. Record disjoint geometric areas and the clearance assumptions underlying any recoverable-area estimate.
- Keep connected LVS-visible matching dummies separate from manufacturing fill. Default to top-level density analysis after routing and pre-fill verification. Qualify fill purposes, exclusions and matching symmetry. Repeat applicable verification after fill, re-extract and then validate electrically. See [density methodology](layout/DENSITY_AND_COMPACTNESS.md).
- Start substantial batches with an independently watchable run directory, atomic status, tool logs and reproducible commands. Record measured durations, outcomes and iteration metrics. Use measured ETA only for known tasks. Preserve a convergence history and the best verified artifact separately from active trials.

- Support an independent terminal dashboard for significant runs. Use
  `layout/scripts/eda-monitor` or the installed `eda-monitor` launcher
  documented in [the workflow README](layout/README.md#independent-terminal-dashboard).
  Keep auto-discovery, known-task counts and iteration records generic.
  Clearly label stale records and the scope of resource metrics. Keep
  plain-text inspection available and the dashboard read-only with
  respect to workflows.

- For each public report, use the [verified report font policy](report/FONT_POLICY.md). Independently audit fonts in imported figures and the compiled PDF, and record the embedded font inventory and PDF checksum.

- Before a schematic or extracted comparison campaign, validate each prepared circuit body against its approved representation with a continuation-aware SPICE check. Audit ordered ports, terminals, models and device parameters including W, L, m, mult and nf. Record hashes for prepared decks and require a new verified checkpoint when inputs change. Use `scripts/spice_consistency.py` for direct-copy checks and validate simulator libraries and fixture configuration separately.
