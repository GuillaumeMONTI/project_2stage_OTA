# Third-party notices

## SKY130 process data and generated views

Copyright 2020 SkyWater PDK Authors. [SKY130 Open Source PDK](https://github.com/google/skywater-pdk) is licensed under [Apache 2.0](LICENSES/Apache-2.0.txt). The accepted generated layout uses SKY130A device geometry and layer assignments. The exported simulation views use SKY130 primitive names and refer to externally installed models. Project geometry and connectivity were generated for this design. PDK-derived material retains its applicable upstream terms. See the [toolchain and PDK revision](release/REPRODUCIBILITY.md).

## Embedded fonts

- TeX Gyre Pagella 2.501, Heros 2.004 and Cursor 2.004 are supplied by the [TeX Gyre project](https://ctan.org/pkg/tex-gyre) under the GUST Font License. These fonts replace the legacy Palladio and Nimbus text programs. The map also substitutes Pagella for the legacy Palladio base glyphs referenced by Pazo's virtual fonts.
- The three historical Xschem PDFs embed modern URW Nimbus Sans 1.00 under the alias Helvetica. The published subsets match the glyph outlines of the installed font. The [URW Base35 license](https://github.com/ArtifexSoftware/urw-base35-fonts/blob/master/LICENSE) includes a PDF and PostScript embedding exception.
- Computer Modern and AMS glyph programs in the report are supplied by [AMSFonts](https://ctan.org/pkg/amsfonts) under the SIL Open Font License. Font terms remain separate from the document terms.
- [DejaVu](https://dejavu-fonts.github.io/License.html) glyph programs in plots retain the Bitstream Vera and applicable upstream notices.
- The report embeds Pazo Math and Pazo Math Italic by Diego Puga. [The upstream package](https://ctan.org/tex-archive/fonts/mathpazo) lists the GPL for the Type 1 font programs. The upstream README grants a specific exception for including the font programs in PDF and PostScript documents. The font programs retain their upstream terms.

## Candidate 3 pinned sources and notices

The installed SKY130A Ciel build uses [open_pdks at 1689ac3f](https://github.com/RTimothyEdwards/open_pdks/tree/1689ac3f2dc763876eaf967227c7dfe831b031ae). The pinned [primitive library at 403964dc](https://github.com/fossi-foundation/skywater-pdk-libs-sky130_fd_pr/tree/403964dc7f9cca5ec1a8cc7b4f2a6f532b781676) and open_pdks carry Apache 2.0 license texts. Copies of the pinned terms are in [upstream notices](LICENSES/upstream/). Native layout and extracted views contain project geometry, device references, and extracted network data. Installed PDK model programs, decks and standalone font binaries are not distributed. Magic's tool notice is included for tool attribution.

Both installed KLayout DRC decks identify their runsets as GPLv3 in the pinned headers. The original qualification deck is release 2024.2.11_01.09 and the supplemental header describes v1.0, 2020-10-04. The [open marker record](verification/drc/OPEN-MIM.md) retains hashes and the exact measured findings. Adapted rule source and the raw deck-populated reports remain in the local archive.

The font notices in [upstream notices](LICENSES/upstream/) record the TeX Gyre GUST Font License, DejaVu terms, URW Base35 PDF embedding exception, Diego Puga's Pazo Math document embedding exception, and AMSFonts 3.04 licensing. The embedded font programs retain those upstream terms. The document's CC BY license applies to project-authored content.
