<!-- Managed by the `tasks` convention: see /vault/tracking/INDEX.md. -->

# DramTester-KU5P — tasks

**Next ID: TASK-012** — never recycle a number, even when its item closed.

Planned work we have decided to do: a feature, a refactor, a migration, a cleanup. It starts from intent, not from a failure.

Each item is **its own file**, `<ID>.md`, inside the directory for its state.
Moving an item between states is `git mv`, so an item is in exactly one state
by construction rather than by discipline.

| State | Count | What |
|---|---|---|
| [open/](open/) | 1 | accepted, not started |
| [active/](active/) | 3 | in progress right now |
| [closed/](closed/) | 3 | done (kept for history) |
| [dropped/](dropped/) | 1 | ended without completing |
| [deferred/](deferred/) | 3 | parked pending a named condition |

## Open

DDR platform first (Micro Architect, 2026-12-12): it is manufactured and
brought up before any LPDDR work. Order: TASK-003 with TASK-009,
then TASK-004, TASK-005, TASK-006. TASK-002 closed 2026-12-12: drop-in.

- **TASK-006** ([page](open/TASK-006.md)) — design review and fabrication package; ordering is the Micro Architect's call.

## Active

- **TASK-005** ([page](active/TASK-005.md)) — DDR platform layout: board synced to the TASK-004 schematic (step 1); outline, rules, placement, pcb-router drafts and the length report next.
- **TASK-003** ([page](active/TASK-003.md)) — DDR platform specification (draft 0.2, rebuilt 2026-12-17; choices 1, 6, 8, 10 settled, SI chapter added; choice 11 open): DDR5 RDIMM + DDR4/DDR3/DDR2 sockets on shared pins, SPD-driven rail and VCCO selection, ECC modules, JTAG/UART, clocks.
- **TASK-009** ([page](active/TASK-009.md)) — signal-integrity study: preliminary result in the DDR spec chapter 6 (order DDR2-DDR3-DDR4-DDR5 from the FPGA); connector/IBIS models and JEDEC masks still to replace the assumptions.

## Deferred

- **TASK-008** ([page](deferred/TASK-008.md)) — LPDDR platform specification; deferred until the DDR platform board is built and through bring-up.
- **TASK-010** ([page](deferred/TASK-010.md)) — an FPGA for LPDDR5/5X; deferred with TASK-008.
- **TASK-011** ([page](deferred/TASK-011.md)) — LPDDR6, until an FPGA's I/O supports it.

## Dropped

- **TASK-007** ([page](dropped/TASK-007.md)) — testbed compatibility and testbed set; dropped 2026-12-12, no testbeds in the two-platform plan.

## Closed

- **TASK-004** ([page](closed/TASK-004.md)) — DDR platform schematic captured: legacy sockets, supplies, interlock with cross-inhibit, FPGA pin map and per-generation XDC; external review and re-review closed (BUG-001 to BUG-004); closed 2026-12-17.
- **TASK-002** ([page](closed/TASK-002.md)) — XCKU5P-2FFVB676E is a drop-in for the XCAU25P: 656 balls identical, 20 NC balls become GTY quad 227, 0 changes on used balls; same image size and static power; closed 2026-12-12.
- **TASK-001** ([page](closed/TASK-001.md)) — Antmicro RDIMM tester imported as the DDR platform working copy `DramTester-KU5P/kicad/`, KiCad 10.0.7, connectivity identical to the reference; closed 2026-12-12.
