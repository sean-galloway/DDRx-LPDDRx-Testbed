# Claude Code guide: DDRx / LPDDRx Testbed

## The vault - read first

`vault/` is this repo's working memory.

- `vault/handbook/INDEX.md` - METHOD and project context. Start with
  `vault/handbook/project/project-overview.md`.
- `vault/tracking/INDEX.md` - WORK. Every task, bug and open question is one
  file under `vault/tracking/<area>/`. Never create a `TODO.md` or `TASKS.md`.
- Skills in `.claude/skills/` are signposts to handbook notes; method lives
  in the note. When you learn a durable lesson, add it to the handbook note,
  not to a skill or this file.

## Repo layout

| Path | What |
|---|---|
| `references/` | upstream Antmicro designs, read-only, at recorded commits (`rdimm-ddr5-tester` is a submodule) |
| `pcb-vendors/` | generated vendor order packages; regenerate with `scripts/build_vendor_packages.py` |
| `scripts/` | vendor-package and LCSC-matching scripts |
| `bin/` | `md_to_docx.py` (doc pipeline), `render_block_diagram.py` (diagrams), `check_task_ids.py` (tracker check), `kicad_strip_fills.py` (git filter: board zone fills are not committed; `--install` once per clone) |
| `docs/templates/` | the example document unit to copy for a new book |
| `DramTester-KU5P/` | the DDR and LPDDR platform designs (created by DramTester-KU5P TASK-001) |

: Repo layout

## Rules

- **Never edit `references/`.** Copy into the working design first, so the
  first commit of a working copy is the unmodified reference.
- **Deliverable documents go through the pipeline** (`doc-methods` skill):
  `--style` always, captioned figures/tables/waveforms, an Abbreviations table,
  no emojis.
- **Block diagrams follow the house style** (`block-diagrams` skill) and are
  rendered with `bin/render_block_diagram.py`.
- **Specs are not committed** (JEDEC and AMD licences; the repo is public).
  `vault/handbook/project/reference-library.md` says where they are locally.
- **Commit messages carry no attribution trailers.**
- **Name the user "the Micro Architect"** in docs, trackers and commits.
- **Verify a claim before writing it down**: a number in a note must be
  measurable from a named source (`vault/handbook/authoring/checkable-claims.md`).
