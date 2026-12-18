<!-- Managed by the `tasks` convention: see /vault/tracking/INDEX.md. -->

# DramTester-KU5P — bugs

**Next ID: BUG-006** — never recycle a number, even when its item closed.

A DEFECT with a reproduction: something behaves wrongly and we can say what correct looks like. If you cannot state the expected behaviour, it is an ISSUE, not a bug.

Each item is **its own file**, `<ID>.md`, inside the directory for its state.
Moving an item between states is `git mv`, so an item is in exactly one state
by construction rather than by discipline.

| State | Count | What |
|---|---|---|
| [open/](open/) | 0 | accepted, not started |
| [active/](active/) | 0 | in progress right now |
| [closed/](closed/) | 5 | done (kept for history) |
| [dropped/](dropped/) | 0 | ended without completing |
| [deferred/](deferred/) | 0 | parked pending a named condition |

## Open

(none)

## Active

(none)

## Deferred

(none)

## Closed

- **BUG-001** ([page](closed/BUG-001.md)) — interlock windows overlap at TPS3700 tolerance corners (P1). Fixed 2026-12-17: select cross-inhibit (Q36-Q44, R324-R326); windows corner-checked.
- **BUG-002** ([page](closed/BUG-002.md)) — U51 TPS546B24A has no switch-node R-C snubber (P2). Fixed 2026-12-17: R323 1 ohm 0.5 W + C397 1 nF.
- **BUG-003** ([page](closed/BUG-003.md)) — DDR5 window can reject a valid VDDQ at the regulator's setpoint error (P2). Fixed 2026-12-17: DDR5 divider 34k/1.78k/19.1k; checker at 1.5 % and resistor drift.
- **BUG-004** ([page](closed/BUG-004.md)) — R323 symbol carries the wrong tolerance (P3). Fixed 2026-12-17.
- **BUG-005** ([page](closed/BUG-005.md)) — FPGA U34 carries Antmicro's part number (XCAU25P) in Value and MPN (P1). Fixed 2026-12-18.
