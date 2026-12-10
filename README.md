# Two-stage CMOS OTA in SKY130A

A low-power, PMOS-input operational transconductance amplifier designed as a reference block for precision analog circuits, including PMIC and voltage-reference applications. The project follows the design from first-order estimates through extracted circuit characterization and an application-specific acceptance decision.

## PDF Report

### [Open the interactive PDF report — revision 0.7](https://guillaumemonti.github.io/project_2stage_OTA/report/report_project_2stage_OTA.pdf)

[View the PDF file on GitHub](report/report_project_2stage_OTA.pdf)

The interactive version is recommended for navigating internal section, figure, table, and reference links using your browser's PDF viewer.

[Reproduce and inspect the released evidence](release/REPRODUCIBILITY.md) · [Revision B comparison input audit](release/targeted-review/NETLIST_IMPACT_AUDIT.md)

| Reference C schematic | Accepted Reference C layout |
|---|---|
| ![Reference C Xschem export](release/reference-c/figures/schematic.png) | ![Accepted Reference C GDS layout, rendered by layer](release/reference-c/figures/complete.png) |

**Accepted standalone implementation:** `compensation-C-local1/route-spacing-repair`. The 73.77 × 81.93 µm layout occupies 6043.98 µm² and uses an 885.092 fF Miller capacitor in series with a 115.045 kΩ folded resistor (nominal model values).

## Results

The nominal results below use the unmodified distributed Magic RC deck at TT, 27 °C and 1.80 V. The deterministic limits cover 45 process, supply and temperature combinations at nine loads from 2 to 4 pF.

| Metric | Nominal, 2 pF / 4 pF | Deterministic minimum |
|---|---:|---:|
| DC open-loop gain | 90.13 / 90.13 dB | 87.944 dB |
| Unity-gain frequency | 803 / 764 kHz | 621 kHz |
| Phase margin | 82.17° / 71.23° | 61.678° |
| Gain margin | 15.10 / 20.19 dB | 11.455 dB |
| PSRR at 1 MHz | 45.82 / 44.89 dB | — |
| Quiescent current and nominal supply power | 4.00 µA and 7.20 µW | — |

Magic and KLayout each reported zero findings in the configured checks. Netgen LVS matched uniquely. Independent audits matched 90 extracted devices and 88 GDS transistor channels, including the connected matching dummies. [Physical evidence](release/reference-c/verification/)

Each final Monte Carlo view has 2,700 combined process-and-mismatch realizations, each observed at both endpoint loads. C-RC sampled minima were 88.945 dB gain, 67.451° phase margin and 8.850 dB gain margin. The original 10 dB gain-margin target had 133 statistical misses. The original approximately 1 MHz nominal UGF objective and 3 mV offset-spread objective at 3σ were also unmet. The designer accepted an application-dependent 8 dB archived gain-margin minimum and approximately 750 kHz **nominal** UGF. The 61 primary follower replays support that limited acceptance. The external feedback stress showed substantial overshoot under different loop conditions. [Acceptance decision](FINAL_ACCEPTANCE.md) · [Statistical results](release/reference-c/results/)

## From design intent to verified layout

1. **Specify and size.** Choose the topology and bias allocation, estimate gain and pole positions, and evaluate the ideal model. Size transistors with characterized SKY130A data and qualify the schematic.
2. **Capture physical intent.** Record designer-defined matching groups, allowed orientations and routing layers, dummy strategy, bulk domains, keep-outs and port access.
3. **Explore and implement.** Co-optimize passive electrical values, PCell geometry and placement. Place common-centroid PDIFF units, symmetric mirror groups and contacted dummies. Preserve independent VCM and VDD N-wells, substrate contacts and scoped capacitor keep-outs.
4. **Verify and extract.** Run physical DRC, LVS and independent unit/policy checks. Compare device-only, capacitance-only and distributed-RC views at identical electrical conditions.
5. **Iterate and qualify.** Use parasitic and compensation diagnostics to guide bounded revisions. Qualify the selected candidate across the full deterministic matrix and statistical populations. Review failures, follower behavior and application assumptions before freezing the implementation.

The designer defined the specifications, matching intent and acceptance criteria, selected the physical and electrical trade-offs and authorized the final baseline. AI-assisted implementation translated those decisions into scripts and constraints, orchestrated verification and simulation, and organized evidence for review. The adaptive compactness trial was separately verified and saved 5.34% area. It remains experimental because its electrical qualification was preliminary. [Decision log](ENGINEERING_DECISION_LOG.md) · [Layout methodology](LAYOUT_DESIGN_GUIDELINES.md)

## Tools and reproducibility

The project uses SKY130A with Xschem, ngspice, Magic, KLayout, Netgen and Python under IIC-OSIC-TOOLS. The [reproducibility guide](release/REPRODUCIBILITY.md) pins the tool and PDK versions, provides the commands, and distinguishes what the public files support from what needs the local engineering archive. The [release artifact index](release/reference-c/README.md) lists the schematic, layout, extraction views, verification evidence and numerical results.

Results are simulations and configured physical checks. Magic does not resolve distributed resistance on `net1` and Vout in these decks. The independent geometry-based estimates are separate. Monte Carlo assumes fixed extracted parasitics. Density, fill and reliability depend on receiving-chip integration. The project has no silicon validation, foundry-qualified sign-off or guarantee of statistical yield or optimal compactness.

## Licensing and citation

See the [file-scope licensing map](LICENSE.md), [third-party notices](THIRD_PARTY_NOTICES.md), and [citation metadata](CITATION.cff).
