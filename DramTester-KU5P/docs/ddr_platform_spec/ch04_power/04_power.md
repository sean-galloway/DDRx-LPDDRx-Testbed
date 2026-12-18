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
| VDD = VDDQ, programmable 1.2-1.8 V | DDR4, DDR3/DDR3L and DDR2 sockets | one TI TPS546B24A (20 A, set over PMBus, reads back voltage and current), reaching each socket through that socket's own load switch (Interlock, below); worst-case module 8.0 A (MT36JSZF DDR3 RDIMM, IDD7) |
| 2.5 V auxiliary, always on | DDR4 VPP and DDR4 VDDSPD | output 4 of Antmicro's MPM54304 U20, freed by removing the Ethernet PHY it fed (chapter 5). Antmicro sets every U20 output by register with FB tied to VOUT (R168 fitted, R169 DNP), so the change is the MTP value, not a divider: register 0x0B = 0x9C (Vout_Select4 = 1, V_Ref4 = 0.83 V) gives 2.49 V, 2.453-2.527 V at the data sheet's 1.5 %. An unprogrammed module starts at its 1.5 V default, below the rail, never above it; a divider would turn that default into 3.75 V |
| VPP 2.5 V | DDR4 socket | the 2.5 V auxiliary rail through a load switch, on only for a DDR4 module |
| VTT = VDD/2, sink and source | DDR3 and DDR4 sockets | TI TPS51200 tracking VDD; DDR2 modules have no VTT pin (they terminate on the module) |
| VREFCA (DDR4 and DDR2), VREFCA and VREFDQ (DDR3) | DDR4, DDR3, DDR2 sockets | VDD/2 from the TPS51200's buffered REFOUT |
| VDDSPD 3.3 V, always on | DDR3 and DDR2 SPDs | the board's +3V3 |
| VDDSPD 2.5 V, always on | DDR4 SPD | the 2.5 V auxiliary rail (JEDEC DDR4 VDDSPD is 2.5 V nominal; Antmicro's DDR4 tester runs it from 2.5 V) |
| VCCO 64-66 | FPGA memory banks | Antmicro's programmable VDDQ, now set to the module's VDDQ for every generation (1.1 to 1.8 V) |
| VCCO 67 | bank 67 | 1.8 V as now, or VDDQ if bank 67 carries memory signals (chapter 3, rule 5) |

: Supplies on the DDR platform

## SPD buses

- The DDR2, DDR3 and DDR4 SPDs share one I2C segment from two spare bank 84
  balls (SCL Y16, SDA W16; bank 84 is at 3.3 V), separate from the DDR5
  segment. The DDR5 segment cannot be shared: its SPD hub answers at 0x50
  with HSA strapped low, the same address as a legacy SPD, and runs at
  1.8 V.
- DDR3 and DDR2 sit directly on the 3.3 V segment. DDR4 sits behind a
  PCA9517 buffer (the part Antmicro uses for DDR5), its module side at the
  2.5 V VDDSPD.
- Address straps, tied to GND or the socket's VDDSPD: DDR4 SA = 0 (SPD 0x50,
  thermal sensor 0x18), DDR3 SA = 1 (0x51, 0x19), DDR2 SA = 2 (0x52).
  SA = 6 and 7 are avoided: a DDR4 SPD's page-select writes go to 0x36 and
  0x37, which a DDR3 or DDR2 SPD strapped to 6 or 7 decodes as
  write-protect commands.
- Thermal events: DDR4 EVENT_n and DDR3 EVENT# each go to their own bank 84
  ball, pulled up to that socket's VDDSPD; DDR2 has no event pin.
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
   power-good signals. Select only that socket: a second select disables
   both (Interlock). When changing generation, first set VDDQ and VDD to
   their lowest settings, let them settle, then raise them to the new
   level. A window comparator's upper edge has hysteresis, so a supply
   lowered from above can stay rejected: at the regulators' setpoint error
   (Window accuracy, below) every window can stay closed at its own supply
   after that supply was higher.
5. Release the memory pins and start the controller and PHY for that
   generation (one bitstream per generation, or one with all four PHYs; a
   gateware choice, not a board one).

## Interlock

A software-set VDD or VCCO can be set wrong. The worst case is VCCO at 1.8 V
(DDR2) driving a 1.1 V DDR5 RCD or a 1.2 V DDR4 DRAM. A single window
comparator on the window software selected is not enough: software could
select the wrong generation, and with all three legacy sockets on one VDD
nothing would stop it. The board's check cannot be bypassed by software
(Micro Architect ruling, 2026-12-15):

