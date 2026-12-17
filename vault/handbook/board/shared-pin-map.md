---
title: Shared DIMM pin map
summary: How the DDR platform's four sockets share FPGA balls, where each socket's pinout comes from, the tools that rebuild the map, its XDCs, the socket footprints, symbols and sheets, and the blind-DRC and tail-length traps.
---

# Shared DIMM pin map

Four sockets (DDR5 RDIMM, DDR4, DDR3, DDR2) share one set of FPGA balls in
banks 64-66; the rules are chapter 3 of the DDR platform spec. The map is a
generated artefact, never hand-edited:

| Step | Tool | Output |
|---|---|---|
| Socket pinout from a Micron module data sheet | `scripts/dimm_pinout_from_pdf.py DATASHEET.pdf -o pins.csv` | `DramTester-KU5P/analysis/task-004/pinouts/*.csv` |
| Shared pin map | `DramTester-KU5P/analysis/task-004/build_pin_map.py` | `pin_map.csv`, `socket_nets.csv` |
| Per-generation XDC + Vivado I/O DRC | `gen_xdc.py`, then `vivado -mode batch -source xdc/io_drc.tcl` | `xdc/<gen>.xdc`, `xdc/drc_<gen>.txt` |
| DDR3/DDR2 socket footprints from TE drawings | `gen_dimm_footprints.py`, then `../../../.venv/bin/python check_dimm_footprints.py` | `DramTester-KU5P/kicad/lib/dramtester.pretty/` |
| DDR3/DDR2 socket symbols from `socket_nets.csv` | `gen_dimm_symbols.py`, then `check_dimm_symbols.py` (pins vs CSV and footprint pads) | `DramTester-KU5P/kicad/lib/dramtester.kicad_sym` |
| DDR4/DDR3/DDR2 socket sheets inside the DDR5 sheet, A17/C2/SAVE_n on the CTRL bus | `gen_socket_sheets.py`, then `check_netlist.py` (kicad-cli netlist vs `pin_map.csv`/`socket_nets.csv`) | `DramTester-KU5P/kicad/generated/*-socket.kicad_sch`, sheet symbols in `ddr5-rdimm.kicad_sch`, labels in `fpga-hp-banks.kicad_sch` |
| Legacy SPD bus sheet (PCA9517 for DDR4, pull-ups, FPGA bank 84 labels) | `gen_spd_sheet.py` after `gen_socket_sheets.py`, then `check_netlist.py` (SPD rails, straps, bus nodes; second negative control: a wrong strap must give 1 error) | `DramTester-KU5P/kicad/generated/legacy-spd.kicad_sch`, global labels in `fpga-hd-banks.kicad_sch` |
| Power-IC footprints from TI land patterns (TPS546B24A RVF0040A, TPS51200 DRC0010J, TPS22990 DML0010A, TPS22918 DBV0006A) | `gen_ic_footprints.py`, then `../../../.venv/bin/python check_ic_footprints.py` (copper and paste shapes from the drawing vectors, pad-number labels; touching copper such as DML0010A's VOUT comb compared as one shape; negative controls: side columns 0.1 mm apart, comb teeth 0.06 mm short, a via 0.1 mm off) | `DramTester-KU5P/kicad/lib/dramtester_ic.pretty/` |
| Power-IC symbols from TI pin tables | `gen_ic_symbols.py`, then `check_ic_symbols.py` (every pin vs the data-sheet pin-table text and the footprint pads; negative control: two names swapped gives 2 errors) | `DramTester-KU5P/kicad/lib/dramtester_ic.kicad_sym` |
| DIMM VDD regulator sheet (TPS546B24A) under Antmicro's Supply sheet | `gen_vdd_sheet.py`, then `check_netlist.py` (every pin of the connection table on one net per name, distinct names apart, PWR.SCL/SDA, EN3 and VDC reaching Antmicro's U19/U20 nets; negative control) | `DramTester-KU5P/kicad/generated/dimm-vdd.kicad_sch`, sheet symbol in `supply.kicad_sch` |
| VTT/VREF sheet (TPS51200 per socket) under Antmicro's Supply sheet; socket supply pins on per-socket global labels (VDD_/VTT_/VREF_/VPP_<gen>) | `gen_vtt_sheet.py` after `gen_socket_sheets.py`, then `check_netlist.py` (socket supply pins on their rail; every VTT sheet pin, global labels on the net of that name; negative control) | `DramTester-KU5P/kicad/generated/dimm-vtt.kicad_sch`, sheet symbol in `supply.kicad_sch`, labels in `ddr5-rdimm.kicad_sch` |
| DIMM interlock sheet (TPS22990 per socket, TPS22918 VPP, TPS3700 windows, master switch, DDR5 gating, select cross-inhibit) under Antmicro's Supply sheet; FPGA select labels; Q25/Q26 sources onto DDR5_EN_RTN | `gen_interlock_sheet.py` after `gen_vtt_sheet.py`, then `check_netlist.py` (every interlock pin; select balls; the enable logic evaluated from the netlist for all 4096 input combinations, a socket enabled only while it alone is selected; every window at every resistor/threshold/input-current corner; negative controls: master switch bypassed, a cross-inhibit FET removed, a DDR5 divider resistor changed) | `DramTester-KU5P/kicad/generated/dimm-interlock.kicad_sch`, edits in `fpga-hd-banks`, `ddr5-rdimm`, `supply` |
| Antmicro's `antmicro-footprints` library (global on their machines, absent from their repository) exported from their DDR5 tester PCB, for every footprint a placed symbol names | `/usr/bin/python3 gen_antmicro_footprints.py`, then `/usr/bin/python3 check_antmicro_footprints.py` (KiCad's Python: each footprint placed back at every board instance, pads to 1 nm and courtyard segments exact; negative controls: a pad and a courtyard line moved 0.05 mm) | `DramTester-KU5P/kicad/lib/antmicro-footprints.pretty/`, listed in `fp-lib-table` |
| Drop blocks from Antmicro's hand-drawn sheets (Ethernet, HDMI + SD, HyperRAM) and retarget U20 output 4 | `drop_blocks.py` (idempotent), then `check_drop_blocks.py` (netlist diff against the base commit: dropped parts gone, every freed ball alone, every other node with the same neighbours; two negative controls) | edits in place; `hyperram-flash.kicad_sch` becomes `qspi-flash.kicad_sch` |

