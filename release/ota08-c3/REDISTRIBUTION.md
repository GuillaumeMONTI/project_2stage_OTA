# Candidate 3 source and upstream terms

The [license map](LICENSE.md) assigns project-authored hardware to CERN-OHL-P-2.0, authored software to MIT, and authored reports and datasets to CC BY 4.0, to the extent the project author holds the rights. Mixed files retain applicable upstream terms. [Third-party notices](THIRD_PARTY_NOTICES.md) and the bundled [upstream texts](LICENSES/upstream/) give the source and font record.

| Material | Scope and source availability |
|---|---|
| Project-authored schematic, MAG/GDS, connectivity and extracted views | Hardware source is in design/. Exact design views retain their identities. The installed PDK is external, pinned in the reproduction guide, and upstream primitive material retains its applicable terms. |
| Fixture templates and LVS references | Embedded circuit and authored fixtures follow the hardware scope. Authored software scaffolding follows MIT. External PDK models, parameter files, decks and libraries retain their own terms. |
| Report, report sources, rendered layout, plots, datasets and descriptive logs | Project-authored material follows CC BY 4.0. Embedded font permissions and upstream inputs remain separate. The web layout PNG is converted from the frozen Candidate 3 overview PDF. |
| DRC measurements and annotated masks | Project evidence retains measured coordinates, marker identities and deck hashes. The adapted checker, raw deck-populated marker databases and verbose KLayout logs remain in the local archive pending a separate upstream terms review. |

Upstream decks, model files and standalone font binaries are outside this distribution. Source location for the project hardware is the versioned release/ota08-c3/design/ tree in this repository. Measurements and derived views identify their exact frozen GDS and selected extraction. The hardware source, hashes, gate data and instructions are bundled together.
