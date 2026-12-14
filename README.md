# Two-stage CMOS OTA in SKY130A · Revision 0.8

**OTA08-C3 (Compact Candidate 3)** is the selected electrically qualified implementation of this low-power PMOS-input OTA. Released for public engineering review. Physical release remains on hold pending disposition of two supplemental MIM DRC markers.

## PDF Report

### [Open the interactive PDF report](https://guillaumemonti.github.io/project_2stage_OTA/release/ota08-c3/report/OTA08-C3_editorial-r2-rev2.pdf)

[View the PDF file on GitHub](release/ota08-c3/report/OTA08-C3_editorial-r2-rev2.pdf)

The interactive version is recommended because internal section, figure, table, and reference links remain clickable.

[Editorial R2 rev1](release/ota08-c3/report/OTA08-C3_editorial-r2-rev1.pdf) · [Original v0.8.0 report](release/ota08-c3/report/OTA08-C3_public.pdf) · [Frozen Stage 2H checkpoint](release/ota08-c3/report/report_project_2stage_OTA.pdf) · [Design and qualification package](release/ota08-c3/README.md) · [Saved-data replay](release/ota08-c3/release/REPRODUCIBILITY.md)

| Frozen OTA08-C3 schematic | Selected Candidate 3 GDS |
|---|---|
| [![Frozen OTA08-C3 schematic](release/ota08-c3/figures/frozen-schematic.png)](release/ota08-c3/figures/frozen-schematic.png) | [![Annotated Candidate 3 GDS overview](release/ota08-c3/figures/selected-c3-full-layout.png)](release/ota08-c3/figures/selected-c3-full-layout.pdf) |

The GDS measures **104.40 × 78.17 µm (8,160.95 µm²)**. Moving the input bank’s internal connections to the side made Candidate 3 **20.13% smaller than OTA08-RB**, the qualified rollback. It is **35.03% larger than Reference C**, the v0.7 implementation.

## Electrical qualification

Nominal results use TT, 27 °C, 1.8 V, 0.60 V input DC and an ideal 500 nA sink. The load range is 2–4 pF. Nominal frequency and phase margin in the table are at 2 pF.

| Metric | Nominal | Deterministic minimum | Monte Carlo minimum or bound |
|---|---:|---:|---:|
| DC gain | 89.131 dB | 85.647 dB | 86.781 dB |
| Phase margin | 69.418° | 57.293° | 58.665° |
| Gain margin | — | 16.861 dB | 14.097 dB |
| Unity-gain frequency | 451.264 kHz | — | — |
| Nominal input noise, 2/4 pF (1 Hz–1 MHz) | 150.573 / 150.732 µV RMS | — | — |
| Quiescent current | 4.004 µA | — | — |
| Pooled signed offset bound, abs(mean) + 3σ | — | — | 2.729228 mV at each load |

The design minimum is **45°** across the envelope, with **60° preferred and required at nominal 2 pF**. The archived campaign passed its **54° envelope gate** and nominal 60° gate. Relative to the preferred 60° target, 33 deterministic cases and 14 MC endpoints fell below 60°. The 451.264 kHz nominal UGF is below the 500–750 kHz preference.

The saved campaign covers 45 DC conditions, 405 deterministic AC cases, and 2,700 distinct Monte Carlo draws with 5,400 paired endpoint evaluations. There were zero mandatory electrical failures under the revised criteria. Each pooled offset calculation uses 2,700 signed draws, and the two loads share draw identities. See the [full-precision evidence and MC data dictionary](release/ota08-c3/results/DATA_DICTIONARY.md).

## Scope and open findings

Magic and the original KLayout qualification deck reported zero findings in scope, and Netgen LVS matched uniquely. The supplemental KLayout **m3.3ab and m4.5ab** MIM markers remain open. The selected PEX lacks distributed resistance on net1. The separate 100 Ω sensitivity changed peaking by less than 0.005 dB at the tested limits. Extracted input incident-capacitance imbalance was 14.0% against a 10% review objective.

The studies use fixed extracted parasitics and ideal bias. Receiving-chip integration, fill, reliability, foundry-qualified tape-out and silicon validation are outside this evidence. [Open MIM record](release/ota08-c3/verification/drc/OPEN-MIM.md) · [Replay scope and dependencies](release/ota08-c3/release/REPRODUCIBILITY.md)

## Design decisions and earlier implementations

Guillaume MONTI defined the specifications, matching intent, and acceptance criteria, selected the physical and electrical trade-offs, and directed verification. AI-assisted implementation translated those decisions into scripts and constraints, carried out bounded implementation and verification tasks, and organized the evidence for review.

- **OTA08-RB** is the qualified 10,218.07 µm² rollback for the redesigned circuit. Its headroom, performance, and layout comparisons remain in the [Stage 2H report](release/ota08-c3/report/report_project_2stage_OTA.pdf).
- **Reference C / v0.7** is the earlier accepted 6,043.98 µm² implementation. Its [historical Pages report](https://guillaumemonti.github.io/project_2stage_OTA/report/report_project_2stage_OTA.pdf), [repository PDF](report/report_project_2stage_OTA.pdf), [release evidence](release/reference-c/README.md), and [acceptance decision](FINAL_ACCEPTANCE.md) retain their historical scope.
- [Revision 0.6 release](https://github.com/GuillaumeMONTI/project_2stage_OTA/releases/tag/v0.6.0) remains archived.

[Licensing](LICENSE.md) · [Third-party notices](THIRD_PARTY_NOTICES.md) · [Citation](CITATION.cff)
