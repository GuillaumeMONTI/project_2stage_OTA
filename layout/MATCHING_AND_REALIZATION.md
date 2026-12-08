# Matching intent and logical-to-physical realization

## Phase I · Designer-authored Xschem matching annotations

The designer identifies which instances match. The layout flow chooses unit placement, symmetry, interdigitation, dummies, well and guard strategy and paired routing, subject to designer approval. Equal W/L is neither required nor sufficient for declaring a matching relationship.

Xschem 3.4.8RC file format 1.3 uses a graphical `B` record with a layer, corners and a property string, a `T` text record with a coordinate and property string, and a `C` instance with a symbol, anchor, orientation and properties. This convention uses layer 4, a `match_id` property, and a visible comment with the same stable ID. A versioned JSON sidecar stores authoritative ordered members, priority, optional intended ratio, and requirements. A `proposed_box` only seeds a drawing and is excluded from membership authority. The installed documentation was checked against the public specification. [Xschem developer documentation](https://xschem.sourceforge.io/stefan/xschem_man/developer_info.html)

```text
B 4 300 -409 680 -295 {match_id=PDIFF}
T {MATCH PDIFF | HIGH MATCHING | ratio=1:1 | common centroid; balanced input and source access} 305 -404 0 0 0.22 0.22 {}
```

Priority is `HIGH MATCHING`, `TO BE MATCHED`, `RATIO MATCHING` or `FUNCTIONAL`. `FUNCTIONAL` is an explicit grouping without a matching constraint and may contain a single member. Ratio order follows the sidecar member list. Notes repeat the sidecar requirements. Keep the comment anchor and all intended electrical-device instance anchors strictly inside the rectangle. Instances whose anchors touch its boundary require review. The convention uses instance anchors and the exported electrical inventory, so nearby wires, symbol-pin annotations and device drawing extents are not counted. Strict top-level groups are disjoint. Hierarchical groups, embedded symbols and intentional overlap need a future explicit relation grammar. The current electrical adapter reads standalone Xschem SKY130 primitive decks and fails on unsupported electrical records outside its scope.

Moving a symbol out of its group, moving another symbol inside, deleting or renaming an instance, overlapping rectangles, or changing the annotation to disagree with persistent intent fails reconciliation. The script never updates the membership file from the drawing. Resolve discrepancies by editing the diagram or by explicitly approving a sidecar revision.

Generate the OTA proposal and compare fresh exports:

```bash
/home/guillaume/eda/bin/iic-run python3 -B layout/scripts/xschem_matching.py \
    layout/constraints/ota_matching.json --propose-ota
```

For another compatible schematic, pass `--schematic`, `--spice` and `--output` with its approved sidecar path. Review the JSON manifest for graphical and authoritative membership, schematic positions and symbols, and exported model, pin-ordered connectivity and device parameters. A proposed copy preserves the sibling symbol, which Xschem uses for the top-level pin order. Qualification compares the two complete fresh decks after excluding only the source-path banner. Preserve that comparison whenever annotations are revised. The OTA qualification also checked the save round trip and negative reconciliation cases. [Qualification record](../work/layout/matching/ota-vjq5tlvw/verification.json)

## Phase II · Topology proposals and LLM assistance

The first deterministic recognizer traces pin-ordered MOS connectivity, model, W/L, fingers and multiplicity. It looks for a diode reference with shared gate/source/bulk and comparable unit geometry, or a differential pair with shared internal source and bulk, two external gate nets, distinct drains and equal units. The resulting integer ratios describe unit counts under the common-geometry assumption. They do not predict branch current across bias or PVT. Each proposal includes members, topology, ratio, evidence, engineering reason, physical suggestions, confidence and unresolved ambiguities. The manifest reports matching, conflicting and uncorroborated designer groups. Any new proposal is a review item.

Next qualify hierarchical deterministic graph matching and LLM-assisted review against separate regression circuits. Add recognition for cascodes, symmetric differential paths, resistor dividers and strings, weighted DACs, capacitor arrays and other repeated structures. Feed explicit pin roles, hierarchy, model and dimensional data, multiplicity, functional relationships and existing annotations into the analysis. Record alternatives and ambiguous ports or bias roles. The LLM can explain candidates and propose a rectangle plus sidecar patch. Applying that patch requires designer approval, regenerated SPICE comparison and regression checks. Designer intent takes precedence. [ALIGN methodology](https://arxiv.org/abs/2008.10682) · [Hierarchical symmetry recognition](https://arxiv.org/abs/2010.00051)

## Logical resistor and physical realization contract

A logical instance retains the parent identity, model intent, external terminals, bulk domain, value, ratio, and tolerance even when the approved physical network contains several extracted devices. Use a straight primitive, native PDK fold or serpentine, automatically connected array of named same-PDK resistor units, or explicit series/parallel segments as permitted by the process. Prefer the native PCell when it provides a qualified single-instance representation and exact external-terminal semantics. A physical snake extracting as one model device is distinct from a network of several contacted unit models. Give every explicit segment a unique physical ID.

The [reusable policy](constraints/analog_realization_policy.json) lists supported realization intents and release gates. A realization manifest must contain:

- The source schematic hash, logical hierarchical path, model, external terminal order, body domain and electrical target/tolerances.
- Realization type, PDK generator and version, requested versus effective W/L, placement, orientation, contacted ends, group assignment and mapping from each expected extracted device to the logical parent.
- An explicit association network with segment IDs, terminal-to-net mapping and invented internal node names. For a native fold record bends and requested segment dimensions separately from the extracted model W/L.
- Value and ratio checks for each branch and for the network, together with independent device-property and terminal audits. Use a derived reference describing the approved physical expansion, preserve the original functional deck, and require every extracted segment and node. Keep raw extraction. Reductions must never hide an unexpected device, segment, open, short or wrong bulk tie.
- PDK model or testbench results for contact and end resistance, bend corrections, noise, substrate capacitance and inter-segment coupling. A DC equivalent value is insufficient to qualify distributed or noise behavior.

The native SKY130 RMILLER snake coupon is a measured single-extracted-device proposal; explicit arrays and associative layout generation are roadmap work. See the [decision and evidence](../ENGINEERING_DECISION_LOG.md#pd-16--logical-device-and-physical-realization) and [equation register](../EQUATION_REGISTER.md).

## Segmentation co-optimization roadmap

After the minimal matching workflow, add proposal-only segmentation search for related resistor branches together. Enumerate a common grid-legal unit W/L and integer series/parallel counts, preserve absolute resistances and target ratios within explicit tolerances, and evaluate matrix dimensions, matched first and higher spatial moments where required, aspect, dummy overhead, shared guards and taps, routing access, extracted parasitics and the allocated IP envelope. Evaluate a candidate association using the installed PDK model once per unit, including its contacts; a change in contact count can change branch ratio. A first-order example preserves 1350 ideal squares by replacing 135 series units of W/L = 1/10 µm with 144 units of W/L = 1/9.375 µm, enabling a 12×12 grid. This arithmetic assumes unchanged sheet resistance and zero end resistance, and the proposed length must be checked on the actual manufacturing grid. Use EQ-04 and EQ-11 in the equation register.

For MOS, propose alternative unit widths, multiplicities and fingers only where allowed. Verify effective geometry, bias, loading, junction and gate resistance/capacitance, noise, mismatch, stress and PVT response using actual model-backed identical benches. Total width alone does not ensure equivalence. Feedback must contain original and proposed unit and total geometry, branch counts and associations, expected electrical variation, footprint, matching/gradient benefits, dummy and routing costs, risks and the required requalification. Preserve the existing schematic and obtain explicit approval before implementing changes.

The OTA release does not depend on broader topology recognition or automatic segmentation. Keep the current active geometry frozen, complete the approved floorplan and verification in parallel with separate research regressions, and require separate approval for proposed passive geometry changes.
