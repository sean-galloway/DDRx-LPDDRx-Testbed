# ISSUE-002: DDR2 socket pin 173 - A15 or NC

**Priority:** P3
**Status:** closed
**Owner:** TBD

Raised by the external schematic review of DramTester-KU5P TASK-004
(Kimi), 2026-12-17: item V2 in
`DramTester-KU5P/analysis/task-004/kimi_review.md`. TASK-004 already
lists it as unconfirmed (step 1 pin sources).

## The question

The DDR2 socket J20 wires pin 173 as A15 to FPGA ball R21, net `B.CB5`
(`socket_nets.csv`). That is the same ball as DDR4 ACT_n (pin 62) and DDR3
A15 (pin 171).

- Both local Micron DDR2 tables mark pin 173 NC:
  `pinouts/ddr2_rdimm_micron_MT18HTF.csv` and
  `pinouts/ddr2_udimm_micron_MT18HTF_AY.csv`, both line 174, `173,NC`.
- Other DDR2 designs use pin 173 as A15. Only high-density (4 Gb) DDR2
  parts need it.
- There is no local copy of the JEDEC DDR2 module standard (JESD21-C).

## Ways to close it

Confirm pin 173 against JESD21-C and against a data sheet for a
high-density DDR2 module of the kind we mean to test.

- **A15 confirmed:** close as no-action. The wiring stays.
- **NC on every target module:** driving a pin that is NC on the module is
  harmless, so the wiring can still stay. Record that, and close.

## Resolution (2026-12-17): A15 confirmed, wiring kept, no change

- Micron TN-47-03, "DDR2 Module Pinout Decode Tables" (Rev. B 8/04). Its
  tables are "derived from their respective DDR2 industry standards". It
  lists pin 173 as **A15/NC** for the 240-pin RDIMM (Table 8, back) and
  **A15** for the 240-pin UDIMM (Table 13, back). Pin 174 is A14/NC and A14.
  Read 2026-12-17 from
  https://dtsheet.com/doc/1384263/ddr2-module-pinout-decode-tables.
  The PDF is not kept in the repo.
- This agrees with the local sheets. MT18HTFxxx72AY's note 2 makes pin 174
  A14 only on its 4 GB module, and pin 173 is NC on every module either
  sheet covers: none of them uses the 4 Gb DDR2 devices that need A15.
- `build_pin_map.py`: the `UNCONFIRMED` override is now `PIN_OVERRIDES` and
  cites TN-47-03. `pin_map.csv` and `socket_nets.csv` are rebuilt
  byte-identical.
- The JEDEC standard itself (JESD21-C, MO-237) was not read; no local copy.
  TN-47-03 says that where it and the standard differ, the standard is
  correct.
