# Scope and Settled Decisions

The DDR platform tests RTLDesignSherpa's memory controllers against real
DDR2, DDR3, DDR4 and DDR5 modules on one board. It starts from Antmicro's
RDIMM DDR5 Tester rev 2.x (AM-RDIMM): same footprint, same stackup, same
placement wherever this specification does not change it. It is the first
of the two DramTester-KU5P boards to be built; the LPDDR platform waits for
it, so its FPGA, power and configuration sections become a proven base.

### Figure 2.1: DDR platform

![DDR platform](../assets/graphviz/01_ddr_platform.png)

**Source:** [01_ddr_platform.dot](../assets/graphviz/01_ddr_platform.dot)

## Settled decisions

All of these were settled by the Micro Architect between 2026-12-06 and
2026-12-12 and are recorded in the area tracker. The last three rows were
open choices in the first draft; the Micro Architect accepted the
recommendations on 2026-12-12.

| Topic | Decision |
|-------|----------|
| FPGA | XCKU5P-2FFVB676E, the largest device in the FFVB676 footprint. Never an FFVA676 order code (different ballout). TASK-002 confirmed it is a drop-in for the XCAU25P: every ball Antmicro uses has the same function and bank type, and the configuration image and static power are identical. |
| Assembly | Turnkey at the PCB vendor, with X-ray inspection of the BGAs. |
| Sockets | DDR5 RDIMM (Antmicro's), plus DDR4, DDR3 and DDR2 DIMM sockets on the same FPGA pins. One module installed at a time. |
| Channels | One DIMM, one channel. No second channel and no two-DIMMs-per-channel (chapter 3 gives the pin reasons). |
| Selection | Software reads each socket's SPD, then enables only the populated socket's supplies and sets the bank VCCO. A DIP switch may be a master enable, never the selector. |
| Registered or unbuffered | DDR5 RDIMM only. DDR4, DDR3 and DDR2 sockets wired for both kinds, tested mainly with registered ECC modules. |
| Ranks | Multi-rank modules are part of the test set; rank pins are sized for the widest case (DDR4/DDR3 quad-rank RDIMMs). |
| ECC | DDR5 as 2 x 40-bit subchannels (EC8), DDR4/DDR3/DDR2 as 72-bit. Reed-Solomon chip correction on DDR5 needs EC8 RDIMMs built from x4 parts (ECC-RS). |
| Rate | Whatever TASK-009's signal-integrity study supports with the empty-socket stubs. |
| PCIe x8 | Kept: it uses transceiver pins only, no HP-bank pins, and gives host bandwidth for long test runs. |
| DDR3L | Supported (1.35 V): VDDQ is already programmable, so it costs nothing on the board. |
| Module set | Per generation: 1R and 2R RDIMMs with ECC, a 4R RDIMM for DDR3 and DDR4, and a UDIMM; for DDR5, EC8 RDIMMs built from x4 parts so Reed-Solomon can be tested. |

: Settled decisions

## Out of scope

- LPDDR of any generation (the LPDDR platform, TASK-008).
- DDR5 UDIMMs and SO-DIMMs: a DDR5 UDIMM is keyed and wired differently from
  an RDIMM (14 CA lines per subchannel and a 5 V input, against 7 CA lines
  and 12 V), so it would need its own socket.
- LRDIMMs and NVDIMMs. The DDR4 socket still wires the NVDIMM-N pins as
  Antmicro's DDR4 tester does: SAVE_n and Presence reach FPGA balls; the
  12 V feed and the forced-presence resistor are not fitted. These are hooks
  only, not support.
- A second memory channel: it needs a larger package (FFVD900, KU11P/KU15P)
  and is a later board.
