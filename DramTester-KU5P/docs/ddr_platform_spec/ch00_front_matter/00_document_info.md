# Document Information

This specification fixes what the DDR platform board has to do. It is the
input to the schematic (TASK-004) and layout (TASK-005) work and is tracked
as DramTester-KU5P TASK-003. The LPDDR platform has its own specification
(TASK-008), deferred until this board is built and brought up.

Counts marked "approximate" come from the module families' signal lists
and are confirmed against the JEDEC module standards before TASK-004 fixes
the pin plan; those standards are not yet on hand (chapter 7).

## References

| Key | Source | Title |
|-----|--------|-------|
| AM-RDIMM | Antmicro | RDIMM DDR5 Tester rev 2.x, `references/rdimm-ddr5-tester/` at `6bd4857` |
| T-002 | This repo | DramTester-KU5P TASK-002: XCKU5P drop-in check, Antmicro ball usage |
| T-009 | This repo | DramTester-KU5P TASK-009: signal-integrity study of the shared sockets |
| ECC-RS | This repo | `vault/handbook/project/ecc-reed-solomon.md` |
| KWC | This repo | `vault/handbook/board/kicad-working-copy.md` |
| JESD79-2F | JEDEC | DDR2 SDRAM |
| JESD79-3F | JEDEC | DDR3 SDRAM |
| JESD79-4D | JEDEC | DDR4 SDRAM |
| JESD79-5B | JEDEC | DDR5 SDRAM |
| UG571 | AMD | UltraScale Architecture SelectIO Resources |
| PG150 | AMD | UltraScale Architecture-Based FPGAs Memory IP |

: Related documents

## Terminology

**DDR platform**

The board this document specifies: an XCKU5P-2FFVB676E with one DDR5 RDIMM
socket and one socket each for DDR4, DDR3 and DDR2 DIMMs.

**Shared bus**

The single set of FPGA memory pins wired to all four sockets. Only one
socket is populated at a time; the others are stubs on the bus.

**Nibble lane**

Four DQ lines and their strobe pair, the unit a x4 DRAM drives. On the FPGA
it is half of an I/O byte group, with the strobe on that group's clock-capable
pins.

## Abbreviations

| Abbreviation | Meaning |
|--------------|---------|
| ACT_n | DDR4 activate command input |
| ALERT_n | DDR4/DDR5 CRC or parity error output |
| BA, BG | Bank address, bank group address |
| CA | Command/address |
| CB | Check bits (the ECC byte lanes of a DIMM) |
| CK | DRAM clock |
| CKE | Clock enable |
| CS | Chip select |
| DBC, QBC | Byte-group and quad-byte clock-capable pins of an UltraScale+ I/O bank |
| DIMM | Dual in-line memory module |
| DM, DBI | Data mask, data bus inversion |
| DQ, DQS | DRAM data line, data strobe |
| EC8 | DDR5 DIMM layout with 8 check bits per 32-bit subchannel |
| ECC | Error-correcting code |
| EVENT_n | DDR3/DDR4 module thermal-event output (open drain) |
| FPGA | Field-programmable gate array |
| HD, HP | High-density and high-performance FPGA I/O banks |
| I2C, I3C | Two-wire management buses (the DIMM SPD buses) |
| IDD7 | JEDEC worst-case operating current (all banks interleaved reads) |
| JTAG | IEEE 1149.1 test and configuration port |
| ODT | On-die termination |
| PAR | Command/address parity input |
| PHY | Physical-layer interface |
| PMBus | Power-management bus (I2C-based regulator control) |
| PMIC | Power-management IC (on DDR5 modules) |
| RCD | Registering clock driver (the register on an RDIMM) |
| RDIMM, UDIMM | Registered DIMM, unbuffered DIMM |
| SA | SPD address strap pins (SA0-SA2) |
| SPD | Serial presence detect (the module's identification EEPROM or hub) |
| VCCO | FPGA I/O bank supply |
| VDD, VDDQ | DRAM core and I/O supplies |
| VDDSPD | Module SPD supply |
| VPP | DDR4 wordline supply (2.5 V) |
| VREFCA | Command/address reference voltage |
| VREFDQ | DDR3 data reference voltage |
| VTT | Termination supply, VDD/2 |
| 3DS | Three-dimensional stacked DRAM (dies selected by chip ID) |

: Abbreviations

## Revision History

| Version | Date | Notes |
|---------|------|-------|
| 0.1 | 2026-12-12 | First draft for the Micro Architect's review |
| 0.2 | 2026-12-17 | Schematic capture (TASK-004): per-socket interlock with window comparators, select cross-inhibit and master enable; TPS546B24A VDD; 2.5 V auxiliary rail; Ethernet, HDMI, SD and HyperRAM dropped; board outline may grow 10-30 %. Interlock windows corner-checked after the external review (BUG-001, BUG-003) |

: Revision history
