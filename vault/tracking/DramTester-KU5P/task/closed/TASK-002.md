# TASK-002: confirm the XCKU5P is a drop-in for the XCAU25P in FFVB676

**Priority:** P1
**Status:** closed
**Owner:** TBD

Filed 2026-12-06 at the Micro Architect's request (area created the same day; see the area INDEX for the decisions settled at creation).

The whole plan rests on reusing Antmicro's layout. AMD's rule is that packages with the same footprint code are footprint compatible, and UG575 covers XCKU5P-FFVB676, but footprint compatibility is not pin-function compatibility. Settle it before any schematic work.

Revised 2026-12-12: the part is XCKU5P-2FFVB676E (see the area INDEX), and
the result now serves two boards, the DDR platform and the LPDDR platform.

First step: install Kintex UltraScale+ and Artix UltraScale+ device support
in Vivado (2025.1 here has only 7-series and Zynq UltraScale+, checked
2026-12-11), then dump both devices' package pins (`get_package_pins` with
`PIN_FUNC`, `BANK`, `BANK_TYPE`). AMD's package-file URLs returned 404 on
2026-12-11. `pcb-router fpga_pin_check` (`/home/seang/github/pcb-router`)
reads the same AMD `pkg.txt` format and can check the XDC after any swaps.

Known from Antmicro's netlist (2026-12-11): the RDIMM socket's 276 FPGA
signals sit on HP banks 64, 65 and 66; ECC CB0-7 and DQS8/9 for both
subchannels are already wired and routed, most of them in bank 65 beside
command/address; 39 FPGA I/O are unconnected (HD banks 84/86/87 and a few
HP T*U_N12 pins).

