# ISSUE-001: DDR4 VPP/VDD power-down order not proven

**Priority:** P2
**Status:** deferred until the DDR platform board is assembled (bring-up)
**Owner:** TBD

Raised by the external schematic review of DramTester-KU5P TASK-004
(Kimi), 2026-12-17: item V1 in
`DramTester-KU5P/analysis/task-004/kimi_review.md`, which has the
data-sheet citations. It confirms the open item recorded in TASK-004 ("step 4
review: the DDR4 power-down order").

## The question

JEDEC DDR4 requires VPP to stay at or above VDD while the supplies ramp down.
On sheet `dimm-interlock.kicad_sch`, VDD (TPS22990) and VPP (TPS22918 U58)
share one enable, EN_DDR4, so every turn-off opens both at once.

- VDD discharges through the TPS22990's 218-ohm quick discharge. VPP has
  none (U58's QOD is open).
- The review agrees that the circuit favours VPP staying above VDD. But the
  decay of each rail depends on the module's shutdown current on that rail,
  and no data sheet on hand gives it, so there is no proof that holds for
  every load.

## Ways to close it

1. Measure VDD and VPP at turn-off on representative DDR4 modules at
   bring-up. If VPP >= VDD throughout, close as no-action.
2. Split the enables so VDD turns off before VPP. That needs a separate VPP
   enable and its own window comparators (TASK-004 notes), so it is a design
   change, and it has to be decided before layout (TASK-006).

## Decision (2026-12-17, Micro Architect: "do the recommended")

Take option 1, the measurement, as the review recommended. Option 2 stays
the fallback if the measurement fails. The schematic now has the probe
points (`gen_interlock_sheet.py`, DDR4 VPP row):

- TP29 on VDD_DDR4;
- TP30 on VPP_DDR4;
- TP31 on EN_DDR4, the trigger.

## Bring-up measurement

- **Setup:** an oscilloscope with TP29 and TP30 on two channels and TP31 on
  a third. Trigger on TP31 falling. Use a time base long enough to see both
  rails reach 0 V.
- **Modules:** at least one DDR4 RDIMM and one UDIMM, x4 and x8 if they are
  on hand. Use the highest-capacity modules available: the more DRAM
  devices, the more load on each rail.
- **Turn-offs:** run each of these with the module idle and again right
  after traffic:
  - the select released (software);
  - SW6, the master switch, off;
  - a window trip, by setting VDDQ out of the DDR4 window.

  These all start with EN_DDR4 falling. Added after the re-review
  (2026-12-17, `kimi_rereview.md` section 5), because "at all times" also
  covers power lost upstream of the switches:
  - whole-board input power removed;
  - VDD_DIMM alone turned off (TPS546B24A disabled over PMBus);
  - +2V5_AUX alone turned off, where the fixture allows it.

  For these, trigger on the falling rail rather than TP31, and keep a
  pre-trigger record so the whole decay is on screen.
- **Pass:** VPP_DDR4 >= VDD_DDR4 at every sample, from before the trigger
  until both rails reach 0 V. Record the margin at the closest point.
- **Fail:** take option 2. Give VPP its own enable that releases only after
  VDD_DDR4 has fallen. A separate enable needs its own window comparators,
  or it has to be derived from EN_DDR4 and a VDD_DDR4 detector. That is a
  board change: file it as a bug against the bring-up board.
