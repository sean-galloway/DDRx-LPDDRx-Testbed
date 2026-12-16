# Host Interfaces, Clocks and Peripherals

## Kept from Antmicro's board

| Block | Part on AM-RDIMM | Why it stays |
|-------|------------------|--------------|
| USB-C debug: JTAG + UARTs | FT4232H | JTAG programming and the UART characterization harness over one cable; its EEPROM serial gives each board a unique JTAG identity |
| Configuration flash | W25Q128JW (QSPI) | boot without a host; the KU5P's uncompressed image is 123.5 Mb, so one image fits and a fallback image does not (chapter 7, choice 11) |
| PCIe x8 edge connector | transceiver quads 224-226 | host bandwidth for long test runs; uses transceiver pins, no HP banks |
| Transceiver reference clock | SI5319 | PCIe and other GTY clocks |
| System clock | 100 MHz LVDS oscillator | memory PHY and system reference (see Clocks) |
| Power entry, sequencing, monitors | barrel jack, LM3880, PAC1720/PAC1944 | unchanged unless TASK-002's power budget says otherwise |
| Temperature sensor, fan/heater PWM | TMP451 | FPGA temperature, and the fan and heater control used during tests |
| Buttons, LEDs | - | |

: Blocks kept

## Dropped

| Block | Part on AM-RDIMM | Frees |
|-------|------------------|-------|
| 1 GbE | KSZ9031 + RJ45 | bank 67 pins, board area |
| HyperRAM | IS66WVH16M8 | bank 67 pins |
| microSD | - | bank 67 pins; also removes connector J5, whose NPTH pad is in three of the baseline DRC errors (KWC) |
| HDMI (and its retimer) | SN65DP159 + connector | HD pins, bank 67 clock pin, board area |

: Blocks dropped

The HDMI control bus (HDMI_CTL) stays: it is also the I2C bus of the SI5319
clock multiplier (U39), which is kept. Its pull-ups were on the HDMI sheet and
move beside U39 (R276, R277). The SI5319's input from the FPGA and its output
to the GTY 226 reference clock keep their HDMI_ names. The freed GTY 226
lanes and the second reference clock (M6/M7) are left unconnected.

Dropping these leaves bank 67 holding only the 100 MHz clock input, so it can
move to VDDQ and become memory reserve if TASK-009 needs it.

## Host conventions

- The UART harness (one host program running against cocotb simulation and
  the board) uses one FT4232H UART channel; JTAG uses another. RTLDesignSherpa's
  Genesys2 uses two separate USB chips; this board keeps Antmicro's single
  chip, and the host tools select the channel by serial number and
  interface index.
- Every board gets a unique FT4232H serial at programming time, so board
  locking by JTAG serial works with several boards on one host.

## Clocks

| Clock | Source | Frequency | Notes |
|-------|--------|-----------|-------|
| Memory PHY reference | 100 MHz LVDS oscillator | 100 MHz | the PHY's PLL/MMCM derives every generation's rate; must enter a clock-capable pin the memory interface can reach (PG150 placement rules, checked by the I/O-planning DRC) |
| System clock | same oscillator or the MMCM | design-set | |
| GTY reference | SI5319 | 100 MHz class for PCIe | |
| FT4232H | 12 MHz resonator | 12 MHz | |

: Clocks

If the clock input stays in bank 67 and bank 67 moves to VDDQ, the LVDS
input must be legal at every VDDQ from 1.1 to 1.8 V (UG571); otherwise the
clock moves to a bank 64-66 clock-capable pin or the bank 67 move is
dropped. This is an open choice (chapter 7).
