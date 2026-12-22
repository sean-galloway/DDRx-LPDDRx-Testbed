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

### 2026-12-18: step 2, board outline

- **Decided (Micro Architect, 2026-12-18): "grow the top edge".** The
  sockets stack outward from the FPGA (DDR2, DDR3, DDR4, DDR5) at the
  10.16 mm pitch of the SI model (spec chapter 6); DDR2 takes the DDR5
  socket's place, so Antmicro's FPGA-to-first-socket routing keeps its
  length. Three pitches: +30.48 mm, 165 x 128.73 mm without the PCIe
  fingers, +31 % on spec choice 12's 16,211 mm2 (just over its 30 %).
  Taller than a PCIe full-height card (111.15 mm, CEM via secondary
  sources: Altium's edge-card guide, the PCIe form-factor table); a
  standing DIMM already exceeds the 20.32 mm slot width, so the card was a
  bench or riser card before.
  Rejected: a ~9.8 mm pitch to stay at 30 % (1.5 mm between DDR2/DDR3
  socket bodies, heat-spreader clash, SI re-run) and sockets between the
  DDR5 socket and the FPGA (tears up Antmicro's DDR breakout).
- `grow_outline.py` moved the y = 100 points of the Edge.Cuts lines (4)
  and of the full-board GND (In1/3/5/7/10) and +3V3 (In8) planes (4) to
  y = 69.52, as a text edit (8 lines; a pcbnew save rewrites ~108,000).
  It stops unless exactly those points move. Zone fills are stale until
  the next refill. The VDC area on In9 (x 231.6-265) also reaches the old
  top edge; left as is for placement to decide.
- Board bounding box 165.12 x 133.29 mm; `check_board.py` PASS, DRC
  unchanged (no edge errors).

### 2026-12-18: step 2, stackup record

Antmicro's stackup is kept (12 copper layers, 6 x PR1080 0.07 mm prepreg,
5 x Isola 370HR 0.1 mm core, ENIG). It sums to 1.19 mm against a 1.61 mm
board thickness: ISSUE-003, to settle with the PCB vendor's stackup and
impedance table before the trace widths are final.

### 2026-12-18: step 2, UG583 matching rules

- **Package flight times are already on the board.** U34 has a pad-to-die
  length on 370 pads, all 150 memory-bus pads included. Vivado 2025.1's
  package pins (`MIN_DELAY`/`MAX_DELAY`, fs; its CSV export gives the same
  in ps, "Package Pin Delay Version: PRODUCTION 1.0 6/9/2016") show each is
  Antmicro's midrange delay / 6.6732 ps/mm (UG583's 169.5 ps/in; ratio
  6.6729-6.6736 over the 370), and the XCKU5P-FFVB676 delays equal the
  XCAU25P's on all 370 pads. No change needed.
