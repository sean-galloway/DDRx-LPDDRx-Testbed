# TASK-001: import the Antmicro reference designs with their provenance

**Priority:** P1
**Status:** closed
**Owner:** TBD

Filed 2026-12-06 at the Micro Architect's request (area created the same day; see the area INDEX for the decisions settled at creation).

Bring the Antmicro sources the carrier is derived from into the repo, read-only, so every later change is a diff against a known revision.

Scope:

- Repositories: `antmicro/ddr5-tester` (RDIMM DDR5 Tester, rev 2.x with the XCAU25P-2FFVB676I), the LPDDR4 Test Board, and the LPDDR4 and DDR5 testbeds (`antmicro/lpddr4-testbed`, `antmicro/ddr5-testbed`). Record each one's commit hash and board revision.
- Licence: the designs are Apache 2.0. Keep the LICENSE and NOTICE files and record the attribution in the area README.
- Placement: decide between a vendored copy under `references/` and git submodules. Measure the size first; KiCad projects with 3D models can be large.
- Our working copy (the one TASK-004/005 edit) goes in `DramTester-KU5P/kicad/`, copied from the reference at the recorded hash, never edited in `references/`.

State on 2026-12-09 (when this tracker moved to the DDRx-LPDDRx-Testbed repo):

| Source | Where | Commit | Notes |
|---|---|---|---|
| `antmicro/rdimm-ddr5-tester` (rev 2.x, XCAU25P) | `references/rdimm-ddr5-tester/` (git submodule) | `6bd4857` (`rev.1.0.1-production-184`) | full KiCad 9 sources; the clone is 1.1 GB with history, 0.1 GB checked out |
| `antmicro/lpddr4-test-board` | fab outputs only in `references/lpddr4-test-board/` | `5c8b5d3` | KiCad sources are outside this repo |
| `antmicro/lpddr4-testbed` | fab outputs only in `references/lpddr4-testbed/` | `93e67cf` | KiCad sources are outside this repo |
| `antmicro/ddr5-testbed` | fab outputs only in `references/ddr5-testbed/` | `5db9286` | KiCad sources are outside this repo |

The rdimm tester's `.kicad_pcb` reports KiCad 9.0 (`version 20241229`); the other three still need their KiCad version recorded.
- Record the KiCad version the sources need and pin it for the area.

Done when: the reference sources are in the repo at recorded hashes, they open cleanly in the pinned KiCad version, and the working copy exists as an unmodified starting point (first commit = the reference, so later diffs show only our changes).

## Progress

**2026-12-12, closed for the DDR platform.**

- Working copy: `DramTester-KU5P/kicad/`, first commit `9bcddc4` = the
  reference at `6bd4857` unmodified (no `.git`, no CI file).
- KiCad pinned at 10.0.7 (installed here; `pcb-router` targets KiCad 10).
  The copy was upgraded to KiCad 10 format in its own commit.
- The upgrade first dropped the 11 bus aliases and split 562 nets without any
  error; fixed by moving the aliases into the project file. Connectivity is
  now identical to the reference (824 nets, `scripts/kicad_net_equiv.py`),
  and the board file's pad and copper nets are unchanged.
- ERC/DRC baseline recorded, identical to the untouched reference: see
  [[kicad-working-copy]].
- The other three references are fab outputs only, so no KiCad version
  applies. Importing the LPDDR4 Test Board's KiCad sources belongs to the
  LPDDR platform and moves to TASK-008 when it resumes.
