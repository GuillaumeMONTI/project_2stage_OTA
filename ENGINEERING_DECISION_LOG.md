# OTA physical-design engineering decision log

This is the working source for the physical-design chapter of the final LaTeX report. It records why each option was considered, what the evidence supports, and what remains open. Update entries as decisions change and retain the prior alternatives and run IDs. Enter final implementation and electrical characterization results only after the corresponding work has been performed.

## Evidence and revision ledger

**Evidence classes.** **PDK rule** denotes a requirement in a named installed rule deck. **Designer requirement** denotes approved circuit, integration or workflow intent. **Analysis** denotes an equation or calculation with stated assumptions. **Tool estimate** denotes placement, routing reservation or extraction results at the stated scope. **Verified** denotes an actual check on the stated geometry. **Simulation** denotes a measured result from a defined electrical bench. Use **pending**, **blocked**, **failed** or **out of scope** for checks without a passing result. Coupon verification, full-IP verification and electrical verification each have their own scope.

| Revision | Status and comparison basis | Evidence |
|---|---|---|
| Characterized schematic | Frozen functional baseline. At nominal 4 pF the simulated gain is 89.7 dB, UGF 1.068 MHz and phase margin 75.0°. The worst phase margin in the 45-point schematic PVT matrix is 64.7°. | [Frozen schematic](dfii/project_2stage_OTA/ota_2stage_transistor.sch), [characterization](report/sections/06_characterization.tex), [PVT table](report/generated/pvt_summary_table.tex) |
| Routed layout `run-mnxpl1j6` | Historical full-IP verified layout, 84 × 57 µm and 4,788 µm². Magic full DRC reported zero errors, applicable KLayout GDS DRC zero markers, and Netgen a unique match. The unreduced audit matched 38 devices, including 36 MOS channels, with two distinct N-wells and six ports. Distributed RC coverage is partial on the compensation branch. | [Verification](work/layout/ota_2stage_transistor/run-mnxpl1j6/verification.txt), [Netgen log](work/layout/ota_2stage_transistor/run-mnxpl1j6/lvs.log), [annotated layout](work/layout/ota_2stage_transistor/run-mnxpl1j6/overview.png) |
| Height, dummy and adjacency studies | Placement-only comparisons under exploratory constraints. See individual entries below for the rejected options and rationale. | [Height sweep](work/layout/floorplan-exploration/run-6v5noqgm/results.json), [dummy/guard sweep](work/layout/floorplan-exploration/run-44qyue45/comparison.csv), [terminal-aware shortlist](work/layout/floorplan-exploration/adjacency-5gqf0aiu/results.json) |
| Connected MOS shortlist | Designer approved connected MOS dummies while freezing the active circuit. The leading 4×6 R0 comparison at the 50 µm study target was 129.01 × 49.25 µm. A 115.58 × 50.42 µm alternative was smaller. These are placement estimates. | [Connected-dummy comparison](work/layout/floorplan-exploration/connected-mos-c6i6_tra/results.json), [52-device dummy manifest](work/layout/floorplan-exploration/connected-mos-c6i6_tra/candidate-1/dummy_manifest.json) |
| Lower-metal `lower-metal-cztzsygy` | Current comparison baseline for co-optimization. Estimated 119.38 × 54.97 µm and 6,562.32 µm². Reserve-level designer checks passed. | [Results](work/layout/floorplan-exploration/lower-metal-cztzsygy/results.json), [preview](work/layout/floorplan-exploration/lower-metal-cztzsygy/floorplan.svg) |
| Passive proposal `cooptimized-npqji87a` | Pending designer approval. Estimated 74.18 × 82.43 µm and 6,114.66 µm². Isolated passive coupons and reserve checks passed. Integrated DRC, LVS, extraction and electrical requalification are pending. | [Results](work/layout/floorplan-exploration/cooptimized-npqji87a/results.json), [preview](work/layout/floorplan-exploration/cooptimized-npqji87a/floorplan.svg), [approval record](work/layout/floorplan-exploration/cooptimized-npqji87a/proposal.json) |

Preserve resolved run IDs, source and artifact hashes, PDK revision, tool versions, deck paths and options, commands, disabled checks and applicable acceptance tolerances. The archived full run used the SKY130A installation recorded in [AGENTS.md](AGENTS.md). Evidence under ignored `work/` must be retained alongside the repository or restored before final report verification. The figures below identify source illustrations for the LaTeX revision.

## PD-01 · Electrical and physical design co-optimization

Equation provenance and validity limits are recorded under EQ-01 in the [equation register](EQUATION_REGISTER.md).

**Problem and mechanism.** The compensation components are large physical obstacles, while their electrical functions allow different shapes. Aspect and folding can change keep-outs and sensitive routing as well as intrinsic parasitics. Freeze the circuit topology, active models, active W/L, fingers and multiplicities, and approved dummy inventory. Declare each passive variable and electrical tolerance independently.

**Analysis and alternatives.** The conceptual optimization minimizes a weighted physical cost \(F(A,\mathrm{aspect},\mathrm{unused},\mathrm{access},\mathrm{span})\) subject to \(|C_{\mathrm{model}}-C_{\mathrm{ref}}|\le\epsilon_C\) and \(|R_{\mathrm{body}}/R_{\mathrm{ref}}-1|\le\epsilon_R\). The study used 0.5 fF at typical and 0.1% body resistance as screening tolerances. Compare frozen shapes, orientation-only changes, iso-capacitance shapes and tuned folds.

**Selection, comparison and evidence.** The best-scoring proposal changes capacitor aspect and folds the resistor. Area falls from 6,562.32 to 6,114.66 µm² (6.8%). Best straight-resistor packing in this search is about 6,676 µm², so the fold drives most of the gain. Individual primitive checks and reservation checks passed. Designer selection is pending. Requalification must cover the complete routed layout rather than inferring performance from nominal passive equivalence. [Constraints](layout/constraints/ota_passive_cooptimization.json) · [Ranked results](work/layout/floorplan-exploration/cooptimized-npqji87a/results.json)

## PD-02 · Capacitor aspect-ratio optimization

Equation provenance and validity limits are recorded under EQ-02 in the [equation register](EQUATION_REGISTER.md).

**Problem and mechanism.** Retain Miller capacitance while improving packing and terminal access. Both parallel-plate area and edge fields contribute. Changing the outline also moves terminal apertures and changes the routing projection.

**Analysis and alternatives.** At fixed model corner and mismatch disabled, define \(x=W+\Delta_{M3}\), \(y=L+\Delta_{M3}\), where \(\Delta_{M3}\) includes the installed width bias and tolerance terms. Then \(C=A_cxy+2P_c(x+y)\), giving \(y=(C-2P_cx)/(A_cx+2P_c)\). Typical coefficients are 2.00 fF/µm² and 0.19 fF/µm, with \(\Delta_{M3}=-0.025\) µm. The installed Magic generator allows 2–30 µm per axis. The width sweep rejected 12 µm when the solved length exceeded 30 µm. Eight isolated geometries were generated and screened, with both R0 and R90 candidate placement orientations.

**Selection, comparison and evidence.** The area-ranked proposal uses 21.00 × 17.19 µm R0, with a measured 23.16 × 17.59 µm outline versus 21.16 × 19.40 µm for the square PCell. The longer, shallower plate helps the combined passive placement. The 15.50 × 23.28 µm alternative yields a shorter modeled compensation connection at higher area. Isolated DRC and raw extracted W/L are recorded for each sampled geometry. The keep-out and regional access checks are placement-level evidence. [Passive coupon measurements](work/layout/floorplan-exploration/passive-0a186lgj/passive_measurements.json) · [Short-connection illustration](work/layout/floorplan-exploration/cooptimized-npqji87a/short-net1.svg)

## PD-03 · Nominal schematic values and actual PDK model values

Equation provenance and validity limits are recorded under EQ-03 and EQ-04 in the [equation register](EQUATION_REGISTER.md).

**Problem and mechanism.** The symbol displays sizing equations and the simulator uses a corner-dependent device model. Model dimension corrections, contacts and voltage and temperature terms change the electrical value.

**Analysis and alternatives.** The MIM symbol displays \(C_{\mathrm{sym}}=MF[2WL+0.38(W+L)]\) fF for µm dimensions. The installed model uses effective dimensions, corner terms and mismatch when enabled. The resistor sizing target uses \(R_{\square}L/W\) and the model adds an effective end contribution. Symbol-only or constant-area matching would compare different electrical quantities.

**Selection, comparison and evidence.** Archive both values. The 19 × 19 µm baseline gives 736.440 fF by symbol and 734.522 fF by installed typical model. The proposed geometry gives 736.492 fF and 734.565 fF, respectively. Relative to the baseline model, the proposed C differs by +0.043 fF at typical, +0.081 fF at the tested high/high passive corner and about +0.001 fF at the tested low/low corner. These are model-equation calculations. OTA simulation with the proposed layout remains pending. [Characterized passive design](report/sections/05_transistor_design.tex) · [Corner comparison](work/layout/floorplan-exploration/cooptimized-npqji87a/proposal.json)

