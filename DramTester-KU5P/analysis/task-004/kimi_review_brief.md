# TASK-004 schematic review brief (for Kimi)

Board: DramTester-KU5P DDR platform. This is Antmicro's DDR5 RDIMM tester
(Apache-2.0), reworked for an AMD XCKU5P-2FFVB676E FPGA. It adds a DDR4
socket, a DDR3 socket and a DDR2 socket next to the existing DDR5 socket,
with their supplies, SPD bus and power interlock. The Micro Architect is the
project owner. Task record:
`/mnt/data/github/DDRx-LPDDRx-Testbed/vault/tracking/DramTester-KU5P/task/closed/TASK-004.md`
(read it first: it records every decision and ruling, with sources).

Repo root: `/mnt/data/github/DDRx-LPDDRx-Testbed`. The paths below are full
paths.

## What to review

Look for real defects: wrong connections, wrong values, violated data-sheet
rules, missing parts, unsafe power behaviour. For each finding, give the
sheet, the reference designator or pin, the data-sheet page or table it
breaks, and how bad it is. Do not report style.

1. **Interlock and power sequencing (highest priority).**
   Sheet: `/mnt/data/github/DDRx-LPDDRx-Testbed/DramTester-KU5P/kicad/generated/dimm-interlock.kicad_sch`.
   - Per-socket VDD switches TPS22990 (U55/U59/U62) and the DDR4 VPP switch
     TPS22918 (U58).
   - Window comparators TPS3700: are the divider values right for each window?
     The windows are DDR2 1.7-1.9 V, DDR3/3L 1.28-1.58 V, DDR4 1.14-1.26 V and
     DDR5 VCCO 1.06-1.13 V.
   - Wired-AND enables, the BSS138 inhibit and the master switch SW6.
   - Can any single fault, or an unconfigured FPGA, power a socket at the
     wrong voltage?
   - **Known open item:** the DDR4 VPP/VDD power-down order. VDD and VPP
     share one enable. VDD discharges through the switch's 218 ohm
     quick-discharge path; VPP has no discharge. Argue whether VPP stays at or
     above VDD (JEDEC DDR4 requirement), or propose a fix.
2. **DIMM VDD regulator.**
   Sheet: `/mnt/data/github/DDRx-LPDDRx-Testbed/DramTester-KU5P/kicad/generated/dimm-vdd.kicad_sch`.
   - TPS546B24A (U51): strap resistors (VSEL, ADRSEL, MSEL1/2), compensation
     setting 9 at VOUT_SCALE_LOOP 0.25.
   - Power stage: L11 SLC1175-301ME, input and output capacitors.
   - PMBus address 0x14 must not collide with anything else on the power bus.
3. **VTT/VREF.**
   Sheet: `/mnt/data/github/DDRx-LPDDRx-Testbed/DramTester-KU5P/kicad/generated/dimm-vtt.kicad_sch`.
   - TPS51200 U52-U54, one per legacy socket, each fed from that socket's
     switched VDD.
   - DDR2's VREF-only mode: EN is tied low. Does REFOUT really stay on?
   - PGOOD and EN wiring to the interlock.
4. **Legacy SPD bus.**
   Sheet: `/mnt/data/github/DDRx-LPDDRx-Testbed/DramTester-KU5P/kicad/generated/legacy-spd.kicad_sch`.
   - PCA9517 U50 level translation 3.3 V to 2.5 V for DDR4.
   - SA straps (DDR4 SA=0, DDR3 SA=1, DDR2 SA=2), pull-ups, EVENT_n.
   - DDR4 NVDIMM-N hooks: SAVE_n, Presence, 12V via R322 not fitted.
5. **Socket sheets.**
   - `/mnt/data/github/DDRx-LPDDRx-Testbed/DramTester-KU5P/kicad/generated/ddr4-socket.kicad_sch`
   - `/mnt/data/github/DDRx-LPDDRx-Testbed/DramTester-KU5P/kicad/generated/ddr3-socket.kicad_sch`
   - `/mnt/data/github/DDRx-LPDDRx-Testbed/DramTester-KU5P/kicad/generated/ddr2-socket.kicad_sch`

   Check every socket pin against the module pinout. Check supply pins
   (VDD/VDDQ/VPP/VTT/VREFCA/VREFDQ/VDDSPD), and that NC/RFU pins are flagged.
   Shared address/command signals ride the DDR5 buses; the pin map is
   `/mnt/data/github/DDRx-LPDDRx-Testbed/DramTester-KU5P/analysis/task-004/pin_map.csv`
   and the socket net table is
   `/mnt/data/github/DDRx-LPDDRx-Testbed/DramTester-KU5P/analysis/task-004/socket_nets.csv`.
