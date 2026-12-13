# OTA08-C3 · Two-stage CMOS OTA in SKY130A

Candidate 3 passed the recorded electrical qualification. Released for public engineering review. Physical release remains on hold pending disposition of two supplemental MIM DRC markers.

[Public engineering report](report/OTA08-C3_public.pdf) · [Frozen Stage 2H checkpoint](report/report_project_2stage_OTA.pdf) · [Selected layout](figures/selected-c3-full-layout.pdf) · [Frozen schematic](figures/frozen-schematic.png) · [Reproducibility](release/REPRODUCIBILITY.md) · [Open DRC record](verification/drc/OPEN-MIM.md)

OTA08-C3 measures **104.40 × 78.17 µm, 8,160.95 µm²**. It is **20.13% smaller** than the qualified OTA08-RB rollback (10,218.07 µm²) and **35.03% larger** than Reference C from v0.7 (6,043.98 µm²). The routing redesign brings inter-block signals out of the side of the input pair while preserving the verified device and passive geometries.

| Selected Candidate 3 metric | Verified result |
|---|---:|
| Nominal DC gain, supply current | 89.131 dB, 4.004 µA |
| Nominal unity-gain frequency, 2 pF | 451.264 kHz, below the 500–750 kHz preference |
| Nominal phase margin, 2 pF | 69.418° |
| Deterministic minimum phase margin | 57.293° |
| MC minimum phase margin | 58.665° |
| Pooled MC offset bound \|mean\| + 3σ | 2.729228 mV at both loads |
| Coverage | 45 DC conditions, 405 deterministic AC cases, 2,700 distinct MC draws and 5,400 paired endpoint evaluations |
| Mandatory electrical failures | Zero |

Nominal is TT, 27 °C, 1.80 V with a 0.60 V input bias and the ideal 500 nA sink. Revised phase-margin acceptance uses at least 60° at the nominal 2 pF point and at least 54° over the deterministic envelope and statistical endpoints. The separate comparison against the original 60° envelope counts 33 deterministic and 14 MC misses. Pooled signed offset must be strictly below 5 mV. Calculations use nine equally sized voltage/temperature cells and are separate for the two paired loads.

Magic and the original KLayout qualification deck reported zero findings in scope. Netgen LVS matched uniquely. The supplemental KLayout MIM m3.3ab and m4.5ab findings remain open pending rule-owner disposition. The selected PEX lacks distributed net1 resistance. A bounded 100 Ω case changed peaking by less than 0.005 dB at the tested limits. The extracted input incident-capacitance imbalance is 14.0% against a 10% review objective. Results use fixed extracted parasitics and ideal bias, with sensitivity comparisons limited to the documented fixtures. Receiving-chip integration, fill, reliability, foundry-qualified tape-out, and silicon validation are outside this evidence.

See [SHA256SUMS](SHA256SUMS) and the [MC data dictionary](results/DATA_DICTIONARY.md). [Licensing](LICENSE.md) and [third-party notices](THIRD_PARTY_NOTICES.md) describe the existing policy and scope.
