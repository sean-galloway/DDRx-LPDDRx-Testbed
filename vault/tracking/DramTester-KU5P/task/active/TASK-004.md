# TASK-004: schematic capture for the XCKU5P carrier in KiCad

**Priority:** P1
**Status:** active
**Owner:** TBD

Filed 2026-12-06 at the Micro Architect's request (area created the same day; see the area INDEX for the decisions settled at creation).

Revised 2026-12-12: "the carrier" below is now the **DDR platform** (area
INDEX); the LPDDR platform's equivalent is filed once TASK-008 settles.
Assembly is turnkey at the PCB vendor.

Edit the working copy from TASK-001 to the spec from TASK-003, applying the pin and power changes from TASK-002.

Scope:

- FPGA symbol and footprint for XCKU5P-FFVB676 (generated from AMD's package file, not hand-entered), replacing the XCAU25P;
- power tree changes from TASK-002's budget; power-on sequencing per the XCKU5P data sheet;
- the programmable memory-bank VCCO regulator, the testbed ID EEPROM and the interlock from TASK-003;
- USB-JTAG and USB-UART per TASK-003;
- testbed connector pin assignment;
- ERC clean, with every waived ERC message listed and justified.

Pin-plan check before handing to layout: build a Vivado I/O-planning project for the XCKU5P with the carrier's pin assignment as an XDC and run its I/O DRC (bank voltage, DQS on byte-lane clock pins, differential pairs). The XDC is a deliverable: it becomes the board's constraint file.

Done when: ERC is clean, the Vivado I/O-planning DRC passes, and the schematic is reviewed.

## Scope revised (2026-12-12)

The original scope predates the two-platform plan. Against the DDR
platform spec (TASK-003): no testbed connector or testbed-ID EEPROM (TASK-007
dropped); USB keeps Antmicro's single FT4232H (spec chapter 5); the FPGA
symbol and footprint stay Antmicro's (TASK-002: same balls, same functions).
Steps, in order:

1. Socket pinouts from sources, and the shared FPGA pin map with its XDC and
   a Vivado I/O DRC (done, below).
2. Schematic: DDR4, DDR3 and DDR2 socket sheets on the shared nets, socket
   order DDR2-DDR3-DDR4-DDR5 from the FPGA (spec chapter 6); per-socket
   VDD/VPP/VTT/VREF and the SPD bus (chapter 4); the VDDQ window interlock;
   Ethernet, HyperRAM, microSD and HDMI removed (chapter 5).
3. ERC clean against the KiCad working-copy baseline, every waiver listed;
   netlist re-checked against pin_map.csv.
4. Review.

## Progress

**2026-12-12, step 1 done: pin map and I/O DRC** (Micro Architect: "Yes
continue").

Sources (`DramTester-KU5P/analysis/task-004/pinouts/`, one CSV per table):

- DDR4 288-pin: Antmicro's Data Center RDIMM DDR4 Tester (submodule
  `references/data-center-dram-tester` at e7c85eb), from its netlist; one
  symbol typo (`DQS_1_t`) corrected.
- DDR3 240-pin: five Micron tables (two dual-rank RDIMMs, one quad-rank
  RDIMM, one single- and one dual-rank UDIMM), parsed by
  `scripts/dimm_pinout_from_pdf.py`. The two dual-rank RDIMM tables agree
  on every pin; the quad-rank sheet confirms S2#/S3# on pins 79/198, the
  dual-rank UDIMM sheet CK1 on 63/64.
- DDR2 240-pin: Micron RDIMM and UDIMM tables (UDIMM: CK1 137/138, CK2
  220/221, A14 174).
- Vendor PDFs are local only (`references/vendor-datasheets/`, git-ignored).
- Source defects handled in the builder and printed as warnings: Micron's
  dual-rank UDIMM sheet prints "2.26" for pin 94 (DQS5 in every other
  table); the quad-rank sheet labels pin 134 "DM0/TDQS9" (DM1/TDQS10).
- Unconfirmed: DDR2 A15 on pin 173 (JEDEC pattern; only 4 Gb DDR2 parts use
  it); wired to the DDR4 ACT_n ball at no cost. Confirm against a JEDEC
  DDR2 module standard.

Pin map (`build_pin_map.py` -> `pin_map.csv`, `socket_nets.csv`):

- Antmicro's DDR5 assignment kept ball for ball. DDR4/3/2 data by nibble
  lane: bytes 0-3 on subchannel A, bytes 4-7 on subchannel B, CB on A.CB;
  every DIMM nibble stays in one FPGA nibble with its strobe on that byte
  group's DBC/QBC pins (checked).
- Command/address in bank 65 byte groups 1-3: DDR5's CA group plus the two
  subchannel-B check-bit nibbles. Shared by function where it exists (A0-A13,
  BA0-1, CS0-3, CKE, ODT, PAR, ALERT_n, RESET_n, CK0); DDR3/DDR2 RAS/CAS/WE
  on DDR4's RAS_n/A16, CAS_n/A15, WE_n/A14 balls, BA2/A14/A15 on BG0/BG1/
  ACT_n. CK1 (UDIMMs) and CK2 (DDR2 UDIMM) on the freed strobe pairs. DDR4
  A17 and C2 on free balls AF20 (bank 64) and M24 (bank 66).
- Balls: DDR5 150, DDR4 149, DDR3 145, DDR2 145; 152 of the 153 memory I/O
  used, 143 by all four generations.

XDC and DRC (`gen_xdc.py` -> `xdc/ddr4.xdc`, `ddr3.xdc`, `ddr3l.xdc`,
`ddr2.xdc`, `io_drc.tcl`): Vivado 2025.1 pin-planning design per generation
(POD12/SSTL12 at 1.2 V, SSTL15 at 1.5 V, SSTL135 at 1.35 V, SSTL18_I at
1.8 V, DCI, internal VREF), report_drc: 0 violations on all four (149, 145,
145, 145 ports). Negative control (DDR4 with one DQ moved to SSTL15) reports
4 violations (BIVC-1, BIVR-1, DCI cascade), so the check is armed. DDR5 has
no XDC here: Antmicro's assignment is unchanged and they publish no
constraint file.
