<!-- Managed by the `tasks` convention: see /vault/tracking/INDEX.md. -->

# DramTester-KU5P — task rollup

Canonical tracker for the DRAM test platforms: two boards built around a
Kintex UltraScale+ XCKU5P-2FFVB676E (in place of the Artix UltraScale+
XCAU25P-2FFVB676I on Antmicro's RDIMM DDR5 Tester rev 2.x), with
RTLDesignSherpa's controllers in front of each memory:

- **DDR platform:** standard memory sockets, DDR5 RDIMM plus DDR4, DDR3 and
  DDR2 DIMM sockets, one module installed at a time, ECC modules included.
  Starts from Antmicro's RDIMM tester layout.
- **LPDDR platform:** LPDDR2, LPDDR3 and LPDDR4 parts soldered down, each on
  its own HP bank.

Both replace the 2026-12-06 plan of one carrier with swappable testbeds (see
"Revised 2026-12-12" below). The hardware sources will live in
`DramTester-KU5P/` at the root of this repo (created by TASK-001); the
Antmicro sources they derive from are under `references/`.

Moved here 2026-12-09 from RTLDesignSherpa
(`vault/tracking/projects/fpga-systems/DramTester-KU5P/` at `7acc33897`).
IDs, wording and decisions are unchanged; only paths were rewritten to this
repo, and RTLDesignSherpa-specific names (basalt, gabbro, `board_lock.sh`,
its PHYs and controllers) are now qualified as that repo's.

Created 2026-12-06 at the Micro Architect's request, after the board survey
of that day: no off-the-shelf dev board both runs a custom DDR4/DDR5 PHY
and covers several memory generations; the Kintex-7 testers are I/O-speed
bound; Antmicro already moved its RDIMM DDR5 Tester to UltraScale+ at rev
2.0 (rated 2400 Mb/s).

Settled at creation (Micro Architect, 2026-12-06):

- No Arm cores: a plain FPGA carrier, not a Zynq.
- The FPGA is the XCKU5P in FFVB676, chosen because it shares the package
  code with Antmicro's XCAU25P, so the rev 2.x layout is the starting point.
  Whether it is a true drop-in is TASK-002's question, not an assumption.
- Logic is not the constraint: the full basalt + gabbro Genesys2 rig routes
  at 60,526 LUTs (RTLDesignSherpa basalt FPGA-system book, ch03), within either part.
- ECC: DDR5 runs with ECC (2 x 40-bit subchannels, as on an EC8 RDIMM) and
  DDR4 with ECC (72-bit). LPDDR4/LPDDR5 have no side-band ECC lanes in JEDEC;
  ECC there is inline (controller-side, stored in the array) and needs no
  board change. **Corrected 2026-12-12:** this line first said the ECC lanes
  were an enhancement over Antmicro's design. They are not: the RDIMM
  tester's netlist and layout already wire and route CB0-7 and DQS8/9 on both
  subchannels (32 DQ + 8 CB + 10 DQS pairs each) to HP banks 64-66.
- LPDDR4X and LPDDR5 are out of scope: their 0.5-0.6 V I/O is below what
  UltraScale+ HP banks support.

## Revised 2026-12-12 (Micro Architect)

The swappable-testbed carrier is replaced by two multi-socket platforms, so
no custom testbed per memory type is needed.

- **Part:** XCKU5P-2FFVB676E (FFV**B**676; the FFVA676 order codes are a
  different ballout and must not be substituted). It is the largest device in
  the FFVB676 footprint; the board keeps that footprint for now rather than
  moving to FFVD900 for a KU11P. Antmicro's board uses XCAU25P-2FFVB676I.
- **Assembly:** the PCB vendor does all assembly, turnkey, with X-ray
  inspection of the FPGA and memory BGAs; the FPGA may be consigned.
- **DDR platform:** DDR5 RDIMM, DDR4, DDR3 and DDR2 sockets on shared FPGA
  pins, only one module installed at a time (empty sockets are stubs, as on
  DDR3/DDR4 combo motherboards). Software reads each socket's SPD over I2C,
  then enables only that socket's rails and sets the bank VCCO; a DIP switch
  may serve as a hardware master enable but is never the selector. The
  achievable rate is TASK-009's question.
- **LPDDR platform:** LPDDR2, LPDDR3 and LPDDR4 soldered down, one HP bank
  each (16-bit channel per part at about 52 pins per bank), its own VCCO per
  bank, software selects the active part. No LPDDR2/3/4 modules exist; the
  only LPDDR module standards (LPCAMM2, SOCAMM) are LPDDR5X.
- **LPDDR5/5X** stays off the KU5P (0.5 V I/O, rates past the HP pins);
  finding an FPGA that runs it under our own controller is TASK-010.
  **LPDDR6** is deferred until a device supports it (TASK-011).
- **Reed-Solomon ECC on DDR5** needs an EC8 RDIMM built from x4 parts: 10
  chips per subchannel (8 data + 2 check) allow 8 interleaved RS(10,8)
  codewords over GF(2^8), one byte per chip each, correcting any single chip.
  An x8 RDIMM has one check chip per subchannel and can only detect a dead
  chip. See [[ecc-reed-solomon]].

## DDR platform first (Micro Architect, 2026-12-12)

"let's prioritize the ddr board first. I will have that one manufactured
first so we can know we have a solid design before working on lpddr." The
DDR platform is designed, fabricated and brought up before LPDDR work
resumes; TASK-008 (LPDDR spec) and TASK-010 (LPDDR5 FPGA) are deferred until
then, and the LPDDR board reuses the DDR board's proven FPGA, power and
configuration sections.

## Lanes

**Every item is its own file**, `<ID>.md`, filed under the directory for its
state. Moving an item between states is `git mv`. Each lane carries its own
`Next ID`.

| Lane | open | active | closed | dropped | deferred |
|---|---|---|---|---|---|
| [task/](task/INDEX.md) | 2 | 3 | 2 | 1 | 3 |
| [bug/](bug/INDEX.md) | 0 | 0 | 4 | 0 | 0 |
| [issue/](issue/INDEX.md) | 0 | 0 | 1 | 0 | 1 |

Open counts exclude the reserved `-000` template in each lane.

Cite an item from outside with the area: "DramTester-KU5P TASK-001".
