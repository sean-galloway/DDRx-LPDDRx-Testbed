#!/usr/bin/python3
"""TASK-004: check kicad/lib/antmicro-footprints.pretty against Antmicro's DDR5 tester PCB.

For every footprint in the library and every instance of it on the board:
load the library copy, give it the instance's side, orientation and position,
and compare each pad (number, position, size, shape, drill, orientation and
copper layers) with the board's, to 1 nm, and the courtyard segments exactly.
Negative controls: one pad, and one courtyard line, of one footprint moved 0.05 mm must fail.

    /usr/bin/python3 check_antmicro_footprints.py
"""
from __future__ import annotations

import sys

import pcbnew

from gen_antmicro_footprints import BOARD, LIB, OUT


def pads(fp: pcbnew.FOOTPRINT) -> list[tuple]:
    out = []
    for p in fp.Pads():
        pos, size, drill = p.GetPosition(), p.GetSize(pcbnew.F_Cu), p.GetDrillSize()
        out.append((str(p.GetNumber()), pos.x, pos.y, size.x, size.y, int(p.GetShape(pcbnew.F_Cu)),
                    drill.x, drill.y, round(p.GetOrientationDegrees() % 360, 3),
                    tuple(sorted(int(l) for l in p.GetLayerSet().CuStack()))))
    return sorted(out)


def courtyard(fp: pcbnew.FOOTPRINT) -> list[tuple]:
    """Courtyard segments as drawn (KiCad's cached courtyard polygon differs by rotation; these do not)."""
    side = pcbnew.B_CrtYd if fp.IsFlipped() else pcbnew.F_CrtYd
    def key(s):    # a rectangle turned off-axis keeps only its corners (start/end read 0)
        if s.GetShape() in (pcbnew.SHAPE_T_RECTANGLE, pcbnew.SHAPE_T_POLY):
            corners = tuple((v.x, v.y) for v in s.GetCorners())
        else:
            corners = ()
        return (int(s.GetShape()), corners) if corners else \
               (int(s.GetShape()), ((s.GetStart().x, s.GetStart().y), (s.GetEnd().x, s.GetEnd().y)))
    return sorted(key(s) for s in fp.GraphicalItems() if s.GetLayer() == side)


SCRATCH = pcbnew.BOARD()      # Flip() needs a parent board (a parentless footprint segfaults)


def placed(lib_fp: pcbnew.FOOTPRINT, inst: pcbnew.FOOTPRINT) -> pcbnew.FOOTPRINT:
    fp = pcbnew.FOOTPRINT(lib_fp)
    SCRATCH.Add(fp)
    if inst.IsFlipped():
        fp.Flip(fp.GetPosition(), pcbnew.FLIP_DIRECTION_TOP_BOTTOM)
    fp.SetOrientation(inst.GetOrientation())
    fp.SetPosition(inst.GetPosition())
    return fp


def check(lib: dict[str, pcbnew.FOOTPRINT], board: pcbnew.BOARD) -> tuple[list[str], int]:
    errs, n = [], 0
    for inst in board.GetFootprints():
        if str(inst.GetFPID().GetLibNickname()) != LIB:
            continue
        name = str(inst.GetFPID().GetLibItemName())
        if name not in lib:
            continue
        n += 1
        mine = placed(lib[name], inst)     # keep alive: GetCourtyard returns a reference into it
        a, b = pads(mine), pads(inst)
        if a != b:
            diff = next((x, y) for x, y in zip(a + [None] * len(b), b + [None] * len(a)) if x != y)
            errs.append(f"{name} at {inst.GetReference()}: pad {diff[0]} vs board {diff[1]}")
        if courtyard(mine) != courtyard(inst):
            errs.append(f"{name} at {inst.GetReference()}: courtyard lines differ")
    return errs, n


def main() -> int:
    board = pcbnew.LoadBoard(str(BOARD))
    names = sorted(p.stem for p in OUT.glob("*.kicad_mod"))
    io = pcbnew.PCB_IO_KICAD_SEXPR()
    lib = {n: io.FootprintLoad(str(OUT), n) for n in names}
    errs, n = check(lib, board)
    print(f"{len(lib)} footprints, {n} board instances compared; {len(errs)} errors"
          + "".join(f"\n  ERROR {e}" for e in errs[:20]))
    unused = [k for k in lib if not any(str(f.GetFPID().GetLibItemName()) == k for f in board.GetFootprints())]
    if unused:
        errs.append(f"not on the board: {unused}")
    bad = dict(lib)
    victim = next(k for k in names if k.startswith("R_0402"))
    fp = pcbnew.FOOTPRINT(lib[victim])
    pad = next(iter(fp.Pads()))
    pad.SetPosition(pad.GetPosition() + pcbnew.VECTOR2I(pcbnew.FromMM(0.05), 0))
    bad[victim] = fp
    ctl, _ = check(bad, board)
    print(f"NEGATIVE-CONTROL ({victim} pad moved 0.05 mm): {len(ctl)} errors (must be > 0)")
    bad2 = dict(lib)
    fp2 = pcbnew.FOOTPRINT(lib[victim])
    SCRATCH.Add(fp2)
    line = next(s for s in fp2.GraphicalItems() if s.GetLayer() == pcbnew.F_CrtYd)
    line.Move(pcbnew.VECTOR2I(0, pcbnew.FromMM(0.05)))
    bad2[victim] = fp2
    ctl2, _ = check(bad2, board)
    print(f"NEGATIVE-CONTROL ({victim} courtyard line moved 0.05 mm): {len(ctl2)} errors (must be > 0)")
    ok = not errs and n > 0 and len(ctl) > 0 and len(ctl2) > 0
    print("PASS" if ok else "FAIL")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
