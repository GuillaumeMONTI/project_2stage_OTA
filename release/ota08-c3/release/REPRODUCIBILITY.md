# Candidate 3 reproducibility

From the package root, run these offline checks:

    sha256sum -c SHA256SUMS
    python3 reproduce/verify_saved.py

The checker uses the standard library of Python 3.11 or newer (required for hashlib.file_digest) to audit the saved coverage, electrical gates, signed drain headroom and model margin, both offset pools, and follower records. Stage 3A also checked the archived bench bodies against the selected RC deck and verified their saved output hashes. Full per-attempt simulator logs, raw waveform files and scheduler state remain in the local archive. The exported MC output-hash index identifies those archived files.

[Frozen schematic and netlist](../design/schematic/), [GDS and native Magic layout](../design/layout/), and [three extracted views](../design/extraction/) are byte-identical copies. [Fixture templates](../reproduce/fixtures/) preserve representative archived benches with external model paths tokenized. The [fixture register](../reproduce/fixture-register.json) records original bench hashes and external include names. Replace @SKY130A_ROOT@ with the installed SKY130A root in scratch copies. The templates embed the circuit and use relative output filenames. No templates were executed during preflight.

The environment was IIC-OSIC-TOOLS 2026.11 and SKY130A Ciel revision 1689ac3f2dc763876eaf967227c7dfe831b031ae. Recorded versions are Xschem 3.4.8RC, Magic 8.3.706, KLayout 0.30.14, Netgen 1.5.332, ngspice 47 and Python 3.12.3. Xschem symbols, PDK models, parameter files, layer maps, rule decks and Netgen setup remain external. Full clean-room simulation replay and physical regeneration have not been verified. The archival full campaign, physical generation and exact plot regeneration still require the local headroom helper checkout, the raw trace cache and the author’s orchestration and launcher. The export supports reanalysis of complete saved OP and endpoint tables and inspection of representative fixtures.

The [open DRC record](../verification/drc/OPEN-MIM.md) contains measured marker coordinates, mask imagery, deck identities and the archived evidence boundary. The adapted checker and raw deck-populated reports remain in the local archive.

## Report sources

Build the staged source with pdfLaTeX, Biber, TikZ/circuitikz, siunitx and the TeX Gyre, Pazo and AMS packages required by the [font policy](../report/source/FONT_POLICY.md).

    export OTA_REPORT_OUTPUT="$(pwd)/report-rebuild"
    bash report/source/build-review.sh

The LaTeX source uses bundled figure and table inputs. PDF metadata and toolchain differences can change the rebuilt hash. The exact frozen [Stage 2H checkpoint](../report/report_project_2stage_OTA.pdf) keeps its archival status text and its verifier identity. The separate [public engineering report](../report/OTA08-C3_public.pdf) adds publication status only. Apply the [status patch](../report/PUBLIC-STATUS.patch) to a scratch source copy from the repository root with patch -p1, then build that copy to reproduce the public wording.
