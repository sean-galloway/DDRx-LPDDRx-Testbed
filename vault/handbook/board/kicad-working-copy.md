---
title: KiCad working copy
summary: Where the DDR platform's KiCad project lives, the pinned KiCad version, the format-upgrade trap that silently split 275 nets, and the ERC/DRC baseline every change is measured against.
---

# KiCad working copy

The DDR platform is edited in `DramTester-KU5P/kicad/`, a copy of
`references/rdimm-ddr5-tester/` at `6bd4857`. Never edit the reference
itself; it is the fixed point every diff is measured against.

## KiCad version: 10.0.7

Antmicro's sources are KiCad 9 format. The working copy was upgraded to
KiCad 10 format on 2026-12-12, as its own commit, so later diffs carry only
design changes. KiCad 10 opens KiCad 9 files, but saving converts them; mixing
versions between editors churns every file.

## Trap: the upgrade dropped the bus aliases

KiCad 10 keeps bus aliases in the project file (`schematic.bus_aliases` in
`.kicad_pro`), not in the root schematic. `kicad-cli sch upgrade` rewrites
each schematic on its own and never saves the project, so the 11 aliases on
the root sheet (`DDR5_RDIMM`, `PCIe_x8`, `JTAG`, ...) vanished. It reported success,
and ERC did not complain. The netlist did: 824 nets became 1,099, with 562
nets changed, the RDIMM CA lines and JTAG among them.

Fix used: copy the aliases into `schematic.bus_aliases` in the `.kicad_pro`
(a map of alias name to its member list) before upgrading. The result has
the same 824 nets as the reference, node for node.

Rule: after any change meant to leave connectivity alone (format upgrade,
sheet reshuffle, symbol swap), run

    scripts/kicad_net_equiv.py references/rdimm-ddr5-tester/data-center-rdimm-ddr5-tester.kicad_sch \
        DramTester-KU5P/kicad/data-center-rdimm-ddr5-tester.kicad_sch

It exits 1 on any differing net; it reports 562 for the broken upgrade.
ERC passing proves nothing here.

The board file upgraded cleanly: all 3,370 pad nets and 22,335 track, arc
and via net assignments are unchanged.

## Baseline (KiCad 10.0.7, 2026-12-12)

Identical for the untouched reference and the upgraded working copy, so
all of it is Antmicro's state as KiCad 10 sees it, not ours:

| Check | Count | What |
|---|---|---|
| ERC | 797 warnings | `footprint_link_issues`: the Antmicro libraries are not installed here |
| ERC | 1 warning | `same_local_global_label` |
| DRC | 199 warnings | `lib_footprint_issues` (same cause) |
| DRC | 19 errors | `courtyards_overlap` |
| DRC | 3 errors | `copper_edge_clearance`: J5's NPTH pad against GND and +3V3 zones |
| DRC | 15 + 2 warnings | `track_dangling`, `npth_inside_courtyard` |
| DRC | 7 errors | unconnected: sub-millimetre arc pairs on A.DQS2, A.DQS5, B.DQS9 (In2/In6) |
| DRC parity | 86 warnings | 60 field mismatches (exclude-from-BOM), 25 footprint-name mismatches, 1 extra footprint |

: ERC and DRC baseline of the working copy

Commands (DRC takes about 2 minutes):

    kicad-cli sch erc --format json --severity-all -o erc.json DramTester-KU5P/kicad/data-center-rdimm-ddr5-tester.kicad_sch
    kicad-cli pcb drc --format json --severity-all --schematic-parity -o drc.json DramTester-KU5P/kicad/data-center-rdimm-ddr5-tester.kicad_pcb

Symbols are cached in the schematics and footprints are embedded in the
board, so nothing is missing for editing; the library warnings go away once
Antmicro's component library is installed. The 7 unconnected DQS arcs and the
J5 clearance come with Antmicro's design; resolve them when TASK-005
touches those nets.