## PD-04 · Resistor geometry, squares, folding and end resistance

Equation provenance and validity limits are recorded under EQ-04 and EQ-05 in the [equation register](EQUATION_REGISTER.md).

**Problem and mechanism.** The long straight high-poly resistor consumes space and restricts terminal placement. Bends change the relationship between drawn segments and extracted effective length. Contacts and end regions contribute resistance and parasitics.

**Analysis and alternatives.** For the fixed 0.35 µm width, \(N_{\square}=L_{\mathrm{eff}}/W\) and \(R_{\mathrm{body}}=R_{\square}N_{\square}\) with nominal \(R_{\square}=2\) kΩ/□. The installed nominal small-signal model adds \(R_{\mathrm{end}}=-46.62/W^2+331.73/W+20.576\) Ω at the model reference conditions with statistical variation disabled. Compare four straight orientations and two- or three-leg snakes. Untuned folds extracted at 32.83 and 32.96 µm. The tested retuned three-leg fold still extracted 31.81 µm, outside the resistor screening tolerance.

**Selection, comparison and evidence.** The proposed two-leg resistor has 15.08 µm generator legs, model effective length 31.49 µm and approximately 89.97 squares, versus 31.50 µm and 90 squares straight. Body resistance is 179.943 versus 180.000 kΩ. The nominal end term is about 0.588 kΩ in both. The measured proposed rotated outline is 18.16 × 2.12 µm; the straight rotated comparison uses 36.06 × 1.30 µm including the mask reserve. The selected folded coupon passed Magic and KLayout DRC and extracted as one resistor at 31.49 µm. Final checks must retain physical terminal assignment, grounded bulk, effective length, poly geometry and bend parasitics. [Fold coupon extraction](work/layout/floorplan-exploration/passive-0a186lgj/passive_11/parasitics.spice)

## PD-05 · Passive parasitics and OTA performance

Equation provenance and validity limits are recorded under EQ-06 and EQ-07 in the [equation register](EQUATION_REGISTER.md).

**Problem and mechanism.** Compensation depends on the network seen by `out_s1` and Vout. Substrate shunt, terminal coupling and interconnect resistance change the pole/zero balance and can affect stability, output loading, PSRR and settling.

**Analysis and alternatives.** In a simplified two-stage model with an effective series compensation resistor, the left-half-plane zero magnitude is approximately \(1/[2\pi C_M(R_M-1/g_{m2})]\) when \(R_M>1/g_{m2}\), with the usual neglect of other feedforward and loading terms. Added series access resistance also affects that expression. The installed MIM model uses plate resistance \(R_{\square}y/x\) and a via-resistance term divided by a model-estimated contact count. Compare straight and folded resistor extraction and separate intended MIM C from added substrate and coupling terms to avoid counting the same model effect twice.

**Selection, comparison and evidence.** The new capacitor's modeled plate-plus-contact R falls from 0.0500 to 0.0414 Ω and its isolated bottom-plate substrate estimate falls from 9.15 to 9.06 fF. The fold adds approximately 0.30 fF of extracted terminal mutual coupling. The area winner improves `out_s1` HPWL from 98.76 to 48.67 µm but lengthens the `net1` proxy from 5.72 to 11.33 µm. The 1.55 µm alternative trades footprint for compensation access. These are estimates. Use matched schematic, device-only, C-only and RC benches to measure DC, UGF, margins, PSRR, noise and transient response. [Coupon and placement metrics](work/layout/floorplan-exploration/cooptimized-npqji87a/results.json)

## PD-06 · Matching matrices and common centroid

Equation provenance and validity limits are recorded under EQ-08 in the [equation register](EQUATION_REGISTER.md).

**Problem and mechanism.** A first-order spatial gradient causes systematic offset if unit-bank centroids differ. Edge effects, curvilinear gradients, orientation, contact access and unequal route loading can survive centroid matching.

**Analysis and alternatives.** For a local parameter \(p(\mathbf r)=p_0+\mathbf g\cdot\mathbf r\), the bank-average difference is \(\mathbf g\cdot(\bar{\mathbf r}_A-\bar{\mathbf r}_B)\) with equally weighted units. Prefer equal orientation and rotationally symmetric bank occupancy, and compare edge population and parasitics separately. Evaluate 2×12, 3×8, 4×6, native transposes and quarter turns. The 3×8 palindrome middle row keeps centroid balance but changes side-edge populations. Native 6×4 was too tall for the earlier shallow caps. Quarter turns required additional matched pin escapes.

**Selection, comparison and evidence.** Keep the 4×6 R0 alternating rows `ABABAB` and `BABABA`, with 12 units per bank. The qualified 4×6 coupon was about 949.47 µm² versus 975.86 µm² for the transposed coupon and had lower `out_s1` coupling. The published routed layout had coincident bank centroids, equal planned input lengths of 195.39 µm and 33 routing vias each, yet input capacitance estimates differed at 47.93 and 51.17 fF. The revised 4×6 preserves geometric matching intent. Its paired resistance and coupling require separate verification. [PMOS coupon evidence](work/layout/pmos_diffpair/run-1oebo3e8/measurements.md) · [Top-level measured baseline](work/layout/ota_2stage_transistor/run-mnxpl1j6/measurements.json)

## PD-07 · Position-dependent peripheral MOS dummy sizing

Equation provenance and validity limits are recorded under EQ-09 in the [equation register](EQUATION_REGISTER.md).

**Problem and mechanism.** Row ends and corners see different poly, diffusion, implant, STI and contact environments. Poly-only structures continue the poly pattern. Connected MOS replicas can also reproduce diffusion neighborhood, with footprint and junction-loading costs.

**Analysis and alternatives.** Keep the active dimension along the facing edge and reduce the perpendicular dimension to an appropriate contacted PDK minimum. Map X/Y to W/L after rotation. Evaluate corners separately. As a geometric approximation, preserving contacted clearance across a row when device half-width changes from \(h_a\) to \(h_d\) reduces center distance by \(h_a-h_d\). Holding center pitch in the gate direction can still change diffusion-edge spacing. Compare row-end poly, full-perimeter poly, minimum MOS, full replicas and position-dependent MOS.

**Selection, comparison and evidence.** Designer approved full-perimeter MOS with all four terminals on the local body net. The selected 52 count is PDIFF 24, NLOAD 12 and PTAIL 16. PDIFF uses W/L of 7.40/0.15 on sides, 0.42/1.00 at row edges and 0.42/0.15 at corners. Long NLOAD side dummies retain L = 12 µm at the original gate pitch. PTAIL applies the same method under R90. Candidate 1's guarded PDIFF envelope fell from 31.08 × 60.07 µm with full replicas to 30.23 × 46.11 µm with reduced geometry in the connected-dummy comparison. Twelve contacted variants were measured. The final unreduced device audit must cover each dummy's size, position, orientation and ties. [Dummy geometry and orientation illustration](work/layout/floorplan-exploration/connected-mos-c6i6_tra/candidate-1/floorplan.svg) · [Manifests and comparison](work/layout/floorplan-exploration/connected-mos-c6i6_tra/results.json)

## PD-08 · Shared N-wells, well proximity, bulk resistance and guard rings

Equation provenance and validity limits are recorded under EQ-04 in the [equation register](EQUATION_REGISTER.md).

**Problem and mechanism.** PDIFF bodies follow VCM and PTAIL bodies follow VDD. A merged well would short independent bias domains. Well edges, STI, substrate injection and contact resistance affect systematic matching, body bias and latch-up.

**Analysis and alternatives.** Compare isolated unit wells, continuous same-bias wells and extra internal taps. A first-order strip estimate is \(R_{\mathrm{well}}\approx R_{\square,\mathrm{well}}L/W\), with a bulk disturbance of order \(I_{\mathrm{bulk}}R_{\mathrm{well}}\). This omits current spreading, contact network, substrate coupling and integration boundary effects. The installed KLayout `nwell.2a` spacing is 1.27 µm under its applicable scope. The 15 µm center-to-ring threshold is a designer screening input.

**Selection, comparison and evidence.** Use continuous contacted N+ rings inside separate VCM and VDD wells encompassing all same-domain MOS, grounded outer P+ guards and a shared grounded NLOAD guard. The historical GDS audit found two wells with the expected bias. The 4×6 connected-dummy option estimated 11.37 µm to its well ring and 12.47 µm to its substrate ring, versus a 15.87 µm substrate reach in the 3×8 option. Reserve no internal taps initially and review actual PDK checks, well resistance, latch-up and symmetric access before finalizing. [Shared well and guard illustration](work/layout/floorplan-exploration/connected-mos-c6i6_tra/candidate-1/floorplan.svg)

## PD-09 · Metal-layer allocation and routing restrictions

Equation provenance and validity limits are recorded under EQ-10 in the [equation register](EQUATION_REGISTER.md).