Regenerate in this order: `gen_socket_sheets.py`, `gen_spd_sheet.py`,
`gen_vdd_sheet.py`, `gen_vtt_sheet.py`, `gen_interlock_sheet.py`. Each
replaces its own items by uuid and appends them to a sheet it shares
(`fpga-hd-banks`, `supply`), so a different order gives the same content in
a different item order: a diff that is all moves, not a change.

A TI data sheet can lack its package pages (TPS3700 has none for DDC0006A).
Then the footprint waits for TI's standalone package drawing (for DDC0006A,
MPDS124I), and `check_ic_symbols.py` reports it PENDING, never passed. Do not
copy a look-alike package: DDC0006A and DBV0006A share pads and pitch, but
DDC's columns are 2.7 mm apart and DBV's 2.6 mm.

## Sources

- **DDR4** comes from Antmicro's DDR4 tester netlist (a KiCad design that
  was built), not a data sheet.
- **DDR3/DDR2** come from Micron module data sheets. Use more than one table
  per socket (RDIMM, UDIMM, quad-rank): no single module shows every pin
  (S2#/S3# only on quad-rank, CK1 only on dual-rank UDIMMs).
- Vendor PDFs stay in `references/vendor-datasheets/` (git-ignored); only
  the extracted pin CSVs are committed.
- **Data sheets have typos.** Micron printed "2.26" for a DQS pin and
  "DM0/TDQS9" on DM1's pin. `build_pin_map.py` ranks the tables (RDIMM strobe
  names win) and rejects anything that is not a signal name, printing a
  WARNING. Read the warnings; a new one is a new defect to explain.

## The blind-DRC trap

`report_drc` on `link_design` (an empty netlist) runs no I/O rules: it
reported "0 violations" with "Checks found: 0" for every generation. The I/O
rules run only in a pin-planning design (`set_property design_mode
PinPlanning`, `open_io_design`). `io_drc.tcl` ends with a negative control,
DDR4 with one DQ moved to SSTL15, which must report violations (it reports
4: BIVC-1, BIVR-1, DCI cascade). If the control reports 0, the DRC is blind
again and the clean results mean nothing.

## Socket footprints

- Built only from the manufacturer's customer drawing ("Recommended PCB
  layout" sheet), never from a distributor summary: those give pitch and row
  spacing but not hole sizes, peg positions or keep-outs. TE's site refuses
  automated downloads; the Micro Architect fetches the drawing PDF and the 2D
  DXF into `references/vendor-datasheets/`.
- TE's "CVM" DXF is a scaled view sheet, not a layout; it cannot check a
  footprint. `check_dimm_footprints.py` reads the hole circles from the
  drawing PDF's vectors instead (TE draws them as 12 line segments on
  C-1932000 and 4 Bezier arcs on C-1489841), fits one scale, and reports the
  worst hole error (0.006 mm DDR3, 0.001 mm DDR2). A footprint built with the
  DDR3 key split on the DDR2 drawing fails it at 2.5 mm, so the check is armed.

## Vendor drawings a checker cannot read

TI's land patterns are vector shapes on a fixed scale, so `check_ic_footprints.py`
measures them. Coilcraft's SLC1175 drawing is neither: not to scale (about
22 px/mm on one axis, 24 on the other) and its dimensions are outlined
glyphs, not text. Such a footprint is read by eye, the checker prints it as
NOT CHECKED, and the step 4 review re-reads it. Do not fake a check by
re-asserting the transcribed numbers.

## The tail-length trap

