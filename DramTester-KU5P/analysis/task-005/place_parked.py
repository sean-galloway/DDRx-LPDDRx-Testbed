"""First-pass placement of the parts TASK-004 added (TASK-005 step 3).
Run with KiCad's python (/usr/bin/python3).

    /usr/bin/python3 place_parked.py [--dry-run]

The parts sync_board.py parked below the board are placed on F.Cu, each as
near as it fits to the pads it connects to:

- free space is a 0.25 mm raster: inside the outline less a margin,
  outside every placed footprint's courtyard, clear of vias, F.Cu tracks
  and F.Cu graphics (copper text); a part with plated holes (through pins,
  or thermal vias in an exposed pad) must also clear B.Cu courtyards and
  the tracks on B.Cu and every inner layer;
- a part's anchor is the centroid of the placed pads that share a local
  net with it (nets with at most LOCAL_MAX pads; GND and the wide rails
  would pull everything to the middle), falling back to its sheet's anchor;
- parts go largest first, so an IC lands before its passives and they
  cluster round it; an IC's spot must also have free room (RESERVE times
  the area of the parked parts on its local nets: inductor, capacitors,
  dividers) so they can; rotations 0 and 90 are tried, nearest free spot
  wins;
- the power stage goes first, to hand-chosen TARGETS (nearest legal spot);
  test points stay out of the gaps between the sockets (SOCKET_FIELD).

This is a draft for review in KiCad, not a final placement. Zones are
refilled. The .kicad_pro bytes are kept.
"""
from __future__ import annotations

import argparse
import collections
import statistics as st
import sys

import numpy as np
import pcbnew

import netlist as nl

CELL = 0.25          # mm raster
GAP = 0.25           # mm between courtyards
EDGE = 1.0           # mm from the board edge
TRACK_CLEAR = 0.2    # mm from F.Cu copper
LOCAL_MAX = 40       # pads: nets wider than this do not anchor
RESERVE = 2.0        # an IC's spot should have RESERVE x its satellites' area free round it
PARKED_Y = 205.0     # mm: sync_board.py parks new parts below this
X0, X1, Y0, Y1 = 100.0, 265.0, 69.52, 190.0   # outline above the PCIe fingers
# Power stage by hand-chosen targets (Micro Architect, 2026-12-18: the left
# end of the sockets, TASK-005 option 1). The placer takes the nearest legal
# spot to each target, in this order, before the general pass. Area A, the
# column x 101-112, y 75-111 beside the socket ends, is clear on every layer
# and holds the whole VDD path top to bottom: 12 V input capacitors, the
# regulator U51, its inductor, the bulk polymers, then the three VDD load
# switches next to the socket ends. Area B (below the bracket LEDs) is left
# to the interlock and VTT ICs, whose thermal vias also need clear layers.
TARGETS: tuple[tuple[str, float, float], ...] = (
    ("C339", 103.6, 76.5), ("C340", 108.4, 76.5), ("C341", 103.6, 79.0), ("C342", 108.4, 79.0),
    ("U51", 104.6, 85.0), ("L11", 105.6, 95.5),
    ("R323", 111.0, 92.0), ("C397", 111.0, 95.5), ("C350", 111.0, 99.0),
    ("C356", 104.0, 103.5), ("C357", 109.2, 103.5),
    ("U62", 103.3, 108.0), ("U59", 107.0, 108.0), ("U55", 110.7, 108.0),
)
# Placed parts the socket move left touching J20 (bracket-LED resistors):
# placed again like parked parts, next to their LEDs and transistors.
REPLACE = ("R11", "R12", "R13", "R16", "R19")
SOCKET_FIELD = (112.0, 74.0, 265.0, 112.5)   # no test points between the sockets
MM = pcbnew.FromMM
TO = pcbnew.ToMM


