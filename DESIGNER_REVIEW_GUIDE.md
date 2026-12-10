# Final OTA designer review guide

## Review scope

Review the local report PDF and its engineering claims. The accepted
standalone implementation is Reference C at
`compensation-C-local1/route-spacing-repair`. The separately verified
`adaptive-C-trial/route-strip-repair` demonstrates a 5.34% area saving
and stays experimental. The designer concluded that this saving did
not justify repeating the complete deterministic and statistical
qualification. Schematic, compensation and layout optimization are
closed for this project.

```bash
cd /home/guillaume/eda/designs/project_2stage_OTA
bash report/build-review.sh
xdg-open work/report-final-review/report_project_2stage_OTA.pdf
```

## Review sequence

| Review item | What to check | Evidence |
|---|---|---|
| Final performance and scope | Confirm the accepted checkpoint, original and revised criteria, and scope of the bandwidth and GM allowances. | [Acceptance record](FINAL_ACCEPTANCE.md) |
| Design reasoning | Trace sizing, Miller compensation, matching intent, dummy strategy, layer reservations and human approval points from the original study to Reference C. | [Decision log](ENGINEERING_DECISION_LOG.md), [equation register](EQUATION_REGISTER.md) |
| Physical and compactness evidence | Compare complete and DIFF-only exported GDS panels at the same scale. Identify group changes, remaining reservation and routing constraints. Check that the estimated rows are distinguishable from the routed rows. | [Adaptive trial review](work/layout/ota_approved_implementation/adaptive-C-trial/REVIEW.md) |
| Physical checks and PEX | Confirm the two zero DRC counts, unique LVS and independent property checks. Check that diagnostic resistances stay separate from the unmodified RC view. | [Reference C inspection and evidence](work/post-layout/final-statistical/INSPECT.md) |
| Measurement and acceptance | Tie the AC, follower, PSRR and noise results to their fixtures. Check the original GM miss count, 61 primary follower replays and contrasting external fixture. | [Deterministic review](work/post-layout/final-statistical/DETERMINISTIC_REVIEW.md), [statistical review](work/post-layout/final-statistical/FINAL_REVIEW.md), [waiver evidence](work/post-layout/reference-C-acceptance/REVIEW.md) |
| Report readiness | Check figures, readability, nomenclature, units, numerical consistency, evidence bounds and references. | [Report build and evidence index](report/REVIEW.md) |

## Technical lessons and worked interview questions

### 1. Miller compensation and the output pole

