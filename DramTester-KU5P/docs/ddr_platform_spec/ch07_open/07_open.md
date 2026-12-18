# Open Choices

Each item names who settles it. "Micro Architect" items are decisions;
the others are results a task produces. On 2026-12-12 the Micro Architect
accepted every recommendation in this table: items 6, 8 and 10 are settled
(chapter 1), and the recommendations for 3, 4, 5, 7 and 9 are the working
defaults until the named task confirms or changes them.

| # | Choice | Options | Recommendation | Settled by |
|---|--------|---------|----------------|------------|
| 1 | XCKU5P drop-in | drop-in / drop-in with changes / not a drop-in | settled 2026-12-12: drop-in | TASK-002 |
| 2 | Rate per generation with four sockets | - | preliminary (chapter 6): single-socket rate for DDR5, DDR4, DDR2; DDR3 one bin lower (1866) | TASK-009, after connector and IBIS models |
| 3 | CA lines: shared or per generation | shared by position / per-generation groups in bank 67 | shared (chapter 6: CA passes at least as high as DQ) | TASK-009, then the Micro Architect |
| 4 | Bank 67 on VDDQ | keep 1.8 V / move to VDDQ | keep 1.8 V (choice 3 does not need bank 67) | follows 3 and the UG571 LVDS check |
| 5 | Socket order | DDR5, DDR4, DDR3, DDR2 from the FPGA outward, or another order | DDR2, DDR3, DDR4, DDR5 from the FPGA outward (chapter 6; replaces draft 0.1's DDR5-first default) | TASK-009, then the Micro Architect |
| 6 | Keep PCIe x8 | keep / drop | keep (no HP pins used; host bandwidth) | settled 2026-12-12: keep |
| 7 | Interlock circuit | window comparator on VDDQ / per-generation fixed regulators / other | window comparators per socket on VDD and VCCO, load switch per socket (chapter 4, Interlock) | built in TASK-004, 2026-12-16; review in TASK-004 step 4 |
| 8 | DDR3L | support (1.35 V) / DDR3 only | support: VDDQ is programmable, it costs nothing on the board | settled 2026-12-12: support |
| 9 | Gateware per generation | one bitstream per generation / one with all four PHYs | one per generation to start | gateware, not the board |
| 10 | Module set to buy | per generation: 1R and 2R RDIMM with ECC, a 4R RDIMM (DDR3/DDR4), a UDIMM; DDR5 EC8 x4 for Reed-Solomon | as listed | settled 2026-12-12: as listed |
| 11 | Configuration flash size | keep 128 Mb (one image) / 256 Mb (a fallback image beside the working one) | 256 Mb in the same 1.8 V family, if its footprint fits Antmicro's pad; a bad flash write then cannot leave the board unbootable | Micro Architect |
| 12 | Board size | Antmicro's outline (165 x 98.25 mm) / larger | grow only where the four sockets, the per-socket supplies and the interlock need it | settled 2026-12-16: board area may grow 10-30% over Antmicro's outline (16,211 mm2), aiming low; revised 2026-12-18 (TASK-005): top edge grows 30.48 mm (three 10.16 mm socket pitches), 165 x 128.73 mm, +31% (5,029 mm2), above the PCIe full-height 111.15 mm |

: Open choices

## Documents still needed

- JEDEC module standards for DDR2, DDR3 and DDR4 RDIMM/UDIMM and DDR5 RDIMM
  (connector pinouts, the module-side supplies and termination). They
  confirm chapter 2's approximate counts and chapter 4's supply list before
  TASK-004 fixes the pin plan.
- DDR4 RCD and DDR5 RCD data sheets (control words, parity behaviour).
- AMD UG571, PG150 and DS922 (I/O standards, memory placement rules, rates).