6. **Edits to Antmicro's own sheets.** Compare with the baseline at commit
   `fa0165e~1`, using `git -C /mnt/data/github/DDRx-LPDDRx-Testbed diff fa0165e~1 HEAD -- <file>`.
   - `/mnt/data/github/DDRx-LPDDRx-Testbed/DramTester-KU5P/kicad/fpga-mgt.kicad_sch`:
     HDMI removed. Unused GTY quad 226: RX on GND, TX and refclk left open,
     per UG578 Table 5-6.
   - `/mnt/data/github/DDRx-LPDDRx-Testbed/DramTester-KU5P/kicad/fpga-hp-banks.kicad_sch`:
     Ethernet and HyperRAM removed. Freed balls have no-connect flags.
   - `/mnt/data/github/DDRx-LPDDRx-Testbed/DramTester-KU5P/kicad/fpga-hd-banks.kicad_sch`:
     microSD and HDMI I2C removed, interlock select labels added.
   - `/mnt/data/github/DDRx-LPDDRx-Testbed/DramTester-KU5P/kicad/qspi-flash.kicad_sch`:
     HyperRAM half removed.
   - `/mnt/data/github/DDRx-LPDDRx-Testbed/DramTester-KU5P/kicad/dc-dc-io.kicad_sch`:
     MPM54304 U20 output 4 changed from 1.2 V to +2V5_AUX by MTP register
     0x0B = 0x9C.
   - `/mnt/data/github/DDRx-LPDDRx-Testbed/DramTester-KU5P/kicad/ddr5-rdimm.kicad_sch`:
     sheet blocks for the legacy sockets; the DDR5 switch Q25/Q26 is now
     gated by the interlock.
   - `/mnt/data/github/DDRx-LPDDRx-Testbed/DramTester-KU5P/kicad/supply.kicad_sch`
     and the root sheet
     `/mnt/data/github/DDRx-LPDDRx-Testbed/DramTester-KU5P/kicad/data-center-rdimm-ddr5-tester.kicad_sch`.
   - The SI5319 (U39) I2C pull-ups R276/R277 replaced pull-ups that were on
     the removed HDMI sheet.
7. **FPGA pin plan and XDCs.**
   - Files:
     `/mnt/data/github/DDRx-LPDDRx-Testbed/DramTester-KU5P/analysis/task-004/xdc/ddr4.xdc`,
     `ddr3.xdc`, `ddr3l.xdc`, `ddr2.xdc`, with Vivado DRC reports `drc_*.txt`
     in the same directory.
   - Check IOSTANDARD per generation and the bank VCCO.
   - Check DQS pins on byte-lane clock pins and differential pairs.
   - Check the 3.3 V signals (SPD, EVENT_n, interlock selects, Presence) only
     in 3.3 V HD banks.

## Out of scope

