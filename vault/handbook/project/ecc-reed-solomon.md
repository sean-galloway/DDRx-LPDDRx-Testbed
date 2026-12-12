---
title: ECC and Reed-Solomon on the DDR platform
summary: Which modules carry side-band ECC, why Reed-Solomon chip correction on DDR5 needs x4-part EC8 RDIMMs, and how the RS(10,8) interleave maps onto a subchannel burst.
---

# ECC and Reed-Solomon on the DDR platform

The Micro Architect's target (2026-12-12) is Reed-Solomon ECC on DDR5 with
ECC modules, on the DDR platform (DramTester-KU5P TASK-003).

## What the board carries

- **DDR5 RDIMM (EC8):** each subchannel is 40 bits, 32 DQ + 8 CB, with 10
  DQS pairs (DQS8/9 strobe the CB nibbles on x4 modules). Antmicro's RDIMM
  tester already wires and routes all of it on both subchannels to HP banks
  64-66 (checked from its netlist and layout, 2026-12-11: CB nets average
  60-64 mm with 2 vias each). No board change is needed for ECC.
- **DDR4 ECC DIMM:** 72 bits, 64 DQ + 8 CB.
- **LPDDR:** no side-band ECC lanes in JEDEC. ECC is inline, stored in the
  array by the controller; it needs no pins.

## Why x4 parts for Reed-Solomon

A burst on one DDR5 subchannel is BL16. With **x4 parts** the subchannel has
10 chips (8 data + 2 check), and each chip delivers 4 bits x 16 beats = 64
bits = 8 bytes per burst. Interleave 8 codewords of **RS(10,8) over
GF(2^8)**, each codeword taking one byte from each chip: two check symbols
correct one bad symbol per codeword, so the code corrects any single failed
chip (chipkill).

With **x8 parts** the subchannel has 5 chips (4 data + 1 check). One check
symbol per codeword can detect a failed chip but not correct it.

So the module requirement is an **EC8 RDIMM built from x4 parts**. Overhead
is the usual 25% (8 check bits per 32 data bits). DDR5's on-die ECC (inside
each chip) runs regardless and does not replace this.

## Open points

- Whether the controller also wants a stronger mode across both subchannels
  (a longer code spanning 20 chips) is a gateware decision, not a board one.
- Module part numbers for the x4 EC8 RDIMMs go in TASK-003.
