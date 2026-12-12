# Memory Types and Modules

## Generations

| | DDR2 | DDR3 / DDR3L | DDR4 | DDR5 |
|---|---|---|---|---|
| Component standard | JESD79-2F | JESD79-3F (DDR3L: JESD79-3-1) | JESD79-4D | JESD79-5B |
| Module connector | 240-pin | 240-pin | 288-pin | 288-pin |
| VDD = VDDQ | 1.8 V | 1.5 V / 1.35 V | 1.2 V | 1.1 V, made on the module |
| Other supplies from the board | VREF | VREFCA, VREFDQ, VTT | VPP 2.5 V, VREFCA, VTT | 12 V bulk and 3.3 V management input to the module PMIC |
| FPGA I/O standard (HP bank) | SSTL18 | SSTL15 / SSTL135 | POD12 | as Antmicro's DDR5 gateware drives it at 1.1 V |
| JEDEC speed bins | 400-1066 Mb/s | 800-2133 Mb/s | 1600-3200 Mb/s | 3200 Mb/s and up |
| Modules tested | RDIMM and UDIMM, ECC and non-ECC | RDIMM and UDIMM, ECC and non-ECC | RDIMM and UDIMM, ECC and non-ECC | RDIMM, EC8 and non-ECC |
| PHY | RTLDesignSherpa's own UltraScale+ PHY | LiteDRAM `USPDDRPHY` | LiteDRAM `USPDDRPHY` | Antmicro's DDR5 gateware |

: The four generations on the DDR platform

The board's rate per generation is TASK-009's result: the empty sockets are
stubs on every shared line, and the KU5P HP banks set a ceiling of their own.
Antmicro rates its single-socket rev 2.x board at 2400 Mb/s for DDR5, below
the lowest JEDEC DDR5 bin; that is the reference point for DDR5, not a
promise for the shared bus.

## Registered and unbuffered modules

On DDR2, DDR3 and DDR4 a registered and an unbuffered module fit the same
socket (same key), so one socket per generation takes both. The difference
is electrical:

- **RDIMM.** The RCD re-drives command, address and clock to the DRAMs, so
  the FPGA sees one load per CA line. Adds one clock of CA latency, a parity
  input and an error output, and on DDR4 control words the controller
  programs at initialization. ECC modules are mostly RDIMMs.
- **UDIMM.** Every DRAM on the module loads the CA bus (8 to 18 loads), on
  top of the empty-socket stubs, so it will run slowest. No RCD to program.
  More clock pairs from the host (two or three, against one).

The board is wired for both on DDR2/DDR3/DDR4 and testing is mainly with
registered ECC modules. DDR5 is RDIMM only.

## Ranks and stacking

| | DDR2 | DDR3 | DDR4 | DDR5 RDIMM |
|---|---|---|---|---|
| Package ranks per module | 1-2 (4 on some RDIMMs) | 1-4 | 1-4 | 1-2 per subchannel |
| Chip selects from the host | up to 4 | up to 4 | up to 4 | 2 per subchannel |
| Stacked dies (3DS) | - | - | up to 8 per rank, chip ID C0-C2 | chip ID carried in the command |
| Bank groups x banks per group | 4 or 8 banks | 8 banks | 2-4 x 4 | 4-8 x 2-4 |

: Rank and bank structure per generation

The test module set includes multi-rank modules for every generation, so
rank switching, rank-to-rank turnarounds and ODT across ranks are exercised
on a single socket.

## Host-side signals per module

Approximate counts of the FPGA-driven signals for the widest module of each
generation (a x4 registered ECC module), to be confirmed against the module
standards before TASK-004:

| Group | DDR2 RDIMM | DDR3 RDIMM | DDR4 RDIMM | DDR5 RDIMM (both subchannels) |
|---|---|---|---|---|
| DQ + CB | 72 | 72 | 72 | 80 |
| DQS pairs (x4) | 18 (36 pins) | 18 (36 pins) | 18 (36 pins) | 20 (40 pins) |
| Address, bank, command | about 22 | about 22 | about 23 | 14 (CA0-6 per subchannel) |
| CS, CKE, ODT | 8 | 8 | 8 (+3 chip ID) | 4 CS |
| CK pairs | 1 (3 on UDIMM) | 1-2 (2 on UDIMM) | 1-2 | 2 |
| Parity, error, reset | 3 | 4 | 4 | about 5 |
| Total, approximate | about 143 | about 146 | about 150 | 147 on Antmicro's board |

: Approximate FPGA signal count per generation

On x8 modules the second strobe pin of each byte lane carries DM or DBI
instead, so a x8 module uses the same pins as a x4 one.
