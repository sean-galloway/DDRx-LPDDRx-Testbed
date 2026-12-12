<!-- Managed by the `tasks` convention: see /vault/tracking/INDEX.md. -->

# DramTester-KU5P — tasks

**Next ID: TASK-012** — never recycle a number, even when its item closed.

Planned work we have decided to do: a feature, a refactor, a migration, a cleanup. It starts from intent, not from a failure.

Each item is **its own file**, `<ID>.md`, inside the directory for its state.
Moving an item between states is `git mv`, so an item is in exactly one state
by construction rather than by discipline.

| State | Count | What |
|---|---|---|
| [open/](open/) | 4 | accepted, not started |
| [active/](active/) | 2 | in progress right now |
| [closed/](closed/) | 1 | done (kept for history) |
| [dropped/](dropped/) | 1 | ended without completing |
| [deferred/](deferred/) | 3 | parked pending a named condition |

## Open

DDR platform first (Micro Architect, 2026-12-12): it is manufactured and
brought up before any LPDDR work. Order: TASK-002, TASK-003 with
TASK-009, then TASK-004, TASK-005, TASK-006.

- **TASK-004** ([page](open/TASK-004.md)) — KiCad schematic for the DDR platform; ERC clean and a Vivado I/O-planning DRC pass.
- **TASK-005** ([page](open/TASK-005.md)) — DDR platform layout from Antmicro's rev 2.x; UG583 routing rules; DRC clean.
- **TASK-006** ([page](open/TASK-006.md)) — design review and fabrication package; ordering is the Micro Architect's call.
- **TASK-009** ([page](open/TASK-009.md)) — signal-integrity study: the rate four shared DDR sockets support.

## Active

- **TASK-003** ([page](active/TASK-003.md)) — DDR platform specification (draft 0.1 written, awaiting review): DDR5 RDIMM + DDR4/DDR3/DDR2 sockets on shared pins, SPD-driven rail and VCCO selection, ECC modules, JTAG/UART, clocks.
- **TASK-002** ([page](active/TASK-002.md)) — confirm the XCKU5P-2FFVB676E is a drop-in for the XCAU25P: Vivado device support first, pin diff, DDR/ECC bank budget, power, thermal, licence. Gates TASK-004.

## Deferred

- **TASK-008** ([page](deferred/TASK-008.md)) — LPDDR platform specification; deferred until the DDR platform board is built and through bring-up.
- **TASK-010** ([page](deferred/TASK-010.md)) — an FPGA for LPDDR5/5X; deferred with TASK-008.
- **TASK-011** ([page](deferred/TASK-011.md)) — LPDDR6, until an FPGA's I/O supports it.

## Dropped

- **TASK-007** ([page](dropped/TASK-007.md)) — testbed compatibility and testbed set; dropped 2026-12-12, no testbeds in the two-platform plan.

## Closed

- **TASK-001** ([page](closed/TASK-001.md)) — Antmicro RDIMM tester imported as the DDR platform working copy `DramTester-KU5P/kicad/`, KiCad 10.0.7, connectivity identical to the reference; closed 2026-12-12.
