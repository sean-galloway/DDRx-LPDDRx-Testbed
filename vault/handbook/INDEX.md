---
title: DDRx / LPDDRx Testbed handbook
summary: The repo's working memory - project context, reference provenance, documentation method. Start here.
---

# Handbook

Atomic notes, one topic each. Indexes are navigation only; content lives in
notes. Several authoring notes were copied from RTLDesignSherpa on 2026-12-09
and say so at the top; a `[[link]]` with no note here resolves in that repo.

## Areas

- [project/](project/INDEX.md) - what this project is building, the decisions
  already settled, the upstream reference designs and the spec library
- [authoring/](authoring/INDEX.md) - documentation practice: the PDF pipeline,
  diagram house style, where docs live, commit messages
- [fpga/](fpga/INDEX.md) - FPGA and PHY bring-up notes
- [board/](board/INDEX.md) - the KiCad working copy: version, traps, ERC/DRC baseline

## Skills

- [[skills]] - every `.claude/skills/` signpost and the note it points at.

## House rules for the handbook itself

- One topic per note; link, never duplicate.
- Every note has title/summary frontmatter.
- A lesson earned by a real failure names the failure.
- No emojis (notes get quoted into pipeline documents).
- Name the user "the Micro Architect" in notes, trackers and documents.
