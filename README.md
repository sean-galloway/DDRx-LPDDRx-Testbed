# DDRx / LPDDRx Testbed Project

Open-hardware memory testbeds for every standard in the DDR2/LPDDR2 to
DDR5/LPDDR5 span, built on Antmicro's open-hardware DRAM testers (Apache-2.0).

Two strands:

1. **Antmicro reference boards, as designed.** We are having three made:
   - `lpddr4-test-board`: Kintex-7 LPDDR4 test mainboard
   - `lpddr4-testbed`: LPDDR4 SO-DIMM-form-factor testbed
   - `ddr5-testbed`: DDR5 SO-DIMM-form-factor testbed

   The order packages are in [pcb-vendors/](pcb-vendors/README.md), with the
   order specs and how to regenerate them with
   `scripts/build_vendor_packages.py`.
2. **DramTester-KU5P carrier.** A rework of Antmicro's RDIMM DDR5 Tester
   rev 2.x around a Kintex UltraScale+ XCKU5P-FFVB676, taking swappable
   testbeds so one carrier covers DDR2, DDR3, DDR4, DDR5 and LPDDR2/3/4, with
   side-band ECC lanes for DDR4 (72-bit) and DDR5 (2 x 40-bit). Plan and
   decisions: [project overview](vault/handbook/project/project-overview.md);
   work: [DramTester-KU5P tracker](vault/tracking/DramTester-KU5P/INDEX.md).

New testbeds for the generations Antmicro does not cover (DDR2, DDR3,
LPDDR2, LPDDR3, DDR4 component) are filed as tasks when started
(DramTester-KU5P TASK-007). The earlier LPDDR2/LPDDR3 testbed plan for the
LPDDR4 Test Board is in
[vault/handbook/project/lpddr2-lpddr3-testbeds.md](vault/handbook/project/lpddr2-lpddr3-testbeds.md).

## Layout

| Path | What |
|---|---|
| [vault/](vault/INDEX.md) | handbook (method, project context, reference provenance) and tracker (tasks, bugs, issues) |
| `references/` | upstream Antmicro designs, read-only; provenance in [reference-designs](vault/handbook/project/reference-designs.md) |
| `pcb-vendors/` | vendor order packages (PCBWay, MacroFab) |
| `scripts/` | vendor-package builder and LCSC matcher |
| `bin/` | doc pipeline, block-diagram renderer, tracker checker |
| `docs/templates/` | example document unit to copy for a new book |

: Repository layout

## Getting started

```bash
git clone --recurse-submodules https://github.com/sean-galloway/DDRx-LPDDRx-Testbed.git
# or, in an existing clone:
git submodule update --init

python3 -m venv .venv && . .venv/bin/activate
pip install -r requirements.txt
```

`references/rdimm-ddr5-tester` is a git submodule pinned to the upstream
commit the carrier derives from. Its history is about 1 GB, so clone with
`--recurse-submodules` only if you need it.

## Doc pipeline

Specs and review packages are Markdown document units built into styled DOCX
and PDF by `bin/md_to_docx.py`. To start a book, copy
`docs/templates/example_doc/` and `docs/templates/generate_example_pdf.sh`,
then run the script. How it works is in
[vault/handbook/authoring/doc-generation.md](vault/handbook/authoring/doc-generation.md).

Beyond `requirements.txt`, the pipeline needs:

| Tool | Used for | Install (Ubuntu) |
|---|---|---|
| pandoc | Markdown to DOCX | `apt install pandoc` |
| LibreOffice (`soffice`) | DOCX to PDF, table of contents | `apt install libreoffice` |
| graphviz (`dot`) | block diagrams | `apt install graphviz` |
| wavedrom-cli | timing diagrams | `npm install -g wavedrom-cli` |
| rsvg-convert | SVG to PNG | `apt install librsvg2-bin` |
| ImageMagick (`convert`) | PNG palette encoding | `apt install imagemagick` |
| mermaid-cli (`mmdc`), optional | mermaid diagrams | `npm install -g @mermaid-js/mermaid-cli` |
| Noto fonts | PDF fonts | `apt install fonts-noto` |

: Doc-pipeline toolchain

## Tracking

Tasks, bugs and open questions live in `vault/tracking/<area>/`, one file per
item. Check the tracker with `python3 bin/check_task_ids.py`; the convention
is in [vault/tracking/INDEX.md](vault/tracking/INDEX.md).

## License

Apache-2.0 ([LICENSE](LICENSE)). The designs under `references/` are
Antmicro's, also Apache-2.0; each keeps its own LICENSE.
