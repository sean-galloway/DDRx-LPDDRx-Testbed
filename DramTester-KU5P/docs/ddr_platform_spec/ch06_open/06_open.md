# Open Choices

Each item names who settles it. "Micro Architect" items are decisions;
the others are results a task produces. On 2026-12-12 the Micro Architect
accepted every recommendation in this table: items 6, 8 and 10 are settled
(chapter 1), and the recommendations for 3, 4, 5, 7 and 9 are the working
defaults until the named task confirms or changes them.

| # | Choice | Options | Recommendation | Settled by |
|---|--------|---------|----------------|------------|
| 1 | XCKU5P drop-in | drop-in / drop-in with changes / not a drop-in | - | TASK-002 (needs Kintex and Artix UltraScale+ device support installed in Vivado) |
| 2 | Rate per generation with four sockets | - | - | TASK-009 |
| 3 | CA lines: shared or per generation | shared by position / per-generation groups in bank 67 | shared, unless TASK-009 shows the stubs cost too much | TASK-009, then the Micro Architect |
| 4 | Bank 67 on VDDQ | keep 1.8 V / move to VDDQ | move to VDDQ only if choice 3 needs it | follows 3 and the UG571 LVDS check |
| 5 | Socket order | DDR5, DDR4, DDR3, DDR2 from the FPGA outward, or another order | as listed | TASK-009 |
| 6 | Keep PCIe x8 | keep / drop | keep (no HP pins used; host bandwidth) | settled 2026-12-12: keep |
| 7 | Interlock circuit | window comparator on VDDQ / per-generation fixed regulators / other | window comparator | TASK-004 |
| 8 | DDR3L | support (1.35 V) / DDR3 only | support: VDDQ is programmable, it costs nothing on the board | settled 2026-12-12: support |
| 9 | Gateware per generation | one bitstream per generation / one with all four PHYs | one per generation to start | gateware, not the board |
| 10 | Module set to buy | per generation: 1R and 2R RDIMM with ECC, a 4R RDIMM (DDR3/DDR4), a UDIMM; DDR5 EC8 x4 for Reed-Solomon | as listed | settled 2026-12-12: as listed |

: Open choices

## Documents still needed

- JEDEC module standards for DDR2, DDR3 and DDR4 RDIMM/UDIMM and DDR5 RDIMM
  (connector pinouts, the module-side supplies and termination). They
  confirm chapter 2's approximate counts and chapter 4's supply list before
  TASK-004 fixes the pin plan.
- DDR4 RCD and DDR5 RCD data sheets (control words, parity behaviour).
- AMD UG571, PG150, DS922 and the XCKU5P package file (TASK-002).
