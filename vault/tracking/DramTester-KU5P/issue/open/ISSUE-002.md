# ISSUE-002: DDR2 socket pin 173 - A15 or NC

**Priority:** P3
**Status:** open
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
