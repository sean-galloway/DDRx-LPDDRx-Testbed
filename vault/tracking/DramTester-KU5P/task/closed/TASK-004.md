# TASK-004: schematic capture for the XCKU5P carrier in KiCad

**Priority:** P1
**Status:** closed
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
  **Confirmed 2026-12-17** (ISSUE-002): Micron TN-47-03 lists pin 173 as A15/NC
  (RDIMM) and A15 (UDIMM).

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

**2026-12-15, step 2 started: DDR3/DDR2 socket footprints** (Micro Architect
fetched TE's drawings).

- Parts: DDR3 TE 1-1932000-0 (drawing C-1932000 rev H7), DDR2 TE
  3-1489841-1 (C-1489841 rev B4); both vertical THT, retention barb, 2.67 mm
  tail for the 1.6 mm board. 3-1489841-2, first suggested, is the 3.18 mm
  tail for 2.36 mm boards; same footprint, wrong part.
- `gen_dimm_footprints.py` writes both into
  `DramTester-KU5P/kicad/lib/dramtester.pretty/` (project `fp-lib-table`
  entry `dramtester`): 4 rows at +-0.95/+-2.85 mm, 0.70 mm finished holes,
  1.00 mm pads, key slot 1.80 x 2.45 mm NPTH (after pin 48 DDR3, pin 64
  DDR2), 2.45 mm NPTH pegs at -7.5/130.5 mm, 142 mm courtyard, extractor
  shadow on Cmts.User. kicad-cli 10.0.7 loads and plots both.
- `check_dimm_footprints.py` against the drawing PDF vectors: 240/240 holes,
  worst error 0.006 mm (DDR3) and 0.001 mm (DDR2), pegs within 0.002 mm;
  negative control (DDR3 key split on the DDR2 drawing) fails at 2.5 mm.
- Pin numbering (pin 1 inner row, pin 2 outer, 121 outer, 122 inner) read
  from the drawing's pin callouts. The vector check covers positions, not
  numbers; the step 4 review re-reads the callouts against the footprint.
- Symbols `DIMM-240_DDR3` and `DIMM-240_DDR2` generated by
  `gen_dimm_symbols.py` from `socket_nets.csv` into
  `DramTester-KU5P/kicad/lib/dramtester.kicad_sym` (project `sym-lib-table`
  entry `dramtester`), footprint field set to the `dramtester:` footprints.
  Three units: data byte lanes, command/address/control/SPD, power.
  `check_dimm_symbols.py` reads the library back: 240/240 pins per socket,
  0 name mismatches against `socket_nets.csv`, all on grid, pin set equal to
  the footprint pads; negative control (DQ0/DQ1 swapped) gives 2 errors.
- Socket sheets: `gen_socket_sheets.py` writes
  `kicad/generated/{ddr4,ddr3,ddr2}-socket.kicad_sch` (J18 DDR4 on Antmicro's
  Bus_DDR4_2199155-1 symbol and footprint, copied to `lib/antmicro.pretty`
  under Apache-2.0; J19 DDR3; J20 DDR2) as children of the DDR5 sheet (paper
  now A2, sheet symbols below the existing content). Shared signals are
  members of the A/B/CTRL{DDR5_RDIMM} buses; VSS on GND; NC/RFU/MP flagged.
- A17/C2: `MEM_A17`/`MEM_C2` added to the DDR5_RDIMM alias, board nets now
  `CTRL.MEM_A17`/`CTRL.MEM_C2` (`build_pin_map.py`; pin map and XDCs
  regenerated, XDCs unchanged), labels on FPGA balls AF20/M24 replacing
  their no-connect flags.
- `check_netlist.py` (kicad-cli netlist): 584 ball-mapped socket pins, 0
  errors, every DDR4/3/2 signal on the net of its FPGA ball and the DDR5
  socket pin; negative control 2/2. OPEN, by design until the supply/SPD
  work: VDD, VDDQ, VPP, VTT, VREFCA/DQ, VDDSPD, 12V, SA0-2, SCL/SDA,
  EVENT_n, Presence, SAVE_n.
- ERC against the step-1 baseline: the same 797 footprint-link warnings
  (Antmicro footprints live only in the PCB) and 1 MODE2 label warning, plus
  34 unconnected sheet pins and 26 single-pin labels, all on the OPEN nets.

**2026-12-15, power design: findings and Micro Architect rulings.**

- Antmicro's DDR4 tester supply (TI TPS65295) cannot be reused for VDD: its
  VDDQ is sensed directly at a fixed 1.2 V (data sheet: VDDQSNS 1.188-1.212
  V, no feedback divider), so no 1.35/1.5/1.8 V. Its VPP is fixed 2.5 V.
- Antmicro's DDR4 schematic leaves the DIMM VREFCA pin on a one-pin net
  (netlist of `references/data-center-dram-tester`); ours drives it.
- Worst-case module VDD current from the Micron sheets on hand: MT36JSZF
  4 GB DDR3 RDIMM IDD7 8.0 A (MT36JSZF_72PZ); MT18JSF 2 GB UDIMM 5.5 A;
  MT18HTF DDR2 RDIMM 5.4 A.
- Gap in spec chapter 4's interlock: a window comparator on the window
  software selected does not stop software selecting the wrong generation
  while all three sockets share one VDD.
- **Ruled (Micro Architect, 2026-12-15):** per-socket VDD load switches,
  each closable only while VDD and VCCO 64-66 sit inside that socket's
  fixed, resistor-set window (DDR2 1.7-1.9 V, DDR3/DDR3L 1.28-1.58 V, DDR4
  1.14-1.26 V); spec chapter 4 to be updated to match.
- **Ruled:** module VDD from a second MPM54304 with all four channels in
  parallel (12 A) and an MCP4726 trim, the same scheme as Antmicro's VDDQ;
  subject to the data sheet confirming 4-phase parallel.
- **Superseded (2026-12-15):** the MPM54304 data sheet (Rev. 1.0, page 1
  and pin table) allows only channels 1+2 (2 x 3 A, 6 A) or 3+4 (2 x 2 A,
  4 A) in parallel, never all four, so one MPM54304 gives at most 6 A per
  output, short of the 8.0 A worst case. The same page shows channel 3,
  Antmicro's VDDQ_local, is a 2 A channel, not 3 A.
- **Ruled (Micro Architect, 2026-12-15):** module VDD from a TI TPS546B24A
  (20 A PMBus buck, VOUT 0.25-5.5 V by VOUT_COMMAND, VOUT/IOUT/temperature
  telemetry, margining). The PMBus setting replaces the MCP4726 trim.
  Symbol and footprint wait on the full TI data sheet: ti.com serves
  automated downloads a 10-page preview without the mechanical section.

**2026-12-15, SPD bus wired; spec chapter 4 updated.**

- Spec chapter 4 now carries the rulings: per-socket VDD (and DDR4 VPP)
  switches with non-overlapping fixed windows (DDR5 VCCO 1.06-1.13 V added
  so the DDR4 window does not overlap it), TPS546B24A for VDD, TPS51200 for
  VTT/VREF, and a 2.5 V always-on auxiliary rail from MPM54304 U20 output 4
  (today 1.2 V for the Ethernet PHY only, freed by its removal) for DDR4 VPP
  and DDR4 VDDSPD.
- Finding: DDR4 VDDSPD is 2.5 V nominal (Antmicro's DDR4 tester ties it to
  VPP and runs its SPD bus at 2.5 V through a translator); the spec's single
  3.3 V VDDSPD was wrong for DDR4. The DDR5 segment (1.8 V, hub at 0x50
  with HSA low) cannot be shared with the legacy SPDs.
- Legacy SPD segment: bank 84 balls Y16 (SCL), W16 (SDA), 3.3 V, 4.7k
  pull-ups; DDR3/DDR2 SPDs on it directly, DDR4 behind PCA9517 U50 (A side
  2.5 V, EN tied to VCC(A)); EVENT_n: DDR4 on Y13 (10k to 2.5 V), DDR3 on
  AA13 (10k to 3.3 V). Straps DDR4 SA=0, DDR3 SA=1, DDR2 SA=2, tied
  directly. `gen_spd_sheet.py` writes `generated/legacy-spd.kicad_sch`
  (U50, R261-R266, C337-C338); `+2V5_AUX` power symbol added to the
  `dramtester` library.
- `check_netlist.py`: 0 errors; SPD pins now checked (rails, straps, bus
  nodes, buffer B side on the balls); negative controls 2/2 (swapped DQ)
  and 1/1 (wrong strap). OPEN: VDD, VDDQ, VPP, VTT, VREFCA/DQ, and DDR4
  12V, Presence, SAVE_n.
- XDCs gain `lspd_scl/sda`, `ddr4_event_n`, `ddr3_event_n` (LVCMOS33);
  Vivado I/O DRC 0 violations on all four (153/149/149/149 ports),
  negative control 4.
- ERC: +9 footprint-link warnings (the new Antmicro-library parts, same
  class as the baseline), 1 power_pin_not_driven on +2V5_AUX until U20
  output 4 is reworked, open sheet pins down to the module supplies.

**2026-12-15, VDD regulator and VTT/VREF parts: footprints and symbols.**

- Full TI data sheets fetched by the Micro Architect (TPS546B24A SLUSE15A,
  181 pages; TPS51200 SLUS812E, 40 pages).
- Footprints `TI_RVF0040A` and `TI_DRC0010J` (`gen_ic_footprints.py`,
  library `dramtester_ic`) from TI's example board layout and stencil
  pages, thermal vias as drawn. `check_ic_footprints.py` reads the drawing
  vectors: every pad, via, thermal outline and paste window within 0.0001 mm
  after one scale fit; pad-number labels agree (8 and 4); negative control
  (side columns 0.1 mm apart) fails.
- Symbols `TPS546B24A`, `TPS51200` (`gen_ic_symbols.py`): every pin checked
  against the data-sheet pin-table text and the footprint pads by
  `check_ic_symbols.py`; negative control 2/2.
- TPS546B24A straps (data sheet Tables 7-8 to 7-18), standalone at
  12 V in:
  - VSEL divider code 4, R2G code 0 (7.15k to BP1V5, 4.64k to AGND): boot
    1.2 V, VOUT_SCALE_LOOP 0.25, range 1-3 V. Boots at the lowest
    generation's level; software sets 1.35/1.5/1.8 V over PMBus.
  - ADRSEL 10.0k to AGND, no divider: PMBus 0x14, SYNC auto. The power bus
    already uses 0x10, 0x18, 0x30, 0x31, 0x4C, 0x4D, 0x50, 0x58, 0x60, 0x68,
    0x69 (Antmicro's sheet notes).
  - MSEL2 10.0k to AGND, no divider: standalone, OC warn/fault 15/19 A,
    TON_RISE 3 ms.
  - MSEL1 17.8k / 26.1k: 650 kHz, compensation setting 9, from TI's 1.2 V,
    12 V example (section 8.2). **Open:** that compensation is TI's for
    VOUT_SCALE_LOOP 0.5; at 0.25 (our 1-3 V range) the voltage-loop gain
    halves. Recompute with the data sheet's equations 26-30 for 1.2 and
    1.8 V before layout; COMPENSATION_CONFIG is also PMBus-writable.
  - Power stage from TI's example: 300 nH Coilcraft SLC1175-301ME;
    2 x 330 uF KEMET T520-B (in Antmicro's library) and 6 x 100 uF
    ceramic out; 4 x 22 uF 25 V and 3 x 6.8-10 nF in; BOOT 100 nF; VDD5
    4.7 uF; BP1V5 1 uF; AVIN 1 uF with a 10 ohm filter. The inductor needs
    Coilcraft's drawing (site refuses automated downloads).
- VTT/VREF: one TPS51200 per socket, fed from that socket's switched VDD
  (VLDOIN, and REFIN = VDD/2 by two equal resistors). A single TPS51200 on
  the shared VDD would put VTT on an idle module's termination. DDR2 (no
  VTT pin) uses only REFOUT for VREF, with EN held low: REFOUT stays on
  with EN low ("REFOUT is independent of the EN pin state", SLUS812E
  6.3.3 and 6.3.5), and switches off and discharges when REFIN falls below
  0.375 V, so an unselected socket gets no VREF either. VIN from +3V3.

**2026-12-15, DIMM VDD regulator sheet.**

- Coilcraft SLC1175 data sheet fetched by the Micro Architect (Document
  838-1/838-2, rev 03/12/26). SLC1175-301ME: 300 nH, Isat 27 A at 10 % drop,
  Irms 58 A at 20 C rise. Footprint `Coilcraft_SLC1175` from the recommended
  land pattern (2.60 x 3.35 mm pads, 7.95 mm centres); the drawing is not to
  scale and its numbers are outlined glyphs, so `check_ic_footprints.py`
  prints it NOT CHECKED. **Step 4 review: re-read it against Document 838-2.**
- Compensation resolved: the data sheet's voltage-loop target (equation 30)
  scales with 1/VOUT_SCALE_LOOP; with our output bank (T520B ESR 40 mohm
  against TI's 6 mohm, 0805 ceramics derated at 1.8 V) it comes to about 8
  at scale 0.25. TI's bench halved its own computed gain for margin, so
  setting 9 (current loop 3, voltage loop 4; TI's 17.8k/26.1k) is used.
  Loop gain does not depend on VOUT within the range, so one setting covers
  1.2-1.8 V; raise it over PMBus (COMPENSATION_CONFIG) on the bench if the
  transient response needs it.
- `gen_vdd_sheet.py` writes `generated/dimm-vdd.kicad_sch` (page 23, under
  Supply; U51, L11, C339-C357, R267-R275, a PWR_FLAG on AVIN): PVIN from
  VDC, EN/UVLO on the sequencer's EN3, PMBus on PWR.SCL/SDA (0x14), output
  `VDD_DIMM` sensed at the regulator (sense moves to the switch common point
  in layout), `VDD_DIMM_PG` and `VDD_DIMM_ALERT_n` pulled up to +3V3 for the
  interlock. New strap resistors `R_7k15/4k64/17k8/26k1_0402` in
  `dramtester_ic`, cloned from Antmicro's R_10k_0402 with Bourns
  CR0402-FX part numbers by Antmicro's own code scheme.
- `check_netlist.py`: VDD sheet 0 errors (all pins; PWR.SCL/SDA reach U19,
  EN3 and VDC reach U20); negative control caught. ERC: +28 footprint-link
  warnings (Antmicro library parts, baseline class); no new error.

**2026-12-15, dropped blocks removed; U20 output 4 is +2V5_AUX.**

- `drop_blocks.py` (with `sch_graph.py`) removed the Ethernet sheet (U15
  KSZ9031, J6, 62 parts), the HDMI + SD Card sheet (U38 SN65DP159, J4, J5,
  J11, 94 parts), the HyperRAM half of the flash sheet (U1, C1-C4, R1, R2;
  the sheet is now "QSPI Flash", `qspi-flash.kicad_sch`; the W25Q128JW
  configuration flash is untouched) and the 16 HDMI AC-coupling capacitors
  on the MGT sheet. 827 -> 650 parts.
- 62 FPGA balls freed, each with a no-connect flag: Ethernet RGMII 17 and
  HyperRAM 13 (bank 67 / HP), microSD 7, HDMI I2C and GPIO 9 (HD), GTY 226
  lanes 14 and refclk 1 (M6/M7). The GTY pins are left unconnected as
  UG578 allows for unused transceivers. **Step 4: confirm against UG578.**
- Kept on purpose: HDMI_CTL is also the SI5319's (U39) I2C bus. Its 2.2k
  pull-ups were on the HDMI sheet, so R276/R277 (to +3V3) now sit beside
  U39. The SI5319 paths (HDMI_REC_CLK_*, HDMI_SI5319_CLK_*) keep their names.
- U20 output 4: labels `1V2_*` -> `2V5_*`, the +1V2 power symbol is now
  `+2V5_AUX`, which joins the SPD sheet's rail. No part changes. Antmicro sets
  all four U20 outputs by register with FB tied to VOUT (R168 0R fitted,
  R169 DNP), so the change is the MTP value: reg 0x0B = 0x9C (Vout_Select4 =
  1, V_Ref4 = 0.83 V, 2.49 V +-1.5 %). The note is on the DC-DC IO sheet. The
  unprogrammed 1.5 V default is under-voltage only. C193 (22u 0603) is the
  same part as on the 5 V output. **Bring-up: program U20 buck 4 before a
  DDR4 module goes in.**
- `check_drop_blocks.py` diffs the netlist against 42e211b: 0 errors.
  Dropped parts gone, every freed ball alone, every other surviving node
  with the same neighbours (+1V2 merged into +2V5_AUX), R276/R277 on U39
  SCL/SDA and +3V3. Negative controls 81 (>= 2) and 1 (= 1). `drop_blocks.py`
  re-run: no change. Socket/SPD/VDD generators re-run: stable.
  `check_netlist.py` PASS.
- ERC: `power_pin_not_driven` on +2V5_AUX is gone. Footprint-link
  warnings 834 -> 657 (removed parts). Unchanged: 14 `pin_not_connected` and
  6 `isolated_pin_label` (the open module-supply sheet pins), 1 MODE2
  `same_local_global_label` (baseline).
- The PCB still holds the removed footprints until layout updates from the
  schematic.

**2026-12-15, VTT/VREF sheet; socket supply pins wired.**

- The socket sheet blocks in `ddr5-rdimm.kicad_sch` now carry per-socket
  global labels on their supply pins: `VDD_<gen>` (VDD, and VDDQ on DDR2),
  `VTT_<gen>`, `VREF_<gen>` (VREFCA, and DDR3's VREFDQ, from one REFOUT),
  `VPP_DDR4`. These are the load-switch outputs. The DDR4 NVDIMM-only pins
  (12V, Presence, SAVE_n) are still open.
- `gen_vtt_sheet.py` writes `generated/dimm-vtt.kicad_sch` (page 24, under
  Supply): U52 (DDR4), U53 (DDR3), U54 (DDR2) TPS51200, with R278-R287 and
  C358-C378. Values are from TI's 3.3 V-input DDR3 example (SLUS812E Figure
  7-1):
  - REFIN: 10k/10k from VDD_<gen>, plus 1 nF;
  - VLDOIN: 2 x 10 uF; VO: 3 x 10 uF;
  - REFOUT: 0.1 uF; VIN: 4.7 uF on +3V3;
  - PGOOD: 10k pull-up (`VTT_<gen>_PG`). TI shows 100k, but the board's
    100k left with the HDMI sheet;
  - EN: on `VTT_<gen>_EN` with a 10k pull-down, so VTT stays off until
    the interlock enables it.

  DDR2 makes VREF only: EN is tied low, PGOOD is not connected, and VO and
  VLDOIN get one 10 uF each. New part: `C_1n_0402` (Murata
  GRM155R71H102KA01D, X7R), cloned from Antmicro's C_100n in
  `dramtester_ic`. `gen_vdd_sheet.py` now has a shared `build()`; the VDD
  sheet output is byte-identical.
- `check_netlist.py`: socket supply pins are now checked against their rail
  (0 errors; OPEN is down to 12V x2, Presence, SAVE_n). VTT sheet: 95 pins,
  0 errors. Global labels and power pins are checked against the net of
  that name (the VDD sheet passes this too). New negative control: REFOUT
  expected on VTT, which must fail.
- ERC: `pin_not_connected` 14 -> 3 (the NVDIMM pins); `isolated_pin_label`
  6 -> 2. Three new `power_pin_not_driven` errors (U52-U54 VLDOIN on
  VDD_DDRx), which clear when the load switches drive those rails.
- Next: the load switches and window comparators. Proposed TI parts, waiting
  on their data sheets:
  - TPS22990: VDD switch, one per socket;
  - TPS22918: DDR4 VPP switch;
  - TPS3700: window comparator, two per legacy socket (VDD and VCCO), one
    for DDR5 VCCO.

### 2026-12-15: board size

- The Micro Architect ruled that the board may grow up to 10% beyond
  Antmicro's outline (165 x 98.25 mm, from the PCB's Edge.Cuts) if needed
  (spec chapter 7, choice 12). Layout uses that room only where the four
  sockets, the per-socket supplies and the interlock need it.
- 2026-12-16: the Micro Architect clarified the limit as board area, and
  widened it: the area may grow 10-30% (16,211 mm2 today; 17,833 to
  21,075 mm2). Aim for the low end; the full 30% is the ceiling.

### 2026-12-16: the interlock

- `gen_interlock_sheet.py` writes `kicad/generated/dimm-interlock.kicad_sch`
  (page 25, under Supply, 68 parts) to spec chapter 4:
  - TPS22990 U55/U59/U62 per legacy socket: VDD_DIMM to VDD_<g>, CT 10 nF
    (about 0.2 ms rise), PG on VTT_<g>_EN with 10k to +3V3 (DDR2's PG to
    GND); TPS22918 U58 for VPP_DDR4 from +2V5_AUX (CT and QOD open).
  - TPS3700 per socket on VDD_DIMM and on VDDQ, plus one for DDR5 VCCO.
    Dividers are E192 0.1 % thin film, cloned from Antmicro's Yageo
    RT0402 part. The nominal edges are within 0.1 % of the windows; each
    edge can move about 1.3 % with the comparator's 1 % reference.
  - Enables are wired-AND nodes: FPGA select (AB15/AB14/AC13, 4.7k in,
    47k down; PUDC_B is strapped high, so the pins float until
    configured), both windows, and a BSS138 on ILK_INH. ILK_INH is low only
    while the CVS-03B master switch SW6 is on and VDD_DIMM_PG is good.
  - DDR5: a BSS138 in series with the sources of Antmicro's Q25/Q26, gated
    by the DDR5 window and the master switch.
- Edits outside the sheet: VTT EN pull-downs dropped (PG drives EN), a
  PWR_FLAG on VDD_DIMM, the Q25/Q26 source stubs on `ddr5-rdimm`, and
  the select labels on `fpga-hd-banks`. The XDCs gain `ilk_sel_ddr4/3/2`
  (LVCMOS33); the Vivado I/O DRC is 0 violations for every generation, and
  the negative control is 4.
- Parts from drawings: footprints TI_DML0010A (the VOUT comb and the VIN
  pad are solder-mask defined) and TI_DBV0006A match TI's vectors to
  0.0000 mm. There are three negative controls. Symbols TPS22990, TPS22918
  and TPS3700 match the pin tables, with a TPS3700 OUTA/OUTB swap as the
  control.
- `check_netlist.py`: 206 interlock pins, 0 errors. The enable logic is
  evaluated from the netlist for all 4096 combinations of master, power
  good, selects and windows, with 0 errors. Bypassing the master switch
  gives 384 errors.
- ERC: the VLDOIN `power_pin_not_driven` errors are gone; footprint links
  750 (7 of them the TPS3700s); otherwise the same as before.
- **Done the same day:** the TPS3700 footprint `TI_DDC0006A`, from TI's
  package drawing MPDS124I (drawing 4214841/E). The data sheet has no
  package pages. The pads are 1.1 x 0.6 mm at 0.95 mm pitch, with the
  columns 2.7 mm apart. `check_ic_footprints.py` matches the copper and
  stencil vectors with 0.0000 mm error. A new control, the columns at DBV's
  2.6 mm, fails as it must. `check_ic_symbols.py`: PASS with nothing
  pending. ERC footprint-link issues: 743, all of them Antmicro libraries
  that KiCad's library configuration does not include.
- **Step 4 review:** the DDR4 power-down order. VDD and VPP share
  EN_DDR4, so every turn-off opens both at once.
  - Power-up: VPP leads, since the TPS22918's rise with CT open is faster
    than the TPS22990's 0.2 ms.
  - Power-down: VDD discharges through the TPS22990's 218-ohm quick
    discharge, and VPP has none, so VPP should decay more slowly and stay at
    or above VDD. This is not verified; measure it at bring-up. A separate
    VPP enable would need its own window comparators.
  - Also check the sheet's layout by eye (generated style, A2).

### 2026-12-16: DDR4 NVDIMM-N pins

The last three socket pins are now wired, as on Antmicro's DDR4 tester (its
netlist: R186, R185, R157, TP10, balls AF22 and Y10). NVDIMMs stay out of
scope (spec chapter 1); these are hooks only.

- SAVE_n (pin 230): FPGA ball AE18, a free N12 ball in bank 64, so it runs
  at VDDQ (1.2 V with DDR4, as Antmicro's 1.2 V ball). It is a pin-map row
  (`build_pin_map.py`, net `CTRL.MEM_SAVE_n`) and LVCMOS12 in the DDR4 XDC
  only. While the FPGA is unconfigured the ball floats, but the interlock
  keeps the DDR4 socket unpowered then.
- Presence (pin 57): `DDR4_PRESENCE`, ball AC14 (bank 84, 3.3 V, the last
  free ball there), R320 47k to +3V3 (Antmicro: 100k; 47k is already on the
  board), R321 0R to GND not fitted. It is in every generation's XDC.
- 12V (pins 1, 145): `DDR4_12V`, test point TP28, R322 0R from VDC not
  fitted. Fitting R322 feeds 12 V to the socket around the interlock.
- Parts are on the legacy SPD sheet (13 parts). `check_netlist.py` checks
  that sheet's table too (31 pins, 0 errors; new negative control: the
  presence pull-up expected on GND). Socket pins: 0 errors, nothing OPEN.
- Vivado I/O DRC: DDR4 158 ports, DDR3/DDR3L/DDR2 153 each, 0 violations;
  negative control 4.
- ERC: `pin_not_connected` 3 -> 0, `isolated_pin_label` 2 -> 0, footprint
  links 743 -> 747 (R320-R322 and TP28, Antmicro's libraries). What is left
  is the footprint-link class and the MODE2 label clash (step 3 waivers).

### 2026-12-16: step 3, ERC

- The 747 `footprint_link_issues` all had one cause: Antmicro's parts name
  `antmicro-footprints`, a global library on their machines that is not in
  their repository. `gen_antmicro_footprints.py` exports the 62 footprints
  that placed symbols name from their DDR5 tester PCB, where they are
  embedded, into `kicad/lib/antmicro-footprints.pretty`. It is listed in
  `fp-lib-table` and is otherwise unmodified (Apache-2.0).
  `check_antmicro_footprints.py` places each one back at all 766 board
  instances: 0 errors on pads (to 1 nm) and courtyards. Negative controls (a
  pad or a courtyard line moved 0.05 mm) both fail.
- ERC: 1 message, waived:

  | Message | Where | Why waived |
  |---|---|---|
  | `same_local_global_label` MODE2 | `fpga-config.kicad_sch`: local and global label MODE2 on one sheet | In Antmicro's baseline unchanged (their ERC: the same message). The netlist has one MODE2 net, SW4 pin 5, R14 and FPGA ball AF12, so the mode switch reaches the FPGA as intended. Renaming would hand-edit Antmicro's sheet for a cosmetic warning. |

- Netlist against `pin_map.csv`: `check_netlist.py` PASS (above).
- Step 3 is done. Step 4, the review, is next.

### 2026-12-16: step 4 review, unused GTY pins (UG578)

- Read against UG578 v1.4 (19 Dec 2025), Table 5-6 and "Analog Power
  Supply Pins". Quad 226 is unused now, but it stays powered, because its
  power supply group also feeds the PCIe quads 224 and 225.
  - TX pairs: "If a transmitter is not used, leave the associated pin pair
    unconnected." Left open: correct.
  - Reference clocks: "leave the reference clock input pins unconnected."
    MGTREFCLK1 of 224/225/226 and MGTREFCLK0 of 225 are open: correct.
  - **RX pairs: "If a receiver will never be used under any conditions,
    connect the associated pin pair to GND."** All four of quad 226's RX pairs
    were floating (three freed by the HDMI drop; Antmicro already left RX3
    open). Fixed: `drop_blocks.py` replaces their no-connects with GND
    symbols (M1 M2 K1 K2 H1 H2 F1 F2).
  - MGTRREF/MGTAVTTRCAL: unchanged; the PSG is powered and used.
- `check_netlist.py` checks the eight receivers are on GND and that quad
  226's TX and MGTREFCLK1 balls are unconnected; the negative control (a TX
  ball expected on GND) gives 1 error. PASS.
- `check_drop_blocks.py` diffed the working tree against 42e211b, so every
  sheet added since then broke it. It now compares the two commits it was
  written for, 42e211b and e4f3125: PASS.
- ERC: still only the MODE2 waiver.

### 2026-12-16: step 4 review, footprints read by eye

- **SLC1175** (`Coilcraft_SLC1175`) re-read against Document 838-2 (rev
  03/12/26), rendered at 400 dpi. Recommended land pattern: pads 2.60 mm
  (0.102 in) across by 3.35 mm (0.132 in) along the 10.8 mm axis, centres
  7.95 mm (0.313 in). Footprint: pads 2.6 x 3.35 at y = +-3.975, body 7.5 x
  10.8 on F.Fab, courtyard 0.25 mm clear of body and pads. Matches. The
  terminal (2.11 wide, 2.40 nom long) lies inside each pad. Still not
  machine-checked (outlined glyphs); this is the read-back.
- **DIMM pin numbering** re-read from the callouts on sheet 3 of
  ENG_CD_1932000 (H7) and ENG_CD_1489841 (B4), "viewed from connector
  side" (top). Both drawings, rows top to bottom: PIN 121 (outer, x = 0),
  PIN 122 (inner, x = 1.0), PIN 1 (inner, x = 0), PIN 2 (outer, x = 1.0);
  PIN 240 and PIN 120 at the far end in the 122 and 2 rows. The footprints
  have 121 at y -2.85, 122 at -0.95, 1 at +0.95, 2 at +2.85, and 240/120 at
  x = 123. Match. The keys fit the modules: DDR3 47.00 + 2.50 = 49.5 mm
  (48 pins before the key, 72 after), DDR2 63.00 + 2.50 = 65.5 mm (64
  before, 56 after).

### 2026-12-16: step 4 review, generated-sheet readability

- On every generated sheet (DDR4/3/2 sockets, legacy SPD, DIMM VDD, VTT,
  interlock), labels sat on the pin ends and covered the pin numbers,
  adjacent GND symbols touched, and the "Pg. n" intersheet references
  were drawn on top of the global labels.
- Fixed in the generators (method in the handbook note, "Generated sheets:
  readable by construction"):
  - 5.08 mm stubs to every label and power symbol;
  - runs of same-rail pins share one symbol;
  - intersheet references placed past the label text;
  - IC references above the value;
  - wider passive pitch on the VTT (66.04 mm) and interlock (58.42 mm)
    sheets;
  - the two VDD-sheet PWR_FLAGs moved apart;
  - `GND_ROT` corrected for vertical pins.
- Regenerated twice: identical files. `check_netlist.py` PASS (the netlist
  is unchanged in connectivity). ERC: only the MODE2 waiver. Rendered and
  read: no label covers a pin number or another label.


### 2026-12-17: step 4, external review (Kimi)

- The brief now says to run the check scripts with `.venv/bin/python`. Two
  of them need pymupdf, which the system interpreter does not have.
- The review is `DramTester-KU5P/analysis/task-004/kimi_review.md`
  (reviewed at 58dc801). Its two open verification items, V1 and V2, are now
  issues:
  - DramTester-KU5P ISSUE-001: the DDR4 VPP/VDD power-down order. The circuit
    favours VPP staying above VDD, but without module shutdown currents
    there is no proof that holds for every load. Measure it at bring-up, or
    split the enables.
  - DramTester-KU5P ISSUE-002: DDR2 pin 173, A15 or NC. Confirm it against
    JESD21-C and the target high-density modules.
- Its two major findings, each checked against the local data sheet, are
  now bugs:
  - DramTester-KU5P BUG-001 (F1): the interlock windows overlap at the
    TPS3700's tolerance corners (VIT+ 396-404 mV). The DDR5/DDR4 gap is
    10 mV, so the spec's "at most one socket" guarantee does not hold.
  - DramTester-KU5P BUG-002 (F2): there is no R-C snubber on U51's switch
    node. SLUSE15A section 8.2.2.8 says one "must be placed".
- Kimi found no other defects. Step 4 stays open until both bugs are fixed
  and re-checked.
- BUG-002 fixed the same day: R323 (1 ohm, 0.5 W 0805) and C397 (1 nF)
  from SW to GND on the VDD sheet. `check_netlist.py` checks the branch,
  with a negative control.
- BUG-001 fixed the same day (the Micro Architect chose the cross-inhibit):
  - Each legacy select inhibits the other legacy sockets and DDR5
    (Q36-Q44), and each select has a 47k pull-down (R324-R326).
  - `check_netlist.py` now also checks every window at every tolerance
    corner, with a negative control.
  - Spec chapter 4 is updated.
  - Found on the way: the DDR5 window can stay closed at 1.1 V when VDDQ is
    lowered from above, so generation changes go by way of the lowest
    setting (chapter 4, selection sequence).
- Step 4: both review defects are fixed. ISSUE-001 (VPP/VDD power-down) and
  ISSUE-002 (DDR2 pin 173) stay open as verification items.

### 2026-12-17: the review's open items (Micro Architect: "do the recommended")

- ISSUE-002 closed. DDR2 pin 173 is A15, per Micron TN-47-03 (Rev. B 8/04,
  Tables 8 and 13), so the wiring is unchanged. `build_pin_map.py` now cites
  the source; the pin tables rebuild byte-identical.
- ISSUE-001 deferred until the board is assembled. The measurement is the
  recommended closure, and splitting the enables is the fallback.
  - Probe points added to the interlock sheet: TP29 VDD_DDR4, TP30
    VPP_DDR4, TP31 EN_DDR4 (trigger).
  - The procedure and the pass criterion are in the issue.
  - `check_netlist.py` PASS (interlock: 83 parts, 242 pins). ERC: only the
    MODE2 waiver.
- A re-review brief for Kimi covers everything changed since the review:
  `analysis/task-004/kimi_rereview_brief.md`.
- Step 4 is done apart from that re-review. Once it comes back clean,
  TASK-004 can close; ISSUE-001 then carries over to bring-up.


### 2026-12-17: re-review (Kimi) and its findings

Report: `analysis/task-004/kimi_rereview.md`, at `83f1fe9`. Three findings:

- **F1, single fault in the cross-inhibit:** accepted as a documented limit (Micro Architect, 2026-12-17),
  not a defect. The spec's Interlock section now says exclusivity holds
  with every interlock part working; an open inhibit transistor removes
  that inhibit, so software selects one socket at a time as well. Single-
  fault tolerance would need a redesigned select chain.
- **F2, setpoint error:** BUG-003. The window check now uses the VDDQ
  regulator's 1.5 % (MPM54304 VFB3) and the divider resistors' 25 ppm/C.
  DDR5 failed (RED), so its divider is now 34k / 1.78k / 19.1k, window
  1.05-1.15 V, with 15.3 mV worst-case margin each side.
- **F3, R323 tolerance field:** BUG-004, fixed.
- Section 5: ISSUE-001's procedure gains pre-trigger capture and the
  upstream power-loss cases (whole board, VDD_DIMM, +2V5_AUX).
- Kimi confirmed the rest: FPGA select load 0.772 mA, BSS138PW gate drive,
  the corner equations, the guard-band argument, the snubber values.
- All seven check scripts PASS; ERC only the MODE2 waiver.

### 2026-12-17: closed (Micro Architect)

Closed without a third review. The re-review's changes since `83f1fe9`
(the DDR5 divider, the checker budget, R323's tolerance) are covered by
`check_netlist.py` at every tolerance corner, with the DDR5 negative
control firing. The spec is rebuilt as draft 0.2
(`docs/DramTester_DDR_Platform_Spec_v0.2.pdf`, 47 pages; 0.1 moved to
`docs/Archived/`).

Carried forward:

- ISSUE-001 (DDR4 VPP/VDD power-down) is deferred to bring-up, with its
  procedure in the issue.
- Snubber tuning (R323/C397) from the measured switch-node waveform at
  bring-up (BUG-002).
- Layout is TASK-005.