**Problem and mechanism.** Broad internal upper-metal signal routing simplifies congestion while consuming power-distribution resources and changing coupling to arrays and high-impedance nodes. NLOAD_2 output routing could also disturb the precision mirror environment.

**Analysis and alternatives.** Estimate track pitch from \(p\ge\max(w_{\mathrm{wire}},w_{\mathrm{landing}})+s\), then reserve via room and spare capacity. Compare historical M3/M4 global channels against M1/M2 signal routes with M3 horizontal and M4 vertical true supply conductors. LI serves device access. VCM and current-reference nets are internal bias nets. Exceptions need named nets, geometry, scope and evidence.

**Selection, comparison and evidence.** Adopt the lower-metal policy and reserve 0.65 µm signal pitch plus one spare signal track per occupied cut. Keep NLOAD_0/NLOAD_1 in a protected mirror zone with a 9.00 µm active-row separation from NLOAD_2, equivalent side replicas and Vout exclusion. The prior 115.58 × 50.42 µm estimate did not fit the revised channel and supply model. The new lower-metal baseline was 119.38 × 54.97 µm. The reserve checker accepted the candidate and rejected wrong-layer, wrong-direction and mirror-intrusion examples. Audit observed exported conductors and via connectivity after routing. [Routing policy](layout/constraints/analog_physical_policy.json) · [Lower-metal annotated floorplan](work/layout/floorplan-exploration/lower-metal-cztzsygy/floorplan.svg)

## PD-10 · Capacitor routing keep-out

Equation provenance and validity limits are recorded under EQ-10 in the [equation register](EQUATION_REGISTER.md).

**Problem and mechanism.** Signals or rails over or under a MIM or MOM can add shunt and coupling paths, including supply noise injection. The SKY130A MIM terminal access occupies M3, VIA3, dedicated capacitor and contact geometry, and M4.

**Analysis and alternatives.** Generate a projection \(K=\mathrm{bbox}(\cup_i G_i)\oplus s\) from observed occupied layers \(G_i\), with clearance \(s\). This bounding box is a conservative planning approximation. Compare unrestricted crossings, a projected keep-out and intentional reviewed shielding. Approximate plate-overlap coupling scales with \(\epsilon A/d\) for a uniform parallel field and requires extraction for actual fringe geometry.

**Selection, comparison and evidence.** The previous 19 × 19 µm MIM reserve was 23.84 × 22.08 µm, including 1.34 µm planning clearance. Recompute the projection for each aspect and orientation and protect LI and M1–M5 at OTA scope. Use bounded top and bottom terminal escapes and perimeter supply routing. The checker rejected unrelated power above and signal underneath. Shielding was deferred pending coupling evidence and approval. The final check must classify actual net geometry independently and validate each terminal exception. [Capacitor geometry audit](work/layout/floorplan-exploration/cooptimized-npqji87a/policy_geometry.json)

## PD-11 · Fixed-height IP methodology and top-level abutment

Equation provenance and validity limits are recorded under EQ-10 in the [equation register](EQUATION_REGISTER.md).

**Problem and mechanism.** A standard boundary and common rail positions can simplify abutment in an ADC, DAC or bias assembly. Fixed height can also drive excessive width, increase sensitive wire spans and change guard clearances.

**Analysis and alternatives.** Compare free \((W,H)\), one- or two-axis maximum limits, and fixed integration dimensions. In fixed mode, optimize occupancy and parasitic proxies within the declared \(W\times H\), with aligned rail centers, widths, pin offsets, and compatible guard termination. Verify continuity and electrical isolation across abutted boundaries.