- PCB layout. The board still carries removed footprints; layout comes later.
- Antmicro's unchanged sheets, except where they connect to the changes above.
- DDR5 pin assignment (Antmicro's, unchanged).
- The single ERC waiver: MODE2 `same_local_global_label` in Antmicro's
  baseline, which is justified in TASK-004.

## What has already been checked by script

All in `/mnt/data/github/DDRx-LPDDRx-Testbed/DramTester-KU5P/analysis/task-004/`. Each check has a negative control.

Run them from that directory. Two interpreters are needed:

- `check_dimm_footprints.py` and `check_ic_footprints.py` need pymupdf: run
  them with the repo's venv,
  `/mnt/data/github/DDRx-LPDDRx-Testbed/.venv/bin/python <script>`.
- `check_antmicro_footprints.py` needs KiCad's `pcbnew` module: run it with
  the system `python3`, which KiCad installs it into.
- The others run with either.

- `check_netlist.py`: every socket pin is on its FPGA ball, rail or strap net.
  The interlock enable logic is evaluated over 4096 input combinations. GTY
  226 pins are checked.
- `check_drop_blocks.py`: the dropped blocks change nothing else.
- `check_dimm_footprints.py`, `check_ic_footprints.py`,
  `check_antmicro_footprints.py`: footprints against the drawing vectors and
  Antmicro's PCB.
- `check_dimm_symbols.py`, `check_ic_symbols.py`: symbols against pin tables
  and pads.
- ERC: one message, the waiver above.

The scripts check connectivity against tables built from the data sheets.
They do not check whether the design intent is right, so values, sequencing
and data-sheet rules are where an outside review helps most.

## References (full paths)

Spec and design notes:
- DDR platform spec (power is chapter 4, pin plan chapter 3, open choices chapter 7):
  `/mnt/data/github/DDRx-LPDDRx-Testbed/DramTester-KU5P/docs/ddr_platform_spec/ddr_platform_spec_index.md`
  - `/mnt/data/github/DDRx-LPDDRx-Testbed/DramTester-KU5P/docs/ddr_platform_spec/ch03_pin_plan/03_pin_plan.md`
  - `/mnt/data/github/DDRx-LPDDRx-Testbed/DramTester-KU5P/docs/ddr_platform_spec/ch04_power/04_power.md`
  - `/mnt/data/github/DDRx-LPDDRx-Testbed/DramTester-KU5P/docs/ddr_platform_spec/ch07_open/07_open.md`
  - The PDF of the spec: `/mnt/data/github/DDRx-LPDDRx-Testbed/DramTester-KU5P/docs/Archived/DramTester_DDR_Platform_Spec_v0.1.pdf`
- Shared pin map note: `/mnt/data/github/DDRx-LPDDRx-Testbed/vault/handbook/board/shared-pin-map.md`

FPGA:
- XCKU5P-FFVB676 package pin file (AMD):
  `/mnt/data/github/DDRx-LPDDRx-Testbed/DramTester-KU5P/analysis/task-002/xcku5p-ffvb676-2-e.tsv`
- UG578 v1.4, UltraScale GTY transceivers: text extraction at
  `/mnt/data/github/DDRx-LPDDRx-Testbed/references/vendor-datasheets/ug578_v1.4.txt`.
  The PDF was not kept; it is on docs.amd.com, UG578.

Vendor data sheets (all in `/mnt/data/github/DDRx-LPDDRx-Testbed/references/vendor-datasheets/`):

| File | Part | Used for |
|---|---|---|
| `tps546b24a.pdf` | TI TPS546B24A (SLUSE15A) | DIMM VDD buck U51 |
| `slc1175.pdf` | Coilcraft SLC1175 (Doc 838) | L11 |
| `tps51200.pdf` | TI TPS51200 (SLUS812E) | VTT/VREF U52-U54 |
| `tps22990.pdf` | TI TPS22990 | VDD switches U55/U59/U62 |
| `tps22918.pdf` | TI TPS22918 | DDR4 VPP switch U58 |
| `tps3700.pdf` | TI TPS3700 | window comparators |
| `mpds124i.pdf` | TI DDC0006A package drawing | TPS3700 footprint |
| `MPM54304.pdf` | MPS MPM54304 | U20 output 4 (+2V5_AUX) |
| `ENG_CD_1932000_H7.pdf` | TE 1-1932000-0 | DDR3 socket J19 |
| `ENG_CD_1489841_B4.pdf` | TE 3-1489841-1 | DDR2 socket J20 |
| `A700000013722481.pdf` | TE 1-1932000-0 product sheet | DDR3 socket |
| `MT36JSZF_72PZ.pdf`, `MT36JSZF_72PDZ.pdf`, `MT36KDZS_72PZ.pdf` | Micron DDR3 RDIMMs | DDR3 pinout, IDD |
| `MT18JSF_72AZ.pdf`, `MT9JSF12872AZ.pdf` | Micron DDR3 UDIMMs | DDR3 pinout, IDD |
| `MT18HTFxx72.pdf`, `MT18HTFxxx72AY.pdf` | Micron DDR2 RDIMM/UDIMM | DDR2 pinout, IDD |

Module pinouts as CSV, extracted from the above:
`/mnt/data/github/DDRx-LPDDRx-Testbed/DramTester-KU5P/analysis/task-004/pinouts/`

Reference designs:
- Antmicro DDR5 RDIMM tester, the baseline:
  `/mnt/data/github/DDRx-LPDDRx-Testbed/references/rdimm-ddr5-tester/`
- Antmicro DDR4 RDIMM tester, the source of the DDR4 socket, VPP and NVDIMM
  hook wiring:
  `/mnt/data/github/DDRx-LPDDRx-Testbed/references/data-center-dram-tester/`
  (schematic `DDR4.kicad_sch`)

JEDEC: DDR2 JESD79-2F is at
`/mnt/data/github/dfi-specs/ddr2-lpddr2/jedec/DDR2_JESD79-2F.pdf`. There is
no local copy of the DDR3 (JESD79-3) or DDR4 (JESD79-4) standards, or of the
DIMM standards (JESD21-C). Cite them from your own knowledge and say so.

Rendered sheets: run
`kicad-cli sch export pdf /mnt/data/github/DDRx-LPDDRx-Testbed/DramTester-KU5P/kicad/data-center-rdimm-ddr5-tester.kicad_sch -o <out>.pdf`
to get the whole schematic as one PDF.

## Abbreviations

| Term | Meaning |
|---|---|
| DIMM / RDIMM / UDIMM | Dual in-line memory module / registered / unbuffered |
| DRC / ERC | Design rule check / electrical rule check |
| GTY | AMD UltraScale+ transceiver type |
| MTP | Multiple-time programmable (register memory) |
| NC / RFU | Not connected / reserved for future use |
| NVDIMM-N | Non-volatile DIMM, type N |
| PG / PGOOD | Power good |
| PMBus | Power management bus |
| QOD | Quick output discharge |
| SPD | Serial presence detect (module EEPROM) |
| VCCO | FPGA I/O bank supply |
| VPP | DDR4 wordline pump supply (2.5 V) |
| VTT / VREF | Termination voltage / reference voltage |
| XDC | Xilinx design constraints file |
