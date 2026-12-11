---
title: Project overview
summary: One FPGA carrier plus swappable memory testbeds covering DDR2..DDR5 and LPDDR2..LPDDR4; the decisions settled on 2026-12-06 and the task sequence.
---

# Project overview

## Goal

Testbeds for every standard in the DDR2/LPDDR2 to DDR5/LPDDR5 span, built on
Antmicro's open-hardware memory testers (KiCad, Apache-2.0). Two strands:

1. **Antmicro boards as-is.** The LPDDR4 Test Board (Kintex-7), the LPDDR4
   testbed and the DDR5 testbed are being fabricated from Antmicro's sources;
   the order packages are in `pcb-vendors/`.
2. **The DramTester-KU5P carrier.** A rework of Antmicro's RDIMM DDR5 Tester
   rev 2.x around a Kintex UltraScale+ XCKU5P-FFVB676 (in place of the Artix
   UltraScale+ XCAU25P-FFVB676), taking swappable testbeds so one board, one
   FPGA family and one PHY style cover DDR2, DDR3, DDR4, DDR5 and
   LPDDR2/3/4, with RTLDesignSherpa's memory controllers in front of each.
   Tracker: `vault/tracking/DramTester-KU5P/`.

## Why a new carrier (board survey, 2026-12-06)

- No off-the-shelf dev board both runs a custom DDR4/DDR5 PHY and covers
  several memory generations.
- The Kintex-7 testers (LPDDR4 Test Board, DDR5 Tester rev 1.x) are I/O-speed
  bound.
- Antmicro already moved its RDIMM DDR5 Tester to UltraScale+ at rev 2.0
  (rated 2400 Mb/s), so that layout is the starting point.

## Settled decisions (Micro Architect, 2026-12-06)

- No Arm cores: a plain FPGA carrier, not a Zynq.
- XCKU5P in FFVB676, chosen because it shares the package code with
  Antmicro's XCAU25P. Whether it is a true drop-in is DramTester-KU5P
  TASK-002's question, not an assumption.
- Logic is not the constraint: the full RTLDesignSherpa basalt + gabbro
  Genesys2 rig routes at 60,526 LUTs, within either part.
- ECC is an enhancement over Antmicro's design: side-band ECC byte lanes so
  DDR5 runs with ECC (2 x 40-bit subchannels, as on an EC8 RDIMM) and DDR4
  with ECC (72-bit) falls out of the same wiring. LPDDR4/5 have no side-band
  ECC lanes in JEDEC; ECC there is inline (controller-side) and needs no board
  change.
- LPDDR4X and LPDDR5 are out of scope for the carrier: their 0.5-0.6 V I/O is
  below what UltraScale+ HP banks support.

## Task sequence (DramTester-KU5P)

| Task | What | Gates |
|---|---|---|
| TASK-001 | import the Antmicro references with provenance | TASK-004 working copy |
| TASK-002 | XCKU5P vs XCAU25P drop-in: pin diff, 80-DQ ECC budget, power, thermal, licence | TASK-004 |
| TASK-003 | carrier specification (memory types, connector, ECC lanes, VCCO interlock, host I/O, clocks) | TASK-004 |
| TASK-004 | KiCad schematic, ERC clean, Vivado I/O-planning DRC | TASK-005 |
| TASK-005 | PCB layout from rev 2.x, UG583 rules, DRC clean | TASK-006 |
| TASK-006 | design review and fabrication package | ordering (Micro Architect) |
| TASK-007 | testbed compatibility and the first testbed set | new testbed tasks |

: DramTester-KU5P tasks (the tracker is the authority; this table is orientation)