- each socket has its own VDD load switch (and, for DDR4, its own VPP load
  switch; for DDR5, Antmicro's 12 V and 3.3 V management switches);
- a socket's switches can close only while both VDD and VCCO 64-66 sit
  inside that socket's fixed window, set by resistors, not by software:

  | Socket | Window |
  |--------|--------|
  | DDR2 | 1.7-1.9 V |
  | DDR3 / DDR3L | 1.28-1.58 V |
  | DDR4 | 1.14-1.26 V |
  | DDR5 (VCCO only; the module makes its own VDD) | 1.05-1.15 V |

  : Interlock windows

  Each window accepts its generation's supply and rejects every higher
  generation's supply, so a socket cannot be powered from a higher
  generation's level whatever software does;
- at most one socket can be enabled at a time, whatever software does and
  whatever the voltages: the socket selects inhibit each other in hardware
  (corrected 2026-12-17, DramTester-KU5P BUG-001; the windows alone do not
  ensure this, see "Window accuracy" below). This holds with every part
  of the interlock working: the board is not single-fault tolerant (an
  open inhibit transistor removes that inhibit), so software selects one
  socket at a time as well (Kimi re-review F1, 2026-12-17);
- the switch enables are also gated by the regulator power-good and by the
  master-enable switch, and a switch opens as soon as either voltage leaves
  its window;
- default after reset is every switch open, VDD and VCCO at their lowest
  settings.

The comparator and switch parts are a TASK-004 choice; this list is the
requirement. TASK-004 builds it as follows (sheet "DIMM interlock"):

- **Switches:** TI TPS22990 (10 A, 3.9 mOhm) per legacy socket, from the
  shared VDD to that socket's VDD; TI TPS22918 for DDR4 VPP from the 2.5 V
  auxiliary rail. Each switch's enable is one node that anything can pull
  low: two TI TPS3700 window comparators (VDD and VCCO 64-66), the FPGA's
  socket select (through 4.7k, with 47k to ground, so an unconfigured FPGA
  enables nothing), and an inhibit transistor. The VDD switch's power-good
  output enables that socket's VTT regulator, so VTT follows VDD.
- **Cross-inhibit:** each legacy socket's enable is also pulled low by one
  transistor (BSS138) per other legacy socket, gated by that socket's
  select. The DDR5 enable is pulled low by three more, one per legacy
  select. A socket is enabled only while it alone is selected, and DDR5
  only while no legacy socket is selected. Two selects at once enable
  neither socket. Each select line has its own 47k to ground, so these
  gates are held off while the FPGA is unconfigured. `check_netlist.py`
  evaluates the enables from the netlist over all 4096 input combinations.
- **Master enable and power good:** one slide switch. The inhibit line is
  released only while the switch is on and the VDD regulator reports power
  good. The DDR5 socket's VCCO comparator and the master switch gate a
  transistor in series with Antmicro's 12 V and 3.3 V management-switch
  drivers.
- **Window accuracy:** each nominal trip point is the table's window edge
  (0.1 % thin-film dividers, E192 values, within 0.13 % of the edge). The
  TPS3700's rising threshold is 396-404 mV and its falling threshold
  387-400 mV (SBVS187G, Electrical Characteristics). The dividers are
  0.1 % and 25 ppm/C, taken as 0.35 % each over 100 C from 25 C. With
  the input currents, each edge's rising trip point can move up to 1.6 %
  either way, and its falling point from 3.8 % below to 0.6 % above
  nominal. Adjacent windows therefore overlap at their tolerance corners
  (DDR5/DDR4 and DDR4/DDR3). The cross-inhibit, not the windows, keeps
  sockets exclusive. The supplies are checked at their setpoint error:
  VDDQ +-1.5 % (MPM54304 buck 3 feedback accuracy, Rev. 1.0 p. 7) and VDD
  +-0.8 % (TPS546B24A output accuracy at 1 V, SLUSE15A p. 8); one divider
  serves both comparators, so the larger is used. `check_netlist.py`
  checks every window at every corner of resistor, threshold and input
  current:
  - each generation's supply (DDR5 1.1 V, DDR4 1.2 V, DDR3L 1.35 V, DDR3
    1.5 V, DDR2 1.8 V), +-1.5 %, is accepted when approached from below;
  - every higher generation's supply, -1.5 %, is rejected.

  The DDR5 window was widened to 1.05-1.15 V for this (corrected
  2026-12-17, DramTester-KU5P BUG-003): at 1.06-1.13 V a 1.1 V VDDQ
  +1.5 % could be rejected and DDR5 not start. The hazard the interlock
  exists for, a 1.8 V VCCO on a 1.1 V or 1.2 V module, is rejected with a
  wide margin. The windows are not guard-banded inward: with 3.8 % of
  falling travel, DDR4's lower edge cannot both stay above 1.14 V and
  accept 1.2 V -1.5 %.
