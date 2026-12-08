# Reference C release artifacts

Accepted standalone checkpoint `compensation-C-local1/route-spacing-repair`. The schematic in this directory is the accepted Reference C export. Use the existing [identical companion symbol](../../dfii/project_2stage_OTA/ota_2stage_transistor.sym) from the historical library. The repository's original schematic under `dfii/` is the frozen historical baseline. The compact experiment is recorded in the technical report and is outside this artifact set.

| Directory | Contents |
|---|---|
| [schematic/](schematic/) | Xschem schematic, saved SPICE export, matching and passive realization manifests |
| [layout/](layout/) | Accepted GDS and editable Magic source, pre-route GDS used by the policy audit, placement, route access and supply-screen records |
| [verification/](verification/) | Magic and Netgen logs, KLayout marker DB, dummy-aware LVS reference and independent audit results |
| [extraction/](extraction/) | Device-only, coupling-only and unmodified distributed RC views, Magic extraction metadata and recipe, separate 10 nm diagnostic mesh |
| [results/](results/) | Nominal and 405-case deterministic comparison, statistical summaries and per-seed scalar metrics, parasitic tables, compensation/PSRR comparisons and functional-acceptance metrics |
| [figures/](figures/) | Actual Reference C schematic and rendered accepted GDS |

The original distributed RC view omits distributed resistance on `net1` and Vout. `diagnostic_metal_r_10nm.spice` and the accompanying JSON are separate geometry-based evidence, with device-contact and MIM plate-interior spreading resistance excluded.

Results are copied numerical evidence except for `monte_carlo_samples.csv`, which retains view, temperature, supply, load, seed, metrics and violations from the archived samples. Full simulator checkpoints, raw time-domain traces, solver scratch output and diagnostic rerouting experiments stay in the local archive. References to `work/` in result records are provenance locators.

[Acceptance record](../../FINAL_ACCEPTANCE.md) · [Reproducibility instructions](../REPRODUCIBILITY.md) · [Checksums](SHA256SUMS)
