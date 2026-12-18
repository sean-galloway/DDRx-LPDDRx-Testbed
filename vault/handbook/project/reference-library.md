---
title: Reference library
summary: The JEDEC, DFI and AMD documents the carrier and testbed work needs - which are on this machine (and where), and which are still missing. Specs stay out of git.
---

# Reference library

**Specs are not committed.** JEDEC and AMD documents are licensed for the
downloader, and this repo is public. Keep them in the machine-local
directories below and cite them by document number and section.

## On hand (2026-12-09)

| Document | Number | Local path |
|---|---|---|
| DDR2 SDRAM | JESD79-2F | `/mnt/data/github/cold_storage/MemorySpecs/DDR2_JESD79-2F_DDR2.pdf` |
| DDR3 SDRAM | JESD79-3F | `/mnt/data/github/cold_storage/MemorySpecs/DDR3_JESD79-3F-2.pdf` |
| DDR4 SDRAM | JESD79-4D | `/mnt/data/github/cold_storage/MemorySpecs/DDR4_JESD79-4D.pdf` |
| DDR5 SDRAM | JESD79-5B v1.2 | `/mnt/data/github/cold_storage/MemorySpecs/DDR5_JESD79-5B_v1-2.pdf` |
| LPDDR2 | JESD209-2F | `/mnt/data/github/cold_storage/MemorySpecs/LPDDR2_JESD209-2F.pdf` |
| LPDDR3 | JESD209-3C | `/mnt/data/github/cold_storage/MemorySpecs/LPDDR3_JESD209-3C.pdf` |
| LPDDR4 | JESD209-4E | `/mnt/data/github/cold_storage/MemorySpecs/LPDDR4_JESD209-4E.pdf` |
| LPDDR5 (out of scope for the carrier) | JESD209-5C | `/mnt/data/github/dfi-specs/JESD209-5C.pdf` |
| DFI 2.1.1, 3.1, 4.0, 5.2, 6.0 | - | `/mnt/data/github/dfi-specs/DDR_PHY_Interface_Specification_v*.pdf` |
| DDR5 testbed documentation | Antmicro | `../antmicro/reference-designs/ddr5-testbed/doc/ddr5-testbed.pdf` |
| UltraScale PCB design | UG583 v1.29, 2025-12-23 (downloaded 2026-12-17 for TASK-005) | `/mnt/data/github/cold_storage/AmdDocs/ug583-ultrascale-pcb-design.pdf` |
| LiteDRAM (DDR3/DDR4 `USPDDRPHY`) | `enjoy-digital/litedram` @ `ebf40cc` | `../antmicro/reference-designs/litedram/` |

: Reference documents on this machine

## Still needed

AMD (all free from docs.amd.com; the ASCII package files are under "Package
Files" for UltraScale+ devices):

| Document | Needed by |
|---|---|
| UG575 UltraScale+ packaging and pinouts | DramTester-KU5P TASK-002 |
| Package files `xcau25pffvb676pkg.txt` and `xcku5pffvb676pkg.txt` | TASK-002 pin-by-pin diff; TASK-004 symbol generation |
| DS922 Kintex UltraScale+ data sheet (DC and AC switching) | TASK-002 speed and temperature grades, TASK-004 power sequencing |
| DS931 Artix UltraScale+ data sheet | TASK-002 (the XCAU25P side of the diff) |
| UG571 UltraScale SelectIO | TASK-002/003: HP bank VCCO range, byte-lane (QBC/DBC) DQS rules |
| PG150 UltraScale memory IP | TASK-003/004: memory pin-placement rules the I/O-planning DRC enforces |
| UG576 (GTH) and UG578 (GTY) transceiver guides | TASK-002 MGT supply differences |
| UG570 UltraScale configuration | TASK-004 configuration and JTAG pins |
| Xilinx Power Estimator (XPE) for UltraScale+ | TASK-002 power budget |

: AMD documents still needed

JEDEC and module-level documents:

| Document | Needed by |
|---|---|
| DDR3L addendum (JESD79-3-1) | TASK-003 if DDR3L is targeted (1.35 V I/O) |
| DDR5 RDIMM/UDIMM module and RCD specs (EC8 ECC layout) | TASK-003 ECC lanes, TASK-007 ECC testbed |
| DDR5 SPD contents (JESD400-5) and the SPD hub/PMIC parts | TASK-003/007 testbed ID scheme |

: JEDEC documents still needed

Upstream gateware:

| Source | Needed by |
|---|---|
| `antmicro/rowhammer-tester` (the DDR5 gateware TASK-003 names) | TASK-003 PHY choice for DDR5 |
| `antmicro/lpddr4-dram-controller-integration-soc` | the LPDDR4 bring-up on the LPDDR4 Test Board |

: Upstream gateware still to clone

Part data sheets: Micron MT60B2G8HB (DDR5 x8) and MT53E1G32D2NP (LPDDR4 x32),
the parts on the two Antmicro testbeds.
