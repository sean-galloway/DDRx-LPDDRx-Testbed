---
name: references
description: The Antmicro upstream designs this project derives from (RDIMM DDR5 Tester rev 2.x, LPDDR4 Test Board, LPDDR4 and DDR5 testbeds), where each lives, its commit, and the specs and vendor documents the platform work needs. Use before reading, comparing against, or copying from an upstream design, or when a task needs a datasheet or JEDEC spec.
---

# references

READ FIRST: `vault/handbook/project/reference-designs.md` (provenance table and
what each board is) and `vault/handbook/project/reference-library.md` (specs
on hand and still missing).

- `references/` is read-only upstream. The working design is a copy at a
  recorded commit (DramTester-KU5P TASK-001), so every later change is a diff.
- `references/rdimm-ddr5-tester/` is a git submodule at the recorded commit;
  run `git submodule update --init` after cloning.
- Apache-2.0: keep each upstream LICENSE, and credit Antmicro in any derived
  design's README.
