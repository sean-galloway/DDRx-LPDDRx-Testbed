#!/usr/bin/env python3
"""TASK-004: a connectivity view of one hand-drawn KiCad 10 sheet, for edits to Antmicro's sheets.

Parses a .kicad_sch's top-level items (wires, buses, bus entries, junctions, no-connects,
labels of all kinds, sheet blocks and their pins, placed symbols with their pin points)
and answers "what touches this point". Used by drop_blocks.py.

Pin points come from the lib_symbols copy in the file, transformed by the instance's
position, rotation and mirror. `orphans()` is the self-check: in an ERC-clean sheet every
wire end touches something, so a wrong transform shows up as wire ends that touch nothing.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field
from pathlib import Path

NUM = r"(-?[\d.]+)"


def block(text: str, i: int) -> str:
    """The balanced s-expression starting at text[i] == '('."""
    depth, j, q = 0, i, False
    while True:
        ch = text[j]
        if q:
            if ch == "\\":
                j += 1
            elif ch == '"':
                q = False
        elif ch == '"':
            q = True
        elif ch == "(":
            depth += 1
        elif ch == ")":
            depth -= 1
            if depth == 0:
                return text[i:j + 1]
        j += 1


def P(x: str | float, y: str | float) -> tuple[int, int]:
    """A point in micrometres, so equality is exact."""
    return round(float(x) * 1000), round(float(y) * 1000)


@dataclass
class Item:
    kind: str                  # wire bus bus_entry junction no_connect label global_label hierarchical_label sheet symbol
    start: int                 # offset of '(' in the file text
    text: str
    uuid: str = ""
    name: str = ""             # label text, symbol reference, sheet name
    pts: list = field(default_factory=list)      # segment ends, or the anchor point
    pins: dict = field(default_factory=dict)     # symbol: number -> point; sheet: pin name -> point
    pin_blocks: dict = field(default_factory=dict)   # sheet: pin name -> (offset in item text, text)


SEG = ("wire", "bus", "bus_entry")
LABELS = ("label", "global_label", "hierarchical_label")


def lib_pins(text: str) -> dict[str, dict[int, list[tuple[str, float, float]]]]:
    """lib_id -> unit -> [(number, x, y)] (unit 0 = common to all units), from the file's lib_symbols."""
    i = text.index("(lib_symbols")
    libs = block(text, i)
    out: dict = {}
    for m in re.finditer(r'\n\t\t\(symbol "([^"]+)"', libs):
        sym = block(libs, m.start() + 3)
        units: dict = {}
        for sm in re.finditer(r'\(symbol "[^"]*_(\d+)_(\d+)"', sym):
            sub = block(sym, sm.start())
            if sm.group(2) not in ("0", "1"):         # body style 2 (De Morgan) not used here
                continue
            for pm in re.finditer(rf'\(pin \w+ \w+\s*\(at {NUM} {NUM}(?: {NUM})?\)', sub):
                pb = block(sub, pm.start())
                num = re.search(r'\(number "([^"]*)"', pb).group(1)
                units.setdefault(int(sm.group(1)), []).append((num, float(pm.group(1)), float(pm.group(2))))
        out[m.group(1)] = units
    return out


