---
title: Reference designs
summary: The four Antmicro designs this project derives from - what each is, where it lives in and outside this repo, its commit, licence and KiCad version.
---

# Reference designs

All four are Antmicro open hardware under Apache-2.0. Keep each LICENSE and
credit Antmicro in any derived design's README.

| Design | Upstream | Commit | In this repo | Full KiCad sources |
|---|---|---|---|---|
| RDIMM DDR5 Tester rev 2.x (XCAU25P-FFVB676, the carrier base) | `antmicro/rdimm-ddr5-tester` | `6bd4857` (2026-05-25, `rev.1.0.1-production-184`) | `references/rdimm-ddr5-tester/` (git submodule) | yes, KiCad 9.0 |
| LPDDR4 Test Board (Kintex-7 XC7K70T-1FBG484C mainboard) | `antmicro/lpddr4-test-board` | `5c8b5d3` (2025-11-06) | `references/lpddr4-test-board/`: Gerbers, BOM, CPL | `../antmicro/reference-designs/lpddr4-test-board/` (outside the repo) |
| LPDDR4 testbed (one 200-ball LPDDR4, SO-DIMM form factor) | `antmicro/lpddr4-testbed` | `93e67cf` (2025-11-05) | `references/lpddr4-testbed/`: Gerbers, BOM, CPL | `../antmicro/reference-designs/lpddr4-testbed/` |
| DDR5 testbed (one x8 DDR5, SO-DIMM form factor) | `antmicro/ddr5-testbed` | `5db9286` (2025-11-04) | `references/ddr5-testbed/`: Gerbers, BOM, CPL | `../antmicro/reference-designs/ddr5-testbed/` |

: Upstream designs and where they live

The DDR platform's editable copy of the RDIMM tester is `DramTester-KU5P/kicad/`,
upgraded to KiCad 10; see [[kicad-working-copy]].

The fab-output directories (`references/<board>/`) feed
`scripts/build_vendor_packages.py`; their README files carry the PCB order
spec and the consigned parts for each board.

## What each board is

- **RDIMM DDR5 Tester rev 2.x.** Artix UltraScale+ AU25P, one RDIMM DDR5
  slot, PCIe x8 edge, HDMI, 1 GbE, USB-C debug through an FT4232HQ, JTAG,
  microSD, 16 MB QSPI flash, HyperRAM, 7-15 V DC input. Integrates with
  `antmicro/rowhammer-tester`. Rev 1.x was Kintex-7. The submodule also
  carries `assets/si/` (signal-integrity port data for the DDR5 nets).
- **LPDDR4 Test Board.** 110 x 90 mm, 4 layers, blind vias (0.20 mm,
  F.Cu-In1 and F.Cu-In2) for the BGA fanout, ENIG. Takes testbeds in a DDR4
  SO-DIMM form factor with a custom pinout; not electrically compatible with
  off-the-shelf SO-DIMMs.
- **LPDDR4 testbed.** 69.6 x 30 mm, 4 layers, 1.6 mm, hard-gold fingers;
  Micron MT53E1G32D2NP-046 WT:A. Only one LPDDR4 channel is wired (see
  [[lpddr2-lpddr3-testbeds]] for the connector facts).
- **DDR5 testbed.** 69.6 x 30 mm, 4 layers, 1.258 mm stackup, hard-gold
  fingers; Micron MT60B2G8HB-48B:A.

## Open items against these sources

- The KiCad versions of the three Kintex-7-family designs are not recorded
  yet (DramTester-KU5P TASK-001).
- Their KiCad sources are outside this repo; TASK-001 decides vendored copy or
  submodule.
