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

### 2026-12-17: step 2 started, the UG583 rules

UG583 v1.29 (2025-12-23) is now on hand (reference library). Its DIMM
guidelines (chapter 2, "DDR3/DDR4 DIMM ... Routing" and the constraint
tables) are for one or two slots:

| Rule | DDR3 DIMM | DDR4 DIMM | UG583 |
|---|---|---|---|
| Data total length, package P0 + L0 + L1 + L2 | 7.0 in (1186 ps) | 6.0 in (1017 ps) | Tables 39, 42 |
| Address/command/control total, x1 / x2 | 6.15 / 6.65 in | 7.15 / 7.65 in | Tables 39, 42 |
| DQ/DM to DQS, within a byte | +-10 ps (+-58 mil) | +-10 ps | Tables 40, 43 |
| DQS P to N; CK P to N | 2 ps (12 mil) | 2 ps | Tables 40-41, 43-44 |
| CK to DQS | +-150 ps (+-885 mil) | +-150 ps | Tables 40, 43 |
| Address/command/control to CK, to each device | +-8 ps (+-47 mil) | +-8 ps | Tables 41, 44 |
| Segments: breakout L0 / main L1 / DIMM to DIMM L2 | 0-1.5 / 0-4.0 / <= 0.5 in | same | Tables 36-38 |
| Impedance L1: DQ / DQS / CK | 39 ohm / 66 ohm / 66 ohm | same | Tables 35, 38 |
| Via count, data | 2 for one DIMM, 3 for two | same | Table 38 |

: UG583 DIMM routing rules (delays at 169.5 ps/in; FPGA package flight
times count in both the totals and the skews, at the midrange)

- **Beyond UG583:** four sockets on one bus is outside its one- and two-slot
  topologies, so these rules are necessary, not sufficient. TASK-009's model
  is what covers the four-socket stubs; its preliminary result (order DDR2,
  DDR3, DDR4, DDR5 outward; holds at 115 mm) stands until the routed board
  is re-checked.
- **DDR5 is not in UG583**: the word occurs only as LPDDR5 (checked by
  search, 2026-12-17). Antmicro's DDR5 routing rules (`.kicad_dru`: 40 ohm DQ,
  80 ohm DQS) are the DDR5 reference.
- **Impedance conflict to settle:** UG583's DIMM main-PCB targets are 39 ohm
  DQ and 66 ohm DQS/CK; Antmicro's DDR5 classes are 40 ohm DQ and 80 ohm
  DQS. The nets are shared, so one target serves all four sockets.
- **Package flight times** (P0) for the XCKU5P-FFVB676 are not on hand yet;
  Vivado can export them.
- **Decided (Micro Architect, 2026-12-17):** impedance follows Antmicro's
  classes (40 ohm DQ, 80 ohm DQS) for all four sockets; Antmicro's DDR5
  rules stay the DDR5 reference. Asked whether each socket could have its
  own nets from the FPGA instead of sharing: answered in the conversation
  (not with the FFVB676's memory banks, see spec chapter 3), with a
  bus-switch option and a larger package as the alternatives; open.
- **Decided (Micro Architect, 2026-12-18): stay on the XCKU5P-FFVB676**;
  the four sockets keep sharing one bus, and Antmicro's layout stays the
  base. Limit set: the FPGA alone must not cost more than $3,000. Options
  weighed (HP I/O from AMD XMP103 v2.8; prices are distributor listings
  found by search on 2026-12-18, not quotes):

  | Part | LUTs | HP I/O | Unit price seen | Own nets possible |
  |---|---|---|---|---|
  | XCKU5P-2FFVB676E (current) | 217K | 208 | ~$3,000-3,300 (Octopart, DigiKey) | none |
  | XCKU5P-1FFVB676E | 217K | 208 | ~$2,200 (Mouser $2,197, Newark $2,366) | none |
  | XCKU11P-1FFVD900E | 299K | 312 | ~$2,890-2,940 (DigiKey ES, Octopart) | DDR5 only |
  | XCKU11P-1FFVA1156E | 299K | 416 | ~EUR 3,243 (DigiKey ES) | DDR5 only |
  | XCKU15P-2FFVA1156E | 523K | 468 | $7,487.50 (DigiKey) | DDR5 and DDR4 |

  : FPGA options weighed for own nets and more logic

  Why: under $3,000 the only larger part (XCKU11P-1FFVD900E) adds 38 %
  LUTs, fits only DDR5 on its own banks with no spare HP bank, and costs a
  new board. The own-nets question is closed: shared bus.
- **Decided (Micro Architect, 2026-12-18): speed grade stays -2**
  (XCKU5P-2FFVB676E), although its listings sit at or just over the
  $3,000 limit; the -1 grade was not adopted, so its memory data rates
  (DS922) need no check.

### 2026-12-18: step 2, net classes; BUG-005

- **BUG-005 (closed):** U34's Value and MPN still read Antmicro's
  XCAU25P-2FFVB676I (12 symbol units and the footprint), so a BOM would
  have ordered the wrong FPGA. Now XCKU5P-2FFVB676E; the board file was
  edited for the 2 fields only (a re-sync renews every field UUID, see
  [[layout-flow]]).
- **Net classes** (`netclasses.py`, `set_netclasses.py`,
  `check_netclasses.py`): Antmicro's classes and rules unchanged. Their 154
  patterns (identical to upstream's) had 107 that match no net here:
  Ethernet, HDMI, SD, HyperRAM, GTX lanes and pre-rename supply paths;
  dropped. Added 22: CS, PAR and DDR4's A17 and C2 into the CA class
  (50 ohm SE), the USB pair and QSPI data under their renamed sheets, the
  renamed FPGA rails, the DC-DC sense and local nodes, the DIMM rails
  (VDDQ, VDD_DIMM, VDD_DDR2/3/4, VPP_DDR4, VTT_DDR3/4, VDDSPD) into
  Supply, and DDR4_12V into 12V. `+12V` stays in Default: in the 12V class
  (0.2 mm) Antmicro's 0.15 mm routing gives 24 clearance errors.
- `check_netclasses.py` PASS: 793 nets, 69 patterns, 174 nets checked
  against expected classes, KiCad's resolution and the script's matcher
  agree on every net, no pattern unused; negative control 1. The unchanged
  project fails it (107 unused patterns).
- DRC unchanged from step 1 (clearance 10, shorts 5, courtyards 16).

Still to do in step 2: board outline, stackup record, UG583 length rules
as KiCad rules.