One drawing covers every dash number; the dash picks the solder-tail length,
and the tail must match the board thickness (2.67 mm for 1.6 mm, 3.18 mm for
2.36 mm, 4.00 mm for 3.18 mm). 3-1489841-2 looked right and is the 3.18 mm
tail; the 1.6 mm board needs 3-1489841-1. Check the dash-number table on the
drawing, not the distributor title.

## Socket sheets join the buses by name

Each socket sheet carries one hierarchical bus label per group
(`A{DDR5_RDIMM}`, `B{...}`, `CTRL{...}`) on a bus stub, and a plain local
label (`A.DQ0`) on each socket pin. KiCad joins a label to the bus member of
the same name in that sheet without any bus entry or wire, so the generator
needs no routing. A label that is not an alias member silently becomes a
separate net, which is why `gen_socket_sheets.py` refuses a board net
missing from the `DDR5_RDIMM` alias (a new socket-only signal on a free ball,
like DDR4's `SAVE_n`, goes into `EXTRA_CTRL` first, or the run stops half
way and leaves a broken socket sheet) and `check_netlist.py` checks every pin
against the net that holds its FPGA ball, rather than trusting the label
text (negative control: two swapped DQ balls must give exactly 2 errors).
SPD pins cross sheets on global labels (`LSPD_SCL`, `LSPD_2V5_SDA`,
`DDR4_EVENT_n`, and DDR4's NVDIMM `DDR4_PRESENCE`, `DDR4_12V`) and power symbols (VDDSPD and the SA straps), never sheet
pins. Module supplies leave the socket sheet as sheet pins; the check lists
them as OPEN until they are wired.

## SPD voltages differ by generation

DDR4's VDDSPD is 2.5 V nominal (Antmicro's DDR4 tester feeds it from VPP);
DDR3 needs 3.0-3.6 V. One 3.3 V segment for all three, as the first spec
draft had it, would have put 3.3 V on DDR4 SPDs. The DDR5 SPD hub cannot
share the legacy segment either: with HSA low it answers at 0x50, the same
address as a legacy SPD at SA = 0, and its bus runs at 1.8 V. Check a
supply's nominal in the module standard or a built design before sharing
it across generations.

## Editing Antmicro's hand-drawn sheets

Removing a block from a hand-drawn sheet by deleting labels and parts leaves
dangling wires, bus fragments and FPGA balls with nothing on them.
`sch_graph.py` reads a sheet's connectivity (wires, buses, bus entries,
labels, sheet pins, symbol pin points), and `drop_blocks.py` re-examines
each wire or bus component a removal touched:

- nothing live left: the component goes;
- one symbol pin left: the component goes and the pin gets a no-connect;
- two or more left: only the dead-end branches go.

Pin points come from the file's own lib_symbols. KiCad rotates first and
mirrors second, and an instance with a `lib_name` uses that edited copy, not
its `lib_id`. `Sheet.orphans()` is the check: an ERC-clean sheet has no wire
end touching nothing, so a wrong transform shows up at once. All 17 sheets
had 0 orphans once both were right; mirror-first had left 27 behind.

Check any such edit with a netlist diff against the commit before it, not
with ERC alone. ERC does not notice a kept net that lost a member, which is
what happened to the HDMI control bus: it also served the SI5319.


## pcbnew from Python: three traps

KiCad's own interpreter (`/usr/bin/python3`, not the repo venv) has
`pcbnew`. Outside the GUI, `pcbnew.FootprintLibCreate` finds no plugin
(`'NoneType' object has no attribute 'CreateLibrary'`); use
`pcbnew.PCB_IO_KICAD_SEXPR()` directly. A footprint copy with no parent
board segfaults in `Flip()`, so add it to a scratch `pcbnew.BOARD()` first.
`GetCourtyard()` returns a reference into its footprint, so a temporary
footprint frees it under you, which is another segfault. Do not compare
courtyards by the cached polygon's area: it differs by rotation (0.008% on a
90-degree instance). Compare the segments, and for a rectangle turned off
axis compare `GetCorners()`, because its start and end read 0 (calling
`GetCorners()` on a line segment fails an assertion).

## Generated sheets: readable by construction

Found in the TASK-004 step 4 review: labels placed right on a pin end
cover the pin number, and adjacent GND symbols touch.

- Every label and power symbol sits at the end of a 5.08 mm wire stub
  (`stub()` in `gen_socket_sheets.py`). Horizontal power stubs of one rail
  that end in one column at 2.54 mm pitch share a vertical wire and one
  symbol (`rails_items()`).
- KiCad draws the project's intersheet reference ("Pg. n") at the stored
  `Intersheetrefs` position even with `(hide yes)`. `fields_autoplaced`
  only moves it when someone edits the label. `global_label()` stores it
  past the end of the label text, using a width model fitted to
  Antmicro's own labels.
- A pin of library angle 90 (bottom of the body) takes GND at rotation 0
  (18 of 18 on Antmicro's sheets). `GND_ROT` had 90 and 270 swapped, which
  drew five GND symbols pointing into their parts.
- Check the result visually: `kicad-cli sch export svg`, then
  `rsvg-convert` to PNG, then read the PNG. ERC and the netlist checks
  cannot see overlaps.