class Raster:
    def __init__(self) -> None:
        shape = (int((Y1 - Y0) / CELL) + 1, int((X1 - X0) / CELL) + 1)
        self.occ = np.zeros(shape, dtype=bool)
        e = int(EDGE / CELL)
        self.occ[:e, :] = self.occ[-e:, :] = True
        self.occ[:, :e] = self.occ[:, -e:] = True

    def _idx(self, x0, y0, x1, y1):
        return (max(int((y0 - Y0) / CELL), 0), min(int((y1 - Y0) / CELL) + 1, self.occ.shape[0]),
                max(int((x0 - X0) / CELL), 0), min(int((x1 - X0) / CELL) + 1, self.occ.shape[1]))

    def mark(self, x0, y0, x1, y1) -> None:
        r0, r1, c0, c1 = self._idx(x0, y0, x1, y1)
        self.occ[r0:r1, c0:c1] = True

    def free(self, x0, y0, x1, y1) -> bool:
        if x0 < X0 or y0 < Y0 or x1 > X1 or y1 > Y1:
            return False
        r0, r1, c0, c1 = self._idx(x0, y0, x1, y1)
        return not self.occ[r0:r1, c0:c1].any()


def box(fp, side) -> tuple[float, float, float, float] | None:
    cy = fp.GetCourtyard(side)
    if cy.OutlineCount() == 0:
        return None
    bb = cy.BBox()
    return TO(bb.GetLeft()), TO(bb.GetTop()), TO(bb.GetRight()), TO(bb.GetBottom())


def is_through(fp) -> bool:
    return any(p.GetAttribute() == pcbnew.PAD_ATTRIB_PTH for p in fp.Pads())


def build(board, parked: set[str]) -> tuple[Raster, Raster]:
    """Free space for F.Cu parts (front) and for parts with plated holes,
    whose holes also cross B.Cu and every inner layer (back)."""
    front, back = Raster(), Raster()
    for fp in board.GetFootprints():
        if fp.GetReference() in parked:
            continue
        for side, ras in ((pcbnew.F_Cu, front), (pcbnew.B_Cu, back)):
            b = box(fp, side)
            if b:
                ras.mark(b[0] - GAP, b[1] - GAP, b[2] + GAP, b[3] + GAP)
        if box(fp, pcbnew.F_Cu) is None and box(fp, pcbnew.B_Cu) is None:
            bb = fp.GetBoundingBox(False)
            for ras in (front, back):
                ras.mark(TO(bb.GetLeft()), TO(bb.GetTop()), TO(bb.GetRight()), TO(bb.GetBottom()))
    for t in board.GetTracks():
        if t.Type() == pcbnew.PCB_VIA_T:
            r = TO(t.GetWidth(pcbnew.F_Cu)) / 2 + TRACK_CLEAR
            x, y = TO(t.GetPosition().x), TO(t.GetPosition().y)
            for ras in (front, back):
                ras.mark(x - r, y - r, x + r, y + r)
        else:
            # F.Cu copper blocks front; B.Cu and inner copper block the holes
            ras = front if t.GetLayer() == pcbnew.F_Cu else back
            r = TO(t.GetWidth()) / 2 + TRACK_CLEAR
            (xa, ya), (xb, yb) = [(TO(p.x), TO(p.y)) for p in (t.GetStart(), t.GetEnd())]
            n = max(int(max(abs(xb - xa), abs(yb - ya)) / CELL), 1)
            for i in range(n + 1):
                x, y = xa + (xb - xa) * i / n, ya + (yb - ya) * i / n
                ras.mark(x - r, y - r, x + r, y + r)
    for d in board.GetDrawings():
        if d.GetLayer() == pcbnew.F_Cu:
            bb = d.GetBoundingBox()
            front.mark(TO(bb.GetLeft()) - TRACK_CLEAR, TO(bb.GetTop()) - TRACK_CLEAR,
                       TO(bb.GetRight()) + TRACK_CLEAR, TO(bb.GetBottom()) + TRACK_CLEAR)
    for z in board.Zones():
        if z.GetIsRuleArea() and z.GetDoNotAllowFootprints():
            bb = z.GetBoundingBox()
            for ras in (front, back):
                ras.mark(TO(bb.GetLeft()), TO(bb.GetTop()), TO(bb.GetRight()), TO(bb.GetBottom()))
    return front, back


