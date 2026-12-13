# TASK-009: signal-integrity study for the multi-socket DDR platform

**Priority:** P1
**Status:** active
**Owner:** TBD

Filed 2026-12-12 at the Micro Architect's request (see the area INDEX,
"Revised 2026-12-12").

The DDR platform puts four sockets (DDR5 RDIMM, DDR4, DDR3, DDR2) on shared
FPGA pins with one module installed, so each empty socket is an unterminated
stub. Find the rate that topology supports before the layout is committed.

Scope:

- topology options: socket order along the bus, which nets share (DQ/DQS,
  CA, CK), and whether some groups get dedicated pins instead;
- simulate DQ/DQS and CA/CK eyes per generation with the other sockets
  empty, at the rates the KU5P HP pins and our PHYs can reach;
- start from Antmicro's DDR5 signal-integrity data in
  `references/rdimm-ddr5-tester/assets/si/`;
- compare against the single-socket rate, so the cost of sharing is a number.

Done when: a short report gives the supported rate per generation for the
chosen topology, and TASK-003 records it.

## Progress

**2026-12-12, preliminary result** (Micro Architect: "continue"; TASK-003
recommendations accepted).

Model: `DramTester-KU5P/analysis/task-009/si_multisocket.py` (frequency-
domain nodal solve, lossy stripline from Antmicro's stackup, lumped socket
and die parasitics, PRBS9 eye for writes, reads and CA). Run with the
testbed `.venv` (numpy, matplotlib). Results `out/results.csv`, eyes
`out/eyes_write.png`. Written up as chapter 6 of the DDR platform spec.

- The open stub beyond the populated socket dominates: DDR5 nearest the
  FPGA closes above 1600 MT/s.
- Order DDR2, DDR3, DDR4, DDR5 from the FPGA outward keeps DDR5 (4800) and
  DDR4 (3200) at their single-socket rate, DDR3 one bin lower (1866), DDR2
  unaffected; holds at 115 mm; doubled stub parasitics cost one bin.
- CA (SDR, unterminated at the RCD) passes at least as high as DQ: CA shared,
  bank 67 stays on 1.8 V. No far-end termination.

Still to do before closing: replace the assumed connector, module and
driver parasitics with the chosen connectors' models, IBIS for the KU5P and
the DRAMs, and the JEDEC receiver masks (the pass criterion is a
placeholder); re-check on the routed board.
