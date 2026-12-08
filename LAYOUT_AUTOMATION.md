# AI-Assisted Analog IC Layout Automation

## Purpose and scope

This work extends the schematic-level SKY130A two-stage OTA project into physical implementation. The objective is to develop a reproducible analog layout methodology in which the circuit designer defines the electrical and physical design intent, and an AI coding agent translates that intent into executable placement, routing and verification procedures.

The goal is not to delegate analog design decisions to an AI model or to replace the physical-design verification tools. It is to reduce repetitive implementation work, explore layout alternatives and automate verification while retaining engineering control over matching, symmetry, wells, parasitics, area and electrical equivalence.

The OTA is the first application of this methodology. Reuse for other analog IPs, such as voltage references, DACs and ADCs, is a longer-term objective rather than a capability already demonstrated.

## Design environment

The development environment consists of an Ubuntu host, IIC-OSIC-TOOLS 2026.11 running in Docker, and the SKY130A open PDK. OpenAI Codex CLI runs on the host from the project repository. The host and container share the design directory, while the EDA software executes inside the container.

| Tool | Role |
| --- | --- |
| Xschem | Electrical schematic and reference SPICE netlist |
| ngspice | Schematic and extracted-circuit simulation |
| Magic / Tcl | PDK device generation, layout geometry and extraction |
| Python | Constraint processing, generation orchestration and quantitative checks |
| KLayout | GDS inspection, layer-aware visualization and independent applicable DRC checks |
| Netgen | LVS, including device-property comparison |
| Codex CLI | AI-assisted development, execution, debugging and iteration of the automation scripts |

A small host-side `iic-run` wrapper maps the current project directory into the Docker container and executes EDA commands there. This allows the local coding agent to use the same installed tools and files as the designer without duplicating the EDA installation. The existing graphical container must be running for this wrapper to work. A separate headless execution environment is a possible future improvement, not a completed feature.

The intended Git workflow separates layout development from the schematic reference using the `layout/automation` branch. Project-specific agent instructions are maintained in `AGENTS.md`. Permission controls remain in place; schematic changes, dependency installation and publication are subject to designer approval.

## Engineering workflow

1. Establish an electrical reference from the frozen schematic and its independently generated SPICE netlist.
2. Define the complete IP floorplan constraints, matching groups, device geometry, well domains, interfaces and routing priorities.
3. Generate technology-correct device geometry using the installed PDK generators. Calculate candidate group dimensions, routing access and spacing before committing to a floorplan.
4. Place the device groups within the top-cell floorplan, allowing their dimensions, orientation and position to be adjusted together within the specified constraints.
5. Generate local matching-sensitive interconnect and top-level interconnect, using technology-aware routing primitives and preserving the electrical reference.
6. Run physical verification and quantitative constraint checks. Correct failures by changing the generation inputs or implementation, not by weakening the verification criteria.
7. Extract parasitics and compare schematic-level and post-layout performance using consistent simulation conditions and model versions.

The designer reviews the results and decides which physical trade-offs are acceptable. A DRC/LVS pass is necessary, but it does not by itself establish good analog matching, low parasitics or electrical performance.

## Physical hierarchy and floorplanning policy

Software modularity and physical layout hierarchy are separate design decisions. Reusable functions for device arrays, guard rings, contacts, routing and verification do not require a separate physical layout cell for every matching group.

For a compact, single-block analog IP such as this OTA, the preferred physical implementation is one top-level layout cell. The PMOS differential pair, NMOS mirror, bias mirror, second-stage devices and compensation components are treated as placement and routing groups within that cell. PDK-generated primitive instances may remain hierarchical where useful and supported, but matching groups should not automatically become independent physical subcells with fixed boundaries and artificial ports.

Standalone matching cells are useful as development and qualification coupons. Their verified generation logic should be reused when assembling the real IP, rather than automatically importing the completed coupons as independent physical blocks. The IP-level floorplan controls group placement, well separation, guard-ring sharing, routing channels and pin access.

For a larger or genuinely hierarchical IP, such as a bandgap reference containing resistor arrays and functional subcircuits, selective physical hierarchy may be appropriate. In that case, top-level height, width, pin-access and routing budgets must be established before individual blocks are laid out. Local blocks are designed to meet these allocated envelopes and can be revised as the top-level floorplan evolves. Their interfaces and final interconnections are verified again at IP level.

The proposed floorplanning strategy is constraint-driven: hard requirements (electrical connectivity, device dimensions, PDK rules, maximum IP dimensions where specified, well isolation) must be satisfied; area, routing length, matching quality and sensitive-node parasitics are optimization objectives. A conflict or infeasible constraint set must be reported instead of silently relaxed. The designer sets the relative priorities where objectives compete.

## Repository organization

