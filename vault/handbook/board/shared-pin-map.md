---
title: Shared DIMM pin map
summary: How the DDR platform's four sockets share FPGA balls, where each socket's pinout comes from, the tools that rebuild the map and its XDCs, and the blind-DRC trap.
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
