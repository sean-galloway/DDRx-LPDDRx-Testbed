<!-- Managed by the `tasks` convention: see /vault/tracking/INDEX.md. -->

# DramTester-KU5P — issues

**Next ID: ISSUE-004** — never recycle a number, even when its item closed.

An observed problem that is not yet a diagnosed defect or a decided piece of work: an anomaly, a risk, an open question. It RESOLVES INTO a bug, a task, or a recorded no-action.

Each item is **its own file**, `<ID>.md`, inside the directory for its state.
Moving an item between states is `git mv`, so an item is in exactly one state
by construction rather than by discipline.

| State | Count | What |
|---|---|---|
| [open/](open/) | 1 | accepted, not started |
| [active/](active/) | 0 | in progress right now |
| [closed/](closed/) | 1 | done (kept for history) |
| [dropped/](dropped/) | 0 | ended without completing |
| [deferred/](deferred/) | 1 | parked pending a named condition |

## Open

- **ISSUE-003** ([page](open/ISSUE-003.md)) — board stackup sums to 1.19 mm, board thickness is 1.61 mm (P1). Resolves with the PCB vendor's stackup and impedance table.

## Active

(none)

## Deferred

- **ISSUE-001** ([page](deferred/ISSUE-001.md)) — DDR4 VPP/VDD power-down order not proven (P2). Waits on: the DDR platform board assembled; probe points TP29-TP31 and the procedure are in the page.

## Closed

- **ISSUE-002** ([page](closed/ISSUE-002.md)) — DDR2 socket pin 173: A15 or NC (P3). Closed 2026-12-17: A15 per Micron TN-47-03; no change.

