"""The schematic's netlist and the board's connectivity, in one shape, for the TASK-005 scripts.

schematic(): kicad-cli's netlist of the root schematic -> parts {ref: Part} and nodes {(ref, pin): net}.
board(path): the same read from a .kicad_pcb with KiCad's pcbnew (run in KiCad's python, /usr/bin/python3).
"""
from __future__ import annotations

import re
import subprocess
import tempfile
from dataclasses import dataclass
from pathlib import Path

HERE = Path(__file__).resolve().parent
KICAD = HERE.parent.parent / "kicad"
PROJECT = "data-center-rdimm-ddr5-tester"
BOARD = KICAD / f"{PROJECT}.kicad_pcb"
FLAGS = ("exclude_from_bom", "dnp", "exclude_from_board")


@dataclass(frozen=True)
class Part:
    ref: str
    footprint: str          # lib:name
    value: str
    path: str               # KIID path: sheet uuids then the symbol uuid, "/a/b/c"
    fields: tuple[tuple[str, str], ...] = ()     # the symbol's user fields (schematic side only)
    flags: frozenset[str] = frozenset()          # exclude_from_bom, dnp, exclude_from_board


def _tokens(text: str):
    for m in re.finditer(r'\(|\)|"(?:[^"\\]|\\.)*"|[^\s()"]+', text):
        t = m.group()
        yield t[1:-1].replace('\\"', '"') if t.startswith('"') else t


def sexpr(text: str) -> list:
    stack, cur = [], []
    for t in _tokens(text):
        if t == "(":
            stack.append(cur)
            cur = []
        elif t == ")":
            done, cur = cur, stack.pop()
            cur.append(done)
        else:
            cur.append(t)
    return cur[0]


def _field(node: list, key: str):
    for x in node[1:]:
        if isinstance(x, list) and x and x[0] == key:
            return x
    return None


def _val(node: list, key: str, default: str = "") -> str:
    f = _field(node, key)
    return f[1] if f and len(f) > 1 else default


def parse_netlist(text: str) -> tuple[dict[str, Part], dict[tuple[str, str], str]]:
    root = sexpr(text)
    parts = {}
    for c in _field(root, "components")[1:]:
        ref = _val(c, "ref")
        sp = _field(c, "sheetpath")
        tstamps = _val(sp, "tstamps") if sp else "/"
        uid = _val(c, "tstamps") or _val(c, "tstamp")
        fl = _field(c, "fields")
        fields = tuple((_val(x, "name"), x[2] if len(x) > 2 else "") for x in (fl[1:] if fl else [])
                       if isinstance(x, list) and x[0] == "field")
        flags = frozenset(_val(x, "name") for x in c[1:] if isinstance(x, list) and x[0] == "property"
                          and _val(x, "name") in FLAGS)
        parts[ref] = Part(ref, _val(c, "footprint"), _val(c, "value"), tstamps.rstrip("/") + "/" + uid,
                          fields, flags)
    nodes = {}
    for n in _field(root, "nets")[1:]:
        name = _val(n, "name")
        for x in n[1:]:
            if isinstance(x, list) and x[0] == "node":
                nodes[(_val(x, "ref"), _val(x, "pin"))] = name
    return parts, nodes


def schematic() -> tuple[dict[str, Part], dict[tuple[str, str], str]]:
    with tempfile.TemporaryDirectory() as d:
        out = Path(d) / "x.net"
        subprocess.run(["kicad-cli", "sch", "export", "netlist", "--format", "kicadsexpr", "-o", str(out),
                        str(KICAD / f"{PROJECT}.kicad_sch")], check=True, capture_output=True)
        return parse_netlist(out.read_text())


def board(path: Path = BOARD):
    """(parts, nodes) of a board; needs pcbnew."""
    import pcbnew
    b = pcbnew.LoadBoard(str(path))
    parts, nodes = {}, {}
    for f in b.GetFootprints():
        ref = f.GetReference()
        fid = f.GetFPID()
        parts[ref] = Part(ref, f"{fid.GetLibNickname()}:{fid.GetLibItemName()}", f.GetValue(),
                          f.GetPath().AsString())
        for p in f.Pads():
            num = p.GetNumber()
            if num and p.GetNetname():
                nodes[(ref, num)] = p.GetNetname()
    return parts, nodes
