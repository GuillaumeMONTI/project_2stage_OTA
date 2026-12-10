# Analog report equation register

Use [the BibTeX library](report/backmatter/analog_references.bib). Cite a verified edition and locator where available. Omit unverified page and equation numbers. Record the actual installed PDK revision and file or parameter name for technology coefficients. For an application derivation cite the starting model and show the steps. Do not equate PDK model equations, optimization scores or first-order screens with measured behavior.

## Audit of the OTA decision log

| ID and application | Equation and provenance | Meaning, assumptions and validity |
|---|---|---|
| EQ-01 · PD-01, PD-13, PD-14 | Minimize \(F\) over an explicit feasible set under capacitance and resistance bounds. Area, aspect and unused-area score coefficients are OTA project definitions in [constraints](layout/constraints/ota_adjacency_exploration.json). | Finite candidate prioritization with designer-selected proxy weights. Score units are a ranking convention. The feasible set is the searched subset and proximity is a proxy for parasitics. |
| EQ-02 · PD-02, PD-03 | \(x=W+\Delta_{M3}\), \(y=L+\Delta_{M3}\), \(C=A_cxy+2P_c(x+y)\). Source `sky130_fd_pr__cap_mim_m3_1.model.spice`, parameters `wc,lc,carea,cperim,czero`; `m3_dw,tol_m3,camimc,cpmimc` from the installed ngspice model and corner files. Solve algebraically for \(y=(C-2P_cx)/(A_cx+2P_c)\). | Area and fringe contributions for one rectangular primitive; use the stated corner and disable mismatch for this comparison. The inverse formula is our algebraic rearrangement. Record dimensions, actual extracted geometry and grid rounding. Compare the archived [measurements](work/layout/floorplan-exploration/passive-0a186lgj/passive_measurements.json). |
| EQ-03 · PD-03 | \(C_{\mathrm{sym}}=MF[2WL+0.38(W+L)]\) fF, from the installed Xschem MIM symbol sizing expression and the [characterized design record](report/sections/05_transistor_design.tex). | Symbol display calculation with \(W,L\) in µm and nominal coefficients. The installed model has separate effective dimensions, corner terms and mismatch. |
| EQ-04 · PD-03, PD-04, PD-08, PD-12, PD-15 | \(R=\rho L/A\), derived strip form \(N_{\square}=L/W\), \(R=R_\square N_{\square}\), \(R_\square=\rho/t\); \(\Delta V=IR\), \(J=I/(Wt)\). Ling, Sanny and Moebs, *University Physics Volume 2*, [§9.3](https://openstax.org/books/university-physics-volume-2/pages/9-3-resistivity-and-resistance) and [Ch. 9 key equations](https://openstax.org/books/university-physics-volume-2/pages/9-key-equations). | Uniform cross section, material and current density with fixed temperature or explicit \(R_\square(T)\). The well estimate omits spreading and contact networks. The model poly body uses the extracted effective length. Use installed resistance, not a bulk-material guess, for actual screening. |
| EQ-05 · PD-04 | \(R_{\mathrm{end}}=-46.62/W^2+331.73/W+20.576\) Ω, from `rcon` in installed `sky130_fd_pr__res_xhigh_po__base.model.spice`. | End contribution at model reference conditions with statistical variation disabled and infinitesimal signal. The full model also includes temperature and voltage terms, substrate capacitance and process variation. |
| EQ-06 · PD-05 | \(f_z=1/[2\pi C_M(R_M-1/g_{m2})]\) for \(R_M>1/g_{m2}\). Reference small-signal model in Razavi, *Design of Analog CMOS Integrated Circuits*, 2nd ed., [Ch. 10, Stability and Frequency Compensation](https://www.mheducation.co.uk/design-of-analog-cmos-integrated-circuits-9781259255090-emea). OTA derivation sets output voltage to zero at the transmission zero and equates feedforward \(sC_M/(1+sR_MC_M)\) to \(g_{m2}\), yielding \(s_z=g_{m2}/[C_M(1-g_{m2}R_M)]\). | Inverting transconductor with a single series compensation branch, ignoring other feedforward and higher-order device dynamics. Left-half-plane sign follows from the stated inequality. Magnitude in hertz is \(\lvert s_z\rvert/(2\pi)\). Neither frequency nor phase margin is a sign-off prediction. |
| EQ-07 · PD-05 | \(R_{\mathrm{plate}}=R_{\square,M3}y/x\), \(R_{\mathrm{contact}}=R_{\mathrm{VIA3}}/N_{\mathrm{model}}\); installed `cap_mim_m3_1.model.spice` parameters `r1,r2,num_contacts`. | Compact model plate and parallel contact terms. Modeled contact count differs from a physical cut count, and actual escape and distributed plate parasitics require extraction. |
| EQ-08 · PD-06 | \(p(\mathbf r)=p_0+\mathbf g\cdot\mathbf r\) and \(\overline p_A-\overline p_B=\mathbf g\cdot(\overline{\mathbf r}_A-\overline{\mathbf r}_B)\). Project derivation by taking arithmetic bank means and subtracting. Hastings 2nd ed. is background on physical matching; specific pages await verification. Pelgrom et al., [1989 original paper](https://doi.org/10.1109/JSSC.1989.572629), supports the separate dependence of statistical mismatch on area, distance and orientation. | Equally weighted units and a linear systematic gradient. Higher-order cancellation requires equal higher spatial moments. This derivation is distinct from a Pelgrom random-mismatch equation. |
| EQ-09 · PD-07 | Center pitch change \(h_a-h_d\) follows from fixed edge clearance \(p-h_1-h_2\) for two facing envelopes. Project geometric derivation. | Preserve envelope gap on the selected axis. Does not prove equality of diffusion-edge distances, stress or contact effects. |
| EQ-10 · PD-09, PD-10, PD-11 | \(p\ge\max(w_{\mathrm{wire}},w_{\mathrm{landing}})+s\), \(K=\mathrm{bbox}(\cup_iG_i)\oplus s\), area \(WH\). Project geometric budgets using actual PDK rule dimensions as inputs. \(C\approx\epsilon A/d\) from Ling et al., [§8.1](https://openstax.org/books/university-physics-volume-2/pages/8-1-capacitors-and-capacitance), adapted to a uniform dielectric. | Simple track packing ignores turns and local cut collisions. Projected capacitor bbox is conservative. Parallel-plate coupling approximation neglects fringe and multilayer effects. |
| EQ-11 · PD-12, PD-16, PD-18 | Series sum and parallel inverse-sum from Ling et al., [§10.2](https://openstax.org/books/university-physics-volume-2/pages/10-2-resistors-in-series-and-parallel). Equal cuts give \(R_{\mathrm{array}}=R_{\mathrm{cut}}/n\). Identical units with \(n_s\) series units per string and \(n_p\) identical parallel strings give \(R_{\mathrm{eq}}=(n_s/n_p)R_u\). | Kirchhoff and Ohmic limits, equipotential nodes, and ideal units. Via crowding, contact/end contributions, interconnect, bias and parasitics require explicit modeling. The 135-to-144 illustration is project arithmetic on EQ-04 and EQ-11. |
| EQ-12 · PD-13 | \(\mathrm{HPWL}=(\max x-\min x)+(\max y-\min y)\), standard placement proxy; see Kahng et al., *VLSI Physical Design*, 1st ed., [Ch. 4, Global and Detailed Placement](https://link.springer.com/book/10.1007/978-90-481-9591-6). OTA branch weights and score are local definitions under EQ-01. | Lower-bound bounding span for rectilinear pin connections; excludes detours, layer changes and detailed RC. |
| EQ-13 · PD-15 | \(\tau=R_{\mathrm{eq}}C\), Ling et al., [§10.5, Eq. 10.9](https://openstax.org/books/university-physics-volume-2/pages/10-5-rc-circuits). | One independent capacitor and a resistive equivalent. Coupled or distributed systems require a network analysis. |

| EQ-14 · PD-19 | \(A=v_o/(v_{in+}-v_{in-})\), \(G_{\rm dB}=20\log_{10}\lvert A\rvert\); \(\mathrm{PM}=180^\circ+\angle A(f_u)\) and \(\mathrm{GM}_{\rm dB}=-G_{\rm dB}(f_{-180})\). Razavi, *Design of Analog CMOS Integrated Circuits*, 2nd ed., Ch. 10 (stability, phase margin and two-stage compensation). The bench uses the same first falling crossings and log-frequency interpolation as [the published PVT script](scripts/run_pvt.py). | Bench definitions for the OTA open-loop AC test with DC feedback maintained. Low-frequency gain is evaluated at 1 Hz to match the published convention. Relative changes in dB quantities use the ratio of corresponding linear amplitudes, \(10^{\Delta_{\rm dB}/20}-1\). |
| EQ-15 · PD-19 | \(H_R=[v(\mathrm{net1})-v(\mathrm{Vout})]/[v(\mathrm{out\_s1})-v(\mathrm{Vout})]\). For an ideal series RC under phasor KVL, \(H_R=R/(R+1/(j\omega C))=j\omega RC/(1+j\omega RC)\), where the capacitor impedance follows from \(i=C\,dv/dt\). See Ling et al., *University Physics Volume 2*, [§10.5](https://openstax.org/books/university-physics-volume-2/pages/10-5-rc-circuits); the branch-voltage ratio is this study's diagnostic. | The measured complex ratio includes the installed compact models and bench. The ideal expression omits end resistance, substrate shunts, plate resistance, and routing. Its RC characteristic frequency is distinct from the OTA's compensation zero in EQ-06. |

The decision-log entries and the final report equation audit below form the source and validity register for the revised report.

**PD-24 geometric area metrics.** Define the functional diffusion
occupancy as the union area of identified active-MOS DIFF divided by
the exported IP bounding-box area. Apply the same denominator to the
screened unused region. Both definitions are project-specific geometric
ratios. They do not model local pattern density, CMP or process yield.
For manufacturing metrics use the relevant layer-purpose unions and
window accounting in the installed density checker, documented in
[the density audit](layout/DENSITY_AND_COMPACTNESS.md).

**PD-27 nominal extraction diagnostics.** From capacitor charge
(q_P=C_{PN}(v_P-v_N)), differentiate to obtain
(i_P=jomega C_{PN}(v_P-v_N)=-i_N). Dynamic differential impedance
in this project's symmetric fixture is ((v_P-v_N)/[(i_P-i_N)/2]).
With equal per-side source resistance (R_s) and a single bridging
capacitor, the differential source-to-pin transfer is
(1/(1+2jomega R_s C_{PN})). This is an application derivation
from the phasor capacitor and Kirchhoff equations in the OpenStax
circuit reference cited in EQ-13 and EQ-15. It omits all other
admittances, feedback paths and intrinsic device capacitance.
Use the actual complex response for the complete OTA.
Source-referenced CMRR is (20log_{10}|A_d/A_{cm}|), where the
common-mode voltage is the mean of the two source voltages. Use
EQ-14 for voltage-ratio conversion. For noise use the ngspice
integrated input/output noise from 1 Hz to 1 MHz; these are RMS
values built from the model noise spectra, not an analytical
white-noise estimate.

**PD-28 post-layout PVT and PSRR.** Use EQ-14 for the
actual open-loop complex response and crossing interpolation. The
design's positive-supply rejection convention is
(-20log_{10}|v_o/v_{DD}|) with the input DC biased and the amplifier
in unity feedback. This is the attenuation of the closed-loop
supply-to-output transfer in the archived fixture. It does not
assume DC input-referred PSRR and is specific to the stated load.

From (q_{ij}=C_{ij}(v_i-v_j)), the AC branch current is
(jomega C_{ij}(v_i-v_j)). Apply the junction law to each measured
output-terminal branch. If the external load is an ideal shunt,
its current is (C_L,dv_o/dt). This is a charge balance at the output,
not a claim that one fixed capacitance sets the slew of the entire
compensated amp. See [OpenStax §10.3, Kirchhoff's Rules](https://openstax.org/books/university-physics-volume-2/pages/10-3-kirchhoffs-rules)
and [§15.2, Simple AC Circuits](https://openstax.org/books/university-physics-volume-2/pages/15-2-simple-ac-circuits).
The MOS charge derivatives are bias-dependent model quantities from
ngspice BSIM, and must not be added as independent grounded
capacitances to the Magic layout incidence sum. The installed MIM
model, resistor and compensation-zero approximation are covered
in EQ-02, EQ-05, EQ-06 and EQ-07. Razavi 2nd edition Chapter 10
provides the compensation context for EQ-06.

For a diagnostic element knockout, compare the recomputed complex
network response to the same untouched E bench. Response changes
from separate knockouts are generally nonadditive. These are endpoint
sensitivity observations, not the physical intercept of a single wire
or equivalent to a designer-approved component change.

## PD-29 joint Miller study

P. E. Allen, *CMOS Analog Circuit Design*,
[Lecture 23, Design of Two-Stage Op Amps, page 23-20 (3/11/2016)](https://aicdesign.org/wp-content/uploads/2018/08/lecture23-160311.pdf#page=20),
gives the separated-root estimates $p_1 \approx -g_{m1}/(A_v C_C)$,
$p_2 \approx -g_{m2}/C_{II}$, $p_R \approx -1/(R_C C_I)$, and
$z=-1/[C_C(R_C-1/g_{m2})]$. See Razavi, 2nd edition, Chapter 10,
for pole splitting and the feedforward-zero mechanism. These are
angular quantities. For $R_C>1/g_{m2}$ the zero is in the left half
plane. Equating the zero to the output pole gives the load- and
bias-dependent estimate $R_C \approx (1+C_{II}/C_C)/g_{m2}$.

The OTA application uses $Y_C=sC_C/(1+sR_CC_C)$. Two-node KCL with
first-stage and second-stage inverter convention and shunts
$Y_1=g_1+sC_I$, $Y_2=g_2+sC_{II}$ gives the positive overall transfer
$H=g_{m1}(g_{m2}-Y_C)/[Y_1Y_2+Y_C(Y_1+Y_2+g_{m2})]$.
$g_i$ denotes a sum of compact-model output conductances, distinct
from $g_{mi}$. The grounded capacitance approximations are proxies
formed from model derivatives and layout incidence; they omit coupling
bootstrapping, mirror and bias poles and distributed phase shifts.
Interpret fitted roots as effective rational-model features from
sampled AC data; they are not uniquely localized device poles or zeros.

For the intermediate loads, a second AC solution with the input
disabled and a unit current injected at Vout gives the complex
driving impedance $Z_{oo}$ and transfer $Z_{no}$ to Vin_N.
Changing only the external shunt by $\Delta Y=s\Delta C_L$ yields
$v_o'=v_o/(1+Z_{oo}\Delta Y)$ and
$v_n'=v_n-Z_{no}\Delta Y v_o'$. This is the single-node KCL update
of the same linearized SPICE system. It holds because a capacitor
does not change the DC operating point, and preserves the actual
differential excitation denominator. The reconstructed baseline was
checked against directly stamped 2 pF and 4 pF traces. See EQ-14
for sampled margin extraction and EQ-02/EQ-04/EQ-05 for passive
geometry estimation.

## PD-30 Reference C implementation

The Reference C 405-point run uses the PD-29 single-node load update
on the fresh unmodified distributed Magic RC deck, with 200 AC
samples per decade. Verify each stored stage against the independently
stamped 2 pF and 4 pF endpoint traces at the initial representative
PVT cases. Stability margins and the interpretation of a finite-source
PSRR comparison follow EQ-14 and the PD-28/PD-29 discussion.

The ratio of the two measured MIM plate areas uses the drawn
model dimensions and provides a geometric comparison to the
coupling term emitted at the top plate. It is not a separate
prediction of capacitance or a justification for altering the
extracted deck. Use EQ-02 for the installed MIM model coefficients
and its distinct area and perimeter terms, and EQ-04/EQ-05 for
poly effective geometry and the resistance model.

## PD-31 Final statistical qualification

The offset estimate follows the archived unity-follower bench
derivation in the schematic report. With both inputs near their
DC bias and an additive input offset, the linearized relation
$V_o=A_0(V_i-V_o+V_{OS})$ gives
$V_{OS}=V_o(1+1/A_0)-V_i$. Use the 1 Hz differential gain to
approximate $A_0$. This is an operational estimate from a
closed-loop DC solution, with the original sign convention.
An independent exact differential-voltage search would require
an explicit output bias target. The AC measurements use EQ-14
and test all crossings within the archived frequency band.

For an empirical event proportion $p=k/n$ use the two-sided
95% Wilson score interval
$(p+z^2/(2n)\pm z\sqrt{p(1-p)/n+z^2/(4n^2)})/(1+z^2/n)$
with $z=1.959964$. Count realizations within one representation,
one bias/temperature point and one load. The two load results
share a draw and are correlated. The interval quantifies
finite-sample uncertainty conditional on the simulation model.
Mean ± three sample standard deviations is a descriptive
summary. Tail-probability conversion would require a separately
justified distribution law.
[NIST Engineering Statistics Handbook §7.2.4.1](https://www.itl.nist.gov/div898/handbook/prc/section2/prc241.htm).

Ngspice evaluates `GAUSS(nom,rvar,sigma)` relative to the nominal
argument and `AGAUSS(nom,avar,sigma)` with absolute variation.
Accordingly a model expression using `GAUSS(0,rvar,sigma)` gives
no random contribution. The installed combined SKY130 deck uses
this form for nominal MIM area capacitance density and xhigh-poly
sheet resistance. Other model terms, including MIM effective
dimension and local passive mismatch, have nonzero random
contributions. Preserve the installed model and record this
coverage limitation. [Ngspice statistical parameters](https://nmg.gitlab.io/ngspice-manual/statisticalcircuitanalysis/usingrandomparam_eters.html).
## PD-32 Independent resistance sweep and parasitic audit

Allen, *CMOS Analog Circuit Design*, Lecture 23, p. 23-20 gives
`p4 = -1/(Rz CI)` and `z1 = -1/[CC (Rz - 1/gm6)]`.
When Rz exceeds 1/gm6, increasing Rz lowers the LHP zero
and resistor-pole frequencies together. The former can add
phase lead near unity and the latter can reduce high-frequency
margin. The competing effects depend on the separate output
pole, wiring parasitics and the actual phase crossing. Use
the PD-29 two-node assumptions and compare with simulated
full-network AC, rather than choosing a resistance from the
first-order zero location. Frequency values in the plot divide
angular frequencies by 2π.
[Allen's lecture](https://aicdesign.org/wp-content/uploads/2018/08/lecture23-160311.pdf#page=20).

For literal interconnect resistors, stamp conductance 1/R into
Kirchhoff's nodal matrix L. With a one-ampere source into node a
and out of node b on a connected component, effective terminal
resistance is `(ea-eb)^T L⁺ (ea-eb)`. This follows by solving
the circuit's KCL with all other terminal currents zero. It omits
PDK device conductances and requires both observation nodes to
be on the same extracted resistive component. A sum of branch
resistances generally does not give the effective resistance.

## PD-33 Specification waiver and follower acceptance

Retain EQ-14 and the PD-31 Wilson interval for the archived
specification measurements. The complete population has 300
realizations per representation and temperature/supply cell.
The load points share each realization and must not be treated
as independent draws when computing a bound.

The project measures overshoot as the positive excursion beyond
the estimated final output, divided by the completed output step.
Settling is the last departure from the specified band around
that final output, referenced to the commanded edge. This follows
the archived threshold convention and uses interpolation between
trace samples. The tolerance relative to final output omits
static input-referred offset. A finite dwell provides a bounded
simulation observation rather than a proof of asymptotic stability.

The separate external stress fixture uses a series voltage
injection and measures `-V(fbreturn)/V(Vin_N)`. This is a
voltage-return estimate whose accuracy for true return ratio
depends on the impedance and bilateral paths at the injection
point. It is not the archived differential-drive GM. See
R. D. Middlebrook, *Measurement of Loop Gain in Feedback Systems*,
International Journal of Electronics, vol. 38, issue 4, pp. 485–512,
1975. [Paper](https://doi.org/10.1080/00207217508920421).


## PD-34 Final report equation audit

The original numerical sizing, nominal settings and results remain
historical A evidence. Citations use verified edition-level locators
where a narrower locator was unavailable. The report corrected the
linear/decibel gain notation and distinguishes the 2.2 pole ratio as
a chosen design guard. The two-pole phase equation gives a limiting
ratio of √3 for 60° only under pole separation and negligible zeros.

| Report scope | Relationship, source and validity |
|---|---|
| Original architecture and first-order design | Branch currents and supply budget use KCL and the ideal parallel-unit mirror construction. Equal split assumes zero differential drive and identical units. Width from characterized current density is arithmetic at the measured bias; device results are from the SKY130A characterization, rather than a square-law fit. |
| First-order and ideal Miller model | Gain per stage is transconductance times equivalent output resistance; linear stage magnitudes multiply and their decibel magnitudes add. Dominant-pole UGF, separated output pole, RHP zero and resistor-to-zero placement follow EQ-06, Razavi 2nd ed. Ch. 10 and Allen Lecture 23 p. 23-20. The reduced model omits extra feedforward dynamics. PM follows the unwrapped gain-crossover phase in EQ-14. |
| Original transistor design | Intrinsic gm/gds is an operating-point quantity. Loaded gain uses KCL and the sum of small-signal output conductances. Parallel m(W/L) is a first-order device-strength proxy at comparable inversion and bias; dimensions do not guarantee current equivalence. Symbol MIM expression EQ-03 and sheet approximation EQ-04 are separately identified from installed model coefficients EQ-02 and EQ-05. |
| Historical slew, headroom and noise | I/C follows capacitor charge under constant drive. Thermal voltage kT/q follows the Boltzmann factor; four thermal voltages define a selected weak-inversion reverse-current screen, not a BSIM saturation limit. The headroom relations apply KVL to fixed-bias terminal voltages. Noise integration and input referral follow ngspice output conventions, with separate sources added as variances only when uncorrelated. PSRR dB is a fixture amplitude definition. |
| Historical PVT and Monte Carlo | PVT sets, pass thresholds and 20–80% slew are project definitions. Follower DC offset is defined from output error and the configured feedback. Local mismatch inverse-square-root area uses the Pelgrom area term under its usual random mismatch assumptions. Mean, standard deviation and observed extrema are simulated population summaries. |
| Final geometry, compactness and reliability | Bounding rectangle area and dimensionless occupancy ratios are geometric project definitions. EQ-08 is the linear gradient centroid calculation. EQ-04 and EQ-11 give uniform conductor resistance, IR drop, average density and ideal parallel cut behavior. These screens do not qualify EM or nonuniform current spreading. |
| Final parasitic and electrical analysis | A coupling displacement current follows capacitor charge and differential or common-mode voltage across the two terminals. Effective resistance uses the PD-32 unit-current nodal solution. EQ-14 and the saved AC bench establish measurement conventions and distinguish crossing summaries from the external feedback stress fixture. Updated resistance diagnostics and PVT values are tool/model observations. |
| Final statistical acceptance | PD-31 Wilson score interval and PD-33 settling, overshoot and loop return are explicitly identified. Wilson’s zero-count bound is z²/(n+z²), from the score formula with one cell and n independent draws; dependence of the two loads prevents pooling them as independent trials. Middlebrook's series-injection condition bounds interpretation of the different stress-fixture return ratio. |

## Revision 0.7 review — analytical source audit

| Report use | Verified source or derivation | Scope and limitations |
| --- | --- | --- |
| Stage gain, UGF, output pole and charging-current slew | P. E. Allen, *CMOS Analog Circuit Design*, Lecture 23, 11 March 2016, p. 23-7. Razavi, *Design of Analog CMOS Integrated Circuits*, 2nd ed., Ch. 10 for stability context. | Allen denotes second-stage gm by gm6 and uses angular frequencies for poles and GB. Stages are linearized at fixed bias, the first pole dominates crossover, and the separated output pole is load-dominated. Divide angular frequency by 2π to report hertz. The slew estimate assumes current-limited charging and excludes other current limits. |
| 60° phase target and 2.2 design factor | Project derivation from the dominant-pole phase of −90° and a second phase lag atan(ωu/ωp2). Allen Lecture 23, p. 23-7 gives 2.2 with remaining root magnitudes at least ten times angular GB. Pages 23-9–23-10 apply the rule for sizing. | tan(30°) = 1/√3 gives a √3 frequency ratio in the two-pole limit. Ratios 2 and 2.2 are engineering choices. The two-pole result at 2.2 is 65.6° before additional lag. |
| Zero null, LHP zero, additional pole and 110 kΩ ideal-model calculation | Allen Lecture 23, p. 23-20 gives separated roots and the resistor pole. Page 23-21 gives the cancellation expression. The report balances the Miller admittance at zero output and equates the approximate LHP zero to the output-pole magnitude. | Rz maps to RMILLER. At 54.4 µS, 4 pF and 0.8 pF, the two resistance terms are 18.4 and 91.9 kΩ. The ideal-model 110 kΩ is rounded. Nulling leaves output-pole lag. LHP placement relies on alignment. C1 is the reduced-model first-stage-node capacitance, excluding CMILLER. These ideal calculations are separate from transistor-level Revision A and accepted C results. |
| Current efficiency and initial geometry | Silveira, Flandre and Jespers, IEEE JSSC 31(9), 1314–1319 (1996), DOI 10.1109/4.535416. | Lookup at characterized bias and length yields current per width. The width calculation is algebra. Dimension ratios do not specify compact-model drain current. |
| Headroom screen | Enz, Krummenacher and Vittoz, *Analog Integrated Circuits and Signal Processing* 8, 83–114 (1995), weak-inversion asymptote, DOI 10.1007/BF01239381. | The factor is 1 − exp(−abs(VDS)/UT) at fixed gate bias in the simplified model. The reverse current at four thermal voltages is 1.83% of the forward component. Applying this assumed headroom to PTAIL_1, PTAIL_2 and NLOAD_2 gives illustrative limits, with no established inversion-region applicability. The archive does not establish a matching completed Revision A threshold and inversion coefficient over PVT. |
| Input/output headroom, offset and effective extracted resistance | Application derivations from Kirchhoff’s voltage or current law in the stated fixtures. | The offset expression assumes linear unity feedback and uses the archived 1 Hz gain magnitude. A resistor branch and terminal-to-terminal effective resistance measure different quantities. |
| Capacitive feedthrough and MIM sizing | Capacitor charge law in OpenStax *University Physics*, Vol. 2, Ch. 8. The MIM area and edge coefficients come from the installed SKY130A Xschem symbol/model as distinguished in EQ-02. | Differentiating charge gives coupling current. Actual response also depends on relative phase and impedance. The symbol value is a nominal estimate and excludes wiring PEX. |
| Sample failure interval | E. B. Wilson, JASA 22(158), 209–212 (1927), DOI 10.1080/01621459.1927.10502953, and the NIST score-interval form. | At zero misses in 300 independent draws in one cell, the two-sided 95% Wilson upper bound is about 1.26%. Endpoint loads on one draw are correlated. |

The archived 20–80% slew convention reports an average magnitude: 0.6 × absolute step divided by the absolute difference of threshold-crossing times. On falling edges the 80% crossing precedes the 20% crossing. The convention is a project measurement choice.

## Targeted follow-up evidence

The capacitor perturbations apply the phasor charge law I = j2πf C(Va−Vb) at the original extracted endpoints. Reported PSRR is −20 log10 of the magnitude of the complex output-to-applied-supply voltage ratio in the follower. A perturbation's difference is evaluated against its own fixture baseline. Independent dB changes are not summed. [PSRR data and provenance](release/targeted-review/README.md)

The historical width lookup applies W = ID/J at the archived companion characterization bias. Its NFET sweep used W = 10 µm, L = 1 µm, VDS = 0.9 V, TT and 27 °C. At gm/ID ≈ 15 V⁻¹ the current density was about 1.764 µA/µm, yielding 0.142 µm at 250 nA. The installed Magic SKY130A nfet_01v8 generator minimum is 0.42 µm. Interpolation to 0.595 µA/µm gives 19.35 V⁻¹. The reconstruction measures the actual circuit at the much narrower geometry rather than applying a width-scaled current as a prediction. Device output resistance is the reciprocal of the model's small-signal output conductance at the saved bias.

The Revision A input-pair bias is compared with a gate sweep of the same PDK unit at fixed nominal drain-to-source bias, using the weak-to-strong transition in the model's gm/|ID| curve as evidence. This comparison does not assign a universal inversion coefficient from the threshold reading or qualify ICMR and OCMR.
