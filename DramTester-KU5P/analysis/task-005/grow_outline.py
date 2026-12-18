"""Grow the board's top edge for the three added DIMM sockets (TASK-005
step 2; Micro Architect, 2026-12-18: "grow the top edge").

    python3 grow_outline.py [--dry-run]

The sockets stack outward from the FPGA (DDR2, DDR3, DDR4, DDR5) at the
10.16 mm pitch the SI model used (spec chapter 6), so the board grows by
three pitches. The board file is edited as text: a pcbnew load-and-save
rewrites about 108,000 lines.

Moves the y = TOP points of the Edge.Cuts lines and of the full-board GND
and +3V3 planes. Zone fills are left stale until the next refill. Stops
without writing unless exactly the expected points move.
"""
from __future__ import annotations

import argparse
import re
import sys

import netlist as nl

PITCH = 10.16           # mm, DIMM socket pitch (spec chapter 6)
GROWTH = 3 * PITCH      # three sockets added above Antmicro's one
TOP = 100.0             # mm, Antmicro's top edge
NEW_TOP = round(TOP - GROWTH, 4)
PLANES = ("GND", "+3V3")  # zones drawn to the board edge
EXPECTED = {"edge": 4, "zone": 4}

BLOCK = re.compile(r"\n\t\((gr_line|zone)\n.*?\n\t\)", re.S)
POINT = re.compile(r"\((start|end|xy) ([-\d.]+) ([-\d.]+)\)")


def _move_top(text: str) -> tuple[str, int]:
    """Move the points at y = TOP; return the text and how many moved."""
    hits = [m for m in POINT.finditer(text) if abs(float(m.group(3)) - TOP) <= 1e-6]

    def sub(m: re.Match) -> str:
        if abs(float(m.group(3)) - TOP) > 1e-6:
            return m.group(0)
        return f"({m.group(1)} {m.group(2)} {NEW_TOP:g})"
    return POINT.sub(sub, text), len(hits)


def grow(board: str) -> tuple[str, dict[str, int]]:
    """Return the edited board text and how many points moved, by kind."""
    moved = {"edge": 0, "zone": 0}

    def block(m: re.Match) -> str:
        b = m.group(0)
        if m.group(1) == "gr_line":
            if '(layer "Edge.Cuts")' not in b:
                return b
            new, n = _move_top(b)
            moved["edge"] += n
            return new
        net = re.search(r'\(net "([^"]*)"\)', b)
        if not net or net.group(1) not in PLANES:
            return b
        outline, sep, fills = b.partition("(filled_polygon")
        new, n = _move_top(outline)
        moved["zone"] += n
        return new + sep + fills

    return BLOCK.sub(block, board), moved


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--dry-run", action="store_true")
    args = ap.parse_args()
    text = nl.BOARD.read_text()
    new, moved = grow(text)
    print(f"top edge {TOP:g} -> {NEW_TOP:g} mm (+{GROWTH:.2f}); points moved {moved}")
    if moved != EXPECTED:
        sys.exit(f"expected {EXPECTED}: board not written")
    if not args.dry_run:
        nl.BOARD.write_text(new)
        print(f"wrote {nl.BOARD}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