The first stage supplies a transconductance into a high-impedance node.
The inverting output stage and the compensation path increase effective
loading at that node and establish the dominant pole. With adequate pole
separation and negligible additional feedforward, the first-order
unity-frequency estimate is $f_u\simeq g_{m1}/(2\pi C_M)$. The
series resistor changes the feedforward zero. In the two-node model
$s_z=1/[C_M(1/g_{m2}-R_M)]$. This follows by setting the output
voltage to zero and equating series-branch admittance to output-stage
transconductance. It assumes constant small-signal operating-point
properties and omits the mirror, bias network and distributed parasitics.
See the Miller derivation and the final operating-point and compensation
tables in the report. [Equation register](EQUATION_REGISTER.md) · [Allen, Lecture 23, p. 23-20](https://aicdesign.org/wp-content/uploads/2018/08/lecture23-160311.pdf)

**Interview question.** Using nominal C-RC $g_{m1}\approx4.855\,\mu\text{S}$,
$g_{m2}\approx54.679\,\mu\text{S}$, $C_M=885.092$ fF and $R_M=115.045$ kΩ,
estimate UGF and identify the zero's half plane.

**Worked answer.** The one-pole estimate is $4.855\times10^{-6}/(2\pi \times885.092\times10^{-15})\approx873$ kHz. Also
$1/g_{m2}\approx18.29$ kΩ, smaller than $R_M$, so the zero is in
the left half plane at approximately 1.86 MHz in the two-node model.
The actual nominal UGF is 803 or 764 kHz at 2 or 4 pF. Loading and
additional poles move the crossing. The resistance-sweep figure shows
why a higher resistor can improve hot heavy-load PM while lowering
cold light-load GM. The estimates guide the trade-off but do not
predict a complete loop response.

### 2. Gain margin, phase margin and the measurement fixtures

For the archived AC bench $A(f)=V_o/[V_{in,P}-V_{in,N}]$. The
1 GH path closes the loop at DC, where the 1 F capacitor is open.
In the measured AC band, the capacitor holds the negative input near
AC ground and the inductor has a high impedance. The DC operating
point remains the follower point. At a downward unity crossing,
$PM=180^\circ+\angle A(f_u)$. At an odd-180° phase crossing,
$GM=-20\log_{10}|A|$. These are crossing-based measures of the
documented fixture with phase unwrapping. Multiple crossings require
checking all applicable candidates, not picking the best-looking one.
GBW is $A_0 f_p$ in the one-pole approximation.

**Interview question.** Which failure does the final cold 2 pF case
illustrate, with PM 88.18° and GM 11.455 dB?

**Worked answer.** The 0 dB crossing has phase about −91.82°, so
there is ample phase margin at that crossing. At the −180° crossing
the gain magnitude is $10^{-11.455/20}\approx0.267$, leaving an
amplitude increase of about 3.74 before unity. The GM and PM minima
occur at different conditions. The C-RC load-envelope figure uses
all 45 PVT results at each load, so its vertical range is observed
corner spread rather than a statistical interval. This is why reading
a single phase margin cannot replace a gain-margin check.

### 3. Matching and layout interpretation

For an equally weighted device group in a linear spatial field,
$p(\mathbf r)=p_0+\mathbf g\cdot\mathbf r$ gives the between-bank
error $\mathbf g\cdot(\bar{\mathbf r}_A-\bar{\mathbf r}_B)$. A
common centroid cancels this term when weights and unit populations
are equal. Pelgrom's local random term scales approximately as
$1/\sqrt{WL}$ for the applicable device mismatch parameter, under
the area-model assumptions. The two mechanisms are separate.
Contacted dummies reproduce edge environment, shared N-wells provide
consistent bulk domains, and mirrored access controls systematic
interconnect imbalance. [Pelgrom et al.](https://doi.org/10.1109/JSSC.1989.572629)

**Interview question.** How should the matching diagram be interpreted
given 18 VIA1 cuts on each input but a length difference of 5.50 µm?

**Worked answer.** Both PDIFF branches use 12 equally weighted sites
with coincident centroids in the 4-by-6 R0 matrix. The layout has
171.395 and 176.895 µm centerlines, yet mean extracted driving-point
resistances are 362.45 and 362.81 Ω, a difference of about 0.10%.
Compare actual access, widths and topology along the gate paths
before translating length into resistance. Matching diagrams show the
site pattern and bulk domains. Layout views show gates, dummies, metal
and access. Neither proves mismatch cancellation at all orders.
The 52 dummies contribute physical environment and remain present in LVS.

### 4. Parasitic inventory, component partitioning and PSRR

For a coupling capacitor, $i=C\,d(v_a-v_b)/dt$. For equal-and-opposite
input excursions, the 13.313 fF input coupling gives each source an
effective differential loading of about 26.63 fF relative to its
single-ended excursion. An ideal common-mode excursion produces no
mutual displacement current. Finite source impedance converts that
current to voltage error. The 99.437 fF incident out_s1 value contains
8.427 fF to substrate and several explicit couplings, including
38.840 fF to net1. Those couplings cannot all be treated as grounded
capacitances. The parasitic-loading and aggregate-coupling tables
separate them and exclude intentional and intrinsic capacitance.

An ideal parallel Miller split adds charges, $C_M=C_a+C_b$.
The installed typical MIM model is $2xy+0.38(x+y)$ fF with
$x=W-0.025$ and $y=L-0.025$ in µm. The unequal pair used 88.350
and 796.709 fF. Additional access and substrate loading offset its packing
advantage, so the physically verified compact experiment kept one MIM.
The complete and DIFF-only images illustrate the winning pitch change.

**Interview question.** Nominal C-RC PSRR is 44.89 dB at 1 MHz and 4 pF.
What output ripple follows from 1 mV supply ripple, and what did halving
VDD–Vout coupling change?

**Worked answer.** In the follower fixture
$PSRR=-20\log_{10}|V_o/V_{DD}|$. The amplitude transfer is
$10^{-44.89/20}\approx0.00570$, so 1 mV gives about 5.70 µV.
Halving the 5.816 fF direct path improves ideal-bias PSRR by 0.550 dB,
to 45.44 dB. Halving the combined bias–GND, bias–VCM and bias–Vout
paths improves it by 3.374 dB with ideal bias, but by −0.022 dB
with a fixed 1 MΩ reference. Interpret the numerical sensitivity
table with the bias schematic and the full PSRR response. Diagnostic
perturbations do not establish achievable routing or the response
with an integrated bias generator.

### 5. Offset, noise, and statistical model limits

In a linear DC follower approximation, $V_o=A_0(V_i+V_{OS}-V_o)$
gives $V_{OS}=V_o(1+1/A_0)-V_i$. The archive uses the 1 Hz magnitude
for $A_0$ and 0.6 V for $V_i$. Noise is different: integrated RMS
is the square root of the integral of the power spectral density over
1 Hz–1 MHz and is specific to the stated source and fixture.

**Interview question.** Does the final 4 pF nominal C-RC offset meet
the original approximately 3 mV spread objective? Does zero GM misses
at 8 dB guarantee yield?

**Worked answer.** The offset mean is −0.067 mV and the standard
deviation 1.134 mV, so $3\sigma=3.403$ mV. The largest observed
C-RC condition-level spread is 3.766 mV at −40 °C and 1.80 V.
The objective was not fully achieved. Zero misses in a 300-draw cell
gives about $1.96^2/(300+1.96^2)=1.26\%$ as the upper end of a
two-sided 95% Wilson score interval under independent draws within
the cell. The two loads share device realizations, the extracted
parasitics are fixed and some statistical variation terms are limited
by the installed model. The same 4 pF distributions are shown in
the histograms and accompanying statistics table.

### 6. Functional evidence and specification waivers

In the transient fixture, the 20–80% slew estimate is
$0.6\Delta V/(t_{80}-t_{20})$. Settling is the last departure from
the final-output tolerance band. It measures trajectory rather than
static offset. The nominal 2 pF C-RC rising slew of 0.365 V/µs
corresponds to approximately 0.49 µs for the middle 60% of a 300 mV
excursion. The 61 follower replays had no observed sustained
oscillation. Their normal unity-loop fixture is distinct from the
programmable external feedback stress and voltage-return probe.

**Interview question.** Why retain the 60° PM requirement if the
designer accepts an 8 dB archived GM allowance?

**Worked answer.** The accepted 8 dB value is application-dependent.
The saved 2 pF external stress case at feedback factor 3.9837 gave
about 8 dB by the separate voltage-return estimate, 39.3° PM,
13.61 dB closed-loop peaking and roughly 72% small-step overshoot.
That return estimate is sensitive to injection-point impedances and
is a different measurement from the archived differential-drive GM.
The side-by-side replay figure shows this difference without pooling
the fixtures. The 60° PM and 80 dB gain criteria remain, and the
original 10 dB/1 MHz objectives and misses stay in the record.
Only the original Reference C carries the complete electrical evidence.

## Closing the review

Record any report corrections and confirm that the original specifications,
all observed misses and the accepted waiver boundaries are visible.
Approval of the review PDF is a separate publication decision.

## Figure-by-figure interpretation for the 0.7 review

| Figure | What to look for |
|---|---|
| 1 — Project orientation | Read the six stages as a navigation map. The full workflow and its feedback loops are Figure 27. |
| 2 — Conceptual OTA | Follow the differential input to the single-ended first-stage node, the inverting output stage and the series Miller link. Symbols give connectivity without dimensions. |
| 3 — Ideal equivalent | Locate the two transconductances and finite output resistances. Compare the idealized element model with the physical schematic in Figure 6. |
| 4 — Ideal frequency response | Compare how load changes the second-pole behavior and how the series resistor changes crossover phase. Ideal curves exclude the extracted network. |
| 5 — Main measurement circuits | Identify which sources are active for differential AC, transient, PSRR and noise. In the AC figure the inductor acts at DC and the capacitor provides the AC reference. |
| 6 — Revision A schematic | Trace the original transistor connections and original compensation. Use Figure 18 for final Reference C. |
| 7 — Historical resistor sweep | Compare Revision A AC responses at 4 pF. The four colored markers identify separate unity crossings and measure phase margin against −180°. The final RC resistor sensitivity appears in Figure 23. |
| 8 — Revision A offset | Read spread and mean separately. Compare the historical 300-draw study with the final C view in Figure 24. |
| 9 — Revision A gain | Use the spread to understand model variation without interpreting its tails as guaranteed yield. |
| 10 — Height-constrained floorplan | Read the candidate placements and allocated channels. These are exploratory dimensions. |
| 11 — Co-optimized floorplan | Identify the compact passive region and its adjacency to first and second stages. Keep the planning envelope separate from the GDS footprint. |
| 12 — Matching-site patterns | Count the active A/B and branch 0/1/2 sites and distinguish the contacted D sites. VCM belongs to the PDIFF source and well, VDD to PTAIL, and GND to the NLOAD substrate. |
| 13 — Routing panels | Compare M1 access, M2 spines, upper-metal power use and paired input escapes. The enlarged input panel shows the repeated routing motif. |
| 14 — Unused-area screen | Identify protected/reserved regions first. The remaining highlighted regions still require legal placement and routing. |
| 15 — Miller partition | Both capacitors of the split version share the same two plate nets and one series resistor. |
| 16 — Adaptive plans | Compare group reservations at the same scale. PTAIL and NLOAD shrink while the compensation components remain equivalent. |
| 17 — Exported layout comparison | The complete and DIFF-only panels use the same scale. DIFF-only isolates true placement; complete views show routing constraints that the active layer omits. |
| 18 — Reference C schematic | Follow the actual nets and group outlines. Detailed matching instructions are separated from the schematic to preserve legibility. |
| 19 — Extraction views | The matched fixtures compare schematic, device, capacitance and RC views. The estimated-R diagnostic is a separate branch. |
| 20 — Open-loop gain and phase | Read both rows for each load. The lower row is essential when comparing phase at the magnitude crossing. |
| 21 — PVT envelopes | Each vertical interval is the minimum-to-maximum of all 45 PVT results at that load. It is not a probability band. |
| 22 — PSRR response | Compare archived fixture curves versus frequency. Use the numerical sensitivity table to distinguish direct VDD coupling from the bias paths. |
| 23 — Independent resistor sweep | The panels show different limiting conditions. Higher resistance can improve hot heavy-load PM and nominal UGF while lowering cold light-load GM. |
| 24 — Final 4 pF histograms | Compare equal bin edges across two independently seeded views. Use the nominal 4 pF statistics table for numerical means and spreads. |
| 25 — Statistical and feedback fixtures | Follow the offset DC feedback, the series return probe and the bias shunt. The stress loop and the archived differential-drive bench measure different quantities. |
| 26 — Follower versus counterexample | Compare unity follower and external stress for the same worst archived draw. Both panels share a percent-of-completed-step scale. The unity follower moves 10.00 mV and the stress fixture moves 2.51 mV. |
| 27 — Full workflow | The dashed links show redesign, physical fixes and qualification feedback. The numbered sequence locates designer decisions and deliverables. |

### Short worked checks for the 0.7 review

**Why is the first non-dominant pole target not exactly twice crossover?**
With a dominant pole already contributing −90°, a 60° margin gives the added pole only 30° of phase lag. Thus ωu/ωp2 ≤ tan(30°) = 1/√3. Two is a conservative round number in this model. A ratio of 2.2 gives about 65.6° in the two-pole model. Allen's approximate rule assumes the remaining roots have magnitudes at least ten times the angular gain-bandwidth frequency. Divide angular frequency by 2π for hertz. With 5 µS, 4 pF and 0.8 pF, that guard gives 55 µS. See report §§3.4 and 4.3. [Allen, Lecture 23, pp. 23-7, 23-9–23-10, and 23-20–23-21](https://aicdesign.org/wp-content/uploads/2018/08/lecture23-160311.pdf)

**What were the output resistances in the ideal figure?**
A 43.5 dB stage gain is about 150 V/V. Dividing by 5 µS gives about 30 MΩ, close to the archived 29.7 MΩ. The 43.7 dB output target is about 153 V/V. Dividing by 54.4 µS gives about 2.81 MΩ. Each is a stage equivalent. In the 4 pF ideal case 1/gm2 = 18.4 kΩ moves the zero to infinity. Adding 1/(CMILLER ωp2) ≈ 91.9 kΩ places it near the ideal output pole at 2.16 MHz. At 4 pF the 18.4 kΩ null leaves output-pole lag (67.4° PM, 909.1 kHz UGF). Moving the zero near that pole at 110 kΩ gives 90.1° and 985.2 kHz in the saved ideal run. Alignment varies with bias, load and parasitics. The resistor-pole capacitance C1 is the reduced-model first-stage-node capacitance, excluding CMILLER. C uses the independently qualified 115.045 kΩ nominal modeled value.

**What does four thermal voltages mean?**
At 27 °C, UT ≈ 25.9 mV and the reverse term exp(−4) is 1.83%. The follow-up measured final Revision A PDIFF_P at |VGS| = 0.802 V, |VDS| = 0.775 V and gm/ID = 19.96 V⁻¹. A fixed-drain-bias sweep of one identical unit reached about 30 V⁻¹ at picoampere current and about 20 V⁻¹ at the circuit bias. That supports a transition away from the low-current exponential limit, even with model |VTH| ≈ 1.028 V. At 1.62 V and −40 °C in TT models, raising the input from 0.15 V to 0.90 V collapses PTAIL_1 headroom. The checks do not qualify a swing range. [Enz, Krummenacher, and Vittoz](https://doi.org/10.1007/BF01239381)

**Why did early length refinement help?**
The 10 µm-wide NFET characterization at 0.9 V drain bias gives 1.764 µA/µm near the original 15 V⁻¹ efficiency target. At 250 nA this asks for 0.142 µm, below the 0.42 µm generator floor. The recovered common fixture gives 78.63, 79.22 and 81.81 dB for 0.42/1, 0.45/1 and 0.60/2 µm. Between the second and third cases, NLOAD_1 output resistance rises from 25.32 to 31.17 MΩ despite the decrease in transconductance. The original justification for choosing the 0.45 µm width is undocumented. Reconstructing the gain explains the engineering difference without inventing intent.

**How do the two capacitance tables answer different questions?**
The 38.840 fF out_s1–net1 entry is counted once in the pair inventory. It also contributes to the incident total at both endpoints. For out_s1, 8.427 + 91.010 = 99.437 fF. The other net moves, so that total is not an AC-ground load. R435 is a separate 1.18653 MΩ local substrate branch. Use a nodal resistance calculation for an effective terminal resistance.

**What happened when the two direct supply paths were tested?**
At 1 MHz and 4 pF, C-schematic gives 57.25 dB and C-RC gives 44.89 dB. The follow-up first isolated VDD–out_s1 and VDD–Vout. Removing the 0.02351 fF first-stage term gives only +0.00122 dB at 1 MHz but +0.188 dB at 100 kHz in ideal bias. Halving 5.81571 fF at VDD–Vout gives +0.550 dB at 1 MHz. Removing both gives +1.131 dB. Coupling current scales with frequency, capacitance and both endpoint phasors. The transfer from each injected current to Vout depends on the circuit.

The matched bias tests show +3.374 dB with ideal bias, +3.231 dB with a tracking 1 MΩ reference, and −0.022 dB with a fixed 1 MΩ reference when the three bias terms are halved together. These are fixture-dependent sensitivities. The recommendation is to keep Reference C and assess the receiving system’s bias source before any rerouting. [Targeted evidence](release/targeted-review/README.md)

**Why did passing deterministic margins still lead to replays?**
All deterministic C-RC cases pass the original GM and PM criteria. The combined statistical library still produces 133 misses of 10 dB, all at cold 2 pF. A sampled minimum of 8.850 dB is evidence for this model and population. The 61 replay configurations test follower behavior, while the separate stress fixture shows about 39.3° PM and about 72% overshoot. That counterexample prevents applying the 8 dB archived-GM allowance to a different loop. See §§10–11 and [the acceptance record](FINAL_ACCEPTANCE.md).
