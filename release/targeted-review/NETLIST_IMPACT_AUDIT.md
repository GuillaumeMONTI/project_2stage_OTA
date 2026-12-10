# Revision B netlist impact audit

The faulty nominal comparison used 8 functional MOS units instead of 36. The archived corrected B and dummy-aware B runs supersede it. The accepted Reference C and its electrical qualification are unchanged. No simulations were repeated for this audit.

## Failure and scope

The initial nominal comparison under `work/post-layout/nominal-16s5hakz/` used truncated copies named `B.spice` and `B_dummy.spice`. Compare them with the complete Xschem export at `work/ota-passive-evaluation/run-rf2hom6x/revised/ota_2stage_transistor.spice`. The schematic serialization retained each MOS instance's first physical line and omitted its `+` continuation. These continuations carry some diffusion-resistance and spacing parameters as well as multiplicity. Per-unit W, L, nf, model and ordered terminal connectivity were preserved.

| Functional instance | Intended m / mult | Default effective units in truncated copy |
| --- | ---: | ---: |
| NLOAD_2 | 2 | 1 |
| PDIFF_N | 12 | 1 |
| PDIFF_P | 12 | 1 |
| PTAIL_2 | 6 | 1 |

The other four functional MOS instances each retain one effective unit. The dummy-aware copy kept its 52 dummies and therefore represented 60 total MOS units instead of 88. This was an input-copy defect. The original Xschem export and the verified extracted decks retained their device counts.

The [machine-readable inventory](netlist-impact-inventory.json) lists the exact paths, SHA-256 values and 16 saved dependent benches. The scan identified the distinctive 1/1/1/1 property signature in 2 of 7,821 archived SPICE files and followed local include dependencies. Saved bench counts include failed and repeated attempts. The original source version that emitted the bad copies was unavailable. The omitted continuation content is directly observable in the deck comparison.

## Campaign and artifact disposition

| Campaign or artifact | Effect and evidence |
| --- | --- |
| First B and dummy-aware B nominal and retry cases, both 2 and 4 pF | Invalidate the affected DC, AC, PSRR, noise, transient, settling, input-source-impedance and supplemental feedback results wherever a faulty B case supplied data. The old 4 pF case had partial traces but no complete summary row. Some 2 pF retries were written below the original nominal run directory. |
| Original nominal derivative files | Supersede B and B-dummy entries in `metrics.json`, `nominal.csv` and `source_impedance.csv`, B-dependent rows in `comparisons.csv` and `finite_feedback.csv`, and B curves in `open_*`, `psrr_*`, `noise_*`, `tran_*` and `settle_*` PNGs. The corrected review index documents the original and recovery runs and keeps the original files unchanged. Comparisons among independently correct extracted variants remain usable. |
| Corrected nominal index | `normalized-references-16s5hakz` supplied the eight corrected recovery operations. The B and B-dummy case links in `review-16s5hakz` point to these cases. Both B rows of the public `deterministic_performance.csv` agree field for field with the corrected metrics. |
| Legacy nominal plot generation | `scripts/report_ota_final.py` had mixed corrected table metrics with traces from the original nominal directory. It now takes both loads from the corrected review index and requires all comparison traces. Rebuilding the plot and nominal export from those archives reproduced all 18 public performance rows by named field. The old `nominal_open_loop.pdf` derivative was an archive plot, outside the released report figure inventory. The active gain/phase plot uses Revision A and the final C schematic/RC. |
| Original schematic characterization and paired A/B PVT | The characterized A uses its own schematic or archived testbench export. All 45 paired A/B benches retain both complete MOS inventories. The generator derives B from the archived AC bench body by changing its two passive geometries. The B post-layout PVT generator uses the authoritative revised export. All 59 saved embedded B post-layout PVT bench copies inspected match that export. |
| PSRR and compensation exploration | The initial nominal B PSRR curves are superseded. The compensation diagnostics used Revision B extracted/dedicated diagnostic cores and the corrected nominal metric index. Their RC bias-path inputs and the released finite-source PSRR figure are independent of the faulty schematic copy. The targeted direct-first PSRR investigation used the complete B and C schematic exports and the corresponding device-only, C-only and RC extraction views. All eight targeted PSRR input manifests match the saved deck hashes. |
| Final deterministic C characterization | The final source manifest names the accepted C export and fresh device, capacitance and RC decks. The 45 saved full-matrix bench bodies match the accepted RC extraction for all 405 PVT/load measurements. |
| Final Monte Carlo | All 2,700 saved C schematic and 2,700 saved C-RC bench bodies match their respective approved circuit representations. The 133 original gain-margin misses remain in the record. |
| Functional acceptance | The 78 saved follower and feedback-stress bench bodies inspected match the accepted C-RC body. This archive count differs from the 61 primary follower replays because it includes additional fixtures and attempts. The original application-specific allowance and external-feedback counterexample remain in force. |
| NMOS sizing and headroom follow-up | Independent early and final Revision A source decks. The controlled width/length reconstruction is a present-day simulation comparison. The reason for the earlier 0.45 µm historical choice remains undocumented. |

At TT, 1.8 V, 27 °C and 2 pF, the faulty B run reported 1.484 µA supply current, 681 kHz UGF, 52.0° PM, 46.0 dB GM and 53.40 dB PSRR at 1 MHz. The matching corrected results are 4.001 µA, 1,184 kHz, 89.0°, 12.80 dB and 59.91 dB. The invalid B trace differs by up to 20.93 dB over the PSRR band. It cannot support a schematic-versus-layout conclusion. The corrected targeted tests retain the direct paths as the first hypothesis and compare their measured effects against indirect bias coupling in each bias fixture.

The accepted C schematic, GDS, unmodified extraction decks, released datasets and historical qualification manifest were checked by SHA-256. The study leaves the published PDF and the v0.6.0 tag in place. The extraction, statistical model, reliability and manufacturing limitations still apply.

## Campaign preflight

Use the approved deck for the specific representation being copied.

```bash
python3 scripts/spice_consistency.py approved.spice prepared.spice my_top_cell
```

The check joins continuation lines and compares the ordered subcircuit interface and full per-instance statements. It detects changes in terminals, models and properties, including explicit W, L, m, mult and nf. It is a strict copy check and can reject differently ordered parameter tokens. Give each intentionally changed simulation representation its own reviewed reference. Validate model-library selection, external includes and testbench behavior separately.

The nominal worker verifies prepared deck hashes and rechecks the approved A/B source bodies before running ngspice. Generate new comparisons in an empty run directory. The deterministic PVT and final statistical generators audit serialized subcircuit bodies before simulation. Regression checks passed on the actual corrected and truncated B copies, and with deliberate changes in each of W, L, m, nf, model, connectivity and pin order.
