# Power and Module Selection

## What Antmicro's board already has

- **VDDQ** comes from one output of a multi-rail regulator module
  (MPM54304), trimmed by an I2C DAC (MCP4726) on the power-management I2C
  bus. It feeds VCCO of banks 64, 65 and 66, so the memory bank voltage is
  already software-set.
- **Bank 67** sits on a fixed 1.8 V.
- **The DDR5 RDIMM** takes 12 V bulk and 3.3 V management power and makes
  its own VDD, VDDQ and VPP on its PMIC; the board supplies no DRAM rail.
- **The DDR5 SPD hub** is on its own management bus segment, behind Antmicro's
  I2C/I3C level translator and switches.

## What the DDR platform adds

| Rail | For | Notes |
|------|-----|-------|
| VDD = VDDQ, programmable 1.2-1.8 V | DDR4, DDR3/DDR3L and DDR2 sockets | one regulator wired to all three sockets (only one is populated); sized from worst-case module currents in TASK-004 |
| VPP 2.5 V | DDR4 socket | switched, on only for a DDR4 module |
| VTT = VDD/2, sink and source | DDR3 and DDR4 sockets (DDR2 per its module standard) | a DDR termination regulator tracking VDD |
| VREFCA (and VREFDQ for DDR3) | DDR4, DDR3, DDR2 sockets | VDD/2, low noise, tracking VDD |
| VDDSPD 3.3 V | DDR2, DDR3 and DDR4 SPDs | always on, so a module can be identified while its main rails are off |
| VCCO 64-66 | FPGA memory banks | Antmicro's programmable VDDQ, now set to the module's VDDQ for every generation (1.1 to 1.8 V) |
| VCCO 67 | bank 67 | 1.8 V as now, or VDDQ if bank 67 carries memory signals (chapter 3, rule 5) |

: Supplies on the DDR platform

## SPD buses

- The DDR2, DDR3 and DDR4 SPDs share one 3.3 V I2C segment, each socket
  strapped to a different address (SA0-SA2), so software can read all three
  without a multiplexer.
- The DDR5 SPD hub keeps Antmicro's segment and level translation.
- A read of every socket at power-up also catches two modules installed at
  once; the board then enables nothing.

## Selection sequence

1. Power-up: every DRAM rail is off (DDR2-4 VDD, VPP, VTT and the DDR5 12 V
   switch). The FPGA's memory pins stay high-impedance until step 5, so
   nothing back-powers an unpowered module.
2. The FPGA, or the host through it, reads the SPD of each socket.
3. Exactly one module found: its SPD gives the generation, module type
   (RDIMM or UDIMM), voltage (DDR3L reads as 1.35 V capable), ranks, width
   and ECC. No module, or more than one: stop and report.
4. Set VDDQ (and so VCCO 64-66) to that generation's level, then enable the
   module's rails in its standard's power-up order, then check the
   power-good signals.
5. Release the memory pins and start the controller and PHY for that
   generation (one bitstream per generation, or one with all four PHYs; a
   gateware choice, not a board one).

## Interlock

A software-set VDDQ can be set wrong. The worst case is VCCO at 1.8 V
(DDR2) driving a 1.1 V DDR5 RCD or a 1.2 V DDR4 DRAM. The board needs a
hardware check that cannot be bypassed by software:

- the DRAM rail enables are hardware-gated by the regulator power-good and
  by the master-enable switch;
- a window comparator on VDDQ disables the DRAM rails and the DDR5 12 V
  switch if VDDQ leaves the window of the generation software selected;
- default after reset is all DRAM rails off, VDDQ at its lowest setting.

The exact circuit is a TASK-004 choice; this list is the requirement.