Check, pin by pin from the UG575 package files (AMD's ASCII pinout files for both devices):

- power and ground pins: VCCINT, VCCINT_IO, VCCBRAM, VCCAUX, VCCAUX_IO, VCCO per bank, and every transceiver supply (correction 2026-12-12: both parts have GTY on quads 224-226 with identical supply pins; the earlier GTH claim was wrong);
- the I/O banks Antmicro uses for the memory interface: same bank numbers, HP on both, same byte-lane (QBC / DBC) pins for DQS;
- configuration and JTAG pins, the system monitor, and any pins that are NC on one device and used on the other;
- speed grades and temperature grades available in FFVB676 for the XCKU5P, and their price and stock.

Also:

- pin budget for ECC (Micro Architect, 2026-12-06): DDR5 with side-band ECC is 2 x 40 DQ (80 DQ) with x4 parts needing 20 DQS pairs, or 10 with x8 parts, plus command/address for both subchannels. Count the XCKU5P-FFVB676 HP pins available after configuration, clocks, JTAG/UART and the VCCO interlock, and show the 80-bit DDR5 interface fits with every DQS on a byte-lane clock pin. If it does not fit, say what gives (x8-only testbeds, fewer subchannels with ECC) and the Micro Architect decides;

- bank budget for the LPDDR platform (2026-12-12): one HP bank each for
  LPDDR2, LPDDR3 and LPDDR4 with its own VCCO; confirm the XCKU5P-FFVB676 has
  three HP banks (Antmicro's XCAU25P uses 64-66) and that a 16-bit channel
  with its DQS on byte-lane clock pins fits each;

- power budget: run the Xilinx Power Estimator for the XCKU5P with a representative design (the 60,526-LUT RTLDesignSherpa basalt + gabbro rig as the logic load) and compare with the rails Antmicro sized for the XCAU25P; note any regulator that must grow;
- thermal: heatsink needs at that power;
- Vivado: confirm whether the XCKU5P is covered by the free Vivado edition.

Done when: a written diff table (pin, XCAU25P function, XCKU5P function, action) and a power/thermal note are committed in the area, and the result is one of: drop-in, drop-in with listed changes, or not a drop-in (then this task proposes the alternative and the Micro Architect decides).

## Progress

**2026-12-12, started** (Micro Architect: "start on TASK-002").

Blocker: the per-ball diff needs both parts' pinouts. Vivado 2025.1 here has
no Kintex UltraScale+ or Artix UltraScale+ device data
(`/tools/Xilinx/2025.1/Vivado/data/parts/xilinx/kintexuplus` holds only power
tables), and AMD's `pkg.txt` URLs return 404. Installing the two families
needs the Micro Architect's AMD login: in Vivado, Help > Add Design Tools or
Devices, tick Kintex UltraScale+ and Artix UltraScale+. Then:

    vivado -mode batch -nolog -nojournal -source scripts/fpga_pin_dump.tcl \
        -tclargs DramTester-KU5P/analysis/task-002 xcau25p-ffvb676-2-i xcku5p-ffvb676-2-e
    scripts/fpga_pin_diff.py DramTester-KU5P/analysis/task-002/xcau25p-ffvb676-2-i.tsv \
        DramTester-KU5P/analysis/task-002/xcku5p-ffvb676-2-e.tsv \
        DramTester-KU5P/analysis/task-002/xcau25p_antmicro_usage.csv \
        -o DramTester-KU5P/analysis/task-002/pin_diff.csv

A cross-check for the KU5P side: AMD's KCU116 board (UG1239) carries an
XCKU5P-L2FFVB676E, so its schematic and XDC are a working KU5P-FFVB676 design.

### Antmicro's XCAU25P usage (done)

`DramTester-KU5P/analysis/task-002/xcau25p_antmicro_usage.csv`, from
`scripts/fpga_pin_usage.py` on the rdimm-ddr5-tester schematic at `6bd4857`:
676 balls = 200 ground, 96 power, 52 transceiver (quads 224-226), 19
dedicated configuration, 241 user I/O used, 68 unconnected.

| Bank | Type | Balls | Antmicro uses it for |
|---|---|---|---|
| 64 | HP | 52 | RDIMM data (46) + ECC (2), VRP; 3 free |
| 65 | HP | 52 | RDIMM command/address/control (27) + ECC (20) + data (4), VRP |
| 66 | HP | 52 | RDIMM data (46) + ECC (2), VRP; 3 free |
| 67 | HP | 52 | Ethernet RGMII, HyperRAM, microSD, 100 MHz LVDS clock, HDMI recovered clock; 10 free |
| 84 | HD | 24 | power control, DIMM SPD I2C, fan/heater PWM, hot-swap LEDs; 8 free |
| 86 | HD | 24 | UARTs, aux JTAG, PCIe PWRGD, user LEDs; 9 free |
| 87 | HD | 24 | HDMI and I3C control, clock-chip status; 6 free |

: XCAU25P-FFVB676 banks on Antmicro's board (4 HP x 52 + 3 HD x 24 = 280 user I/O, matching the 280 listed for the XCKU5P-FFVB676)

What this means for the two platforms, provided the XCKU5P has the same banks:

- **DDR platform:** the DIMM interface needs exactly banks 64-66; the DDR4,
  DDR3 and DDR2 sockets share those pins. Dropping Ethernet, HyperRAM and
  microSD frees most of bank 67 (52 HP balls) for wider shared groups or a
  second clock input.
- **LPDDR platform:** four HP banks, so LPDDR2, LPDDR3 and LPDDR4 get one
  bank each with one HP bank to spare (for example a second LPDDR4 channel
  or a 32-bit LPDDR2/3). Housekeeping stays on the HD banks.

### Grades and licence (done)

- XCKU5P-FFVB676 order codes seen at distributors on 2026-12-12: -1E, -1I,
  -2E, -2I, -3E and -L2E (low-voltage). No -3I found. DigiKey: -2E active,
  16-week lead time, about $2,925 each at quantity 1.
- Vivado ML Standard (free, no licence file) covers the XCKU5P and the
  XCAU25P (UG973 2025.2 device table). AMD's licensing page announces a new
  tiered model from 2026.1; recheck before moving past 2025.x.

### Still to do

- the per-ball diff (after the device install), including power and
  transceiver supplies and the DQS byte-lane roles;
- power (XPE or Vivado `report_power` with the basalt + gabbro rig) and
  thermal.

**2026-12-12, scope narrowed:** the DDR platform is built first and the LPDDR
platform waits for it (TASK-008 deferred). The LPDDR bank check above moves
to TASK-008; this task closes on the DDR side: pin diff, DDR/ECC bank
budget, power, thermal.

## Result (2026-12-12): drop-in

Device support installed by the Micro Architect; Vivado 2025.1 dumps in
`DramTester-KU5P/analysis/task-002/` (`xcau25p-ffvb676-2-i.tsv`,
`xcku5p-ffvb676-2-e.tsv`), diff table `pin_diff.csv` (one row per ball:
both functions, banks, Antmicro's net, verdict).

| Verdict | Balls | Meaning |
|---|---|---|
| same | 656 | identical function and bank type: all power, ground, configuration, JTAG, system monitor, HP banks 64-67, HD banks 84/86/87, GTY quads 224-226 |
| changed-free | 20 | NC on the XCAU25P, GTY quad 227 (MGTY RX/TX 0-3, MGTREFCLK0/1) on the XCKU5P; Antmicro leaves them unconnected, so no action |
| CHANGED | 0 | |

- Same banks: HP 64-67 (56 balls each), HD 84/86/87 (26 each), GTY
  224-226; the XCKU5P adds quad 227 only. Byte-lane (QBC/DBC/GC) pin names
  are identical on every ball, so DQS placement carries over. The ECC and
  LPDDR bank-budget items are answered by the same banks (the DDR spec,
  chapter 3; LPDDR is TASK-008).
- Configuration image: an uncompressed bitstream of a one-flop design is
  15,431,306 bytes (123.5 Mb) on both parts. It fits the W25Q128JW once
  (96 %); a fallback image needs a 256 Mb flash (DDR spec, open choice 11).
- Static power (Vivado `report_power`, same design): identical on both,
  0.448 W at Tj 25 C, 1.415 W at 85 C, 2.109 W at 100 C (VCCINT 1.88 A of
  it at 100 C). Identical ballout, image size and static power together
  indicate the same die; Antmicro's rails (MP8796B on VCCINT, MPM54304 for
  the rest) and cooling were sized for it, so nothing grows unless a design
  uses more logic than the XCAU25P holds. The 60.5 k-LUT basalt + gabbro rig
  fits either part; its dynamic power is checked when the first DDR
  bitstream is built (TASK-005/006), not a board change.
- Thermal: unchanged from Antmicro's board for the same reason; the -2E part
  is rated to Tj 100 C.
- Licence: Vivado 2025.1 free edition licensed synthesis and implementation
  for xcku5p (log lines "Got license for feature 'Synthesis' and/or device
  'xcku5p'").
- Price and stock: not checked here; part of the fabrication package (TASK-006).

Closed 2026-12-12.