def place(px: float, py: float, x: float, y: float, rot: int, mirror: str) -> tuple[int, int]:
    """KiCad's symbol transform: library y is up; rotation first, then the mirror (found by
    orphans() on Antmicro's sheets: mirror-first leaves rotated, mirrored parts' pins off their wires)."""
    vx, vy = px, -py
    for _ in range((rot // 90) % 4):            # each step is 90 degrees counter-clockwise on screen
        vx, vy = vy, -vx
    if mirror == "x":
        vy = -vy
    elif mirror == "y":
        vx = -vx
    return P(x + vx, y + vy)


class Sheet:
    def __init__(self, path: Path):
        self.path = path
        self.text = path.read_text()
        self.items: list[Item] = []
        libs = lib_pins(self.text)
        for m in re.finditer(r"^\t\((\w+)", self.text, re.M):
            kind = m.group(1)
            if kind in ("lib_symbols", "version", "generator", "generator_version", "uuid", "paper",
                        "title_block", "sheet_instances", "embedded_fonts"):
                continue
            b = block(self.text, m.start() + 1)
            it = Item(kind, m.start() + 1, b)
            u = re.search(r'\(uuid "([^"]+)"\)\s*\)\s*$', b) or re.search(r'\(uuid "([^"]+)"\)', b)
            it.uuid = u.group(1) if u else ""
            if kind in ("wire", "bus"):
                xy = re.findall(rf"\(xy {NUM} {NUM}\)", b)
                it.pts = [P(*xy[0]), P(*xy[1])]
            elif kind == "bus_entry":
                a = re.search(rf"\(at {NUM} {NUM}\)\s*\(size {NUM} {NUM}\)", b)
                x, y, dx, dy = map(float, a.groups())
                it.pts = [P(x, y), P(x + dx, y + dy)]
            elif kind in ("junction", "no_connect") or kind in LABELS:
                a = re.search(rf"\(at {NUM} {NUM}", b)
                it.pts = [P(*a.groups())]
                if kind in LABELS:
                    it.name = re.match(rf'\({kind} "([^"]*)"', b).group(1)
            elif kind == "sheet":
                it.name = re.search(r'\(property "Sheetname" "([^"]*)"', b).group(1)
                for pm in re.finditer(rf'\n\t\t\(pin "([^"]*)" \w+\s*\(at {NUM} {NUM}', b):
                    it.pins[pm.group(1)] = P(pm.group(2), pm.group(3))
                    pb = block(b, pm.start() + 3)
                    it.pin_blocks[pm.group(1)] = (pm.start() + 3, pb)
            elif kind == "symbol":
                ln = re.search(r'\(lib_name "([^"]+)"\)', b[:300])     # a locally edited copy of the symbol
                lib = ln.group(1) if ln else re.search(r'\(lib_id "([^"]+)"\)', b).group(1)
                a = re.search(rf"\(at {NUM} {NUM} {NUM}\)", b)
                x, y, rot = float(a.group(1)), float(a.group(2)), int(float(a.group(3)))
                mir = re.search(r"\(mirror (\w)\)", b[:400])
                unit = int(re.search(r"\(unit (\d+)\)", b).group(1))
                it.name = re.search(r'\(property "Reference" "([^"]*)"', b).group(1)
                units = libs.get(lib, {})
                for num, px, py in units.get(0, []) + units.get(unit, []):
                    it.pins[num] = place(px, py, x, y, rot, mir.group(1) if mir else "")
            self.items.append(it)

    # -- geometry ---------------------------------------------------------------------------
    @staticmethod
    def on_segment(p, a, b) -> bool:
        """p on the axis-aligned or diagonal segment a-b (ends included)."""
        (x, y), (x1, y1), (x2, y2) = p, a, b
        if (x2 - x1) * (y - y1) != (y2 - y1) * (x - x1):
            return False
        return min(x1, x2) <= x <= max(x1, x2) and min(y1, y2) <= y <= max(y1, y2)

    def touching(self, p, skip: set[int] = frozenset(), graph: str | None = None) -> list[tuple[Item, str]]:
        """(item, how) for everything with a connection point at p; how = end/mid/pin/anchor.
        graph 'wire' or 'bus' restricts segments to that graph (bus entries count as wire)."""
        out = []
        for it in self.items:
            if id(it) in skip:
                continue
            if it.kind in SEG:
                g = "bus" if it.kind == "bus" else "wire"
                if graph and g != graph:
                    continue
                if p in it.pts:
                    out.append((it, "end"))
                elif it.kind != "bus_entry" and self.on_segment(p, *it.pts):
                    out.append((it, "mid"))
            elif it.kind in ("symbol", "sheet"):
                for k, q in it.pins.items():
                    if q == p:
                        out.append((it, f"pin:{k}"))
            elif it.pts and it.pts[0] == p:
                out.append((it, "anchor"))
        return out

    def orphans(self) -> list[tuple[int, int]]:
        """Wire ends touching nothing at all (an ERC-clean sheet has none)."""
        bad = []
        for it in self.items:
            if it.kind != "wire":
                continue
            for p in it.pts:
                if not self.touching(p, {id(it)}):
                    bad.append(p)
        return bad