def offsets(step: float = 0.5, reach: float = 170.0) -> np.ndarray:
    k = np.arange(-reach, reach + step, step)
    xx, yy = np.meshgrid(k, k)
    d = np.hypot(xx, yy).ravel()
    order = np.argsort(d, kind="stable")
    return np.stack([xx.ravel()[order], yy.ravel()[order]], axis=1)


def local_nets(board) -> dict[str, list]:
    """Net name -> its pads (live pad objects), for nets of at most LOCAL_MAX pads."""
    pads = collections.defaultdict(list)
    for fp in board.GetFootprints():
        for p in fp.Pads():
            if p.GetNetname():
                pads[p.GetNetname()].append((fp.GetReference(), p))
    return {n: v for n, v in pads.items() if len(v) <= LOCAL_MAX}


def anchor(fp, nets, placed: set[str]) -> tuple[float, float] | None:
    """Centroid of the placed pads sharing a local net with fp, at their current positions."""
    pts = [(TO(q.GetPosition().x), TO(q.GetPosition().y)) for p in fp.Pads()
           for r, q in nets.get(p.GetNetname(), ()) if r in placed and r != fp.GetReference()]
    if not pts:
        return None
    return st.mean(x for x, _ in pts), st.mean(y for _, y in pts)


def sheet(fp) -> str:
    return fp.GetPath().AsString().rsplit("/", 1)[0]


def sheet_anchor(fp, board, placed: set[str]) -> tuple[float, float] | None:
    """Fallback for a part on GND and a wide rail only (a decoupling
    capacitor): the placed parts of its own sheet that share a non-GND net
    with it, else all placed parts of its sheet."""
    mine = {p.GetNetname() for p in fp.Pads()} - {"GND", ""}
    same = [f for f in board.GetFootprints() if f.GetReference() in placed and sheet(f) == sheet(fp)]
    near = [f for f in same if mine & {p.GetNetname() for p in f.Pads()}] or same
    if not near:
        return None
    return (st.mean(TO(f.GetPosition().x) for f in near), st.mean(TO(f.GetPosition().y) for f in near))


def rel_box(fp, side) -> tuple[float, float, float, float]:
    b = box(fp, side) or (lambda bb: (TO(bb.GetLeft()), TO(bb.GetTop()), TO(bb.GetRight()), TO(bb.GetBottom())))(fp.GetBoundingBox(False))
    x, y = TO(fp.GetPosition().x), TO(fp.GetPosition().y)
    return b[0] - x, b[1] - y, b[2] - x, b[3] - y


def in_field(b) -> bool:
    x0, y0, x1, y1 = SOCKET_FIELD
    return b[2] > x0 and b[0] < x1 and b[3] > y0 and b[1] < y1


def place_one(fp, at, front, back, offs, reserve: float = 0.0) -> tuple[float, float, float] | None:
    """Nearest free spot to `at`. With reserve > 0 (mm2), the spot also needs
    a free square of that area centred on the part, for its satellites."""
    through = is_through(fp)
    half = (reserve ** 0.5) / 2
    best = None
    for rot in (0.0, 90.0):
        fp.SetOrientationDegrees(rot)
        rb = rel_box(fp, pcbnew.F_Cu)
        for dx, dy in offs:
            x, y = float(at[0] + dx), float(at[1] + dy)
            if best and np.hypot(dx, dy) >= best[3]:
                break
            b = (x + rb[0] - GAP, y + rb[1] - GAP, x + rb[2] + GAP, y + rb[3] + GAP)
            if half and not front.free(min(b[0], x - half), min(b[1], y - half),
                                       max(b[2], x + half), max(b[3], y + half)):
                continue
            if fp.GetReference().startswith("TP") and in_field(b):
                continue
            if front.free(*b) and (not through or back.free(*b)):
                best = (x, y, rot, float(np.hypot(dx, dy)), b)
                break
    if not best:
        return None
    x, y, rot, _, b = best
    fp.SetOrientationDegrees(rot)
    fp.SetPosition(pcbnew.VECTOR2I(MM(x), MM(y)))
    front.mark(*b)
    if through:
        back.mark(*b)
    return x, y, rot


