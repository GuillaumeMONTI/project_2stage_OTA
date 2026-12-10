# Revision 0.7 proposed review corrections

Published baseline is tag `v0.6.0` at `d5b3982a1464d6d3e39ccff4e57aa221046dfaa8`. The online README update at `2f40853e1be0599856b75770804aa564e0a3ecc4` is the review branch base and is preserved. The published Pages PDF matched the tagged PDF with SHA-256 `c2d2086ddd453e93d682738a961ba743e597841d04fe55ef2c4dbd93e258d6db`. Page numbers below are printed numbers, with PDF viewer indices offset by three for the Arabic-numbered body.

| Published request or location | Review location | Status and evidence |
| --- | --- | --- |
| Release freeze and separate checkout | Review branch `review/report-0.7` | Read-only access to the engineering archive. No simulation, design edits or publication. Proposed version and prospective v0.7.0 tag are for designer decision. |
| Narrative, hierarchy, paragraph indentation and glossary | §§1–13 and Appendix B | Engineering questions introduce investigations, with explicit observations and decisions. Used the existing accent and font policy, body indentation and widow/orphan controls. |
| Original pp. 3–4, revision labels and external bias | §§1, 2.4 and 4.4 | Revision/view key, B-RC definition, ideal standard bias and distinction between signal, bias and feedback impedances. |
| Initial and revised specifications | §§2.1, 10 and 11 | Original gain, PM, GM, UGF and offset objectives remain traceable. No new waiver. |
| Original pp. 7–10, first-order design, MIM, NMOS sizing and page break | §§3, 5.5.1 | MIM symbol versus model versus PEX, 60° derivation, verified 2.2 guard, 250 nA worked $g_m/I_D$ example and protected second-stage gain introduction. |
| Original pp. 12–14, phase and ideal stage resistances, Miller notation and 110 kΩ | §§4.1–4.3 and Figs. 3–4 | Phase-unwrapping convention, linear gain/resistance arithmetic, nulling versus LHP zero, additional pole and explicit ideal-model result. |
| Original pp. 16–17 and §§5.2.1–5.2.2 | §5 | Circuit gain and current-efficiency assumptions, mirror enlargement underline, NLOAD_2 gate load. The archive contradicts constant W/L for 0.45/1 → 0.60/2. Later mirror enlargement retained W/L = 0.30. |
| Original p. 23 and §6.2 | §§6.1–6.2 | Central 20–80% slope and repeated crossings. 4UT comes from the weak-inversion reverse-current term. A completed Revision A threshold/inversion-coefficient record was not identified. |
| Original p. 27 markup leak | §6.6 mismatch study | Removed both leaked strings and retained out_s1 sizing explanation. |
| Original pp. 33 and 35, FOM, LI, placement and fill | §§7.6–7.7 and Appendix B | Checked installed Magic density code and technology aliases. Official PDK expands Field Oxide. Documented no added fill, receiving-chip windows and post-fill checks, flexible passive placement and ratio-critical exceptions. |
| Original pp. 37–38, capacitor split and matched-scale layout | §7.7, exported-layout figure | Archive gives roughly 88.35+796.71 fF, small segment in the south pocket, with added access and spans. KLayout read-only bbox verified 73.77 × 81.93 and 70.69 × 80.93 µm. Figure source and scale unchanged. No routed split-coupling data. |
| Original pp. 39–40 and Table 18 | §8 and Appendix A | Readable baseline/extraction sequence, preserved three views, diagnostic-only missing-R estimate, R435 worked branch example. Moved run IDs out of narrative. |
| Original Tables 19 and 20 | §8 logical-net tables | Defined pair grouping and endpoint incident totals, preserved the 38.840 and 99.437 fF examples and kept substrate terms distinct. |
| Original Figures 19 and 20 | §§4.4 and 11.1 | Main fixtures before transistor characterization. Offset reuses the AC fixture with DC estimator. Nonideal feedback and bias circuits remain next to replay. |
| Original Tables 22–23 and §9.2 | §§9.1–9.2 | Matched nominal and critical-corner figures retained. PSRR leads with direct-path hypothesis and then bias dependence. VDD–out_s1 inventory value is known and its standalone sensitivity is unavailable. Input balance has its own paragraph in §8. |
| Original §9.3 | §9.3 | Linked pole/zero explanation, separate diagnostic and re-extracted results, both critical corners, rejection of 1100 fF/95 kΩ and alternatives requiring redesign. |
| Original §10 | §10 | Verified 2700 draws per view, paired endpoint loads, separate streams, fixed PEX, original 133 GM misses and Wilson interpretation. |
| Original §11.1 | §§11.1–11.2 | 61 primary replays with finite-source scope, normalized steps, separate 39.3°/72% counterexample, bounds on the waiver. |
| Original Tables 33–34 | §12 | Replaced the two dense tables with a short numbered workflow and retained the feedback-loop figure. |
| Original §13 | §13 | Five labeled paragraphs on its own page. |
| Improvement perspective | §§5–11, 13 | Addresses mismatch, compactness, bias-dependent PSRR, bandwidth/stability tension and integration limits. Untested circuit alternatives are explicitly conditional. |
| Figures and guide | See figure mapping below | Prior editorial simplifications preserved. Figure 6 uses archived data, and guide examples track the revised report. |
| Source and equation review | Equation register and bibliography | See citation and remaining-evidence notes below. |

