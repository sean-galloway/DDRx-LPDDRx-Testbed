---
name: block-diagrams
description: The binding house style for every block diagram - graphviz dot, labeled arrows, one boundary bar, the element key (shape and fill name the class), and the render-then-read check. Use before drawing or changing any block diagram in a spec, README or vault note.
---

# block-diagrams

READ FIRST: `vault/handbook/authoring/block-diagrams.md` (canonical; copied
from RTLDesignSherpa, so its case studies are RTL blocks, but the rules apply
to board-level diagrams unchanged).

The rules that get violated most:
- **Copy the reference, do not retype it:**
  `vault/handbook/authoring/assets/block-diagrams/axi_plane.dot`, or the
  board-level `docs/templates/example_doc/assets/graphviz/01_carrier_testbed.dot`.
- **Shape and fill name the class.** Interface rounded green, logic white,
  registered double border blue, FSM diagonals peach, storage cylinder
  lavender, pick trapezium gold, optional dashed.
- **The key is GENERATED.** Render with `bin/render_block_diagram.py X.dot`
  (or the directory's `regenerate_all_graphviz.sh`), never a hand-drawn key.
- **Render, then read the PNG** at full resolution: no text on a line, every
  flow traceable, every arrow labeled with what it carries.
