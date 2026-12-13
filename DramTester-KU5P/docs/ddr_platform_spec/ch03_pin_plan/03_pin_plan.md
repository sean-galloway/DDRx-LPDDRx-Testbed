# Shared Pin Plan

## Banks available

From Antmicro's netlist (T-002), on the XCAU25P; TASK-002 confirmed the
XCKU5P has the same balls, functions and banks:

| Bank | Type | Antmicro's use | VCCO on Antmicro's board |
|------|------|----------------|--------------------------|
| 64 | HP | RDIMM data (46) + ECC (2); 3 free | VDDQ (programmable) |
| 65 | HP | RDIMM CA/control (27) + ECC (20) + data (4); full | VDDQ |
| 66 | HP | RDIMM data (46) + ECC (2); 3 free | VDDQ |
| 67 | HP | Ethernet, HyperRAM, microSD, 100 MHz clock input, HDMI clock | fixed 1.8 V |
| 84, 86, 87 | HD | power control, SPD I2C, UARTs, JTAG, LEDs | 3.3 V class |

: FPGA banks and their present use

Banks 64-66 hold 156 balls, three of them VRP, so 153 memory I/O. Every
generation's widest module (chapter 2) needs 143-150 of them, so all four
fit in banks 64-66, with little margin. Bank 67 is the reserve, and it can
only take memory signals if its VCCO moves from the fixed 1.8 V to VDDQ
(chapter 4).

There is no room for a second channel: one more 72-bit channel needs about
145 more memory I/O, against bank 67's 52, and the HD banks cannot run DDR.

## Rules

1. **Data by nibble lane.** Every DIMM data nibble (four DQ and its strobe
   pair) lands on one FPGA nibble whose strobe is on that byte group's
   clock-capable (DBC/QBC) pins. DDR5's 20 nibble lanes (2 x (8 data + 2
   ECC)) are the frame; DDR4, DDR3 and DDR2 have 18 (16 data + 2 ECC) and
   take 18 of the 20, nibble for nibble. The two DDR5 nibble lanes no other
   generation uses free 12 pins for their extra command and control lines.
2. **x8 modules on the same pins.** On a x8 module the upper nibble's strobe
   pin carries DM/DBI, so the upper strobe pins must be plain-I/O capable as
   well. They are, on UltraScale+.
3. **Bit order within a nibble is free; nibble order within a byte is not.**
   DQ may be swapped within a nibble on each socket to ease routing (the PHY
   maps bits per generation); the strobe and its nibble may not be separated.
4. **CA sized for the widest case.** DDR4/DDR3 quad-rank RDIMMs need CS0-3
   plus CKE and ODT per rank pair, DDR4 3DS adds C0-C2, and UDIMMs need two
   or three clock pairs. Antmicro routes two chip selects per DDR5
   subchannel; the extra lines come from rule 1's spare nibbles and the six
   free balls in banks 64 and 66.
5. **CA shared by position.** Data must be shared (there are not enough pins
   for anything else). CA could have had per-generation groups in bank 67,
   but TASK-009's first result (chapter 6) shows shared CA passes at least
   as high as DQ, so bank 67 stays on 1.8 V.
6. **Every assignment passes the Vivado I/O-planning DRC** for the XCKU5P
   (bank voltage, strobes on clock-capable pins, differential pairs) before
   layout. The XDC that passes is the board's constraint file.

## Socket order

The order of the four sockets along the bus decides which generation pays
for the open stub beyond the populated socket. TASK-009's first result
(chapter 6) puts the fastest generation at the far end: DDR2, DDR3, DDR4,
DDR5 from the FPGA outward. That keeps DDR5 and DDR4 at their single-socket
rate and costs DDR3 one speed bin. Draft 0.1's default, DDR5 nearest the
FPGA where Antmicro's layout puts it, closed the DDR5 eye above 1600 MT/s.
