# TASK-009: signal-integrity study for the multi-socket DDR platform

**Priority:** P1
**Status:** open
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
