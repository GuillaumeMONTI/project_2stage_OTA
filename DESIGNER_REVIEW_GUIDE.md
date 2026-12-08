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

## Figure-by-figure interpretation for revision 0.6

| Figure | What to look for |
|---|---|
| 1 — Project orientation | Read the six stages as a navigation map. The full workflow and its feedback loops are Figure 27. |
| 2 — Conceptual OTA | Follow the differential input to the single-ended first-stage node, the inverting output stage and the series Miller link. Symbols give connectivity without dimensions. |
| 3 — Ideal equivalent | Locate the two transconductances and finite output resistances. Compare the idealized element model with the physical schematic in Figure 5. |
| 4 — Ideal frequency response | Compare how load changes the second-pole behavior and how the series resistor changes crossover phase. Ideal curves exclude the extracted network. |
| 5 — Historical A schematic | Trace the original transistor connections and original compensation. Use Figure 17 for final Reference C. |
| 6 — Historical resistor sweep | Compare historical A AC responses at 4 pF. The result is not the final RC resistor sensitivity in Figure 24. |
| 7 — Historical A offset | Read spread and mean separately. Compare the historical 300-draw study with the final C view in Figure 25. |
| 8 — Historical A gain | Use the spread to understand model variation without interpreting its tails as guaranteed yield. |
| 9 — Height-constrained floorplan | Read the candidate placements and allocated channels. These are exploratory dimensions. |
| 10 — Co-optimized floorplan | Identify the compact passive region and its adjacency to first and second stages. Keep the planning envelope separate from the GDS footprint. |
| 11 — Matching-site patterns | Count the active A/B and branch 0/1/2 sites and distinguish the contacted D sites. VCM belongs to the PDIFF source and well, VDD to PTAIL, and GND to the NLOAD substrate. |
| 12 — Routing panels | Compare M1 access, M2 spines, upper-metal power use and paired input escapes. The enlarged input panel shows the repeated routing motif. |
| 13 — Unused-area screen | Identify protected/reserved regions first. The remaining highlighted regions still require legal placement and routing. |
| 14 — Miller partition | Both capacitors of the split version share the same two plate nets and one series resistor. |
| 15 — Adaptive plans | Compare group reservations at the same scale. PTAIL and NLOAD shrink while the compensation components remain equivalent. |
| 16 — Exported layout comparison | The complete and DIFF-only panels use the same scale. DIFF-only isolates true placement; complete views show routing constraints that the active layer omits. |
| 17 — Reference C schematic | Follow the actual nets and group outlines. Detailed matching instructions are separated from the schematic to preserve legibility. |
| 18 — Extraction views | The matched fixtures compare schematic, device, capacitance and RC views. The estimated-R diagnostic is a separate branch. |
| 19 — Main measurement circuits | Identify which sources are active for differential AC, transient, PSRR and noise. In the AC figure the inductor acts at DC and the capacitor provides the AC reference. |
| 20 — Statistical and feedback fixtures | Follow the offset DC feedback, the series return probe and the bias shunt. The stress loop and the archived differential-drive bench measure different quantities. |
| 21 — Open-loop gain and phase | Read both rows for each load. The lower row is essential when comparing phase at the magnitude crossing. |
| 22 — PVT envelopes | Each vertical interval is the minimum-to-maximum of all 45 PVT results at that load. It is not a probability band. |
| 23 — PSRR response | Compare archived fixture curves versus frequency. Use the numerical sensitivity table to distinguish direct VDD coupling from the bias paths. |
| 24 — Independent resistor sweep | The panels show different limiting conditions. Higher resistance can improve hot heavy-load PM and nominal UGF while lowering cold light-load GM. |
| 25 — Final 4 pF histograms | Compare equal bin edges across two independently seeded views. Use the nominal 4 pF statistics table for numerical means and spreads. |
| 26 — Follower versus counterexample | Compare unity follower and external stress for the same worst archived draw. Both panels share a percent-of-completed-step scale. The unity follower moves 10.00 mV and the stress fixture moves 2.51 mV. |
| 27 — Full workflow | The dashed links show redesign, physical fixes and qualification feedback. The adjacent tables locate designer decisions and deliverables. |
