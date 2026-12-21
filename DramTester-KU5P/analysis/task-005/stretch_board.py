#!/usr/bin/python3
"""TASK-005 step 4: open a 15 mm power strip by stretching the board at x = 112.

Micro Architect, 2026-12-20: "grow it, add the power strip". The 30 % growth
went to the three added sockets; the added supply parts (DIMM VDD stage, VTT
regulators, interlock) were squeezed into the left column and the gaps of
Antmicro's routing. The left edge is the bracket edge (USB-C J3, light pipe
H2, the LED row), so it is not pushed out alone: everything left of a
vertical cut at x = 112 (between the supply column and the sockets' left
ends) moves 15 mm left, edge, planes and all. That opens a strip x 97-112,
the full board height, clear on every layer, beside the sockets' left ends
(VPP_DDR4, VTT_DDR3) and the supply column.

Rules:

- A footprint goes to the side of its courtyard centre. The load switches
  (U55, U59, U62) and the parts on their input and outputs stay (their copper
  to the sockets is unchanged; VDD_DIMM takes the extra 15 mm). The LED row
  D4-D8 / R40-R46 moves as one.
- A track end or via inside a footprint's courtyard (+0.3 mm) goes with that
  footprint; otherwise with its side of the cut.
- A track with ends on both sides that crosses the cut gets a straight 15 mm
  bridge at the crossing (same layer, width, net). One whose ends disagree
  with the geometry, or crosses beside the parts that stay (y 105.5-127.5),
  is deleted (logged) for re-routing. Arcs across the cut are deleted.
- Zone and board-graphic vertices left of the cut move; a zone edge across
  the cut gets the same bridge (two vertices at the crossing).

Run with KiCad's python: /usr/bin/python3 stretch_board.py [--write]
Without --write the result goes to route-out/stretch.kicad_pcb.
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

import pcbnew

import apply_planes as ap
import route_bus as rb

HERE = Path(__file__).resolve().parent
OUT = HERE / "route-out" / "stretch.kicad_pcb"

XC = 112.0                      # cut, mm
W = 15.0                        # strip width, mm
STAY = {"U55", "U59", "U62",                                   # load switches
        "C351", "C352", "C353", "C354", "C355", "C380", "C387", "C392",  # their VDD_DIMM input
        "C386", "C391",                                        # soft-start (CT)
        "R290", "R291", "R300", "R308"}                        # EN pull-up, VDD_DIMM dividers
LEFT = {"D4", "R40"}            # the LED row stays together
NO_BRIDGE = (105.5, 127.5)      # y band of the parts that stay: crossings there are deleted
                                # (a bridge would run through them) and re-routed
GRAB = 0.3                      # mm round a courtyard that claims a track end or via


def v(x: float, y: float) -> pcbnew.VECTOR2I:
    return pcbnew.VECTOR2I(pcbnew.FromMM(x), pcbnew.FromMM(y))


def shift() -> pcbnew.VECTOR2I:
    return v(-W, 0)


def courtyard(f) -> tuple[float, float, float, float]:
    c = f.GetCourtyard(pcbnew.B_CrtYd if f.IsFlipped() else pcbnew.F_CrtYd)
    if c.OutlineCount():
        r = c.BBox()
        return rb.mm(r.GetLeft()), rb.mm(r.GetTop()), rb.mm(r.GetRight()), rb.mm(r.GetBottom())
    xs = [rb.mm(p.GetPosition().x) for p in f.Pads()] or [rb.mm(f.GetPosition().x)]
    ys = [rb.mm(p.GetPosition().y) for p in f.Pads()] or [rb.mm(f.GetPosition().y)]
    return min(xs), min(ys), max(xs), max(ys)


def classify(b) -> tuple[dict[str, bool], list]:
    """Footprint reference -> moves left; boxes (x0, y0, x1, y1, moves) for claiming."""
    side, boxes = {}, []
    for f in b.GetFootprints():
        ref = f.GetReference()
        x0, y0, x1, y1 = courtyard(f)
        left = (x0 + x1) / 2 < XC
        if ref in STAY:
            left = False
        if ref in LEFT:
            left = True
        side[ref] = left
        if x0 < XC + 20:           # only parts near the cut can disagree with geometry
            boxes.append((x0 - GRAB, y0 - GRAB, x1 + GRAB, y1 + GRAB, left, (x1 - x0) * (y1 - y0)))
    boxes.sort(key=lambda t: t[5])  # the smallest box wins (a part inside a big courtyard)
    return side, boxes


def point_left(boxes, x: float, y: float) -> bool:
    for x0, y0, x1, y1, left, _ in boxes:
        if x0 <= x <= x1 and y0 <= y <= y1 and (x1 - x0) < 30:   # not the sockets' boxes
            return left
    return x < XC


def move_footprints(b, side, log) -> int:
    n = 0
    for f in b.GetFootprints():
        if side[f.GetReference()]:
            f.Move(shift())
            n += 1
    log.append(f"footprints moved: {n}")
    return n


def move_tracks(b, boxes, log) -> tuple[int, int, list[str]]:
    moved = bridged = 0
    deleted: list[str] = []
    new = []
    for t in list(b.GetTracks()):
        if t.Type() == pcbnew.PCB_VIA_T:
            p = t.GetPosition()
            if point_left(boxes, rb.mm(p.x), rb.mm(p.y)):
                t.Move(shift())
                moved += 1
            continue
        a, c = t.GetStart(), t.GetEnd()
        ax, ay, cx, cy = rb.mm(a.x), rb.mm(a.y), rb.mm(c.x), rb.mm(c.y)
        la, lc = point_left(boxes, ax, ay), point_left(boxes, cx, cy)
        if la and lc:
            t.Move(shift())
            moved += 1
            continue
        if not la and not lc:
            continue
        if la and not lc:
            lx, ly, rx, ry = ax, ay, cx, cy
        else:
            lx, ly, rx, ry = cx, cy, ax, ay
        yc = ly + (ry - ly) * (XC - lx) / (rx - lx) if lx < XC < rx else None
        if t.Type() == pcbnew.PCB_ARC_T or yc is None or NO_BRIDGE[0] <= yc <= NO_BRIDGE[1]:
            deleted.append(t.GetNetname())
            b.Delete(t)
            continue
        # right part keeps the track object; left part and bridge are new
        t.SetStart(v(XC, yc))
        t.SetEnd(v(rx, ry))
        for (x0, y0, x1, y1) in ((lx - W, ly, XC - W, yc), (XC - W, yc, XC, yc)):
            s = pcbnew.PCB_TRACK(b)
            s.SetStart(v(x0, y0))
            s.SetEnd(v(x1, y1))
            s.SetWidth(t.GetWidth())
            s.SetLayer(t.GetLayer())
            s.SetNet(t.GetNet())
            new.append(s)
        bridged += 1
    for s in new:
        b.Add(s)
    log.append(f"tracks and vias moved: {moved}, bridged: {bridged}, deleted: {len(deleted)} "
               f"({', '.join(sorted(set(deleted)))})")
    return moved, bridged, deleted


def stretch_chain(pts: list[tuple[float, float]], closed: bool) -> list[tuple[float, float]]:
    """Move points left of the cut; bridge every edge across it."""
    out: list[tuple[float, float]] = []
    n = len(pts)
    for i in range(n if closed else n - 1):
        (x0, y0), (x1, y1) = pts[i], pts[(i + 1) % n]
        out.append((x0 - W, y0) if x0 < XC else (x0, y0))
        if (x0 < XC) != (x1 < XC):
            yc = y0 + (y1 - y0) * (XC - x0) / (x1 - x0)
            out += [(XC - W, yc), (XC, yc)] if x0 < XC else [(XC, yc), (XC - W, yc)]
    if not closed:
        x, y = pts[-1]
        out.append((x - W, y) if x < XC else (x, y))
    return out


def move_zones(b, log) -> int:
    """Edit each outline in place (ZONE.SetOutline keeps the pointer it is given,
    which Python frees: a later fill crashes)."""
    n = 0
    for z in b.Zones():
        o = z.Outline()
        polys = []
        changed = False
        for k in range(o.OutlineCount()):
            chains = []
            for h in range(-1, o.HoleCount(k)):
                ch = o.Outline(k) if h < 0 else o.Hole(k, h)
                pts = [(rb.mm(ch.CPoint(i).x), rb.mm(ch.CPoint(i).y)) for i in range(ch.PointCount())]
                changed |= any(x < XC for x, _ in pts)
                chains.append(stretch_chain(pts, True))
            polys.append(chains)
        if not changed:
            continue
        o.RemoveAllContours()
        for chains in polys:
            for h, pts in enumerate(chains):
                line = pcbnew.SHAPE_LINE_CHAIN()
                for x, y in pts:
                    line.Append(pcbnew.FromMM(x), pcbnew.FromMM(y))
                line.SetClosed(True)
                if h == 0:
                    o.AddOutline(line)
                else:
                    o.AddHole(line, o.OutlineCount() - 1)
        z.UnFill()
        n += 1
    log.append(f"zones stretched or moved: {n}")
    return n


def move_drawings(b, log) -> int:
    n = 0
    for d in b.GetDrawings():
        if isinstance(d, pcbnew.PCB_SHAPE) and d.GetShape() == pcbnew.SHAPE_T_SEGMENT:
            s, e = d.GetStart(), d.GetEnd()
            sx, ex = rb.mm(s.x), rb.mm(e.x)
            if sx < XC or ex < XC:
                if sx < XC:
                    d.SetStart(v(sx - W, rb.mm(s.y)))
                if ex < XC:
                    d.SetEnd(v(ex - W, rb.mm(e.y)))
                n += 1
            continue
        r = d.GetBoundingBox()
        if rb.mm(r.GetRight()) < XC:
            d.Move(shift())
            n += 1
        elif rb.mm(r.GetLeft()) < XC:
            log.append(f"drawing across the cut left as is: {d.GetClass()} on "
                       f"{b.GetLayerName(d.GetLayer())} at x {rb.mm(r.GetLeft()):.1f}-{rb.mm(r.GetRight()):.1f}")
    log.append(f"board drawings moved or stretched: {n}")
    return n


def main() -> int:
    a = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    a.add_argument("--write", action="store_true", help="write the repo board")
    args = a.parse_args()
    b = pcbnew.LoadBoard(str(rb.BOARD))
    before = rb.unconnected(b)
    log: list[str] = []
    side, boxes = classify(b)
    move_tracks(b, boxes, log)        # before the footprints move: claims use their old boxes
    move_footprints(b, side, log)
    move_zones(b, log)
    move_drawings(b, log)
    e = b.GetBoardEdgesBoundingBox()
    log.append(f"board edges: x {rb.mm(e.GetLeft()):.2f}-{rb.mm(e.GetRight()):.2f}, "
               f"y {rb.mm(e.GetTop()):.2f}-{rb.mm(e.GetBottom()):.2f}")
    pcbnew.ZONE_FILLER(b).Fill(b.Zones())
    log.append(f"unconnected (KiCad ratsnest): {before} -> {rb.unconnected(b)}")
    for line in log:
        print(line)
    out = rb.BOARD if args.write else OUT
    rb.save(b, out)
    ap.with_rules(out)
    return 0


if __name__ == "__main__":
    sys.exit(main())
