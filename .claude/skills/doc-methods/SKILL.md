---
name: doc-methods
description: The house documentation pipeline - bin/md_to_docx.py with --style, caption-encoded List of Figures/Tables/Waveforms, document units, title pages, the generate script. Use before writing, building or restructuring any deliverable document (DDR and LPDDR platform specs, review packages).
---

# doc-methods

READ FIRST: `vault/handbook/authoring/doc-generation.md` (mechanics) and
`vault/handbook/authoring/doc-pipeline.md` (decisions and traps). This skill is
a signpost; method lives in those notes.

Essentials:
- Install once: `pip install -r requirements.txt`, plus pandoc, LibreOffice,
  graphviz, wavedrom-cli, rsvg-convert, ImageMagick (README "Doc pipeline").
- Start a book by copying `docs/templates/example_doc/` and
  `docs/templates/generate_example_pdf.sh`; change DOC, REV, the output name
  and the `title_page` block only.
- Always pass `--style`: it routes the PDF through LibreOffice. The lists come
  from the styles YAML `lists:` block, never from `--lof/--lot/--low`.
- Caption everything: `### Figure C.N: ...`, `#### Waveform C.N: ...`, and a
  `: Caption` line under every table. Markdown references `.png`, never `.svg`.
- Every deliverable carries an Abbreviations table in its front matter.
- No emojis in pipeline documents.
- Verify: `pdftotext <Name>.pdf - | grep -iE "list of (tables|figures|waveforms)"`.

When you learn a durable lesson, add it to the handbook note, not here.
