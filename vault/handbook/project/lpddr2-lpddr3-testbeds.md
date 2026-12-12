---
title: LPDDR2/LPDDR3 testbeds on the LPDDR4 Test Board
summary: The plan for LPDDR2/LPDDR3 testbed modules on Antmicro's Kintex-7 LPDDR4 Test Board - why they are easier than LPDDR4, the connector pinout facts from the lpddr4-testbed, and the open rail-voltage question.
---

# LPDDR2/LPDDR3 testbeds on the LPDDR4 Test Board

> **Superseded 2026-12-12.** The Micro Architect replaced swappable testbeds
> with two platforms; LPDDR2/3/4 are now soldered down on the LPDDR platform
> (DramTester-KU5P TASK-008). The JEDEC rail values and connector facts below
> still hold.

Moved into the vault 2026-12-09 from `../antmicro/NOTES.md` (the parent
workspace note the README used to point at). Predates the DramTester-KU5P
carrier; the carrier's programmable VCCO with an ID interlock (DramTester-KU5P
TASK-003) is the general answer to the rail question below.

**Corrected against JEDEC on 2026-12-09.** The original note said LPDDR2/3
have single-ended CK/DQS and run 1.2 V on all three rails, and gave LPDDR4 as
1.1 / 1.1 / 0.6 V. JESD209-2F and JESD209-3C both define CK_t/CK_c and
DQS_t/DQS_c as differential, and both specify VDD1 = 1.8 V (1.70-1.95 V) with
VDD2 = VDDCA = VDDQ = 1.2 V. JESD209-4E gives LPDDR4 VDD1 = 1.8 V and VDD2 =
VDDQ = 1.1 V; a 0.6 V VDDQ is LPDDR4X. The text and matrix below carry the
corrected values.

## Landscape

- Base platform: Antmicro LPDDR4 Test Board (Kintex-7 XC7K70T), Apache-2.0.
  <https://github.com/antmicro/lpddr4-test-board>,
  <https://openhardware.antmicro.com/boards/lpddr4-test-board/>.
- Architecture: fixed FPGA mainboard plus swappable testbed modules in a DDR4
  SO-DIMM form factor with a custom pinout, NOT electrically compatible with
  off-the-shelf SO-DIMMs.
- Existing testbeds: `lpddr4-testbed` (one 200-ball WFBGA LPDDR4) and
  `lpddr5-testbed` (one LPDDR5).
- Controller/PHY: LiteDRAM (Antmicro contributed the LPDDR4 PHY; DFI exposed
  for custom controllers). Tristan integration:
  <https://github.com/antmicro/lpddr4-dram-controller-integration-soc>
  (Vivado project, Tristan LPDDR4 PHY and controller, Zephyr app over UART,
  raw bank/row/column access for rowhammer work).

## Why LPDDR2/3 are easier than LPDDR4

- One 16/32-bit channel per die, no DBI, and a simple supply set
  (VDD1 1.8 V, everything else 1.2 V). CK and DQS are differential, as on
  LPDDR4.
- LPDDR3 tops out at 1866 Mb/s and LPDDR2 at 1066 Mb/s, and both can run much
  slower, which eases soft-PHY timing closure and signal margin. For
  rowhammer-class work, low speed is an advantage.
- Fewer balls (LPDDR3 178, LPDDR2 134, against LPDDR4 200): easier escape
  routing, more forgiving length matching.
- LPDDR3 is still stocked new; LPDDR2 is mostly spot-market.

## Connector pinout facts (from the lpddr4-testbed KiCad sources)

- J1 has 260 pads.
- Only ONE LPDDR4 channel is wired (about 35 signal pins): 16 DQ, 2 DQS pairs,
  2 DMI, 6 CA, CK, CS, CKE, ODT, RESET. Every channel-B ball is unconnected.
- Signal region: pads about 154-210. Pads 1-50 are all GND.
- Unconnected spares: 51-92, 131-153, 212-245, 247-260 (about 100 pads).
- Power: 93-108 VDD2, 116-124 VDD1, 126/128/130 VDDQ; SDA/SCL on 127/129.
- Consequence: a full x32 LPDDR3 (or LPDDR2) channel fits with room to spare,
  and spare pads are free for scope test points.

## Open question: rail voltages (blocking for these testbeds)

The connector's VDD1/VDD2/VDDQ are generated on the mainboard. LPDDR2 and
LPDDR3 need VDD1 1.8 V and VDD2/VDDCA/VDDQ 1.2 V. LPDDR4 needs VDD1 1.8 V and
VDD2/VDDQ 1.1 V, or VDDQ 0.6 V if the board runs the part as LPDDR4X. VDD1
matches. VDD2 and VDDQ must move from 1.1 V (or 0.6 V) to 1.2 V, and the FPGA
bank VCCO driving the memory I/O must move with VDDQ. Check the mainboard
power section: which VDDQ the board actually generates, whether the rails are
resistor-programmable, or whether the mainboard needs rework.

## Plan

1. Settle the mainboard rail question above.
2. Pad-by-pad assignment for an LPDDR3 x32 testbed (JEDEC 178-ball to the
   connector), keeping Antmicro's ground interleave.
3. The same for LPDDR2 (134-ball) if wanted.
4. Testbed PCB in KiCad from the lpddr4-testbed project; hard-gold fingers.
5. Fab and assembly: a routine small low-layer-count board.
6. Gateware: LPDDR2/3 PHY plus init and training (LiteDRAM and the Rowhammer
   Tester have no LPDDR2/3 support); mode-register programming per JEDEC.
   RTLDesignSherpa's pumice (DDR2/LPDDR2) and scoria (DDR3/LPDDR3) controllers
   are the candidates for the controller side.
7. Bring-up: UART-driven raw bank/row/column harness, mirroring the Tristan
   Zephyr app.

## Coverage matrix

| Item | LPDDR4 (existing) | LPDDR3 (target) | LPDDR2 (target) |
|---|---|---|---|
| Balls | 200 WFBGA | 178 | 134 |
| Channels | 2 (only A wired) | 1 | 1 |
| DQ width wired | x16 | x32 (planned) | x16/x32 |
| CK/DQS | differential | differential | differential |
| DBI | yes | no | no |
| VDD1/VDD2/VDDQ | 1.8 / 1.1 / 1.1 V (VDDQ 0.6 V as LPDDR4X) | 1.8 / 1.2 / 1.2 V | 1.8 / 1.2 / 1.2 V |
| Max speed | 4266 Mb/s | 1866 Mb/s | 1066 Mb/s |
| PHY in LiteDRAM | yes | no, must write or port | no, must write or port |
| Testbed PCB | exists | to design | to design |

: LPDDR generations on the LPDDR4 Test Board
