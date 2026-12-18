# TASK-005: PCB layout for the XCKU5P carrier

**Priority:** P1
**Status:** active
**Owner:** TBD

Filed 2026-12-06 at the Micro Architect's request (area created the same day; see the area INDEX for the decisions settled at creation).

Revised 2026-12-12: "the carrier" below is now the **DDR platform** (area
INDEX); the LPDDR platform's equivalent is filed once TASK-008 settles.
Assembly is turnkey at the PCB vendor.

Re-route Antmicro's rev 2.x layout for the TASK-004 schematic, keeping its stackup and placement wherever the schematic did not change.

Scope:

- stackup and impedance: keep Antmicro's unless TASK-002 power changes force a plane change; record the fab house's stackup and impedance table;
- memory interface routing rules per AMD UG583 (UltraScale PCB design): length matching within byte lanes and for command/address/clock, per the fastest memory type targeted;
- power distribution: decoupling per UG583 for the XCKU5P, plane sizing for the TASK-002 budget;
- DRC clean in KiCad, with every waived DRC message listed and justified.

Done when: DRC is clean, the length-match report meets the UG583 rules, and the layout is reviewed.

## Plan (Micro Architect, 2026-12-17)

"Try and add [pcb-router] in, please. otherwise follow your
recommendations." Method: [[layout-flow]] in the handbook. Scripts and
checkers in `DramTester-KU5P/analysis/task-005/`.

1. Board follows the schematic (scripted sync, checker with negative control).
2. Outline (the 10-30 % growth, area INDEX), stackup, net classes, UG583
   length-match rules as KiCad design rules.
3. Placement: sockets in the SI order (DDR2, DDR3, DDR4, DDR5 outward from
   the FPGA, TASK-009 preliminary), supplies and interlock.
4. Routing drafts with pcb-router (FPGA pin swaps off: the pin map is shared
   by four sockets); what is left is finished by hand in KiCad.
5. Length-match report against UG583; the done-when check.

Open before step 3 is final: TASK-009's models (the socket order rests on
its preliminary result) and spec choice 11.

## Progress

### 2026-12-17: step 1, board follows the schematic

- `sync_board.py` on Antmicro's board: 191 parts deleted (Ethernet, HDMI,
  SD, HyperRAM and their support), 165 added (parked below the outline), 4
  footprints replaced (C333-C336, the bank VREF capacitors), 3098 copper
  items moved to renamed nets, 1600 deleted with their nets, symbol fields
  and BOM flags copied.
- `check_board.py` PASS: 771 parts, 3977 pad nets, 0 differences; negative
  control 1 error; KiCad schematic parity 0.
- DRC after the sync: 499 unconnected (the new parts), 199 dangling tracks
  (left by deleted nets), 16 courtyard overlaps (baseline 19), and two
  groups the schematic changes caused, for placement and routing:
  - C333-C336's new footprints clash with vias under U34 (7 clearance);
  - Antmicro's GND stubs still touch Q25/Q26 pin 2, now DDR5_EN_RTN (5
    shorts; TASK-004 moved those sources).
