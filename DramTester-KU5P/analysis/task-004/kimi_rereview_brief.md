# TASK-004 schematic re-review brief (for Kimi)

Your review of commit `58dc801` is
`/mnt/data/github/DDRx-LPDDRx-Testbed/DramTester-KU5P/analysis/task-004/kimi_review.md`.
This brief asks you to re-review only what changed in response to it. The
original brief, `kimi_review_brief.md` in the same directory, still holds
for context, paths and references.

Repo root: `/mnt/data/github/DDRx-LPDDRx-Testbed`. To see every change:

    git -C /mnt/data/github/DDRx-LPDDRx-Testbed diff 58dc801 HEAD -- DramTester-KU5P

## What changed

| Your item | Outcome | Record |
|---|---|---|
| F1, interlock windows overlap | Fixed: cross-inhibit on the socket selects | `vault/tracking/DramTester-KU5P/bug/closed/BUG-001.md` |
| F2, no U51 snubber | Fixed: R323 1 ohm (0.5 W 0805) + C397 1 nF from SW to GND | `vault/tracking/DramTester-KU5P/bug/closed/BUG-002.md` |
| V1, DDR4 VPP/VDD power-down | Deferred to a bring-up measurement; probe points TP29-TP31 added | `vault/tracking/DramTester-KU5P/issue/deferred/ISSUE-001.md` |
| V2, DDR2 pin 173 | Kept as A15, per Micron TN-47-03 Tables 8 and 13 | `vault/tracking/DramTester-KU5P/issue/closed/ISSUE-002.md` |

: Review items and outcomes

Each record gives the change, the checks and the reasoning. Read the record
before the sheet.

## What to review

Look for real defects in the changes. For each finding, give the sheet, the
reference designator or pin, the data-sheet page or table it breaks, and how
bad it is. Do not report style.

1. **Cross-inhibit (highest priority).**
   Sheet: `/mnt/data/github/DDRx-LPDDRx-Testbed/DramTester-KU5P/kicad/generated/dimm-interlock.kicad_sch`.
   - Q36-Q41 drain each legacy socket's EN while another legacy select is
     high. Q42-Q44 drain DDR5_ILK_OK while any legacy select is high. R324-R326
     are 47k pull-downs on ILK_SEL_DDR4/3/2.
   - Does any single fault, or an unconfigured FPGA, still enable two
     sockets, or one socket at a voltage above its generation's?
   - FPGA drive: each select now sees R324-R326 47k plus the 4.7k into a
     possibly grounded EN node. Is that within an LVCMOS33 HD-bank output's
     limits?
   - Is the BSS138PW's gate threshold met by a 3.3 V select over
     temperature?
2. **Window corner analysis.** `check_netlist.py`, function
   `window_corners`:
   - Are the TPS3700 corner equations and the truth-table reading right?
   - Is the acceptance rule (own supply +-1 %, approached from below) and the
     rejection rule (every higher generation's supply -1 %) the right test?
   - Spec chapter 4 now says the windows cannot be guard-banded inward.
     Check that argument.
3. **DDR5 hysteresis procedure.** The DDR5 window's upper edge can release
   as low as 1.0914 V, so DDR5 can stay disabled at 1.1 V after VDDQ was
   higher. Spec chapter 4's selection sequence now changes generation by way
   of the lowest VDDQ/VDD setting. Is that sufficient? Does any other window
   have the same trap?
4. **Snubber.** R323 is Panasonic ERJ-P6WJ1R0V, 1 ohm 5 % 0.5 W 0805. The
   dissipation estimate is C x V^2 x f = 1 nF x (12 V)^2 x 650 kHz = 94 mW.
   Is that estimate and the margin right? C397 is Murata
   GRM155R71H102KA01D, 50 V X7R 0402: does its rating or size matter here?
   Sheet: `/mnt/data/github/DDRx-LPDDRx-Testbed/DramTester-KU5P/kicad/generated/dimm-vdd.kicad_sch`.
5. **VPP/VDD measurement.** `ISSUE-001.md` gives the bring-up procedure and
   the pass criterion (VPP_DDR4 >= VDD_DDR4 at every sample after EN_DDR4
   falls). Is that criterion the right reading of JEDEC DDR4? Are the test
   cases enough?

Spec text to check against the circuit:
`/mnt/data/github/DDRx-LPDDRx-Testbed/DramTester-KU5P/docs/ddr_platform_spec/ch04_power/04_power.md`,
sections "Selection sequence" and "Interlock".

## Out of scope

- Everything your first review found no defect in, unless the changes
  above touch it.
- PCB layout.

## Checks already run at HEAD

Run them from `/mnt/data/github/DDRx-LPDDRx-Testbed/DramTester-KU5P/analysis/task-004/`.
`check_dimm_footprints.py` and `check_ic_footprints.py` need the repo's venv
(`/mnt/data/github/DDRx-LPDDRx-Testbed/.venv/bin/python`, for pymupdf).
`check_antmicro_footprints.py` needs the system `python3` (KiCad's `pcbnew`).
The others run with either.

- `check_netlist.py`: PASS.
  - The interlock logic is checked over 4096 input combinations. A socket is
    enabled only while it alone is selected; DDR5 only while no legacy
    socket is selected.
  - Negative controls: a cross-inhibit FET removed (32 errors); the snubber
    capacitor expected on VDC; a DDR5 divider resistor changed (window
    corners).
- `check_drop_blocks.py`, `check_ic_symbols.py`,
  `check_antmicro_footprints.py`, `check_dimm_symbols.py`,
  `check_dimm_footprints.py`, `check_ic_footprints.py`: PASS.
- ERC: one message, the MODE2 waiver.

## References

- TPS3700: `/mnt/data/github/DDRx-LPDDRx-Testbed/references/vendor-datasheets/tps3700.pdf`
  (SBVS187G; Electrical Characteristics, Table 1).
- TPS546B24A: `/mnt/data/github/DDRx-LPDDRx-Testbed/references/vendor-datasheets/tps546b24a.pdf`
  (SLUSE15A, section 8.2.2.8).
- TPS22918: `/mnt/data/github/DDRx-LPDDRx-Testbed/references/vendor-datasheets/tps22918.pdf`.
- Micron TN-47-03, DDR2 Module Pinout Decode Tables:
  https://dtsheet.com/doc/1384263/ddr2-module-pinout-decode-tables
- Panasonic ERJ-P6WJ1R0V listing:
  https://www.futureelectronics.com/p/passives--resistors--fixed-resistors/erj-p6wj1r0v-panasonic-7091524

## Abbreviations

| Term | Meaning |
|---|---|
| ERC | Electrical rule check |
| HD bank | AMD UltraScale+ high-density I/O bank |
| LVCMOS33 | 3.3 V CMOS I/O standard |
| QOD | Quick output discharge |
| VCCO | FPGA I/O bank supply |
| VDDQ | DRAM I/O supply; here also VCCO of banks 64-66 |
| VPP | DDR4 wordline pump supply (2.5 V) |

: Abbreviations
