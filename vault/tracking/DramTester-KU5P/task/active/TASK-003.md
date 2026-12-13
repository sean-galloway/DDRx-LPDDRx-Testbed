# TASK-003: write the DDR platform specification

**Priority:** P1
**Status:** active
**Owner:** TBD

Filed 2026-12-06 at the Micro Architect's request (area created the same day; see the area INDEX for the decisions settled at creation).

Revised 2026-12-12: this task now specifies the **DDR platform** only
(standard sockets, see the area INDEX); the LPDDR platform is TASK-008. The
testbed-connector and testbed-ID items below are superseded by the socket
and SPD items in the first block; they are kept for the record.

Settled scope (Micro Architect, 2026-12-12):

- Sockets: DDR5 RDIMM (Antmicro's, with its ECC lanes), DDR4, DDR3 and DDR2
  DIMM sockets sharing the FPGA's HP pins; one module installed at a time.
  ECC modules on every generation that has them (DDR4 72-bit, DDR5 EC8).
- Selection: software reads the SPD of each socket over I2C, enables only
  the populated socket's rails and sets the bank VCCO (1.8 V DDR2, 1.5/1.35 V
  DDR3, 1.2 V DDR4, 1.1 V DDR5); everything stays off until a match. A DIP
  switch may be a hardware master enable, never the selector. DDR5 modules
  make their own rails on-module from 12 V (RDIMM).
