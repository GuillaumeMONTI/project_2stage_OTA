# Report font and figure policy

Use TeX Gyre Pagella 2.501, Heros 2.004 and Cursor 2.004 for the report. The revision 0.6 publication build used the TeX Gyre Debian package `20180621-6`. These Type 1 programs are available under the GUST Font License, based on the LaTeX Project Public License. Pazo Math 1.003 retains its original math-specific glyphs and metrics. The template's local pdfTeX map selects modern Pagella glyph programs for the legacy Palladio base references in Pazo's virtual fonts. AMSFonts supply the remaining Computer Modern and AMS symbols.

Inspect each imported PDF with `pdffonts` and check EPS sources for font resources before publication. Verify font program provenance and the applicable document-embedding permission. A PDF font name alone is insufficient. The three historical Xschem PDFs use URW Nimbus Sans in CFF subsets labeled Helvetica. Every non-.notdef outline in those subsets matched the installed Nimbus Sans 1.00 from `fonts-urw-base35 20200910-8`. The EPS sources refer to standard PostScript font names without including font programs. The other vector figures use DejaVu Sans glyphs in Matplotlib exports. See the [third-party notices](../../THIRD_PARTY_NOTICES.md).

For future reports, inspect the final `pdffonts` inventory and the LaTeX recorder's `.fls` inputs. Use only fonts with verified provenance and document-embedding terms, including in imported figures. Render and inspect the resulting pages for missing glyphs, clipping and layout changes. Retain the report checksum and font inventory with the release. Install fonts through the build environment.

Revision 0.6 retains the technical text, figures, tables and 60-page organization. Only the font programs and the resulting typesetting changed. The publication build completed without font, missing-character or overfull-box warnings.

```bash
bash report/build-review.sh
pdffonts work/report-final-review/report_project_2stage_OTA.pdf
sha256sum -c report/report_project_2stage_OTA.pdf.sha256
```