def satellites(fp, nets, parked: set[str]) -> set[str]:
    """Parked parts sharing a local net with fp (GND is never local)."""
    return {r for p in fp.Pads() for r, _ in nets.get(p.GetNetname(), ())
            if r in parked and r != fp.GetReference()}


def area(fp) -> float:
    r = rel_box(fp, pcbnew.F_Cu)
    return (r[2] - r[0]) * (r[3] - r[1])


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--dry-run", action="store_true")
    args = ap.parse_args()
    board = pcbnew.LoadBoard(str(nl.BOARD))
    parked = {f.GetReference() for f in board.GetFootprints() if TO(f.GetPosition().y) > PARKED_Y}
    parked |= set(REPLACE)
    front, back = build(board, parked)
    nets = local_nets(board)
    offs = offsets()
    placed = {f.GetReference() for f in board.GetFootprints()} - parked
    for ref, x, y in TARGETS:
        fp = board.FindFootprintByReference(ref)
        got = place_one(fp, (x, y), front, back, offs)
        if got is None:
            sys.exit(f"{ref}: no legal spot near its target ({x}, {y})")
        placed.add(ref)
        print(f"target {ref}: ({x}, {y}) -> ({got[0]:.2f}, {got[1]:.2f}) rot {got[2]:g}")
    parked -= {r for r, _, _ in TARGETS}
    todo = sorted((board.FindFootprintByReference(r) for r in parked), key=area, reverse=True)
    failed, dist, passes, last = [], [], 0, False
    while todo:
        passes += 1
        waiting = []
        for fp in todo:
            at = anchor(fp, nets, placed) or (sheet_anchor(fp, board, placed) if last else None)
            if at is None:
                waiting.append(fp)
                continue
            reserve = 0.0
            if fp.GetReference().startswith("U"):
                sats = satellites(fp, nets, set(r.GetReference() for r in todo))
                reserve = RESERVE * sum(area(board.FindFootprintByReference(r)) for r in sats)
            got = place_one(fp, at, front, back, offs, reserve)
            if got is None and reserve:
                got = place_one(fp, at, front, back, offs)   # reserve is a preference
            if got is None:
                failed.append(fp.GetReference())
                continue
            placed.add(fp.GetReference())
            dist.append(float(np.hypot(got[0] - at[0], got[1] - at[1])))
        if len(waiting) == len(todo):
            if last:
                failed += [f"{f.GetReference()} (no anchor)" for f in waiting]
                break
            last = True   # no local anchor left: fall back to the sheet
        todo = waiting
    print(f"passes {passes}")
    print(f"placed {len(dist)} of {len(parked)}; distance from anchor median "
          f"{st.median(dist):.1f} mm, max {max(dist):.1f} mm" if dist else "placed none")
    if failed:
        print("not placed:", " ".join(failed))
    if args.dry_run or failed:
        if failed:
            print("board not written: every part must place")
        return 1 if failed else 0
    if not pcbnew.ZONE_FILLER(board).Fill(board.Zones()):
        sys.exit("zone fill failed")
    pro = nl.KICAD / f"{nl.PROJECT}.kicad_pro"
    keep = pro.read_bytes()
    pcbnew.SaveBoard(str(nl.BOARD), board)
    pro.write_bytes(keep)
    print(f"wrote {nl.BOARD}")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
