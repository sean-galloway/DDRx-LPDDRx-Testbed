# ISSUE-001: DDR4 VPP/VDD power-down order not proven

**Priority:** P2
**Status:** open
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

Whether to take option 2 now or wait for option 1 is the Micro Architect's
decision.
