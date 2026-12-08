# Final standalone OTA report review

Run these commands from Ubuntu. The local review build uses pdfLaTeX
and Biber and writes intermediate files and the PDF under `work/`.

```bash
cd /home/guillaume/eda/designs/project_2stage_OTA
bash report/build-review.sh
xdg-open work/report-final-review/report_project_2stage_OTA.pdf
```

The acceptance record is [FINAL_ACCEPTANCE.md](../FINAL_ACCEPTANCE.md).
For the verified physical route, preview commands and characterization
artifacts, see the [final inspection record](../work/post-layout/final-statistical/INSPECT.md).
The [deterministic review](../work/post-layout/final-statistical/DETERMINISTIC_REVIEW.md),
[statistical review](../work/post-layout/final-statistical/FINAL_REVIEW.md)
and [follower waiver study](../work/post-layout/reference-C-acceptance/REVIEW.md)
retain condition-level results and fixture definitions.
Physical and circuit design rationale is preserved in the
[decision log](../ENGINEERING_DECISION_LOG.md), and equations and their
validity limits are indexed in the [equation register](../EQUATION_REGISTER.md).

Source figures selected for the PDF are staged in `figures/final/`.
Their original work paths and hashes are in
[the release figure manifest](../release/report-figures.json).
The saved inventory and deterministic CSVs supply the generated
parasitic tables and the PVT panel. The CAD archives and published
PDF remain separate from the review build.

The final schematic figure uses outlined matching rectangles for PDF
legibility. Its wiring, device symbols and labels come from the
standalone Xschem export of the approved C schematic.

Revision 0.4 adds the bounded adaptive floorplanning investigation and
its measurement-scope comparison. The exported GDS figure uses a
common physical scale. The planning panel uses the saved planning
envelopes. Regenerate those two figures if needed with
`/home/guillaume/eda/bin/iic-run python3 report/build_adaptive_figures.py`.
This reads saved GDS and JSON and writes report figures only.

Use the [designer review guide](../DESIGNER_REVIEW_GUIDE.md) for the
review sequence and knowledge check. The compact implementation
remains experimental.

Revision 0.5 replaces dense plots with selected numerical tables and
archived-data plots, and documents the actual bench connections.
See [the correction checklist](EDITORIAL_CORRECTIONS.md) for a
revision-0.4 figure map and rendered-page verification. Historical
figure files and simulation data are retained.

### Publication audit handoff

The review build and raw evidence under `work/` are local and ignored by
Git. They are outside the current public release. The existing published
PDF is still the tracked release artifact. The revised PDF, new source
and figure assets require a separate release decision.

A later repository audit should compare the intended public artifact
list against a clean checkout. In particular, account for the final
GDS and netlist, physical audit and extraction files, accepted
performance and waiver summaries, figure-regeneration inputs, sample
metadata, PDK and tool provenance, and build and verification
instructions. Decide which will be distributed, retained locally or
linked as separate datasets. No public bundle or clean-checkout
reproducibility claim has been made in this review.