- **Byte groups from the FPGA lanes** (Vivado PIN_FUNC T0-T3, U/L, against
  U34's pad nets): byte i = DQ 8i..8i+7 with DQSi (lower nibble) and
  DQS(i+5) (upper); ECC byte = CB0-7 with DQS4 and DQS9; 10 bytes.
- `gen_length_rules.py` writes 13 skew rules into the `.kicad_dru`
  between marker lines (Antmicro's 12 width rules untouched): DQ to DQS
  per byte 58 mil, DQS and CK P to N 12 mil, CA/CS/PAR/A17/C2 to CK 47 mil
  (UG583 Tables 40-41, 43-44). KiCad bounds the spread, at least as tight
  as UG583's "+-".
- DRC: Antmicro's DDR5 routing passes all of them; 2 skew errors, A17 and
  C2 (added by TASK-004, not routed). Control: byte rules at 0.01 mm and
  pair rules at 0.001 mm fire on all 10 bytes and all 20 DQS pairs; CK P
  and N are both 62.639 mm, so that rule has nothing to flag.
- **Not encoded, open:** UG583's CK to DQS +-150 ps. Antmicro's working
  board has CK 62.6 mm and A.DQS0 113.0 mm of track (about 340 ps apart,
  board only). UG583's tables are for AMD's memory IP; the spec's PHYs are
  RTLDesignSherpa's, LiteDRAM's `USPDDRPHY` and Antmicro's DDR5 gateware
  (chapter 2), whose write leveling sets the limit. To settle with the PHY
  owners before routing is final.
- **Absolute lengths** are left to the step 5 report: KiCad measures a
  whole net, and each bus net runs on through all four sockets. Limits to
  check there: TASK-009's 115 mm to the first socket and UG583's totals
  (DDR4 data 6.0 in, DDR3 CA 6.15 in, both including the package) as a
  reference outside its one- and two-slot topologies.

Step 2 done except ISSUE-003 (stackup thickness) and the CK-to-DQS limit.

### 2026-12-18: step 3 started, the four sockets

- Board file normalised by one plain pcbnew load-and-save (KiCad reorders
  items and drops each footprint's `Footprint` property, which the
  footprint's library ID already carries; a second save changes nothing).
  `check_board.py` PASS and DRC identical before and after.
- `place_sockets.py`: everything above y = 111.7 mm (just below Antmicro's
  DDR5 socket J2) moved up 30.48 mm with J2: 30 footprints, 1163 tracks,
  324 vias, 4 zones, 32 graphics; 203 tracks straddling the cut deleted.
  DDR4 J18, DDR3 J19 and DDR2 J20 placed in the vacated band at J2's
  180 deg (shared-net pads 5.8-7.3 mm from J2's on average; 62 mm at
  0 deg), x by median pad alignment. Pad-row centrelines: DDR2 108.244,
  DDR3 98.084, DDR4 87.924, DDR5 77.764 mm (10.16 mm apart; DDR2 on the
  old J2 line, so the FPGA breakout keeps its length). 76 old J2 escape
  vias inside J20's footprint deleted; zones refilled.
- DRC: shorts 5 and clearance 8 (both at or below step 2), courtyards 20
  (step 2: 16; the 4 new are R11, R12, R13, R19 against J20), skew 50 (the
  bus is cut between the breakout and the sockets until step 4).

### 2026-12-18: step 3, first-pass placement of the added parts

- **Decided (Micro Architect, 2026-12-18): "follow recommendations"** -
  the VDD power stage goes in the column at the left end of the sockets
  (option 1 of three; the others were clearing Antmicro's inner routing in
  the middle, or hand placement in KiCad).
- Why a column: the regulator U51 and the load switches have plated
  thermal vias, so they need room clear on all 12 layers; Antmicro's inner
  routing leaves 19.4 % of the board clear on every layer, largest square
  12 mm (top side alone: 36.5 %, 14.8 mm). The column x 101-112,
  y 75-111 is clear on every layer and sits beside all four sockets' ends.
- `place_parked.py` places the 162 parked parts plus the 5 bracket-LED
  resistors that touched J20, on F.Cu:
  - the power stage first, to hand-chosen targets (nearest legal spot,
    all within 1.5 mm): 12 V input capacitors, U51, L11, the 330 uF
    polymers, then the VDD load switches U62, U59, U55 at the socket ends;
  - then every other part nearest the centroid of the placed pads on its
    local nets (at most 40 pads; decoupling capacitors fall back to the
    parts of their sheet that share their rail), largest first, ICs
    preferring a spot with twice their satellites' area free;
  - free space is a 0.25 mm raster: courtyards, F.Cu copper and graphics
    (the copper logo), vias; parts with plated holes also clear B.Cu and
    inner copper; test points stay out of the gaps between sockets.
  - Median distance to anchor 5.1 mm; 9 of 162 over 25 mm.
- DRC at baseline: courtyards 16 (Antmicro's net ties), clearance 8,
  shorts 5; `check_board.py` PASS. Not written unless every part places.

For review in KiCad (a draft, not final):

- the VTT regulators U52-U54 are 40-60 mm from the sockets' VTT pins;
- Q7 and Q8 (USR_LED2, USR_LED1) stay below the sockets while their LEDs
  moved to the top edge: long, slow LED tracks in step 4;
- passives in the 2-3 mm gaps between sockets (capacitors and resistors
  only; test points excluded);
- the 12 V feed: VDC reaches the board on the right (In9 area), U51's
  input capacitors are at the far left.

### 2026-12-18: step 4, the shared bus drafted through the four sockets

- **pcb-router first (not kept).** A bus stage per socket pair failed all
  145 nets after 5.5 h: the routing window left out the FPGA, and a net with
  a terminal outside the window cannot route. Without the window, one net
  (A.DQ0) routed, but the bus stage re-routes the whole net: it ripped
  Antmicro's 87.5 mm FPGA-to-DDR5 route and laid a 116 mm tree, in ~35 min.
  That loses Antmicro's length matching, and 145 nets would take days.
- **`route_bus.py` instead (Micro Architect: yes).** After the socket move
  every bus net was in pieces: FPGA copper ending at y ~112, DDR5 escape
  ending at y ~81, no copper on J18-J20. The script grows each net as a
  chain from the copper KiCad's connectivity joins to the FPGA ball,
  nearest terminal next (J20, J19, J18, then the DDR5 copper), with a grid
  A* (0.05 mm, 45-degree moves, through vias) on In2/In4/In6, In9 and F.Cu
  at higher cost. Obstacles: all other-net copper with the 0.1 mm clearance,
  NPTH holes (the key slot is an oval) at the 0.2 mm edge clearance, via
  holes 0.25 mm apart. Antmicro's copper is not moved; 350 dead pieces of
  bus nets (joined to no pad) are deleted.
- Nets: every DIMM net of U34 that reaches J18, J19 or J20: 150, including
  B.DQS4 (J20 and J2 only) and MEM_A17, MEM_C2, MEM_SAVE_n (legacy only).
- Result: 149 of 150 joined; 7471 segments, 593 vias (0.45/0.2 mm,
  ISSUE-003); about 7 min. DRC: no new clearance, short, hole or edge
  errors (clearance 8 and shorts 5 are Antmicro's, at C333/C334);
  `check_board.py` PASS. Skew errors 50 -> 109: the chains add length.

Open for step 4 hand finishing and step 5:

- CTRL.MEM_C2: no path from its FPGA ball (187, 142) to J18 pin 235;
- 12 dangling stubs of Antmicro's cut escapes that a chain joins along
  their length (A.DQ1, A.DQ4, A.DQ5, A.DQS0_P/N, ...): need a track split;
- strobe and clock pairs routed as two nets, not coupled; tracks are
  grid steps, to tidy;
- length matching (step 5);
- the board file is 83 MB (GitHub refuses files over 100 MB).


### 2026-12-19: step 4, cut stubs trimmed; MEM_C2 routed

- **The DRC JSON caps `track_dangling` at 199**, as it caps unconnected
  items at 499: the "12 dangling stubs" of 2026-12-18 were the ones that
  fit under the cap. KiCad's own test
  (`CONNECTIVITY_DATA.TestTrackEndpointDangling`) counts 108 dangling bus
  tracks and 316 others on the 2026-12-18 board.
- **Why they were left:** `route_bus.py`'s `prune_stubs` kept any piece
  whose body touched other copper of its net, and the neighbour at the
  piece's own joined end always does. Replaced by `trim_stubs`: KiCad's
  dangling test picks the open end, which is cut back to the nearest
  junction on the body (another track's end, a via or a pad that touches
  it), or the piece is deleted when only its far end is joined; repeat to a
  fixed point. `route_bus.py --trim --write` runs it alone and refuses to
  write if KiCad's unconnected count rises. A first version with its own
  "open end" test disconnected 9 bus nets on a scratch copy (bus
  unconnected 7 -> 16) and was discarded.
- Result: 312 pieces deleted, 64 shortened; dangling bus tracks 108 -> 6:
  one arc on A.CA0 at (196.8, 117.2) (In9, a junction on its body, for hand
  finishing) and the I2C/other bus-prefix nets not in the FPGA bus list.
  Skew 109 -> 111: the stubs counted in KiCad's net length, so the lengths
  are now the real ones (step 5).
- **CTRL.MEM_C2 routed.** Its ball (U34 M24) has only its dogbone via at
  (186.5, 141.5), boxed in on In2/In4/In6/In9/F.Cu (the search fails in
  1 s). `route_bus.py --nets 'CTRL\.MEM_C2$' --extra-layers B.Cu --write`:
  3.0 mm on B.Cu to a via at (185.5, 138.9), then In4/In6/In2; 59.7 mm,
  6 vias, 0.1 mm wide throughout (the B.Cu piece is a breakout neck, like
  Antmicro's F.Cu necks). Unconnected 628 -> 627.
- DRC after both: clearance 8, shorts 5, courtyards 16 (all unchanged),
  skew 111; `check_board.py` PASS. The refill for MEM_C2's vias rewrites
  the zone fills (~144k changed lines).

Open for step 4 hand finishing and step 5:

- the A.CA0 arc stub;
- strobe and clock pairs routed as two nets, not coupled; tracks are
  grid steps, to tidy;
- the rest of the board: 627 unconnected (DRC lists 499; GND, +3V3 and
  the DIMM rails lead), 316 dangling non-bus tracks (GND, +1V8, +3V3,
  +2V5_AUX lead) - pcb-router's planes stage and hand routing;
- length matching (step 5);
- the board file is 86 MB (GitHub refuses files over 100 MB).

### 2026-12-19: step 4, plane vias (pcb-router planes stage)

- **Micro Architect: "go ahead with the plane-connection stage".**
  `route.json` was never committed (only its `route-out/compiled.json`
  survived); rebuilt from that and now committed, as a planes-only config:
  vias 0.45/0.2 (ISSUE-003), bus nets protected, parts not movable, no
  buses, fan-outs, local stage, finish rounds or tidy-up. Nets with an
  inner-layer pour: GND (In1/3/5/7/10), +3V3 (In8), +1V8, VDDQ (In8 areas),
  +2V5_AUX (In4 area), VDC (In9 area). Refs: the 142 parts with a pad on
  those nets that joins no zone (304 pads).
- pcb-router (~40 min, 10 scenarios, all alike): 200 vias, 366 mm. Its
  `routed.kicad_pcb` is **not** taken: its hotspot phase ripped an
  Antmicro INT_CB via at (160.81, 157.95) and re-routed that net, and its
  courtyard step moved R142 by (0.4, -1.3) mm although `movable_refs` was
  empty; DRC gate failed on 6 clearance errors of its copper.
- **`apply_planes.py`** instead adds only the planes stage's own copper on
  GND, +3V3, +1V8 and VDDQ (`routed_0.added.json`) to the repo board, no
  rip, no move. KiCad's DRC (with the project's rules) and pcbnew's
  connectivity judge it; any connected piece in a clearance, short, hole
  or dangling-track error, a new via that joins no zone, or one within a
  via diameter of an existing via, is dropped whole. Dropped 7 of 230
  pieces: the 6 clearance pieces and a GND via 0.43 mm from an existing
  GND via at (123.88, 118.50).
- Kept 943 items (191 vias, 223 pieces). Unconnected 627 -> 370 (now
  under the JSON cap, so exact). DRC otherwise unchanged (clearance 8,
  shorts 5, courtyards 16, skew 111); dangling tracks unchanged (316
  other, 6 bus); `check_board.py` PASS.

Plane-net pads still open (44), by cause:

| Net | Pads | Why |
|---|---|---|
| VDC | U51.21-25, C339-C345, R267, R322 (14) | U51's column (x 101-112) is far from the VDC area on In9 (x 145-265): the 12 V feed of 2026-12-18 placement review |
| +2V5_AUX | U50.1/5, U58, C337, C384, R263-R265, J18.284 (9) | the +2V5_AUX area on In4 (x 113-148, y 138-171) is out of reach |
| +3V3 | U50.8, U56, U63, U65, C338, R261, R266, R276, R277, R319, R320 (11) | no room for a via within 8 mm, or a dropped piece |
| GND | C338, C363, C365, Q31, Q37, SW6 (6) | dropped pieces (clearance) |
| VDDQ | C8, R303, R311 (3) | no room within 8 mm |
| +1V8 | R16 (1) | dropped piece |

: Plane-net pads still unconnected after the plane vias

VDC and +2V5_AUX need a decision (extend a pour, or a track feed); the
rest is hand finishing. The DIMM rails (VDD_DDR2/3/4, VDD_DIMM, VTT_*,
VPP_DDR4) have no pour on any layer, so this stage could not reach them:
their power distribution is still to design.

### 2026-12-20: step 4, the added parts' signals; dead stubs removed

- **Micro Architect: "push to main and continue what is left".** Plane
  vias committed and pushed (58f4323).
- **`route_local.py`**: `route_bus.py`'s grid A* over the whole board, on
  F.Cu, In2, In4, In6, In9 and B.Cu, at the netclass width (0.1 mm). It
  joins each net's pieces nearest first; existing copper is not moved.
  Obstacles beyond `route_bus.py`'s: the board edge, other nets' zones on
  a routed layer (not the In9 VDC plane), board and footprint rule areas,
  and the 12V class's 0.2 mm clearance ([[layout-flow]]). KiCad's DRC
  drops any net whose new copper is in an error; the unconnected count
  must fall.
- Not routed by it, as power to lay out by hand: the plane nets (except
  `--planes`, below), the DIMM rails, U51's power loop (SW, BOOT, SNUB,
  VDD5, AVIN), VIN_BULK, DDR4_12V, DDR5_EN_RTN (Antmicro's 5 shorts) and
  the `unconnected-` nets (J10's unused 3V3 fingers, U33's spare
  channel).
- Signals: 65 nets joined (1875 segments, 218 vias); DONE dropped (a
  dangling end). `route_bus.py` fix on the way: a pad hole and a new
  via's hole are now obstacles for any net (hole to hole, 2 errors).
- `--planes`: 14 open pads on GND, +3V3, +1V8 and VDDQ joined to their
  plane copper by track (0.4-34.6 mm; the long ones feed TPS3700
  supervisors and pull-ups). C8, C338, C363 and C365 (decoupling) are
  left for a via each by hand.
- `route_bus.py --trim --all-nets`: the dead stubs on all 86 nets with a
  dangling end (Antmicro copper cut by the sync and the socket move):
  688 pieces deleted, 29 shortened. Dangling tracks 302 -> 1 (the A.CA0
  arc).
- Unconnected 370 -> 217; clearance 8, shorts 5, courtyards 16, skew 111
  unchanged; `check_board.py` PASS. Board file 89.4 MB.

Still open (217 unconnected, KiCad DRC on the repo board):

| Group | Unconnected | Next |
|---|---|---|
| DIMM rails (VDD_DDR2/3/4, VDD_DIMM, VTT_DDR3/4, VPP_DDR4) | 124 | power distribution: Micro Architect's decision |
| Signals | 36 | by hand: BGA balls with no free escape (ILK_SEL_DDR2/3/4 on U34), the left column round U50/U51 (LSPD I2C, PWR I2C, EN3), the VREF and REFIN nets, DDR4_PRESENCE, DDR5_ILK_OK, the U56 divider, DONE |
| Plane nets | 34 | VDC 14 and +2V5_AUX 9: Micro Architect's decision; GND 4, VDDQ 3, +3V3 3, +1V8 1 by hand |
| U51 power loop, 12 V | 20 | by hand, with the DIMM rails |
| `unconnected-` nets | 3 | none: unused pins KiCad grouped under one no-connect name |

: Open connections after the 2026-12-20 drafts

- **DIMM rail current:** the worst module VDD is 8.0 A (TASK-004, Micron
  MT36JSZF IDD7). The inner layers are 18 um copper (stackup), about
  0.96 mohm per square. The load switches (x 102-113) are 55-95 mm from
  the sockets' VDD pins (x 165-199). An 8 mm strip 80 mm long on one
  inner layer is 10 squares, about 9.6 mohm, or 77 mV at 8 A: all of
  DDR3's +-75 mV. One layer is not enough. J19 and J20 are through-hole,
  so an inner pour reaches their VDD pins; J18's are SMD on F.Cu.
- **Board file 89.4 MB**, under GitHub's 100 MB limit, which more
  routing and refills will reach.

### 2026-12-20: step 4, board without fills; DIMM rail pours

- **Micro Architect: "follow all recommendations and continue"** - DIMM
  rails as pours on two or more layers in parallel, load switches where
  they are; the board committed without zone fills.
- **Board file** (7ffe766): a git clean filter strips the zone fills
  ([[layout-flow]]); the stored board is 66.9 MB, the working copy keeps
  its fills. The rest is Antmicro's User.9 footprint drawings (library
  data, kept).
- **`dimm_rails.py`**: pours for VDD_DDR2/3/4 and VDD_DIMM (priority 40).
  The switches' outputs cross in the left column, so each rail has its own
  layers there (DDR4 In2/In4/In6, DDR3 In6/In8, DDR2 In2/In4/In6/In8/In9);
  each band is In8 + B.Cu (+3V3 gives up In8 in the socket band; nothing
  else of +3V3 or VDDQ was there). VDD_DIMM is an F.Cu pour from L11 to
  the switch inputs and C351-C355. Vias are picked from the obstacle
  raster: 6-9 per switch output, 14 for DDR4's layer change, 329 In8-B.Cu
  stitching vias along the bands, and one beside each F.Cu rail pad
  (J18's 26 VDD pins are SMD). Moved: C369, C370, R281 (DDR3) from under
  the DDR2 pour into the J19/J20 gap. A `.kicad_dru` rule lets a rail pin
  keep one thermal spoke (J20 pin 175).
- **`rail_drop.py`**: DC drop from the fills (sheet per layer from the
  stackup, via barrels at 0.02 mm plating, 8.0 A spread over the socket's
  VDD pins, switch output at 0 V). Without stitching, B.Cu met In8 only at
  the pins and carried almost nothing. With it:

  | Rail | Worst pin at 8 A | Tolerance | Where the drop is |
  |---|---|---|---|
  | VDD_DDR2 | 54.7 mV | +-100 mV (1.8 V) | J20's pin field; first try (no stitching, band through the pins only) 167 mV |
  | VDD_DDR3 | 46.9 mV | +-75 mV (1.5 V) | J19's pin field and the In8 column |
  | VDD_DDR4 | 38.8 mV | +-60 mV (1.2 V) | the band; J18 is SMD, so its band is solid |

  : DC drop of the DIMM rails from the switch to the socket pins

  The band runs through the through-hole socket's own pin field, which
  perforates both layers. Under 8 A the drops take 55-65 % of the VDD
  tolerance before the regulator's own accuracy and ripple. **For the
  Micro Architect:** sensing at the socket (a sense per socket, or a sense
  mux), or the load switches next to the VDD pins with VDD_DIMM sensed at
  the switch common point (the drop up to the switches is then inside the
  loop).
- `route_local.py --planes` re-joined the +3V3 pads the pours cut off
  (J19/J20 SPD supply pins, R274, U55.4, R290, R314, R315, U50.8) and
  U51's sense pin to the VDD_DIMM pour; REFIN_DDR3 re-routed after R281's
  move. U59.4 (+3V3) found no path.
- Unconnected 217 -> 119; DIMM VDD rails 124 -> 5 (VLDOIN of the VTT
  regulators U52-U54, TP29, R284); clearance 8, shorts 5, courtyards 16,
  skew 111 unchanged; dangling tracks 1 (the A.CA0 arc);
  `check_board.py` PASS.

Still open: VDC (14) and +2V5_AUX (9) feeds; VTT_DDR3/4 (14) and VPP_DDR4
(7), with the VTT regulators 40-60 mm from the sockets (placement review of
2026-12-18); U51's power loop and the 12 V nets (20); 36 signal
connections, 11 plane-net pads and U59.4 by hand.

### 2026-12-20: step 4, VDC feed

- **Micro Architect: "do the recommended"**. DIMM rails: kept as drawn
  (sockets' VDD pins have no room beside them for the switches; sensing at
  the socket is a schematic change, left for later). VDC and +2V5_AUX: feed
  by track.
- `route_local.py --power` (wide tracks, class clearance) joined only R322
  for VDC in 23 min: the socket band (rail pours on In8/B.Cu, the bus on
  the inner layers) leaves no 0.6 mm path. So VDC goes round the band as a
  4.5 mm In9 strip (`dimm_rails.py`): up the right edge, along the top edge
  under the DDR5 socket (SMD), down the left column to U51's input.
  VDC 14 -> 1 (C344: no via room within 2.5 mm).
- +2V5_AUX (9): no 0.25 mm path in 25 min; for hand routing.
- Unconnected 119 -> 106; DRC otherwise as before (clearance 12, shorts 5,
  courtyards 16); `check_board.py` PASS; rail drops unchanged.

### 2026-12-21: step 4, the power strip

- **Micro Architect: "grow it, add the power strip"** (beyond the 30 %
  ceiling). Why it was crowded: the 30 % went to the three added sockets
  (three 10.16 mm pitches); the 162 added parts went into Antmicro's area,
  19.4 % of it clear on all layers. The left edge is the bracket edge (USB-C
  J3, light pipe H2, LED row) and the bottom has the PCIe fingers, so the
  board is stretched instead: `stretch_board.py` moves everything left of
  x = 112 (between the supply column and the sockets' left ends) 15 mm west,
  edge and planes included. The load switches, their VDD_DIMM input
  capacitors and dividers stay, so their copper to the sockets is unchanged;
  VDD_DIMM takes the 15 mm (F.Cu + In9, stitched). Tracks across the cut
  were bridged; those beside the parts that stay (y 105.5-127.5) were
  deleted and re-routed (unconnected 106 -> 149 after the stretch). The bracket edge stays straight;
  the bracket-to-finger offset grows by 15 mm (the card was already a bench
  or riser card).
- Board outline 180.1 x 133.3 mm, 22,635 mm2 (Edge.Cuts polygon): +39.6 %
  on Antmicro's 16,211 mm2 (20,704 mm2, +27.7 %, before; the 2026-12-18
  "+31 %" was the 165 x 128.73 mm rectangle, larger than the polygon).
- **`place_strip.py`**: U51's mode resistors, VDD5, BOOT and BP1V5
  capacitors from 25-36 mm away to B.Cu under U51; U58 (VPP) and C385 to
  J18's left end; U53 (VTT_DDR3) with its REFIN divider, pull-ups and VTT
  capacitors to J19's left end. Other nets' copper KiCad's DRC finds
  against a placed pad is deleted and re-routed.
- **`dimm_rails.py`** adds pours: U51's switch node, VPP_DDR4, VTT_DDR3, a
  +2V5_AUX feed up the strip on In4 (from Antmicro's In4 area to U58), and
  a GND via beside each GND pad a pour cut off.
- Unconnected 106 -> 80; DRC otherwise as before (clearance 12, shorts 5,
  courtyards 16); `check_board.py` PASS. Rail drops at 8 A: DDR2 51.6 mV,
  DDR3 51.1 mV (68 % of +-75 mV; was 46.9), DDR4 34.3 mV.
- **Not moved, for the Micro Architect: U52 (VTT_DDR4).** J18's VTT pins
  are mid-socket (x 183.7). The only free B.Cu under J18 is beside the key
  peg, and a via from there lands in J18's SMD VTT pads (or a VTT link
  boxes in the VLDOIN pin). Options: a via in the socket pad, or VTT_DDR4
  by hand from U52 where it is.

Still open (80): +2V5_AUX to the I2C buffer U50 and J18.284 (8), VTT_DDR4
(6), +3V3 (7, the switches' pin 4 among them), the U51 pins VDD5 and EN3
and REFIN_DDR3/CT_DDR2 (boxed in), DDR5 VIN_BULK and DDR4_12V (6),
the I2C/SPD and interlock signals.

### 2026-12-21: step 4, U52 (VTT_DDR4) under J18

- **Micro Architect: "accept a via in the socket pad".** `place_strip.py`
  puts U52 and its parts on B.Cu under J18, between its two VTT pins
  (J18.77/221, x 183.65): U52 at (182.2, 87.8), the three VTT capacitors
  (C363-C365), the REFIN divider and capacitor (R278, R279, C358), the
  VREF capacitor C359, the PGOOD pull-up R280 and the VIN capacitor C360
  (U52 was 65 mm west of the pins and 33-37 mm below them). Two vias in J18.77 and an F.Cu link under
  the socket body to J18.221; `dimm_rails.py` adds a VTT_DDR4 B.Cu pour over
  U52's VO/VOSNS pins, the capacitors and the vias, and U52's VLDOIN via.
- U52's footprint has four thermal vias. At x 182.9 two landed on CK_N's
  In2 escape and the conflict clearing deleted CK_P/CK_N copper; at x 182.2
  they clear it by 0.25 mm and no signal copper was touched (skew 111
  unchanged). They are inside J18's courtyard: DRC `pth_inside_courtyard`
  x4, accepted (J18 is SMD; its VDD vias are there too).
- VREF_DDR4 and VTT_DDR4_EN start from escape vias the script places
  (`route_local.py` cannot drop a via inside the VDD_DDR4 outline), then
  `route_local.py` routes them; +3V3 to U52.10 by `--planes` (21.2 mm).
  The old REFIN_DDR4/VREF routes (vias at both ends, so not dangling) are
  deleted as copper with no pad in its group (207 items).
- Unconnected 80 -> 71; U52's nets complete. DRC otherwise as before
  (clearance 8, shorts 5, courtyards 16, skew 111, dangling 1: the A.CA0
  arc); `check_board.py` PASS. Rail drops at 8 A: DDR2 51.0 mV, DDR3
  50.7 mV, DDR4 36.0 mV (34.3 before: U52 takes part of the B.Cu pour;
  60 % of +-60 mV).

Still open (71): +2V5_AUX to U50 and J18.284 (8), +3V3 (7, the switches'
pin 4 among them), LSPD_SCL/SDA and LSPD_2V5_SCL (8), VIN_BULK and
DDR4_12V (6), VDDQ (3), DDR4_PRESENCE (3), the interlock nets, the U51
pins VDD5 and EN3, REFIN_DDR3 and CT_DDR2 (boxed in).

### 2026-12-21: step 4, the +2V5_AUX feeds

- **Micro Architect: "try the +2V5_AUX feed to U50 by script".**
- J18.284 (DDR4 VDDSPD) joined by `feed_2v5.py`: a 0.25 mm F.Cu stub off
  the pad to a via at (125.0, 91.75), In4 north to y 87.0, west between
  J18's VDD_DDR4 via rows and round its MP3 peg (which flashes on In4) at
  y 84.7, a via at (102.6, 84.7) and F.Cu into U58.1. Not into the In4
  strip: MASTER_n crosses it on In4 at y 87.8, and the fill north of it is
  a separate piece (the first trial landed there and stayed unconnected).
  Re-runs replace its own 9 items.
- The U50 group (U50.1, U50.5, R263.1, R264.1, R265.1, C337.1, C384.1) is
  not routable by the grid router (`route_local.py --power --reach 8`, new
  option, at 0.2 and 0.15 mm: only C337.1, by a 26 mm detour, not kept).
  The pads sit 1-3 mm north of Antmicro's 2 mm +2V5_AUX trunk (F.Cu,
  y 124.9) but are walled off on F.Cu by earlier local routes (VDDQ at
  y 122.85/123.25, WA_VCCO_DDR2 at y 123.05-123.2, a GND stub, MASTER_n),
  and the DDR5 bus fanout under them (In2, In6, In9, B.Cu) leaves almost
  no via spot. For hand work with KiCad's push-and-shove router: seven
  short F.Cu stubs south to the trunk, nudging those tracks.
- Unconnected 71 -> 70; DRC otherwise unchanged; `check_board.py` PASS.
- **Micro Architect: "try the pcb-router trial on the U50 area".** Not
  kept: ripping the walling nets in a band took all their copper
  board-wide, its cleanup deleted the +2V5_AUX trunk, and +2V5_AUX still
  failed (routed as a whole net). Details in layout-flow, "pcb-router to
  unwall a pad group". The U50 group stays for hand routing.

Still open (70): +2V5_AUX to the U50 group (7, above), +3V3 (7), LSPD_SCL/SDA
and LSPD_2V5_SCL (8), VIN_BULK and DDR4_12V (6), VDDQ (3), DDR4_PRESENCE (3),
the interlock nets, the U51 pins VDD5 and EN3, REFIN_DDR3 and CT_DDR2.
