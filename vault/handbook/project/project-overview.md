---
title: Project overview
summary: Two XCKU5P platforms - multi-socket DDR2..DDR5 with ECC, and soldered-down LPDDR2..LPDDR4 - the decisions of 2026-12-06 and 2026-12-12, and the task sequence.
---

# Project overview

## Goal

Testbeds for every standard in the DDR2/LPDDR2 to DDR5/LPDDR5 span, built on
Antmicro's open-hardware memory testers (KiCad, Apache-2.0). Two strands:

1. **Antmicro boards as-is.** The LPDDR4 Test Board (Kintex-7), the LPDDR4
   testbed and the DDR5 testbed are being fabricated from Antmicro's sources;
   the order packages are in `pcb-vendors/`.
2. **The DramTester-KU5P platforms.** Two boards on a Kintex UltraScale+
   XCKU5P-2FFVB676E (in place of the Artix UltraScale+ XCAU25P-2FFVB676I on
   Antmicro's RDIMM DDR5 Tester rev 2.x), with RTLDesignSherpa's memory
   controllers in front of each memory:
   - **DDR platform:** DDR5 RDIMM plus DDR4, DDR3 and DDR2 sockets on shared
     FPGA pins, one module at a time, ECC modules included; software selects
     the socket from its SPD.
   - **LPDDR platform:** LPDDR2, LPDDR3 and LPDDR4 soldered down, one HP bank
     each.
   Tracker: `vault/tracking/DramTester-KU5P/`. The 2026-12-06 plan was one
   carrier with swappable testbeds; it was replaced on 2026-12-12.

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
- ECC: DDR5 runs with ECC (2 x 40-bit subchannels, as on an EC8 RDIMM) and
  DDR4 with ECC (72-bit). (Corrected 2026-12-12: Antmicro's RDIMM tester
  already wires and routes the ECC lanes; it is not our enhancement.) LPDDR4/5 have no side-band
  ECC lanes in JEDEC; ECC there is inline (controller-side) and needs no board
  change.
- LPDDR4X and LPDDR5 are out of scope for the carrier: their 0.5-0.6 V I/O is
  below what UltraScale+ HP banks support.

## Revised decisions (Micro Architect, 2026-12-12)

- Two multi-socket platforms replace the swappable-testbed carrier; no
  custom testbeds.
- XCKU5P-2FFVB676E, the largest device in the FFVB676 footprint; the board
  stays on that footprint (no move to FFVD900 / KU11P for now). Never
  substitute an FFVA676 order code.
- Turnkey assembly at the PCB vendor, BGA X-ray inspection.
- DDR platform: shared-pin sockets, one module installed, SPD-driven rails
  and VCCO, rate set by a signal-integrity study (TASK-009).
- LPDDR platform: soldered LPDDR2/3/4, one HP bank and VCCO each, 16-bit
  channels. LPDDR2/3/4 modules do not exist (LPCAMM2 and SOCAMM are LPDDR5X).
- LPDDR5/5X need another FPGA that allows our own controller (TASK-010);
  LPDDR6 is deferred (TASK-011).
- Reed-Solomon on DDR5 needs x4-part EC8 RDIMMs: [[ecc-reed-solomon]].

## Task sequence (DramTester-KU5P)

| Task | What | Gates |
|---|---|---|
| TASK-001 | import the Antmicro references with provenance | TASK-004 working copy |
| TASK-002 | XCKU5P vs XCAU25P drop-in: Vivado device support, pin diff, ECC and LPDDR bank budgets, power, thermal, licence | TASK-004 |
| TASK-003 | DDR platform specification (sockets, SPD selection, ECC modules, host I/O, clocks) | TASK-004 |
| TASK-004 | DDR platform KiCad schematic, ERC clean, Vivado I/O-planning DRC | TASK-005 |
| TASK-005 | DDR platform layout from rev 2.x, UG583 rules, DRC clean | TASK-006 |
| TASK-006 | design review and fabrication package | ordering (Micro Architect) |
| TASK-008 | LPDDR platform specification (soldered LPDDR2/3/4, one bank each) | LPDDR schematic/layout tasks |
| TASK-009 | signal-integrity study for the shared DDR sockets | TASK-003 rate, TASK-005 |
| TASK-010 | an FPGA for LPDDR5/5X under our own controller | an LPDDR5 platform |
| TASK-011 | LPDDR6 (deferred until a device supports it) | - |
| TASK-007 | testbed set (dropped 2026-12-12) | - |

: DramTester-KU5P tasks (the tracker is the authority; this table is orientation)
