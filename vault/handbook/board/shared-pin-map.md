---
title: Shared DIMM pin map
summary: How the DDR platform's four sockets share FPGA balls, where each socket's pinout comes from, the tools that rebuild the map, its XDCs and the socket footprints and symbols, and the blind-DRC and tail-length traps.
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

## The tail-length trap

One drawing covers every dash number; the dash picks the solder-tail length,
and the tail must match the board thickness (2.67 mm for 1.6 mm, 3.18 mm for
2.36 mm, 4.00 mm for 3.18 mm). 3-1489841-2 looked right and is the 3.18 mm
tail; the 1.6 mm board needs 3-1489841-1. Check the dash-number table on the
drawing, not the distributor title.