The existing schematic, simulation and report organization is retained. The current layout proof of concept introduced the following relevant files and directories:

```text
project_2stage_OTA/
├── AGENTS.md
├── dfii/                         # Schematic and testbenches
├── scripts/                      # Circuit simulation and analysis
├── layout/
│   ├── README.md
│   ├── constraints/
│   │   └── nmos_mirror.json
│   ├── technology/
│   │   └── sky130A_magic.json
│   ├── scripts/
│   │   ├── generate_mirror.py
│   │   └── mirror_magic.tcl
│   └── magic/                    # Initial layout experiments
├── report/                       # Technical report and selected figures
└── work/layout/                  # Local generated runs and tool outputs
```

This records the initial implementation, not an exhaustive listing of later audit utilities. The intended evolution is to consolidate the reusable device, placement, matching, well, routing and verification functions into shared modules, with a top-cell constraint file per IP. Technology-specific geometry and rules remain separate from circuit-specific requirements.

The automation should expose a single top-level generation entry point, with optional intermediate checkpoints for inspection and debugging. Verified deliverables and their generation sources should be version-controlled; large temporary outputs, scratch layouts and repeated verification runs remain under `work/` unless deliberately retained as selected evidence. The final physical file organization and entry point are still to be implemented.

## Qualification results: NMOS current mirror

The first practical milestone was a two-transistor current-mirror coupon derived from the OTA's NLOAD_0 and NLOAD_1 devices. Each transistor has W = 3.6 µm, L = 12 µm, one finger and one unit. The original implementation established automatic device generation, placement, connectivity, GDS export and extraction. Visual review then identified the need for a more compact physical implementation and clearer net visualization.

The revised implementation used two aligned devices with identical orientation, a shared grounded substrate guard ring, a common metal1 source rail and a shorter output route. The local automation agent reported the following results using the same comparison methodology for both versions:

| Metric | Initial coupon | Revised coupon |
| --- | ---: | ---: |
| GDS bounding-box dimensions | 15.060 × 13.590 µm | 13.885 × 10.450 µm |
| Bounding-box area | 204.665 µm² | 145.098 µm² |
| Device center spacing | 8.00 µm | 4.78 µm |
| Added out_s1 shunt + coupling capacitance | 0.907931 fF | 0.856158 fF |

The reported area reduction was approximately 29%, total routed-metal length decreased by approximately 38%, and extracted added out_s1 capacitance decreased by approximately 5.7%. The capacitance metric excludes intrinsic MOS capacitance and is not a full circuit post-layout simulation.

The revised coupon was reported to pass Magic full DRC, the enabled KLayout SKY130A FEOL/BEOL, off-grid and floating-metal checks, and Netgen LVS with a unique match and no property errors. Raw extraction confirmed two physical channels with the original geometry and terminal assignments. A separate negative-control LVS test using an intentionally incorrect reference width demonstrated that device-property discrepancies were detected.

A subsequent connectivity audit reported a continuous source rail, one continuous external substrate ring, and three distinct physical nets. Annotated previews and net highlighting were developed to complement the numerical reports. These results are for a standalone coupon and do not establish full-IP DRC, LVS, PEX or post-layout electrical performance. Context-dependent density, antenna, latch-up and other integration requirements remain to be addressed at the appropriate hierarchy level.

## AI-assisted design and verification discipline

The workflow distinguishes three roles: the designer defines and approves circuit and physical-design decisions; ChatGPT supports design reasoning, constraint definition, task specification and review; the local Codex agent implements and executes scripts in the EDA environment. The AI agent is used as an implementation partner, not as the source of truth for circuit or layout correctness. Engineering decisions are explicit, stored in human-readable constraints and reviewed against actual tool outputs. The schematic is preserved unless an electrical modification is approved. A proposed common-centroid pattern, dummy strategy, routing change or geometry adjustment must be assessed against its electrical and physical consequences.

The first coupon illustrates the iterative methodology: generate, verify, inspect, identify a physical-quality issue, revise, measure and verify again. The initial result was not accepted solely because DRC and LVS passed. This distinction between verification compliance and analog design quality is central to the workflow.

The intended acceptance criteria for a complete IP include applicable DRC and LVS passes, device-property and raw-device checks, correct well/bulk connectivity, geometric matching checks, routed-net continuity, accessible pins, quantitative area and parasitic measurements, and post-layout electrical characterization. Any unverified or context-dependent checks must be identified explicitly.

The current routing implementation is a topology-specific proof of concept. A generalized, constraint-driven top-level placement and routing engine, hierarchical block budgeting for larger IPs, and full OTA post-layout verification remain development milestones. Existing routing backends may be evaluated and adopted where they satisfy the required constraints; their suitability has not yet been established.
