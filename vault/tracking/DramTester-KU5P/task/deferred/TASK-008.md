# TASK-008: write the LPDDR platform specification

**Priority:** P1
**Status:** deferred
**Owner:** TBD

Filed 2026-12-12 at the Micro Architect's request (see the area INDEX,
"Revised 2026-12-12").

The second board: LPDDR2, LPDDR3 and LPDDR4 soldered down on an XCKU5P-2FFVB676E,
so our controllers test each generation without testbeds or sockets. The
output is a short spec under `DramTester-KU5P/docs/` beside TASK-003's.

Contents:

- One part per generation, each on its own HP bank as a 16-bit channel
  (about 52 pins per bank; TASK-002 confirms three HP banks). Part numbers,
  packages and availability for each; the LPDDR4 part can follow Antmicro's
  testbed (Micron MT53E1G32D2NP-046 WT:A).
- Rails per part from JEDEC: LPDDR2/LPDDR3 VDD1 1.8 V, VDD2 = VDDCA = VDDQ
  1.2 V (JESD209-2F/-3C); LPDDR4 VDD1 1.8 V, VDD2 = VDDQ 1.1 V (JESD209-4E).
  Per-bank VCCO to match; software enables one part at a time.
- Identification: LPDDR has no SPD, so software confirms the part from its
  mode registers (manufacturer ID, density) before enabling the test.
- ECC is inline in the controller (no side-band lanes in JEDEC); no pins.
- Host interfaces, clocks and power as TASK-003, shared where possible so
  both boards use one FPGA section.
- Reuse: power, configuration and FPGA sections from Antmicro's RDIMM tester;
  the LPDDR4 Test Board as the reference for LPDDR fan-out.
- Assembly: turnkey at the PCB vendor, BGA X-ray inspection.

Schematic and layout for this board are filed as their own tasks when this
spec is settled.

Done when: the spec is reviewed by the Micro Architect and its open choices
are settled.

## Deferred 2026-12-12

The Micro Architect: "let's prioritize the ddr board first. I will have that
one manufactured first so we can know we have a solid design before working
on lpddr." Resume when the DDR platform board is built and has passed
bring-up; the shared FPGA, power and configuration sections then carry over
as a proven design.
