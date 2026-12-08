# Revision 0.5 correction checklist

Locations below use the printed report page numbers. In the 61-page
review PDF, add three to the numbered body pages to obtain the PDF
viewer page index. Figure numbers in the first column are from the
reviewed 60-page revision 0.4.

## Figure corrections

| Revision 0.4 request | Status | Revision 0.5 evidence |
|---|---|---|
| Fig. 2 — clean conceptual OTA, no placeholder dimensions or values | Done | Fig. 2, p. 4. Symbolic series Miller branch and two gain stages. |
| Fig. 9 — substantially enlarge | Done | Fig. 9, p. 31. Corrected source viewport and full-width rendering. |
| Fig. 10 — substantially enlarge | Done | Fig. 10, p. 32. Corrected source viewport and enlarged portrait rendering. |
| Fig. 11 — readable matrix, active/dummy IDs and bulk domains | Done | Fig. 11, p. 33. Relative placement patterns with a legend and separate bulk domain labels. |
| Figs. 12–16 — consolidate and preserve readability | Done | Figs. 12–13, pp. 35–36. Four labeled routing views on one page, plus unused-area map. |
| Figs. 17–19 — retain adaptive study | Done | Figs. 14–16 and Sec. 7.7, pp. 37–39. Same-scale planning and exported geometry comparisons. |
| Fig. 20 — eliminate overlapping annotations | Done | Fig. 17, p. 40. Retained actual circuit export and outlines. Moved instruction text to surrounding report and matching-site panel. |
| Fig. 21 — numerical coupling table | Done | Tables 19–20, p. 42. Logical-net pairs and sensitive-node loading. Old heatmap stays in the archive. |
| Fig. 23 — gain and phase | Done | Fig. 21, p. 47. Saved nominal traces at 2 and 4 pF. |
| Fig. 24 — GM / PM min/max by load | Done | Fig. 22, p. 48. Extrema of all 45 PVT results at each of nine loads. |
| Fig. 25 — retain PSRR response | Done | Fig. 23, p. 48. |
| Fig. 26 — numerical PSRR sensitivity table | Done | Table 25, p. 49. Individual and grouped changes across bias assumptions. |
| Fig. 27 — retain GM, PM, UGF versus RMILLER; remove fitted poles/zeros | Done | Fig. 24, p. 50. Three panels retained; fitted-root panel absent. |
| Figs. 28 and 29 — remove both from main PDF | Done | Old compensation heatmaps and multidimensional trade-off scatter are absent. One iteration table replaces both, Table 27, p. 50. |
| Fig. 30 — prediction versus fresh extraction table | Done | Table 28, p. 50. |
| Fig. 31 — enlarge selected distributions and align load | Done | Fig. 25, p. 52. Offset, UGF, PM and GM at the 4 pF condition used in Table 29, p. 51. |
| Fig. 32 — remove dense statistical trend figure from main PDF | Done | Absent. Archived voltage/temperature figure retained with the data. |
| Fig. 33 — GM violation rates by voltage | Done | Table 30, p. 51. Counts and percentages for 1.62, 1.80 and 1.98 V. |
| Fig. 34 — separate follower and external stress, remove duplicate legend entries, correct caption | Done | Fig. 26, p. 54. Distinct panels, labels and final-value references for the two saved traces. |

## Other corrections

| Requested correction | Status | Revision 0.5 evidence |
|---|---|---|
| Actual open-loop AC bench and separate DC/AC explanation | Done | Fig. 19(a), p. 44, and Sec. 9.1, p. 43. |
| Unity-gain transient and PSRR circuits | Done | Fig. 19(b,c), p. 44. Large and small steps; supply and signal AC drives. |
| Offset and integrated-noise circuits | Done | Figs. 19(d) and 20(a), pp. 44–45, and Sec. 9.1. |
| External feedback stress and voltage-return probe | Done | Fig. 20(b), p. 45, and Fig. 26, p. 54. |
| Ideal and finite bias-source models | Done | Fig. 20(c), p. 45. Fixed and tracking references distinguished. |
| External common-mode voltage versus internal VCM | Done | Historical headroom analysis, Sec. 6.3, p. 24; matching diagram, p. 33. |
| Scope of ideal bias assumptions | Done | Sec. 2.4, p. 4, fixtures pp. 43–45, and sensitivity Table 25. |
| Identify historical A, Reference C and experimental results | Done | Historical sections, circuit and MC captions, Secs. 7.7, 8–11 and performance summary. |
| Define UGF, GBW, PM, GM | Done | Sec. 2, pp. 3–4, and Sec. 9.1, p. 43. |
| Final operating point and unavailable values | Done | Table 24, p. 46, and accompanying text. Internal RC scalar aliases are explicitly unavailable. Unit-level operating points are reported from the archive. No full-envelope transistor-region table has been inferred. |
| Aggregate parasitic coupling and sensitive loading | Done | Tables 19–20 and the surrounding text, p. 42. |
| Explain large substrate branch resistance | Done | Sec. 8, pp. 41–42. Separates branch elements from pin-to-pin resistance and supply IR drop. |
| Align statistical plot and table | Done | Table 29 and Fig. 25, pp. 51–52, use the same nominal 4 pF population. |
| Original 3 mV at 3 sigma offset objective and nominal versus worst | Done | First-page summary, Sec. 11, pp. 53–54, and [acceptance record](../FINAL_ACCEPTANCE.md). Objective explicitly unmet. |
| Extend first-page summary and distinguish evidence scopes | Done | Table 1, p. 1. Includes nominal power, Iq, gain, UGF, PM, GM, follower output, bandwidth, slew, settling, noise, PSRR and MC offset. Passive values, footprint and verification are stated above it. PVT minima and statistical extrema are separately labeled, and selected-corner tests are bounded to their executed scope. |
| End-to-end methodology before conclusion, including feedback and designer gates | Done | Sec. 12, Fig. 27 and Tables 33–34, pp. 55–56. |
| Technical learning guide with equations, values, evidence limits and worked interview questions | Done | [Designer Review Guide](../DESIGNER_REVIEW_GUIDE.md), technical lessons and worked questions. |
| Figure-by-figure interpretation | Done | [Designer Review Guide](../DESIGNER_REVIEW_GUIDE.md), table covering Figs. 1–27. |
| Compile and inspect rendered pages | Done | Inspected actual PDF panels covering the first-page summary, conceptual and measurement schematics, figures 9–12 and 17, and the electrical, statistical and workflow replacements. |
| Verify removal and preserve archives | Done | Visually checked the replacement electrical and statistical pages. The compiled input list contains no compensation heatmaps, Pareto plot, dense statistical trend figure or parasitic heatmap. Saved files and datasets remain intact. |
| Preserve approved implementation and published PDF | Done | Archived frozen-input and published-PDF hashes verified. No simulations, CAD changes, promotion, commit or push. |

## Remaining evidence limits

The report explicitly retains incomplete distributed resistance on
`net1` and Vout, the distinction between estimated and extracted
parasitics, fixed-parasitic Monte Carlo, application-specific feedback
and bias assumptions, and chip-level density and lifetime reliability work.
These are technical evidence limits rather than missing editorial corrections.