## Figure and table mapping from the published build

| Published item | Review item | Label |
| --- | --- | --- |
| Figure 1, p. 2 | Figure 1, p. 2 | `fig:design-workflow` |
| Figure 2, p. 4 | Figure 2, p. 4 | `fig:ota_topology` |
| Figure 3, p. 12 | Figure 3, p. 10 | `fig:ideal_ota_schematic` |
| Figure 4, p. 15 | Figure 4, p. 13 | `fig:ideal_ac_compensation` |
| Figure 5, p. 16 | Figure 6, p. 16 | `fig:transistor_ota` |
| Figure 6, p. 22 | Figure 7, p. 21 | `fig:transistor_ac_compensation` |
| Figure 7, p. 28 | Figure 8, p. 27 | `fig:mc_vos` |
| Figure 8, p. 29 | Figure 9, p. 27 | `fig:mc_gain` |
| Figure 9, p. 30 | Figure 10, p. 29 | `fig:oldplan` |
| Figure 10, p. 31 | Figure 11, p. 30 | `fig:cooptplan` |
| Figure 11, p. 32 | Figure 12, p. 31 | `fig:matching-final` |
| Figure 12, p. 34 | Figure 13, p. 33 | `fig:route-panels` |
| Figure 13, p. 35 | Figure 14, p. 34 | `fig:unused` |
| Figure 14, p. 36 | Figure 15, p. 35 | `fig:adaptive-miller` |
| Figure 15, p. 36 | Figure 16, p. 35 | `fig:adaptive-plans` |
| Figure 16, p. 38 | Figure 17, p. 37 | `fig:adaptive-gds` |
| Figure 17, p. 39 | Figure 18, p. 38 | `fig:schematic-c` |
| Figure 18, p. 42 | Figure 19, p. 39 | `fig:measurement-views` |
| Figure 19, p. 43 | Figure 5, p. 15 | `fig:bench-basic` |
| Figure 20, p. 44 | Figure 25, p. 52 | `fig:bench-extended` |
| Figure 21, p. 46 | Figure 20, p. 44 | `fig:nominal-ac` |
| Figure 22, p. 47 | Figure 21, p. 44 | `fig:pvt-c` |
| Figure 23, p. 48 | Figure 22, p. 45 | `fig:psrr-comparison` |
| Figure 24, p. 49 | Figure 23, p. 46 | `fig:ronly` |
| Figure 25, p. 51 | Figure 24, p. 49 | `fig:mc-c` |
| Figure 26, p. 53 | Figure 26, p. 52 | `fig:follower` |
| Figure 27, p. 54 | Figure 27, p. 53 | `fig:full-workflow` |
| Table 2, p. 3 | Table 2, p. 3 | `tab:initial_specs` |
| Table 3, p. 11 | Table 3, p. 9 | `tab:initial_sizing` |
| Table 4, p. 13 | Table 4, p. 11 | `tab:ideal_load_sweep` |
| Table 5, p. 14 | Table 5, p. 12 | `tab:ideal_compensation` |
| Table 6, p. 17 | Table 7, p. 17 | `tab:final_transistor_sizing` |
| Table 7, p. 20 | Table 8, p. 20 | `tab:final_transistor_ac` |
| Table 8, p. 21 | Table 9, p. 21 | `tab:transistor_compensation` |
| Table 9, p. 25 | Table 10, p. 24 | `tab:psrr_plus` |
| Table 10, p. 26 | Table 11, p. 25 | `tab:pvt_summary` |
| Table 11, p. 27 | Table 12, p. 26 | `tab:mc_sizing_iterations` |
| Table 12, p. 27 | Table 13, p. 26 | `tab:mc_summary` |
| Table 19, p. 41 | Table 20, p. 41 | `tab:aggregate-coupling` |
| Table 20, p. 41 | Table 21, p. 41 | `tab:sensitive-loading` |
| Table 24, p. 45 | Table 24, p. 43 | `tab:final-op` |
| Table 25, p. 47 | Table 25, p. 45 | `tab:psrr-numeric` |
| Table 27, p. 49 | Table 27, p. 47 | `tab:comp-iterations` |
| Table 28, p. 49 | Table 28, p. 47 | `tab:prediction-fresh` |
| Table 30, p. 50 | Table 30, p. 49 | `tab:gm-voltage` |

