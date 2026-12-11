---
name: doc-placement
description: What kind of documentation lives where in this repo - vault/handbook (method), vault/tracking (work), docs/ (deliverable books), references/ (upstream sources, read-only), beside-the-design README (a link, not a guide). Use before creating, moving or tidying any .md file.
---

# doc-placement

READ FIRST: `vault/handbook/authoring/doc-placement.md`.

- Method and lessons go in `vault/handbook/`; one topic per note.
- Work items go in `vault/tracking/<area>/` (see the `tasks` skill). Never a
  `TODO.md` or `TASKS.md` beside the design.
- Deliverable books (specs, review packages) are document units under the
  design's `docs/` directory, built with the pipeline (see `doc-methods`).
- `references/` holds upstream Antmicro sources at recorded commits. Never
  edit them; copy into the working design first.
- A README beside a design states what it is and links to the book and the
  tracker; it is not a second copy of either.
