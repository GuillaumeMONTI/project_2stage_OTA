# Revision 0.6 final editorial record

Revision 0.5's editorial checklist documents the accepted prior review.
This record covers the nine follow-up changes. Figure and table
identifiers remain the same. The revised PDF has 60 pages. Printed pages 30 and 45–46 show the improved floorplan and gain-reconstruction pagination.

| Correction | Location and evidence |
|---|---|
| Original specifications and later objectives | Table 2 and its following paragraph distinguish the initial 1 MHz nominal objective at 2 pF from the 10 dB criterion used in historical A compensation/PVT and the approximately 3 mV at 3σ objective used in historical mismatch optimization. |
| Gain reconstruction and transconductance efficiency | Table 24 adds summed group \(g_m/\lvert I_D\rvert\) from the archived nominal C-RC unit operating points. The accompanying calculation gives 46.72 dB and 43.03 dB, for 89.75 dB versus the 90.13 dB simulation. The reduced small-signal assumptions and unexplained residual are explicit. |
| Configurable ideal Miller resistor | Figure 3 and the initial AC paragraph identify the configurable series element and the initial 0 Ω setting. |
| Historical offset legend | Figure 7 separates the distribution mean, the 3σ spread and the two mean ± 3σ endpoints. It uses the same archived 300 draws. The prior plot remains archived. |
| Current source symbols | Figure 20(c) uses standard arrow-marked sources oriented from each bias pin to ground. |
| Step amplitudes and scales | Figure 26 uses a common normalized vertical scale for the archived 10.00 mV unity-follower and 2.51 mV stress-fixture output steps. The traces were normalized independently using each archived rising edge's initial and final voltages. |
| Guide encoding and math | [Designer Review Guide](../DESIGNER_REVIEW_GUIDE.md) passes strict UTF-8 decoding. Plain parentheses and escaped closing dollars that prevented equation rendering were replaced by balanced inline math delimiters. |
| Pagination | Relaxed the chapter transition and landscape floorplan float placement. Kept the gain-reconstruction introduction and equations together. Figure sizes and the visual identity are retained. |
| Evidence and publication boundary | Appendix A and the [review build notes](REVIEW.md) identify ignored local evidence and the existing tracked published PDF. They list the release bundle and reproducibility items for the later repository audit. |

No new simulator or physical design jobs were performed. The accepted
Reference C, compact experiment, frozen evidence and published PDF
were preserved. Revision 0.6 closes report development at designer
review. Subsequent work is designer technical mastery and preparation
of the public repository, subject to separate direction.