The nominal, corner and statistical sections can also be found by the section headings above. Published Figures 6, 16, 19 and 20 are identified by their stable source labels. Published Table 18 is the largest resistor branch table, distinct from the top capacitor table. The two removed workflow tables remain in the v0.6.0 TeX source and the decision log provides the retained engineering history.

## Verified source locators and scope

- Allen, P. E., *CMOS Analog Circuit Design*, Lecture 23, 11 March 2016, p. 23-7 for current-limited slew, stage gain, angular GBW, output pole and 2.2 rule. Pages 23-20–23-21 give the resistor-associated pole, signed zero and tuning relation. The √3 relation and the 110.3 kΩ substitution are this report’s derivations. [Lecture source](https://aicdesign.org/wp-content/uploads/2018/08/lecture23-160311.pdf)
- Razavi, Behzad, *Design of Analog CMOS Integrated Circuits*, 2nd edition. Chapter 10 covers stability and frequency compensation. The text uses the chapter locator without asserting an unverified equation number. [Publisher](https://www.mheducation.com/highered/product/Design-of-Analog-CMOS-Integrated-Circuits-Razavi.html)
- Silveira, Flandre and Jespers, 1996, pp. 1314–1319, transconductance-efficiency methodology. The project-specific width and bias values come from saved SKY130A characterization. [DOI](https://doi.org/10.1109/4.535416)
- Enz, Krummenacher and Vittoz, 1995, weak-inversion asymptote. Four thermal voltages is this report’s numerical screen, not an EKV or BSIM universal region flag. [DOI](https://doi.org/10.1007/BF01239381)
- OpenStax *University Physics*, Volume 2, Ch. 8 for capacitor charge/current. PDK symbol and model coefficients are separately identified in EQ-02. [OpenStax](https://openstax.org/details/books/university-physics-volume-2)
- Wilson, 1927, pp. 209–212, score interval, with the NIST computational form cited in the report. Independence applies to draws within a cell, not to the paired loads. [DOI](https://doi.org/10.1080/01621459.1927.10502953)
- SKY130 official mask table and installed `check_density.py` / `sky130A.tech` density flow. The mask name and the checker’s constructed coverage are distinct. [Mask reference](https://skywater-pdk.readthedocs.io/en/main/rules/masks.html)

## Remaining evidence boundaries and approval

No standalone VDD–out_s1 perturbation and no routed split-MIM coupling result were found. No new simulations were run. The report states the Revision A inversion-region evidence boundary and retains the known C-RC missing distributed resistance, statistical PEX model and chip-level qualification limits. Repeating those studies would require approval and is unnecessary for the editorial checkpoint. The documentation-only version remains proposed. Publication and LinkedIn posting remain on hold.

## Verification of the designer-reviewed baseline

- The final build has 59 PDF pages, 56 with Arabic printed numbering. Final pdfLaTeX and Biber logs have no warnings, undefined references, missing-glyph diagnostics or overfull boxes. The rendered page review covered the reasoning headings, indentation, mirror emphasis, new PM markers, fixtures, scaled compactness views and separate conclusion. The marked Bode plot locates the four first descending unity crossings at 863.184, 863.877, 925.431 and 1067.629 kHz with respective PM 42.499°, 46.788°, 64.652° and 74.977°. There is exactly one descending unity crossing per saved trace.
- Mutool and Poppler resolve the internal annotations. Representative targets tested in the Poppler reader engine were the ToC link to §3 (viewer page 8), a figure (page 7), a table (page 6) and a bibliography citation (page 59). A graphical click-through was not automated. External URLs are attached as URI annotations. Some publisher sites restrict automated requests, including the Wilson DOI target, so presence and DOI resolution do not imply unrestricted access. The [open university-hosted copy](https://www.jhanley.biostat.mcgill.ca/c607/ch08/wilson_jasa_1927.pdf) was used to verify Wilson’s article.
- The embedded font family inventory matches v0.6.0. The two revised plots were generated by reprocessing the archived Revision A data with the existing DejaVu font. The reviewed PDF SHA-256 is `daa2e6900dbc6f39565b57cf720f6d5c324a49aab7699473343fd999b31ae56c`.
- Published Table 18 maps to review Table 19 on printed p. 40. Published Tables 22–23 remain Tables 22–23 on review p. 42. Tables 33–34 are replaced by the numbered sequence in §12, printed p. 53. The conclusion starts on p. 54.
- The tagged and released 0.6.0 PDF and live Pages PDF matched the original checksum. The published tag and main branch were rechecked. The local frozen-input and release-payload manifests passed. The checkout diff is limited to reporting sources, the guide, the equation register and two updated/replotted figure assets. Public README, accepted design, release payloads and published report path have no diff.

## Final targeted corrections

The input for this pass was the designer-reviewed 59-page PDF
`daa2e6900dbc6f39565b57cf720f6d5c324a49aab7699473343fd999b31ae56c`.
This pass preserves the structure, accepted implementation and characterization.
The public release remains v0.6.0.

| Reviewed printed location | Correction in the targeted revision |
| --- | --- |
| p. 6, §3.4 | Separates √3 from the 2 and 2.2 engineering choices, gives 65.6° before additional lag and states Allen's ten-times-GB condition. The 55 µS sizing estimate is unchanged. |
| pp. 11–12, §4.3 | Cites the separated roots and cancellation expression at their respective source pages. Compares saved 4 pF nulling and LHP-placement results and defines C1. |
| pp. 8, 17, 22–23 | Differentiates analytical and simulated sizing, qualifies the weak-inversion screen and keeps input/output limits illustrative. |
| p. 22, §6.1 | Uses the absolute threshold-time separation and explains directional crossing order. |
| pp. 43–47, 50–54 | Keeps the PSRR evidence separate from untested layout, current-allocation and architectural options. Adds the alternatives in §11.2. |
| pp. 28, 41, 48 | Uses accepted Reference C terminology, identifies the logical bias net and separates substrate terms. Explains the worst-draw comparison before the secondary fit. |
| Fixtures, glossary and links | Adds a forward fixture link and defines BSIM, EM, RC and MC. |

[Allen Lecture 23](https://aicdesign.org/wp-content/uploads/2018/08/lecture23-160311.pdf), pp. 23-7 and 23-9–23-10, supplies the conditional sizing guidance. Pages 23-20 and 23-21 supply the separated roots and cancellation condition, respectively. [Allen Lecture 24](https://aicdesign.org/wp-content/uploads/2018/08/lecture24-170907.pdf), pp. 24-3–24-5 and 24-11–24-17, discusses stacked and folded devices, gain, bandwidth and the supply path. Razavi, 2nd edition, Ch. 9, covers swing limits of single-stage cascode amplifiers. These passages support the qualitative comparison. None of the candidate architectures was evaluated for this OTA at 1.62 V.

The archive gives no reason for the transition from the calculated/practical 0.42/1 µm NMOS to the first simulated 0.45/1 µm geometry. It does not establish the completed Revision A inversion regions, the applicability of the weak-inversion screen to all headroom devices, or a standalone VDD–out_s1 perturbation.

Final printed locations are pp. 6–7 (pole spacing), pp. 11–12 (Miller),
p. 17 (sizing), pp. 22–23 (slew and headroom), p. 28 (Reference C),
p. 41 (parasitic terminology), p. 48 (worst draw), p. 51 (architectural
alternatives), p. 54 (dedicated conclusion) and p. 55 (glossary).
The targeted build has 59 PDF pages and passed final LaTeX/Biber warning
checks and visual inspection of the changed sections. All 207 internal
GoTo actions resolve to named destinations, with 33 URI actions present.
This validates destinations and annotation presence. It does not measure
graphical click-through or external reachability. Font inventory is unchanged.

Targeted PDF SHA-256:
`50df0916154467af6d139355c2dcd14f077c276303e53ae559389fb785bdd511`.
Frozen design and release manifests passed. The v0.6.0 tag still resolves
to the recorded commit, and the downloaded release asset, its SHA-256
and live Pages PDF match the published bytes. No Git publication action
or electrical simulation was performed.

## Reopened engineering follow-up

This follow-up supersedes the earlier missing-evidence statements about
the direct VDD–out_s1 perturbation and nominal Revision A device bias.

| Previous review | Reopened review |
| --- | --- |
| §3.7 and §5.2 gave the sizing sequence with no matched comparison. | Printed pp. 8 and 17–18 give the archived NFET width lookup, generator minimum, matched geometry comparison and constant-ratio control. The original motivation for choosing 0.45 µm and the earliest complete OTA deck remain unavailable. |
| §§6.2–6.4 illustrated the 4UT screen without final Revision A device data. | Printed pp. 23–25 use final Revision A operating points, a matched nominal input-unit profile and two cold follower points. These do not qualify ICMR or output swing. |
| §9.2 had no independent VDD–out_s1 sensitivity. | Printed pp. 44–48, Tables 27–28 and Figure 22 compare the two direct paths first, then matched bias tests. The older B schematic comparison copy omitted MOS multiplicities in continuation lines. The new comparison uses the full B export. Both unmodified RC traces reproduce their archived ideal-bias sweeps. |
| Appendix A indexed the frozen release. | Printed p. 58 links the supplemental evidence. The conclusion remains on its own page, printed p. 57. |

[Compact diagnostic evidence](../../release/targeted-review/README.md)
includes the four requested frequencies, both loads, fixture/corner
identification, absolute PSRR and changes, deck hashes, original
capacitance lines, physical anchors, and sizing/operating-point data.
The local archive at work/report-0.7-targeted contains the full logged
runs and exact diagnostic changes. The matched runner completed 9 tasks
over 575.1 s and produced 216 PSRR checkpoints. The separate sizing runner
completed 2 tasks in 63.0 s. The cold cases are spot checks.

The 62-page PDF built without final LaTeX/Biber warnings. The revised
pages, including tables, curves and evidence appendix, were rendered and
inspected. All 210 internal GoTo actions resolve and 33 URI actions are
present. The PDF SHA-256 is
f93679129c0775d4e8a09cfff511628a7d13878d1d8aa1bc4608b47c94aadf2b.
Frozen and supplemental manifests passed. The v0.6.0 tag and Pages PDF
still match the published reference.

An unintended build in the original checkout touched only its derived
local report build directory. It was stopped. The saved PDF was restored
from the project copy and the affected auxiliary files from the archived
build snapshot. The interrupted outputs are retained under
work/report-0.7-targeted/interrupted-local-build. The original auxiliary
build logs cannot be asserted byte-identical.

### Revision B comparison audit

The [input audit](../release/targeted-review/NETLIST_IMPACT_AUDIT.md)
records the two truncated copies, dependent benches, replacement
archive and unchanged final qualification inputs. The PSRR discussion
and evidence appendix point to the audit. The legacy plot generator
uses the corrected nominal archive. No new simulations were needed.

The compiled audit references appear on printed pages 46 and 57.
The direct-first PSRR evidence spans pages 45–47, and the NMOS
reconstruction is on pages 17–18. Rendered review covered the
sizing table, PSRR tables and plot, and Appendix A. All 211 named
internal link actions resolved to destinations. The 33 URI actions
were counted without testing external endpoint reachability.

### Publication edits

The cover carries the final revision number. Section 5.3 links to the
available Revision A operating points and distinguishes them from
unmeasured common-mode and swing limits. Section 9.2 identifies the
first-order injection current estimates and their voltage basis.
Appendix A links to the current Pages report and the versioned 0.6
release. The glossary stays together.
