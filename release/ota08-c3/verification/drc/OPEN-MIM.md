# Open supplemental MIM spacing findings

**Physical release remains on hold.** The original KLayout qualification deck and Magic full DRC recorded zero findings in scope. Netgen LVS matched uniquely. The supplemental deck reports two open markers. No waiver or foundry disposition has been recorded.

| Deck or setup | SHA-256 | Recorded outcome |
|---|---|---|
| sky130A_mr.drc | caf4a6b08cb12f78d6bb2d120737424c786b3bae8d6489234b9b269e91107bfc | 0 |
| sky130A.lydrc | 81cf4f998fc6fb6925ccc8618afba3dc8530058db1d0e31dc1f6ad5299e52372 | 2 |
| Magic sky130A.tech | 55fdebfa329544c1cb1e22a3817461603f1dea9a41638b26af8c7751b3e0cc6a | 0 |
| Netgen sky130A_setup.tcl | 7a33f3f54fab57a9d9b0887ac7b7b64ce6c454110e8b7f01f3cfb90a1282dc94 | unique match |

Both KLayout checks used 0.30.14 and Ciel revision 1689ac3f2dc763876eaf967227c7dfe831b031ae. Options requested FEOL, BEOL, off-grid and floating-metal checks with seal disabled in the standalone scope.

| Supplemental marker | Measured edge pair (µm) | Context |
|---|---|---|
| **m3.3ab**, net1, M3 bottom approach | x=97.180, y=18.255–19.495 and 18.655–19.095 | Outside the MIM marker |
| **m4.5ab**, out_s1, M4 top approach | x=65.415, the same y bands in the opposite edge orientation | Inside the MIM marker's west edge at x=65.220 µm |

Both windows contain a continuous 0.440 µm-wide metal transition with zero measured open gap and one same-layer polygon in each window. Both 0.200 × 0.200 µm landing cuts show 0.120 µm minimum cardinal enclosure. Translating rollback by −16.90 µm in X reproduces both exact edge pairs, with zero native electrode and access mask XOR in the compared window. See [measured coordinates](mim-analysis.json) and [annotated masks](mim-actual-marker-analysis.png). The raw supplemental and rollback marker databases remain in the preserved engineering archive.

The Stage 2B reproducer separated the supplemental wide-to-remainder spacing expression from its wide-to-wide test. The former, at source lines 577–582 and 625–630, reproduces both exact derived-boundary markers. The latter reports zero. The original qualification deck at lines 1255–1268 and 1341–1355 snaps and intersects the recovered wide region with input metal, takes non-wide edges from the original metal outline, and applies outside_part(metal.merged) to the wide-derived edges. Its spacing check filters out the internal join and returns zero. The original rules are named m3.3cd and m4.5ab. This establishes an observed classifier and edge-domain discrepancy. Rule applicability is still open.

The adapted Stage 2B checker and raw deck-populated databases and logs are held outside this distribution while their upstream terms are reviewed. The [provenance record](reproducer-provenance.json) identifies the archived checker. The marker measurements and mask analysis are retained. The standalone check was not rerun.

The mask-analysis JSON uses a package-relative GDS path. The [path-redaction record](PATH-REDACTION.json) records that normalization. Archived findings and measured geometry remain unchanged.
