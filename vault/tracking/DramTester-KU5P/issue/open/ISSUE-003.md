# ISSUE-003: board stackup sums to 1.19 mm, board thickness is 1.61 mm

**Priority:** P1
**Status:** open
**Owner:** TBD

Found during DramTester-KU5P TASK-005 step 2 (stackup record), 2026-12-18.

## Observed

Antmicro's stackup in the board file (unchanged by TASK-005), 12 copper
layers, ENIG, bevelled edge connector:

| Layers | Each | Count | Total |
|---|---|---|---|
| F.Cu, B.Cu | 0.035 mm | 2 | 0.070 mm |
| In1-In10.Cu | 0.018 mm | 10 | 0.180 mm |
| prepreg PR1080, Dk 3.92, Df 0.021 | 0.07 mm | 6 | 0.420 mm |
| core Isola 370HR, Dk 4.04, Df 0.021 | 0.1 mm | 5 | 0.500 mm |
| solder mask | 0.01 mm | 2 | 0.020 mm |
| **sum** | | | **1.190 mm** |

: Stackup as the board file lists it

The board thickness setting is 1.61 mm; a PCIe edge card is about 1.6 mm.
0.42 mm is unaccounted for. Neither Antmicro's repository (no fab notes,
no stackup document at `6bd4857`) nor the spec says where it goes.

## Why it matters

Antmicro's impedance rules (`.kicad_dru`: 40 ohm DQ 0.148 mm inner, 50 ohm
CA 0.1 mm, 80 ohm DQS 0.13/0.11 mm) and TASK-009's stripline model both
rest on the thin dielectrics listed. If the fab reaches 1.6 mm with
thicker dielectrics next to the routing layers, the widths are wrong. If
it thickens only a layer between two plane layers, nothing changes.

## Resolves into

The PCB vendor's 12-layer 1.6 mm stackup and impedance table (TASK-005
scope: "record the fab house's stackup and impedance table"): either a
no-action (thickness lands where no signal layer references it) or a task
to re-derive the trace widths and re-run TASK-009. Needs the vendor
chosen for this board; pcb-vendors/ has MacroFab and PCBWay for the
smaller boards.

## Also for the vendor: via drill (2026-12-18, TASK-005 step 4)

All 2491 vias on Antmicro's board are 0.45 mm with a 0.1 mm drill
(`(drill 0.1)` in the board file; every netclass's via is 0.45/0.1). On
a 1.61 mm board that is a 16:1 aspect ratio for a mechanical through
hole. Ask the vendor for its minimum through-drill at this thickness; new
vias from pcb-router are 0.45/0.2 mm (`route.json`) until that answer.