- Rate: what TASK-009's signal-integrity study supports with the stubs.
- One DIMM, one channel (Micro Architect, 2026-12-12: "keep it at a single
  dimm"). No second channel and no two-DIMMs-per-channel. A second channel
  does not fit the KU5P-FFVB676: the DDR5 RDIMM with ECC fills HP banks
  64-66, bank 67's 52 pins cannot carry another channel, and the HD banks
  cannot run DDR. A DDR5 RDIMM already has two independent 40-bit
  subchannels. Multi-rank paths (rank switching, turnarounds, ODT) are
  exercised with multi-rank modules, so the test module set includes them:
  DDR5 RDIMM 1R and 2R (two package ranks is the DDR5 maximum; more only as
  3DS logical ranks addressed by chip ID), DDR4 and DDR3 RDIMMs up to 4R,
  DDR2 up to 2R.
- Registered vs unbuffered (Micro Architect, 2026-12-12, accepting the
  recommendation): DDR5 is RDIMM only (UDIMM is keyed and wired differently:
  14 CA per subchannel and 5 V input, against the RDIMM's 7 CA and 12 V).
  The DDR4, DDR3 and DDR2 sockets accept both registered and unbuffered
  modules (same key), so they are wired for both, including the
  registered-only pins (PAR, ALERT_n, the extra chip selects); testing is
  mainly with registered ECC modules, which put one load per CA line on the
  shared stub bus. Unbuffered modules are supported at whatever rate
  TASK-009 finds for them. The controller programs the register (RCD
  control words) at init on DDR4/DDR5 RDIMMs.
- Rank pins on the shared bus: sized for the widest case, not for DDR5.
  Antmicro routes CS0/CS1 per DDR5 subchannel; DDR4/DDR3 quad-rank RDIMMs
  need CS0-3, plus CKE and ODT per rank (DDR4 3DS adds C0-C2). The pin plan
  carries all of them. Dual channel would need a larger package (FFVD900,
  KU11P/KU15P) and is a later board, not this one.
- Assembly: turnkey at the PCB vendor, BGA X-ray inspection.

Decide what the DDR platform has to do before editing the schematic. The output is a short spec under `DramTester-KU5P/docs/`, built with the house doc pipeline, with block diagrams per the block-diagrams handbook note.

Contents:

- Memory types and rates targeted: DDR2, DDR3/DDR3L, DDR4, DDR5, LPDDR2, LPDDR3, LPDDR4, each with its I/O voltage and the PHY that will drive it (LiteDRAM `USPDDRPHY` for DDR3/DDR4; Antmicro's DDR5 gateware for DDR5; RTLDesignSherpa's own UltraScale+ PHYs for the rest). LPDDR4X and LPDDR5 out of scope (I/O below the HP-bank range).
- Testbed connector: keep Antmicro's connector and pinout if TASK-002 allows, so their existing testbeds plug in; size the bank and pin assignment for the widest case (DDR5, two 32-bit subchannels plus command/address) with DQS on the correct byte-lane pins.
- ECC (an enhancement over Antmicro's design, Micro Architect 2026-12-06): the connector and banks carry the side-band ECC lanes, so DDR5 runs as 2 x 40-bit subchannels (32 data + 8 check each, the EC8 RDIMM layout; x4 parts need their extra DQS pairs) and DDR4 as 72-bit. Spell out which memory types get side-band ECC and confirm the pin budget from TASK-002. LPDDR4/5 have no side-band ECC lanes in JEDEC; their ECC is inline in the controller and is a gateware feature, not a board one. If Antmicro's connector cannot carry the extra lanes, this is where we break compatibility with their testbeds, and TASK-007 records it.
- I/O supply for the memory banks: a programmable VCCO regulator set from an ID EEPROM on each testbed, with a hardware interlock so a supply above the testbed's limit can never be applied (default off until the ID is read and matched). Memory supplies (VDD, VPP, VDDQ where separate) live on the testbed.
- Host interfaces matching the Genesys2 conventions: a USB-JTAG chip with a unique serial (so RTLDesignSherpa's `board_lock.sh` works unchanged) and a separate USB-UART for the UART harness; configuration flash; LEDs and buttons.
- Clocking: reference clocks for the memory PHY and the system clock, with the frequencies each memory type needs.
- What is dropped from Antmicro's board (Ethernet, extra peripherals) to free banks or cost.

Done when: the spec is reviewed by the Micro Architect and the open choices in it are settled.

## Progress

**2026-12-12, draft 0.1 written** (Micro Architect: "continue" after
accepting the RDIMM/UDIMM recommendation).

`DramTester-KU5P/docs/ddr_platform_spec/`, built by
`DramTester-KU5P/docs/generate_ddr_platform_spec_pdf.sh` into
`DramTester_DDR_Platform_Spec_v0.1.pdf` (34 pages). Chapters: scope and
settled decisions (with the block diagram), memory types and modules, shared
pin plan, power and module selection, host interfaces/clocks/peripherals,
open choices.

Findings while writing it:

- Antmicro's board already has a software-set VDDQ (MPM54304 output trimmed
  by an MCP4726 DAC on the power I2C bus) feeding VCCO of banks 64-66; bank
  67 is on a fixed 1.8 V, so it can take memory signals only if moved to
  VDDQ.
- Banks 64-66 give 153 memory I/O; the widest module of each generation
  needs about 143-150 (approximate until the JEDEC module standards are on
  hand), so all four fit there with little margin and bank 67 is reserve.
- DDR4/DDR3/DDR2 take 18 of DDR5's 20 nibble lanes; the two spare nibbles
  plus six free balls carry their extra CA/rank lines.

Superseded by the platform revision: the testbed-connector, testbed-ID and
TASK-007 items in "Contents" above. Open choices are chapter 6 of the spec;
the task closes when the Micro Architect has reviewed the draft and those
are settled.

**2026-12-12, recommendations accepted** (Micro Architect: "follow all
recomendations"). Settled: PCIe x8 kept, DDR3L supported, module set as
recommended; moved into the spec's settled-decisions table (chapter 1). The
recommendations for open choices 3, 4, 5, 7 and 9 are working defaults
until TASK-009, TASK-004 or the gateware confirm or change them. Left open:
choices 1 (TASK-002, blocked on the Vivado device install) and 2 (TASK-009).

**2026-12-12, TASK-002 and TASK-009 results in the spec.** Drop-in
confirmed (chapter 1, open choice 1 settled). Chapter 6 added (TASK-009
preliminary): socket order DDR2, DDR3, DDR4, DDR5 from the FPGA outward
replaces the DDR5-first default; CA shared; bank 67 stays 1.8 V. New open
choice 11: configuration flash 256 Mb for a fallback image (the KU5P image
is 123.5 Mb).
