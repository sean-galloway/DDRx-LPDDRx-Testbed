---
title: Board notes
summary: The KiCad working copy of the DDR platform and how to change it safely.
---

# Board

- [[kicad-working-copy]] - where the project lives, KiCad 10.0.7, the
  bus-alias upgrade trap, `scripts/kicad_net_equiv.py`, the ERC/DRC baseline
- [[shared-pin-map]] - how four sockets share FPGA balls, pinout sources
  and their typos, `build_pin_map.py`/`gen_xdc.py`, the blind-DRC trap
- [[layout-flow]] - TASK-005 layout: scripted schematic sync and its checker,
  pcb-router and its limits, the pcbnew traps that crash a script