**Selection, comparison and evidence.** The OTA uses free dimensions. The early 50 µm height target was exploratory. With connected dummies, the 129.01 × 49.25 µm case was larger than the 115.58 × 50.42 µm alternative. Later free packing chose a taller outline. Maximum-width and fixed 125 × 60 µm smoke cases passed planner checks including fixed rail and pin positions. A chip-level abutment or shared-boundary guard has no verification result. [Free and fixed mode methodology](layout/README.md#lower-metal-and-supply-aware-floorplanning) · [Fixed-mode smoke case](work/layout/floorplan-exploration/lower-metal-d0dddpy8/results.json)

## PD-12 · Supply conductors, IR drop, electromigration and vias

Equation provenance and validity limits are recorded under EQ-04 and EQ-11 in the [equation register](EQUATION_REGISTER.md).

**Problem and mechanism.** Supply drop affects bias and output headroom. Current crowding, heating, electromigration and single-cut failures depend on current duty, temperature, material, geometry and lifetime.

**Analysis and alternatives.** With uniform metal, use \(R=R_\square(T)L/W\), \(\Delta V=IR\), and \(J=I/(Wt)\) for thickness \(t\). Size to the maximum of geometry, IR, applicable EM and integration minima. For ideal equal sharing in \(n\) cuts, \(R_{\mathrm{array}}\approx R_{\mathrm{cut}}/n\). Choose enough cuts for drop, applicable per-cut current and redundancy, then check enclosure and crowding. Use signed or average, RMS and peak currents where the specific limit requires them. Compare universal widths with path-specific budgets.

**Selection, comparison and evidence.** The previous planning rails were 0.80 µm. The co-optimization screened 4 µA nominal and 6 µA peak at 85 °C. With installed resistance and split drop budgets, calculated IR widths are 0.066 µm M3 and 0.074 µm M4. The installed 0.30 µm geometry minima dominate this proposal, estimating 83 and 92 µV peak drop, respectively. One cut meets modeled IR and two are reserved for redundancy. The applicable EM and per-cut limits, RMS currents and mission lifetime remain open. No reliability sign-off follows from the screen. [Sizing and landing records](work/layout/floorplan-exploration/cooptimized-npqji87a/results.json)

## PD-13 · Design-space exploration and floorplan ranking

Equation provenance and validity limits are recorded under EQ-01 and EQ-12 in the [equation register](EQUATION_REGISTER.md).

**Problem and mechanism.** A compact abstract packing can place electrically coupled stages far apart. Area, shape regularity, empty regions, matching symmetry, pin access and parasitics compete.

**Analysis and alternatives.** Start with \(\mathrm{HPWL}=(\max x-\min x)+(\max y-\min y)\). Use distinct terminal access points for critical nets and add weighted branch distances and detour indicators. The terminal-aware score combines area, \(180(\mathrm{aspect}-1)\), \(0.4A_{\mathrm{unused}}\) and configured penalties and wire proxies. HPWL and branch costs overlap and are ranking quantities. They do not predict extracted RC. Compare 25–50 µm study envelopes, alternative matrix shapes, rotations, passive arrangements and capped or free envelopes.

**Selection, comparison and evidence.** The historical verified run was the smallest of three passing templates at 4,788 versus 5,046 and 6,400 µm². Later studies added dummies, explicit guards and lower-metal limits, so their larger footprints reflect different constraints. The 2×12 was attractive under tight height and lost compactness when fully padded. The 3×8 option carried tap and edge-environment review. The free 4×6 co-optimization keeps a smaller bounding box than the lower-metal baseline at the cost of height and a longer area-winner `net1` link. Preserve the alternatives and report each as a finite search over the stated options. [Terminal-aware ranking inputs](layout/constraints/ota_adjacency_exploration.json) · [Height study](work/layout/floorplan-exploration/run-44qyue45/comparison.csv)

## PD-14 · Human engineering review and AI-assisted implementation

Equation provenance and validity limits are recorded under EQ-01 in the [equation register](EQUATION_REGISTER.md).

**Problem and mechanism.** Automation can expand a search and reproduce checks. Its ranking can hide an electrical dependency, assume an unintended system envelope, or conflate a modeled reserve with actual routing.

**Analysis and alternatives.** Treat a numeric score as a prioritization aid within an explicit feasible set, \(\arg\min_{x\in\mathcal F}F(x)\), with hard constraints reviewed independently. Compare autonomous selection against human review of dimensioned layouts, exception windows and Pareto trade-offs. Record who approved each circuit or physical constraint and the tools and evidence used to make it reproducible.

**Selection, comparison and evidence.** The designer removed a historical width screen and later the exploratory 50 µm height target, selected 4×6 R0 as the preferred starting point, approved connected MOS dummies and set the lower-metal policy. AI-assisted work implemented searches, measured coupons, generated previews and recorded checks. Pure packing was superseded by terminal-aware and passive-aware searches. There is no physical or electrical proof from the review process itself. The passive choice and detailed implementation await human approval. [Status and decision history](PROJECT_STATUS.md)

## PD-15 · Extraction coverage, tool limitations and independent verification

Equation provenance and validity limits are recorded under EQ-04 and EQ-13 in the [equation register](EQUATION_REGISTER.md).

**Problem and mechanism.** A unique reduced LVS match can merge parallel devices, and a distributed RC deck can preserve connectivity while leaving a physical segment ideal. Passive-only `net1` is the current example.

**Analysis and alternatives.** For first-order diagnosis estimate \(R_{\mathrm{wire}}=R_\square L/W\), plus access and via resistance. In a simple isolated RC path \(\tau=R_{\mathrm{eq}}C\); a coupled network requires the other terminals' AC behavior. Compare a qualified alternate extractor, a documented geometry-based resistance bound and diagnostic sensitivity sweeps. Probe-port trials did not extend Magic resistance coverage on `net1`.

**Selection, comparison and evidence.** Keep frozen schematic, device-only, C-only and distributed-RC views. The historical deck contains 307 series resistors and 27 coupling capacitors, with distributed resistance on nine nets. Its extraction settings record 10 mΩ threshold, 1 mΩ minimum and zero minimum delay. The `net1` path has connectivity and capacitance but lacks distributed resistance. Netgen merged 28 parallel units per side on the historical comparison, so the independent raw audit was needed to verify 38 devices. For the new layout require explicit dummy and passive properties, continuity and well checks, foundry decks plus designer checks, net-by-net RC coverage and threshold convergence. Validate the `net1` bound with controlled perturbation and annotate any unmet scope in the final report. [RC summary](work/layout/ota_2stage_transistor/run-mnxpl1j6/rc_summary.json) · [Raw device audit](work/layout/ota_2stage_transistor/run-mnxpl1j6/verification.txt)

## PD-16 · Logical device and physical realization

**Problem and mechanism.** A logical resistor specifies model, terminals, value and ratio. A native fold can preserve its one-device identity. An explicit network adds internal nodes, contacted ends, substrate loading and noise or coupling paths. Equivalent DC resistance alone is insufficient.

**Alternatives and current decision.** Compare straight, native serpentine, automatic unit arrays and explicit series/parallel segment networks. Prefer a qualified native PCell. For physical expansion record a versioned logical-to-extracted mapping and derive an approved expanded reference while retaining the original schematic. Verify every segment, bend-dependent effective property and terminal individually. See EQ-04 and EQ-11.

**Comparison, evidence and limits.** The current RMILLER fold proposal is one extracted 31.49 µm effective device compared with a 31.50 µm straight baseline, as quantified in PD-04. Isolated coupon DRC and raw extraction passed. Automatic associated arrays and full-IP equivalence verification remain pending. [Realization contract](layout/MATCHING_AND_REALIZATION.md#logical-resistor-and-physical-realization-contract)

## PD-17 · Designer matching annotations and topology proposals

**Problem and mechanism.** A drawing alone can lose intent when a symbol moves. Dimensions alone can group devices unrelated to precision matching. Keep disjoint graphical regions synchronized against an explicit designer sidecar and the exported electrical inventory.

**Alternatives and current decision.** Use stable rectangle/comment IDs plus ordered persistent members, priority, ratios and requirements. Keep netlist-derived recognition as a second view. The narrow deterministic baseline corroborated PDIFF 1:1, NLOAD mirror 1:1 and PTAIL 1:1:6, with NLOAD_2 separated as functional. Later graph and LLM recognition may propose, explain and compare changes with explicit approval.

**Comparison, evidence and limits.** Initial relocation of the annotated copy without its companion symbol changed Xschem pin order and failed the export comparison. Copying that symbol retained the original six-port order and identical electrical export after excluding the path banner. A headless Xschem save preserved the round-trip copy byte for byte. Eight negative reconciliation checks and an inferred-ratio conflict test passed. The frozen schematic has no adopted annotations. Phase I handles this top-level subset; more complex hierarchy and automatic annotation adoption remain roadmap work. [OTA matching manifest](work/layout/matching/ota-vjq5tlvw/matching_manifest.json)

## PD-18 · Electrical and physical segmentation proposal policy

**Problem and mechanism.** Existing unit counts can frustrate matrix packing and create excess dummies or long interconnect. Changing segmentation can alter contact/end loading, gradients, mismatch, noise and device behavior even at unchanged ideal terminal value.

**Alternatives and analysis.** Jointly optimize related resistor branches over legal common unit W/L, series/parallel counts, absolute values and ratios, area, moments, taps, periphery and access. Under ideal body resistance, the illustrative 135 × 10 and 144 × 9.375 series units at W = 1 µm both give 1350 squares; 144 allows 12×12 placement. This is arithmetic under EQ-04 and EQ-11 and has no PDK validation. For MOS, explore repartitioning only with full model-backed electrical comparisons.

**Decision and evidence.** No active sizing, multiplicity or fingers changed for the OTA. No production segmentation optimization or associated array has been verified. Future feedback must quantify original versus proposed dimensions, electrical variation, matching and physical benefit, overhead and requalification, with designer approval before implementation. This roadmap is independent of the current OTA release. [Development roadmap](layout/MATCHING_AND_REALIZATION.md#segmentation-co-optimization-roadmap)

## PD-19 · Paired schematic-only comparison of the passive revision

**Problem and mechanism.** Isolate the installed compact-model effect of the 21.00 × 17.19 µm capacitor and 31.49 µm effective resistor length before combining them with layout parasitics. Effective geometry influences modeled capacitance, series resistance and model substrate terms. The extracted fold geometry and interconnect coupling remain for later analysis.

**Analysis and alternatives.** Compare the frozen 19 × 19 µm MIM and 31.50 µm resistor to the designer-approved evaluation copy. Use identical AC and DC bench circuits, models and conditions for both. The AC bench maintains DC feedback with the existing large L/C arrangement and measures low-frequency gain at 1 Hz with a 200-point-per-decade sweep from 1 Hz to 100 MHz. Use the same first falling crossings and log-frequency interpolation as the archived PVT study. Instrument the Miller resistor-voltage fraction at 1 MHz. [Equation provenance and assumptions EQ-14 and EQ-15](EQUATION_REGISTER.md).

**Verification and comparison.** Fresh export verified ordered pins, active W/L, fingers and multiplicities, device models and connectivity. The only approved electrical deltas were CMILLER W/L and RMILLER L. The older DC export had an obsolete DUT. The fresh DC bench matches its external circuit and control block and embeds the frozen DUT. Eight paired conditions were run in ngspice 47 with both 2 pF and 4 pF at TT 27 °C/1.80 V, SS 125 °C/1.62 V, FNSP 125 °C/1.62 V and SNFP −40 °C/1.98 V. The 4 pF baseline reproduces archived UGF within 0.005 Hz and archived PM within 0.000001°. Maximum simulated op-node drift was 0.195 µV. The largest gain change was −0.000117 dB, UGF change −0.787 kHz (−0.0457%), PM change −0.00623° and GM change +0.00350 dB. The resistor-voltage fraction changed by at most 0.0000996 absolute at 1 MHz. [Full comparative tables](work/ota-passive-evaluation/run-rf2hom6x/comparison.md) · [Archived baseline cross-check](work/ota-passive-evaluation/run-rf2hom6x/comparison_audit.json)

**Open trade-offs and approval.** The sampled SNFP 2 pF condition yields 8.766 dB baseline and 8.770 dB revised GM, below the 10 dB criterion used in the published 4 pF PVT study. This corner flags an existing light-load limitation. It is not introduced by the geometry revision. No Monte Carlo, full PVT or post-layout run was performed. Fold and MIM access parasitics, the final net1 distributed resistance and the intended low-load stability criterion still need review. Detailed routing waits for schematic and floorplan review. [Separate candidate](work/ota-passive-evaluation/run-rf2hom6x/revised/ota_2stage_transistor.sch) · [Standalone netlist delta](work/ota-passive-evaluation/run-rf2hom6x/standalone-netlist.diff)

## PD-20 · Full schematic AC PVT verification of References A and B

**Problem and method.** The extra nominal study exposed low-load GM.
Run both references at all 45 operating conditions and both loads with
isolated copies of the established AC bench and the same installed
model library. Enumerate falling and rising unity and odd-180° phase
crossings on continuous phase with log-frequency interpolation. Use the
minimum measured GM across phase crossings. A synthetic three-crossing
test verifies that all crossings enter the reduction. Each measured
trace had one phase and one unity crossing. An absent crossing would
describe coverage rather than establish infinite measured margin.
See EQ-14 and the [crossing audit](work/ota-passive-evaluation/ac-pvt-dbd6hmvt/stability_summary.json).

**Results and limitations.** Both references have 12 below-10 dB GM
cases at 2 pF, all at −40 °C across SS, SNFP, TT and FF at all three
supplies. Lowest GM is 8.766/8.770 dB at SNFP/1.98 V/2 pF.
Lowest PM is 64.693°/64.688° at SS/125 °C/1.62 V/4 pF.
Minimum UGF is 827.777/827.682 kHz at FNSP/125 °C/1.62 V/4 pF.
Sampled gain and PM criteria pass at both loads and GM passes at 4 pF.
Maximum A–B deltas are 0.787 kHz UGF, 0.00814° PM and 0.00349 dB GM.
The isolated-bench cross-check differed by less than 28 Hz UGF and
0.001° PM. The review concerns a pre-existing schematic limitation.
[Violations](work/ota-passive-evaluation/ac-pvt-dbd6hmvt/violations.csv)

## PD-21 · Reference B implementation trials and extraction blockers

**Problem and alternatives.** Preserve the approved floorplan and
matched geometry while routing M1/M2 around the capacitor protection
and mirror zone. Compare independent pin access with shared M2 VCM
source trunks and short local dummy ties. Keep all failed checks.

**Measured results.** The two-open fine-grid result had 148 Magic errors
and 62 KLayout markers. Area-pad repair reduced these to 70 and 36
without closing Vin_P or GND. KLayout's remaining set has 31 M1-spacing,
four M2-spacing and one M1-notch marker. Netgen reports 12 versus ten
nets and a mismatch. The raw model/dimension multiset matches all 90
devices and ordered pins. Gate routing is asymmetric in grid length and
via count. Observed M1/M2/VIA1 checks flag four capacitor keep-out
intersections. The attempt remains diagnostic.
[Observed trace](work/layout/ota_approved_implementation/route-rrj85_x1/observed_geometry_diagnostic.json)

**Power and extraction.** Screening at −40 °C and 125 °C extends the
previous 85 °C assumption. At 125 °C and 6 µA, the estimated M3/M4 drops
are 92/102 µV using 0.30 µm planning widths and installed temperature
coefficients. EM, via lifetime and actual branch waveforms have no
sign-off result. The debug extraction yields 442 resistors and 357
capacitors. Neither the regular extraction nor explicit net1 inclusion,
zero thresholds and disabled simplification produced net1 resistance
segments. The named net still has capacitance. A nominal first-order
screen using about 12.21 µm of M2 at 0.28 µm width and 0.125 Ω/square
gives 5.45 Ω before cut and short M3 access terms. Including one nominal
VIA1 and VIA2 term gives a path estimate of order 14 Ω. See EQ-04 and
EQ-13. Verify relevant endpoint resistance independently or validate a
resistance bound once topology and geometry are clean.
[Sensitive-node diagnostic values](work/layout/ota_approved_implementation/route-rrj85_x1/diagnostic_sensitive_summary.json)

**Release status.** Final device/C/RC handoff requires verified geometry,
topology, matching and extraction coverage. These views are diagnostics
and have not been used for post-layout characterization.

### PD-21 follow-up — alternate access and capacitor clearance

The original Vin_P gate access and local GND landing sat under unrelated
M2 tracks. Using the opposite contact of the same gate and an existing
GND strap avoided crossing those tracks while preserving device geometry.
Netgen then matched uniquely against the dummy-aware reference. Two Vout
VIA1 landings still crossed the capacitor keep-out projection. Moving
their centers outward by 0.11 µm removed those intersections in the
scoped GDS trace. Filling a measured 0.091425 µm² enclosed M1 hole
cleared met1.7 in both decks. The spacing counts remain open.

The [checkpoint](work/layout/ota_approved_implementation/route-t69vzm1s/overview.png)
measures 6043.98 µm², 70.68 µm² (1.16%) below the approved planning
envelope. It has 78 Magic errors and 40 KLayout spacing markers. The
[audit](work/layout/ota_approved_implementation/route-t69vzm1s/raw_device_audit.json)
confirms all 90 terminal/property mappings, 88 exact channel boxes
and the two well domains. Coincident PDIFF centroids and correct
connectivity coexist with unequal input access geometry. The route
construction records estimate approximately 104.5 µm and 7 cuts for
Vin_N versus 178.9 µm and 22 cuts for Vin_P. These are construction
estimates. Measure unique routed geometry after rerouting. Prefer
paired corridors with the same transition topology over compensating
for a detour with added conductor length.

The [PEX diagnostics](work/layout/ota_approved_implementation/route-t69vzm1s/PEX_SUMMARY.md)
also show no distributed Vout resistance. Use an independently extracted
or geometry-based terminal resistance network for missing segments,
with explicit endpoint and layer/via mapping. Review net1 series
resistance in the Miller path and Vout access resistance with a
controlled perturbation after the verified physical handoff.

## PD-22 — Joint input routing and manufacturability

**Problem and mechanism.** Sequential shortest trees used different
gate escapes, layer spans and transitions. The router interposed
unrelated trees and favored different anchors. Neither identical
active centroid nor overall tree length compensates for unequal
pin-to-gate series resistance or input loading. Audit exact cut
counts, incident and mutual capacitance and every gate endpoint.

**Alternatives and selection.** Repeated two-spine columns eliminate
per-bank search-order bias and use short M1 gate escapes. The first
template blocked the VCM body return. Routing bulk and supply trees
first restored access. An unshifted gate branch approached adjacent
drains; a 0.20 µm shift and moved feeds encountered repeated fixed
shapes. A 0.04 µm repeated branch shift with feeds at y = 46.145 and
73.625 µm cleared that class while preserving layer assignments.
The gap closure uses exported geometry, fills small holes and narrow
same-net gaps, and avoids other-net clearance and capacitor regions.
It eliminated narrow inside edges without suppressing deck markers.
A zero-DRC precursor still crossed the designer capacitor keep-out
with VIA1 landing edges. Raster the full landing half-width around
the protected projection rather than just the narrower wire margin.

**Comparison and evidence.** The
[reference spacing attribution](work/layout/ota_approved_implementation/optimization/reference-spacing.json)
records marker location, layers and observed net pairs. Of 40 markers,
35 were within a single polygon. The
[review checkpoint](work/layout/ota_approved_implementation/route-16s5hakz/REVIEW.md)
reduces the input centerline difference from 50.04 to 5.50 µm, mean
pin-to-gate resistance difference from 24.23 to 0.36 Ω and incident C
difference from 11.68 to 0.74 fF. VIA1 counts move from 19/6 to 18/18.
The 73.77 × 81.93 µm footprint is unchanged. The design uses more
total conductor and raises mutual input coupling from 6.79 to 13.12 fF.
Both physical DRC decks report zero, LVS matches uniquely and exported
policy, ring and unmerged device audits pass. The revised pin
locations and coupling are review items. Electrical characterization
of this layout is pending.

## PD-23 — Missing distributed resistance and independent estimates

**Observed tool behavior.** With the clean Reference B geometry, the
intermediate `.res.ext` and SPICE decks both omit split net1/Vout
branches. Device-terminal labels and coupling are present. Forced
inclusion with zero thresholds, disabled simplification, and
independent port metadata probes do not restore segments. Magic logs
a Vout extraction attempt. It does not list net1 in that pass. This
supports distinct coverage symptoms without establishing the
extractor's complete internal cause.

**Method and limits.** Preserve Magic's original deck. Use sheet
resistance, separate cut resistances and nodal reduction on actual GDS
polygons to construct separately labeled metal-only diagnostic models.
The strip and two-layer cut fixtures verify numerical treatment and
the governing relationships in EQ-04 and EQ-13. The 10 nm estimate is
13.495 Ω on net1, and 33.458–63.912 Ω from Vout to its eight transistor
M1 landings. No fitted parameters, device-contact impedances or
capacitance redistribution are inserted. The two mesh spacings and
port-test records are linked in the review report. Neither geometry
optimization nor circuit characterization was driven by these diagnostic
networks. Confirm electrical effects after the designer reviews the
physical handoff and preserves the 2 pF gain-margin limitation.

## PD-24 — Active-layer compactness and paired corridor exploration

Use the GDS DIFF, well, tap and route maps to separate local device
packing from the rectangular envelope. The DIFF-only map shows
PTAIL is substantially sparser than PDIFF, including a 9.00 µm
column pitch. A disjoint union-based screen distinguishes device,
passive, protection, routing and accessible empty projections.
412.01 µm² is functional DIFF and 1142.98 µm² is screened open area.
The latter cannot be directly subtracted from the product of width
and height. Most of the largest areas are separated or support
adjacent devices and rails.

Retain the accepted route independently. Trial PTAIL/NLOAD
translations and wider paired spine spacing at the original
envelope. Wider spines reduced extracted mutual C, but the
0.70 µm trials lost two diode-net escapes and the 0.60 µm trial
lost one. The latter is a practical example of clean DRC with
failed LVS and degraded input capacitance balance. A more compact
shared-diffusion realization would require compatibility of adjacent
terminal nets and symmetric orientation, dummy, contacts and
routing requalification. No such geometry was qualified.
[Maps, area definitions and comparisons](work/layout/ota_approved_implementation/compactness-review-16s5hakz/PHYSICAL_REVIEW.md)

## PD-25 — Chip density and manufacturing fill

Connected dummies satisfy matching and are part of schematic-aware
verification. Mask-purpose fill changes process density, not layout
compactness. Follow the open_pdks installed tooling and qualified
foundry variant. The Magic checker uses 700 × 700 µm windows at
70 µm steps. The separate KLayout global complement deck and
ordinary Magic and KLayout DRC serve different scopes. Reserve
precision analog exclusions and symmetric fill at chip level.
Do post-fill verification and extraction before electrical release.
The standalone OTA cannot qualify its receiving chip's windows.
[Installed density and fill audit](layout/DENSITY_AND_COMPACTNESS.md)

## PD-26 — Observable execution and reproducibility

Use JSON task manifests, atomic status, 15 s heartbeats and separate
stage logs for substantial finite jobs. Use measured checkpoint
records for open-ended search. Record verified and rejected
candidate measurements independently of process exit codes.
The accepted baseline's GDS, MAG, verification and extraction
checksums were verified after the trial. Rich and tqdm availability
varies between host and container, so retain the standard-library
implementation. Scope progress to workflow jobs and child tools.

## PD-27 — Nominal post-layout comparison and causal probes

**Reference validation.** Preserve the published A and approved B,
then compare ideal dummy devices, C, D, unmodified E and diagnostic
F. Verify ordered pins, active multiplicities and all 90 extracted
devices. An intermediate B copy discarded Xschem continuation lines.
Reject those outcomes, preserve their logs and re-run with a parser
that compares every active transistor row to A and the qualified
dummy-aware unit inventory.

**Measurement and attribution.** Preserve the original AC, PSRR,
noise and 20–80% slew definitions with nominal paired loads. The
10 ns transient run step is a documented change after timeouts and
was checked against the 2 ns A slew. In the 2 pF results, C to D
reduces gain margin from 12.797 to 10.604 dB, while E is 10.621 dB.
Removal of out_s1 incident C restores 2.284 dB in an isolated
diagnostic. The supply-family resistor probe identifies GND-family
access as the main contributor to the E low-frequency gain shift.
The paired nominal dummies-only comparison shows negligible change.

**Differential loading and extraction.** The 6.79-to-13.12 fF
mutual change reduces the measured 100 kΩ per-side differential
input loading bandwidth by about 4.1% at 2 pF. The effect on
common-mode transfer is much smaller. The independently checked
missing-metal models and 0.5×/2×/added series access probes show
small nominal changes. Excluded access and spreading are stressed,
not established as process bounds. Preserve the unmodified Magic
decks and keep both missing-segment flags open. See EQ-06, EQ-13,
EQ-14 and the PD-27 application derivation.
[Nominal results and methodology](work/post-layout/review-16s5hakz/REVIEW.md)

## PD-28 — AC post-layout PVT, PSRR and optimization priorities

**Evidence and coverage.** Keep the verified Reference B layout and
E extraction frozen. Fully compare 45 PVT conditions at both loads.
Device-only C retains the original 12 failures. D and E add six
2 pF gain-margin failures. At SNFP/−40 °C/1.98 V, E falls to
7.053 dB from B's 8.770 dB. F moving terminal resistance onto the
estimated output and Miller paths does not explain that deficit.
Use sampled 1 Hz gain, all unity and odd-phase crossings, separate
DC-asymptote and operating points. Interconnect R/C remain fixed
in the PVT simulations. See EQ-14 and the PD-28 circuit derivations.

**Physical and electrical attribution.** The 94.26 fF out_s1 sum
includes 32.42 fF to net1, 25.90 fF to VCM, and about 19.26 fF to
input networks. The GDS anchors identify the device and route
areas, while extracted net lumping prevents wire-level attribution
of each edge. At the cold limit, deleting every incident out_s1 C
only reaches 9.03 dB GM. Tester mode and fixture matter. At TT
4 pF and 1 MHz, removing all bias incident C recovers 9.13 dB
PSRR, but removing the several-fF bias-to-VDD edge has negligible
effect because these nodes move together. Prefer reducing measured
sensitive coupling over indiscriminate rail widening or shielding.

**Transient and DC checks.** At 2 pF, the nominal saved current
probes show greater NMOS sinking on both edges after capacitance
addition, reducing available rise current and increasing fall
current. The cold falling edge recrosses the 20% marker.
Use a refined transient step for settling and recrossing
qualification. Ground-family resistance shifts the confirmed
DC plateau by about 0.398 dB and changes the operating point.
This does not compensate for degraded bandwidth, margin or PSRR.

**Review boundary.** Prioritize compensation studies for the
schematic and extracted cold limit, then robust out_s1 and bias
coupling reductions. Rerun applicable verification and electrical
qualification only for designer-approved revisions. All element
deletions studied here are diagnostic. Full post-layout Monte
Carlo, compensation retuning and geometry changes were deferred.
[Detailed analysis and ranked trade-offs](work/post-layout/ac-pvt-16s5hakz/analysis/REVIEW.md)

## Final LaTeX handoff

Use PD-01 through PD-31 as dedicated subsections or as named subsections within larger chapters. Cite the accepted and rejected candidates from the same run and measurement convention. Include the annotated comparison views for matching, dummy and well geometry, metal and keep-out layers, and passive packing. Include the final DRC and LVS records, unmerged property and location comparisons, PEX coverage table and matched simulation deltas when available. Cite context-dependent effects such as abutment, latch-up and EM with their actual check scope.

## PD-29 — Joint Miller compensation and bias-source PSRR

**Problem and requirements.** Reference B and the verified
`route-16s5hakz` extraction remain frozen. The layout-extracted
network dropped to 7.053 dB GM at SNFP, −40 °C, 1.98 V, 2 pF.
Retain the 10 dB GM, 60° PM and 80 dB DC-gain criteria. Keep
approximately 1 MHz nominal UGF as a target and track margins,
passive area, slew, settling, noise and PSRR as trade-offs.

**Mechanism and method.** Use Allen's two-stage model and
Razavi's treatment of pole splitting and the feedforward zero.
With a finite nulling resistance above the reciprocal driver
transconductance, the series Miller network gives a left-half-plane
zero whose separation from the output pole varies with gm and load.
For representative cold SNFP, the model's 35.46 Hz dominant pole
agrees reasonably with the 33.26 Hz simulated rolloff. The model
overestimates UGF at 2 pF and omits the observed fast phase crossing.
Read circuit acceptance from the simulated complex response.
[Equations and conditions of use](EQUATION_REGISTER.md#pd-29-joint-miller-study).

**Alternatives.** Measure two-dimensional changes to the installed
MIM and precision-poly models on a diagnostic copy of E. Keep
existing extracted parasitics and the extraction limitations visible.
Inspect native straight, two-leg and three-leg resistor realizations
and four MIM widths at model-equivalent capacitance. Reject coupon
geometry with markers or inconsistent extracted dimensions. Keep
forecasts from capacitor placement and routing-access reservations
separate from routed-IP verification. The physical-area proxy ranks
the wider electrical grid and measured coupons refine the shortlist.
[Study output and retained alternatives](work/post-layout/compensation-16s5hakz/analysis/REVIEW.md).

**Simulated ranking and competing objectives.** The 42-point coarse
grid yielded three screen passes, and the 40-point refined grid
yielded seven. All three shortlisted pairs passed 45 PVT
conditions at nine load values. Recommend 885 fF/115 kΩ for
review with 11.328 dB minimum GM, 61.469° minimum PM and
0.769 MHz TT UGF at 4 pF. Consider 825 fF/125 kΩ if passive
packing and the 0.820 MHz nominal UGF have greater priority.
It has 0.53 dB and 0.62° of headroom to the two margin limits.
Consider 950 fF/105 kΩ if additional deterministic headroom warrants
0.719 MHz nominal UGF. The 1 MHz objective remains unmet. DC
current stays at the baseline values within simulation precision.
The existing extracted netlist gives 7.053 dB minimum GM across
the archived endpoints. All three shortlist GM minima remain cold
and light-load, and their PM minima occur at the hot SS 4 pF
point. Selection awaits approval of the bandwidth and packing
trade-offs. Re-extract the full routed implementation and repeat
physical and electrical qualification for any approved geometry.

**Nominal performance and packing.** At TT and 4 pF the leading
pair reduces rise and fall slew by 19.1% and 23.8%, respectively,
and reduces 1 MHz PSRR by 2.68 dB. Small-signal follower settling
times improve by 4.8% and 5.7% in the same bench. Test the combined
compensation and bias-routing proposal with the actual bias-source
model. The east-side physical option uses a 24 × 18.15 µm MIM
and a 0.35 µm two-leg folded resistor with 20.03 µm effective
length. Its 34.71 × 22.43 µm reservation requires 1.94 µm more
local width. Selected isolated coupons pass both DRC decks.

**PSRR mechanism and implementation constraints.** At TT and 4 pF,
halving aggregate bias-to-GND, bias-to-Vout and bias-to-VCM coupling
improves 1 MHz PSRR by 3.31 dB with an ideal current source and
2.31–3.30 dB with the tested supply-tracking source impedances.
Fixed-voltage bias references show a much smaller benefit. Halving
direct VDD–Vout coupling gives about 0.48–0.61 dB with ideal or
tracking sources. Shorten bias exposure and check integrated source
impedance and tracking before selecting a shielding strategy.
Grounded shielding adds one of the couplings already implicated.
The geometry must preserve lower-metal routing, capacitor protection
and matching. [Finite-bias diagnostics](work/post-layout/compensation-16s5hakz/bias-psrr/bias_psrr.csv).

## PD-30 — Reference C local Miller implementation and requalification

**Approval and design authority.** The designer approved the
885 fF and 115 kΩ compensation candidate with 24.00/18.15 µm MIM
and 0.35/20.03 µm effective folded poly dimensions. The 1 MHz
nominal UGF goal remains an optimization objective. The fresh
annotated Reference C export differs from B only in the two
passive records. The native two-leg generator uses 9.35 µm legs.
[Reference C manifest](work/layout/ota_approved_implementation/compensation-C-local1/reference-C/passive_realization.json).

**Local placement and alternatives.** The reviewed east-resistor
geometry was wider than the existing Miller reservation. Retain
the south R90 resistor orientation, shift the MIM center 0.75 µm
east and move the shorter folded resistor center 1.31 µm east.
This keeps the original transistor placement, rails and well
domains while reserving the full new cap protection and both
terminal windows. Compare standard routing priorities with a
second trial that orders the bias tree earlier and penalizes
proximity on M1/M2 around out_s1, bias and output paths. Treat
the cost function as a spacing proxy and select using extracted
coupling and simulation. The repeated input geometry is preserved.

**Physical evidence.** Both local trials measure 73.77 × 81.93 µm,
with zero findings in Magic and KLayout, unique Netgen LVS, 90
verified devices and 88 exact GDS channel boxes. Independent checks
pass the two well domains, guard-ring ties and capacitor protection.
The verification uses the unreduced functional-plus-dummy reference.
No historical layout or extraction is replaced.

**Extraction and routing decision.** Favor the coupling-aware
option. The fresh extraction reduces out_s1–VCM from 25.905 to
21.710 fF, bias–Vout from 2.414 to 1.342 fF, and bias–VCM from
3.132 to 2.603 fF. Bias–GND rises from 2.954 to 3.287 fF.
out_s1–net1 rises from 32.420 to 38.840 fF. Both revised routes
place this term at the MIM top plate with nearly identical values.
The physical origin cannot be partitioned uniquely by Magic.
No grounded shield was added. The coupling-aware route recovers
0.92 dB from the Miller-only route at 1 MHz with ideal bias,
while fixed-impedance bias can change the ranking. The renewed
mesh estimates 15.24 Ω on net1 and 33.36–74.39 Ω to Vout device
landings on the selected route. These estimates supplement the
unmodified Magic extraction, which leaves both nets unsplit.

**Electrical requalification.** The new Magic RC deck passes all
405 deterministic PVT/load cases. Minimum gain, PM and GM are
87.944 dB, 61.678° and 11.455 dB, respectively. Worst GM improves
from the archived 7.053 dB. Compared to the selected fixed-parasitic
prediction, GM rises by 0.095–0.173 dB and PM by 0.153–0.260°.
UGF is 4.40–7.37 kHz lower. TT 4 pF UGF remains below the 1 MHz
objective at 0.764 MHz. Nominal RC PSRR is 44.89 dB at 1 MHz and
4 pF, below the archived 46.50 dB. Preserve these trade-offs for
review and the final LaTeX report. Hold statistical qualification
and release pending designer review.
[Evidence, plots and protocol](work/post-layout/compensation-C/analysis/REFERENCE_C_REVIEW.md).

## PD-31 — Final deterministic review and statistical qualification

**Design freeze.** The designer accepted the coupling-aware
Reference C route for statistical electrical qualification. Preserve
the MAG/GDS, footprint, physical verification, all extracted decks and
the complete 405-case deterministic matrix. The nominal 1 MHz UGF
objective remains open.

**Deterministic and extraction evidence.** Consolidate prior
measurements with the fresh final views under distinct identifiers.
Replay the baseline and updated geometry-based resistance network
at TT nominal, SNFP cold/minimum-GM and SS hot/minimum-PM. Adding
the network changes UGF by under 33 Hz and PM/GM by under 0.007°/
0.003 dB in these cases. No acceptance criterion changes state.
The estimated model excludes contact and capacitor plate spreading.
These comparisons bound the measured impact of the tested model.
For slew, retain the first directional crossing of each archived
threshold, interpolated between adjacent samples. For settling,
use the first sample after the final departure from the specified
band within the measurement window. Report absence of re-entry
as a measurement failure. The AC measurements retain all unity
and odd-180° phase crossings in the simulation interval.

**Statistical model and pilot.** Use the installed combined
SKY130 `mc` section with explicit process and mismatch switching.
The final schematic uses eight logical MOS groups and PDK
multiplicity-scaled mismatch. The Magic RC deck instantiates 36
functional and 52 connected dummy MOS units, including 24 VCM,
16 VDD and 12 GND dummies. Random terms are generated by the
PDK compact models. No extra interconnect perturbations are
added. Literal extracted interconnect R/C are held fixed and
geometric process gradients or layout-dependent spatial mismatch
are outside this statistical model.

Pilot tests separately enable process, mismatch and both, and
confirm deterministic behavior with both off. Identical seeds
replay within each view. The complete-library and faster
device-specific input decks agree on the checked seeds. The
final model cache retains every eligible NFET/PFET bin for the
actual device geometry, including overlapping bin boundaries.
Pilot AC results at 60 and 200 points per decade agree within
31 Hz UGF, 0.003° PM and 0.001 dB GM. The PDK's relative Gaussian
expression draws zero change for nominal MIM density and
xhigh-poly sheet resistance when parameterized with zero nominal.
Other process and mismatch terms are active. Historical draws
remain separate. Compare schematic and RC distributions without
claiming a device-by-device correspondence, and keep the two
capacitive loads on the same realization within each view.
[Model checks and run evidence](work/post-layout/final-statistical/).
[Equations and limitations](EQUATION_REGISTER.md#pd-31-final-statistical-qualification).

A solver-only initial-voltage hint was rejected. In the slow
27 °C, 1.62 V schematic seed 803103 it shifted the reported offset
about 401 µV at default tolerances. A tighter solve without the
hint reproduced the original offset across all six replay
checks within 0.00002 µV. The campaign retains the qualified
solver and the test history.

**Final result and disposition.** Retain 5,400 distinct draws and
10,800 valid AC results, with no simulator failures. The final
Magic RC view misses GM in 36, 43 and 54 of 300 realizations at
−40 °C and 2 pF, for 1.62, 1.80 and 1.98 V, respectively.
No gain or PM misses occur and the final schematic meets all
three limits. The RC GM minimum is 8.850 dB. The combined
statistical library's both-switches-off nominal RC GM is
12.73 dB at 2 pF, compared with 15.10 dB for the discrete
typical-model deterministic bench. Retain the library difference
when interpreting the statistical and deterministic results.

**Worst-draw mechanism.** Exact same-deck replay of seed 812018
gives 74.65 µS output-NMOS gm and 1.398 MHz UGF. A passing
same-condition median draw has 63.32 µS and 1.046 MHz.
The low-frequency pole moves from 28.97 to 32.65 Hz and the
effective fitted zeros shift. These fits are explanatory
proxies. A diagnostic 2.2 MΩ shunt raises dense-replay worst GM
from 8.849 to 9.473 dB, whereas an added 35 fF barely moves GM.
Reducing R merits a joint statistical screen subject to the hot
4 pF phase-margin cost and the original bandwidth objective.
Hold release and design changes for designer review.
[Final review and evidence](work/post-layout/final-statistical/FINAL_REVIEW.md).

## PD-32 — Statistical compensation alternatives and parasitic audit

**Independent sensitivity.** At the designer's request, sweep nine
resistance values at each fixed MIM geometry. At 885 fF, increasing
R from 115 to 180 kΩ moves nominal 4 pF UGF from 0.764 to 0.894 MHz
and hot phase margin from 61.68° to 70.78°. The same change reduces
cold light-load GM from 11.46 to 7.23 dB. The lower-capacitance
variant at 180 kΩ approaches 1 MHz and still fails GM at 7.24 dB.
Allen's separated-root model estimates the LHP zero moves from
1.73 to 1.05 MHz and the resistor pole from 9.86 to 6.30 MHz.
Use simultaneous GM/PM limits and full-network simulation. The
analytical roots provide mechanism and direction with explicit
approximations.
[Equation provenance](EQUATION_REGISTER.md#pd-32-independent-resistance-sweep-and-parasitic-audit).

**Statistical mechanism and alternatives.** The previous 133 cold
misses are unchanged. Compare worst, marginal passing, marginal
failing and typical replays. The tail gains higher stage gm and
current, but near the boundary similar output gm can produce
different UGF. Confirm unit-expansion equivalence with mismatch
off. For joint tuning, screen selected saved draws and then
validate shortlisted values with independent seeds. The 1000 fF /
100 kΩ candidate passes the selected saved draws but independently
exhibits cold GM failures. A 1100 fF / 95 kΩ candidate trades
bandwidth and passive reservation for increased margin. Do not
redefine the 1 MHz objective.

**Parasitic inventory and PSRR.** Establish net ownership from
device-only terminal correspondence, logical ports and verified
resistance edges. Keep explicit coupling and substrate shunts
separate. Record the extractor anchors with interpretation limits.
Direct VDD–Vout measures 5.816 fF and halving it improves nominal
1 MHz PSRR by 0.550 dB. Halving the three physically smaller bias
paths to GND, Vout and VCM improves PSRR by 3.374 dB with ideal
bias and 3.231 dB for the 1 MΩ tracking proxy. A fixed bias source
changes the response. Favor shortening and separating the bias
corridor alongside review of local supply-output separation.
Report geometry candidates and rerun verification and extraction
only after placement, circuit and compensation changes are approved.
[Full review and artifact links](work/post-layout/miller-robustness/REVIEW.md).

## PD-33 — Specification Trade-offs and Design Acceptance

The designer froze transistor sizing, compensation and geometry
and retained Reference C. Preserve the 10 dB archived gain-margin
criterion and 1 MHz nominal UGF objective as original design
requirements. Count all 10,800 archived measurements. The final
Magic RC misses 10 dB in 133 cases and 9 dB in seven, all cold
and at 2 pF. No sample missed 8 or 6 dB, with 8.850 dB the
observed floor. The 95% Wilson upper bound for zero misses in
one 300-draw cell is 1.26%, conditional on the models.

Replay all seven sub-9 dB draws and eight representative failures
and controls with finite source impedances and 2–4 pF loading.
Across the 61 primary configurations, there is no sustained
oscillation. The failing-draw maxima were 1.53%/3.94% small/
large overshoot and 1.56/8.51 µs 10 µV settling. Passing
controls included the largest overshoot and longest settling.
At the two checked worst-GM source settings, reducing the
maximum timestep from 10 ns to 5 ns changed the measured
10 µV settling by at most 0.049 µs. Separate external feedback
stress calibrated near 8 dB voltage-return margin exhibits
39.3° PM and 13.61 dB closed-loop peaking. This deliberately
differs from both the archived GM bench and the application
follower. Preserve ≥60° PM and qualify the actual system loop.

Nominal extracted UGF is 0.803 and 0.764 MHz at 2 and 4 pF.
Treat 750 kHz as a nominal allowance, not a population-wide
floor. Conditional application acceptance is recommended
with explicit waivers. Unchanged hard original targets or
an application outside the measured feedback and transient
envelope require designer disposition and possibly architecture
or current-allocation changes. PD-32 records why the passive
alternatives were rejected. No release, sizing, routing or
compensation changes are authorized by this study.
[Specification Trade-offs and Design Acceptance](work/post-layout/reference-C-acceptance/REVIEW.md).

Report-editing checklist for each decision:

1. State the original problem and classify the requirement.
2. Explain the mechanism and the governing equation with its assumptions.
3. Identify the alternatives, including rejected choices and reasons.
4. State the selected implementation or current proposal and its approval status.
5. Compare against a traceable predecessor using consistent units and definitions.
6. Attach the actual verification or simulation evidence, or give the precise pending reason.
7. Record what the result leaves unresolved and which characterization would resolve it.

## PD-34 Final standalone acceptance and report revision

The designer accepted Reference C at the saved coupling-aware
`compensation-C-local1/route-spacing-repair` checkpoint and froze schematic,
compensation and physical optimization. [Final engineering acceptance](FINAL_ACCEPTANCE.md)
is the controlling specification and waiver record. PD-32 and PD-33 retain the
rejected resistance-only and joint compensation alternatives, the original
failures, replay data and the external feedback counterexample. The designer
retained gain and phase requirements and the complete original envelope,
accepted a fixture-dependent 8 dB archived GM minimum with 10 dB retained as
the design target, and accepted approximately 750 kHz nominal UGF in exchange
for deterministic stability. Interconnect extraction gaps, fixed-parasitic
statistics, chip-level density and post-fill verification, and temperature-
and lifetime-dependent reliability qualification remain open limitations.
The reviewed source extends the historical schematic study without changing
its source circuits or results. The local PDF is for designer review.

## PD-35 Bounded adaptive compactness investigation

Reference C remains the conditionally accepted and immutable standalone
implementation. A finite search jointly screened native MIM segmentation,
effective dimensions and aspect, passive and group placement, reduced
PTAIL/NLOAD envelopes, protected capacity and sensitive-terminal spans.
The installed MIM model in EQ-02 and measured PCell parameter grid govern
electrical equivalence. EQ-12 documents the HPWL proxy. The segmentation
search preserved the single series resistor and imposed no upward change
to the nominal aggregate. Both contacted matching dummies and supply
constraints were included. The two-segment unequal option used a vacant
south pocket but added sensitive-node span and isolated substrate
loading. The equal and three-segment options were less compact. The
best physical alternative retained the approved single 24 × 18.15 µm MIM
and native 0.35/20.03 µm resistor.

The independent trial at `adaptive-C-trial/route-strip-repair` saves 5.34%
actual GDS area and passes Magic DRC, KLayout DRC, unique Netgen LVS and
independent property and policy checks. A local VIA1 reservation resolved
the final same-net transition spacing conflict. Fresh extraction,
inventory, and four nominal/corner simulations completed. The input pair
kept its original lengths, via counts and terminal resistances. The
limiting tested GM is 11.435 dB and PM is 61.701°. Nominal 1 MHz PSRR
improves by 0.46 dB while gain drops by about 0.68 dB, with remaining
nominal gain about 89.45 dB. The compact trial has no full electrical or
statistical qualification. Keep it as a verified alternative and retain
Reference C for standalone acceptance. See the [complete comparison,
checkpoints and inspection commands](work/layout/ota_approved_implementation/adaptive-C-trial/REVIEW.md).

## PD-36 — Targeted pre-publication PSRR and NMOS reconstruction

The follow-up first tested direct VDD coupling on separate copies, then the three previously investigated bias paths under the same fixtures. In C-RC, C9 is 0.02351 fF from the first-stage extracted endpoint to VDD and C23 is 5.81571 fF VDD–Vout. In B-RC the corresponding totals are 0.00561 and 5.96132 fF. The endpoint anchors identify terminals, not coupling polygons. Nominal 4 pF and 1 MHz ideal-bias removal of the small term gives +0.00268 dB in B and +0.00122 dB in C. At 100 kHz it gives +0.188 dB in C. Half the direct output coupling gives +0.47971/+0.54972 dB in B/C. Halving the three bias paths together gives +3.31180/+3.37439 dB, with near-zero or adverse changes under fixed 1 MΩ bias. The cold light-load SNFP check preserves the same ranking at 1 MHz for ideal or tracking bias. This is a PSRR spot check. Retain the accepted implementation. Real bias design and bias exposure are higher priorities than the first-stage direct path for a receiving system that needs more rejection.

The 0.42 µm analytical choice is the installed generator minimum after a current-density lookup demanded about 0.142 µm. The archived debug deck independently uses 0.45 µm. The complete earliest circuit deck and the original reason for changing width remain unavailable. A controlled reconstruction yields 78.63, 79.22 and 81.81 dB at 1 Hz with 0.42/1, 0.45/1 and 0.60/2 µm. The 0.60/2 step increased ro despite lower gm. The verified historical 0.60/2 body was the common fixture. A 0.90/2 comparison was added as a nonhistorical constant-ratio control. The separate final Revision A headroom comparisons recover real modeled operating points without claiming qualified swing limits. No accepted device dimensions, compensation, layout or results changed.

[Compact evidence](release/targeted-review/README.md). Local run directory: work/report-0.7-targeted/. The first runner exposed an invalid unsplit out_s1 probe in B-RC and the first operating-point export omitted an expression column. Successful independent cases were preserved. The matched runner completed all nine tasks after addressing the split endpoint and the operating-point export. The separate sizing runner completed the final A input-unit sweep.

The archival overlay audit also found that the older nominal B schematic comparison copy omitted continuation lines, including MOS multiplicities. Its PSRR differs from the matched B schematic by up to 20.93 dB over the eight-decade sweep. It remains in the historical archive and is excluded from the schematic baseline comparison. The unmodified B- and C-RC baselines reproduce their own archived ideal-bias traces to within 0.000001 dB at both loads.

## Revision B nominal comparison input audit

The original B and dummy-aware B copies under the first nominal archive
dropped MOS continuation parameters. Four functional devices fell back
to unit multiplicity and the circuit represented eight functional MOS
units instead of 36. The corrected archived batch already covered both
loads and is the source of the public deterministic table. The legacy
nominal gain plot generator now uses that same index. The final C
deterministic, statistical and follower qualification inputs are
independent of the faulty copy. See the [complete audit and disposition](release/targeted-review/NETLIST_IMPACT_AUDIT.md).
The follow-up PSRR study tests direct feedthrough first and compares it
with fixture-dependent bias coupling. The NMOS reconstruction explains
the measured sizing trade-off without assigning an undocumented
historical motivation.
