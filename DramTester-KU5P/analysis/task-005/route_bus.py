#!/usr/bin/python3
"""TASK-005 step 4: draft the shared memory bus through the four DIMM sockets.

The socket move (place_sockets.py) left every bus net in pieces: Antmicro's
FPGA routing stops at y ~112 (the cut) and its DDR5 escape stops at y ~81.
The DDR2 (J20), DDR3 (J19) and DDR4 (J18) pins have no copper. This script
grows each net as a chain, FPGA copper -> J20 -> J19 -> J18 -> DDR5 copper,
with a grid A* router (0.05 mm, 45-degree moves, through vias between
layers), leaving all existing copper untouched.

Obstacles are all copper of other nets (pads, tracks, vias, F.Cu graphics),
inflated by the 0.1 mm clearance and the track's half width; zones are not
obstacles (they are refilled). Widths follow route.json's impedance table.

pcb-router was tried first (2026-12-18): its bus stage re-routes the whole
net, ripping Antmicro's length-matched FPGA-to-DDR5 copper, at ~35 min per
net. Differential pairs are routed here as two nets: a draft for hand
finishing, as is length matching (step 5).

Run with KiCad's python: /usr/bin/python3 route_bus.py [--out FILE] [--nets REGEX]
The repo board is written only with --write.
"""
from __future__ import annotations

import argparse
import heapq
import math
import re
import sys
import time
from pathlib import Path

import numpy as np
import pcbnew

HERE = Path(__file__).resolve().parent
BOARD = HERE.parent.parent / "kicad" / "data-center-rdimm-ddr5-tester.kicad_pcb"
PROJECT = BOARD.with_suffix(".kicad_pro")

G = 0.05                       # grid, mm
X0, Y0, X1, Y1 = 108.0, 70.0, 266.0, 150.0
NX, NY = int(round((X1 - X0) / G)), int(round((Y1 - Y0) / G))
CLR = 0.1                      # netclass clearance on every bus class
EDGE_CLR = 0.2                 # min_copper_edge_clearance (NPTH holes count as edge)
MARGIN = 0.005                 # slack added to every clearance (tracks run on cell centres)
VIA_D, VIA_DRILL = 0.45, 0.2   # ISSUE-003: 0.2 mm drill until the vendor answers
VIA_COST = 30                  # grid steps (1.5 mm)
SOCKETS = ("J20", "J19", "J18")  # chain order from the FPGA side
PREFIX = "/DDR5 RDIMM/"

LAYERS = ("In2.Cu", "In4.Cu", "In6.Cu", "In9.Cu", "F.Cu")
LAYER_COST = (1.0, 1.0, 1.0, 4.0, 3.0)

# (net regex, inner width, outer width): route.json "impedance"
WIDTHS = (
    (r"[AB]\.DQS\d+_[PN]$", 0.13, 0.26),
    (r"[AB]\.(DQ|CB)\d+$", 0.148, 0.38),
    (r"CTRL\.CK_[PN]$", 0.10, 0.16),
    (r".*", 0.10, 0.256),
)
NARROW, WIDE = 0, 1            # obstacle rasters: half width 0.065 or 0.074
HALF = (0.065, 0.074)


def mm(v: int) -> float:
    return pcbnew.ToMM(v)


def width_for(net: str) -> tuple[float, float]:
    short = net[len(PREFIX):]
    for rx, inner, outer in WIDTHS:
        if re.match(rx, short):
            return inner, outer
    raise AssertionError(net)


class Raster:
    """owner[l, y, x]: 0 free, k net code, -1 several nets."""

    def __init__(self, nl: int):
        self.o = np.zeros((nl, NY, NX), dtype=np.int32)

    def paint(self, l: int, mask_fn, x0: float, y0: float, x1: float, y1: float, code: int):
        i0, i1 = max(0, int((x0 - X0) / G) - 1), min(NX, int((x1 - X0) / G) + 2)
        j0, j1 = max(0, int((y0 - Y0) / G) - 1), min(NY, int((y1 - Y0) / G) + 2)
        if i0 >= i1 or j0 >= j1:
            return
        xs = X0 + np.arange(i0, i1) * G
        ys = Y0 + np.arange(j0, j1) * G
        X, Y = np.meshgrid(xs, ys)
        m = mask_fn(X, Y)
        sub = self.o[l, j0:j1, i0:i1]
        cur = sub[m]
        sub[m] = np.where((cur == 0) | (cur == code), code, -1)


def seg_mask(ax, ay, bx, by, r):
    dx, dy = bx - ax, by - ay
    L2 = dx * dx + dy * dy

    def f(X, Y):
        if L2 == 0:
            return (X - ax) ** 2 + (Y - ay) ** 2 <= r * r
        t = np.clip(((X - ax) * dx + (Y - ay) * dy) / L2, 0, 1)
        return (X - ax - t * dx) ** 2 + (Y - ay - t * dy) ** 2 <= r * r
    return f


def rect_mask(cx, cy, hw, hh, ang, r):
    c, s = math.cos(ang), math.sin(ang)

    def f(X, Y):
        u = (X - cx) * c + (Y - cy) * s
        v = -(X - cx) * s + (Y - cy) * c
        du = np.maximum(np.abs(u) - hw, 0)
        dv = np.maximum(np.abs(v) - hh, 0)
        return du * du + dv * dv <= r * r
    return f


def pad_shapes(pad):
    """(kind, params) in mm: ('rect', cx, cy, hw, hh, ang) or ('seg', ax, ay, bx, by, rad)."""
    p = pad.GetPosition()
    cx, cy = mm(p.x), mm(p.y)
    sx, sy = mm(pad.GetSize().x) / 2, mm(pad.GetSize().y) / 2
    ang = math.radians(-pad.GetOrientationDegrees())
    shp = pad.GetShape()
    if shp == pcbnew.PAD_SHAPE_CUSTOM:     # its outline box: size is only the anchor
        bb = pad.GetBoundingBox()
        x0, y0, x1, y1 = mm(bb.GetLeft()), mm(bb.GetTop()), mm(bb.GetRight()), mm(bb.GetBottom())
        return ("rect", (x0 + x1) / 2, (y0 + y1) / 2, (x1 - x0) / 2, (y1 - y0) / 2, 0.0)
    if shp == pcbnew.PAD_SHAPE_CIRCLE:
        return ("seg", cx, cy, cx, cy, sx)
    if shp == pcbnew.PAD_SHAPE_OVAL:
        if sx >= sy:
            d = sx - sy
            return ("seg", cx - d * math.cos(ang), cy - d * math.sin(ang),
                    cx + d * math.cos(ang), cy + d * math.sin(ang), sy)
        d = sy - sx
        return ("seg", cx + d * math.sin(ang), cy - d * math.cos(ang),
                cx - d * math.sin(ang), cy + d * math.cos(ang), sx)
    return ("rect", cx, cy, sx, sy, ang)


def paint_shape(r: Raster, l: int, shape, infl: float, code: int):
    if shape[0] == "seg":
        _, ax, ay, bx, by, rad = shape
        R = rad + infl
        r.paint(l, seg_mask(ax, ay, bx, by, R), min(ax, bx) - R, min(ay, by) - R,
                max(ax, bx) + R, max(ay, by) + R, code)
    else:
        _, cx, cy, hw, hh, ang = shape
        R = math.hypot(hw, hh) + infl
        r.paint(l, rect_mask(cx, cy, hw, hh, ang, infl), cx - R, cy - R, cx + R, cy + R, code)


def arc_points(t, n: int = 16) -> list[tuple[float, float]]:
    """An arc track as n chords through the circle of its start, mid and end."""
    (x1, y1), (x2, y2), (x3, y3) = [(mm(q.x), mm(q.y)) for q in (t.GetStart(), t.GetMid(), t.GetEnd())]
    d = 2 * (x1 * (y2 - y3) + x2 * (y3 - y1) + x3 * (y1 - y2))
    if abs(d) < 1e-9:
        return [(x1, y1), (x3, y3)]
    ux = ((x1**2 + y1**2) * (y2 - y3) + (x2**2 + y2**2) * (y3 - y1) + (x3**2 + y3**2) * (y1 - y2)) / d
    uy = ((x1**2 + y1**2) * (x3 - x2) + (x2**2 + y2**2) * (x1 - x3) + (x3**2 + y3**2) * (x2 - x1)) / d
    r = math.hypot(x1 - ux, y1 - uy)
    a1, a2, a3 = (math.atan2(y - uy, x - ux) for x, y in ((x1, y1), (x2, y2), (x3, y3)))
    sweep = (a3 - a1) % (2 * math.pi)
    if (a2 - a1) % (2 * math.pi) > sweep:      # mid is on the other way round
        sweep -= 2 * math.pi
    # chords lie inside the arc by r(1-cos(sweep/2n)): pad the radius by that
    out = [(ux + r * math.cos(a1 + sweep * k / n), uy + r * math.sin(a1 + sweep * k / n)) for k in range(n + 1)]
    return out


def in_region(x0, y0, x1, y1) -> bool:
    return x1 >= X0 - 1 and x0 <= X1 + 1 and y1 >= Y0 - 1 and y0 <= Y1 + 1


class Board:
    def __init__(self, path: Path, prune: bool = False):
        self.b = pcbnew.LoadBoard(str(path))
        b = self.b
        if prune:
            print(f"dead bus copper removed: {remove_dead(b, bus_nets(b))} tracks and vias")
        self.lid = [b.GetLayerID(n) for n in LAYERS]
        b.BuildConnectivity()
        self.conn = b.GetConnectivity()
        self.all_cu = list(b.GetEnabledLayers().CuStack())
        nl = len(LAYERS)
        # trace rasters per obstacle width class, and one via raster
        self.tr = [Raster(nl), Raster(nl)]
        self.via = Raster(1)
        t0 = time.time()
        for f in b.GetFootprints():
            for pad in f.Pads():
                self._paint_pad(pad)
        for t in b.GetTracks():
            self._paint_track(t)
        for d in b.GetDrawings():
            if d.GetLayer() in self.lid and d.IsOnCopperLayer():
                bb = d.GetBoundingBox()
                x0, y0, x1, y1 = mm(bb.GetLeft()), mm(bb.GetTop()), mm(bb.GetRight()), mm(bb.GetBottom())
                if in_region(x0, y0, x1, y1):
                    l = self.lid.index(d.GetLayer())
                    shape = ("rect", (x0 + x1) / 2, (y0 + y1) / 2, (x1 - x0) / 2, (y1 - y0) / 2, 0.0)
                    for k in (NARROW, WIDE):
                        paint_shape(self.tr[k], l, shape, CLR + HALF[k] + MARGIN, -1)
                    if d.GetLayer() in self.all_cu:
                        paint_shape(self.via, 0, shape, CLR + VIA_D / 2 + MARGIN, -1)
        print(f"obstacles painted in {time.time() - t0:.0f} s")

    def _paint_pad(self, pad):
        p = pad.GetPosition()
        if not in_region(mm(p.x) - 3, mm(p.y) - 3, mm(p.x) + 3, mm(p.y) + 3):
            return
        code = pad.GetNetCode() or -1
        shape = pad_shapes(pad)
        cu = set(pad.GetLayerSet().CuStack())
        if pad.GetAttribute() == pcbnew.PAD_ATTRIB_NPTH:   # a hole is board edge: 0.2 mm
            hole = shape                                   # the key slot is an oval pad
            for i in range(len(LAYERS)):
                for k in (NARROW, WIDE):
                    paint_shape(self.tr[k], i, hole, EDGE_CLR + HALF[k] + MARGIN, -1)
            paint_shape(self.via, 0, hole, EDGE_CLR + VIA_D / 2 + MARGIN, -1)
            cu = set()
        for i, l in enumerate(self.lid):
            if l in cu:
                for k in (NARROW, WIDE):
                    paint_shape(self.tr[k], i, shape, CLR + HALF[k] + MARGIN, code)
        if cu:
            paint_shape(self.via, 0, shape, CLR + VIA_D / 2 + MARGIN, code)
        if pad.GetDrillSize().x > 0:   # hole: via drill to hole 0.25 mm
            rr = mm(pad.GetDrillSize().x) / 2
            paint_shape(self.via, 0, ("seg", mm(p.x), mm(p.y), mm(p.x), mm(p.y), rr),
                        0.25 + VIA_DRILL / 2 + MARGIN, -1)   # hole to hole holds for any net

    def _paint_track(self, t):
        code = t.GetNetCode() or -1
        if t.Type() == pcbnew.PCB_VIA_T:
            p = t.GetPosition()
            x, y = mm(p.x), mm(p.y)
            if not in_region(x, y, x, y):
                return
            rad = mm(t.GetWidth(pcbnew.F_Cu)) / 2
            shape = ("seg", x, y, x, y, rad)
            for i in range(len(LAYERS)):
                for k in (NARROW, WIDE):
                    paint_shape(self.tr[k], i, shape, CLR + HALF[k] + MARGIN, code)
            paint_shape(self.via, 0, shape, CLR + VIA_D / 2 + MARGIN, code)
            drill = ("seg", x, y, x, y, mm(t.GetDrillValue()) / 2)
            paint_shape(self.via, 0, drill, 0.25 + VIA_DRILL / 2 + MARGIN, -1)   # hole to hole
            return
        pts = [(mm(q.x), mm(q.y)) for q in (t.GetStart(), t.GetEnd())]
        if t.Type() == pcbnew.PCB_ARC_T:
            pts = arc_points(t)
        for (ax, ay), (bx, by) in zip(pts, pts[1:]):
            if not in_region(min(ax, bx), min(ay, by), max(ax, bx), max(ay, by)):
                continue
            shape = ("seg", ax, ay, bx, by, mm(t.GetWidth()) / 2)
            if t.GetLayer() in self.lid:
                i = self.lid.index(t.GetLayer())
                for k in (NARROW, WIDE):
                    paint_shape(self.tr[k], i, shape, CLR + HALF[k] + MARGIN, code)
            paint_shape(self.via, 0, shape, CLR + VIA_D / 2 + MARGIN, code)

    def add_new_copper(self, code, segs, vias, half):
        for (l, ax, ay, bx, by) in segs:
            shape = ("seg", ax, ay, bx, by, half)
            for k in (NARROW, WIDE):
                paint_shape(self.tr[k], l, shape, CLR + HALF[k] + MARGIN, code)
            paint_shape(self.via, 0, shape, CLR + VIA_D / 2 + MARGIN, code)
        for (x, y) in vias:
            shape = ("seg", x, y, x, y, VIA_D / 2)
            for i in range(len(LAYERS)):
                for k in (NARROW, WIDE):
                    paint_shape(self.tr[k], i, shape, CLR + HALF[k] + MARGIN, code)
            paint_shape(self.via, 0, shape, CLR + VIA_D / 2 + MARGIN, code)
            paint_shape(self.via, 0, ("seg", x, y, x, y, VIA_DRILL / 2), 0.25 + VIA_DRILL / 2 + MARGIN, -1)


def cell(x: float, y: float) -> tuple[int, int]:
    return int(round((x - X0) / G)), int(round((y - Y0) / G))


def cells_of_seg(ax, ay, bx, by):
    n = max(1, int(math.hypot(bx - ax, by - ay) / (G / 2)))
    out = set()
    for k in range(n + 1):
        t = k / n
        i, j = cell(ax + t * (bx - ax), ay + t * (by - ay))
        if 0 <= i < NX and 0 <= j < NY:
            out.add((i, j))
    return out


def pad_cells(pad, shrink: float = 0.05):
    """Cells inside the pad (shrunk), where a track end joins it."""
    shape = pad_shapes(pad)
    out = set()
    if shape[0] == "seg":
        _, ax, ay, bx, by, rad = shape
        f = seg_mask(ax, ay, bx, by, max(rad - shrink, 0.02))
        R = rad
        bx0, by0, bx1, by1 = min(ax, bx) - R, min(ay, by) - R, max(ax, bx) + R, max(ay, by) + R
    else:
        _, cx, cy, hw, hh, ang = shape
        f = rect_mask(cx, cy, max(hw - shrink, 0.02), max(hh - shrink, 0.02), ang, 0.0)
        R = math.hypot(hw, hh)
        bx0, by0, bx1, by1 = cx - R, cy - R, cx + R, cy + R
    i0, j0 = cell(bx0, by0)
    i1, j1 = cell(bx1, by1)
    for j in range(max(j0, 0), min(j1 + 1, NY)):
        for i in range(max(i0, 0), min(i1 + 1, NX)):
            x, y = X0 + i * G, Y0 + j * G
            if f(np.array(x), np.array(y)):
                out.add((i, j))
    return out


MOVES = [(1, 0, 1.0), (-1, 0, 1.0), (0, 1, 1.0), (0, -1, 1.0),
         (1, 1, math.sqrt(2)), (1, -1, math.sqrt(2)), (-1, 1, math.sqrt(2)), (-1, -1, math.sqrt(2))]


def astar(B: Board, code: int, k: int, src: dict, dst: dict, box, layers_ok, limit: int | None = None):
    """src/dst: {(l, i, j)}. Returns list of (l, i, j) or None (also after `limit` expansions)."""
    i0, j0, i1, j1 = box
    tro = B.tr[k].o
    vio = B.via.o[0]
    nl = len(LAYERS)
    di0, dj0 = min(i for _, i, _ in dst), min(j for _, _, j in dst)
    di1, dj1 = max(i for _, i, _ in dst), max(j for _, _, j in dst)

    def h(i, j):
        dx = max(di0 - i, 0, i - di1)
        dy = max(dj0 - j, 0, j - dj1)
        return max(dx, dy) + (math.sqrt(2) - 1) * min(dx, dy)

    def free(l, i, j):
        v = tro[l, j, i]
        return v == 0 or v == code

    def via_ok(i, j):
        v = vio[j, i]
        return v == 0 or v == code

    g = {}
    prev = {}
    heap = []
    for s in src:
        l, i, j = s
        if i0 <= i <= i1 and j0 <= j <= j1 and layers_ok[l] and free(l, i, j):
            g[s] = 0.0
            heapq.heappush(heap, (h(i, j), 0.0, s))
    seen = set()
    while heap:
        f, gc, s = heapq.heappop(heap)
        if s in seen:
            continue
        seen.add(s)
        if limit is not None and len(seen) > limit:
            return None
        if s in dst:
            path = [s]
            while path[-1] in prev:
                path.append(prev[path[-1]])
            return path[::-1]
        l, i, j = s
        lc = LAYER_COST[l]
        for di, dj, c in MOVES:
            ni, nj = i + di, j + dj
            if not (i0 <= ni <= i1 and j0 <= nj <= j1):
                continue
            if not free(l, ni, nj):
                continue
            t = (l, ni, nj)
            ng = gc + c * lc
            if ng < g.get(t, 1e18):
                g[t] = ng
                prev[t] = s
                heapq.heappush(heap, (ng + h(ni, nj), ng, t))
        if via_ok(i, j):
            for nl_ in range(nl):
                if nl_ == l or not layers_ok[nl_] or not free(nl_, i, j):
                    continue
                t = (nl_, i, j)
                ng = gc + VIA_COST
                if ng < g.get(t, 1e18):
                    g[t] = ng
                    prev[t] = s
                    heapq.heappush(heap, (ng + h(i, j), ng, t))
    return None


def path_to_copper(path):
    """Grid path -> (segments [(l, ax, ay, bx, by)], vias [(x, y)])."""
    segs, vias = [], []
    xy = lambda i, j: (X0 + i * G, Y0 + j * G)
    start = path[0]
    prev = path[0]
    d = None
    for s in path[1:]:
        if s[0] != prev[0]:
            if start[1:] != prev[1:]:
                segs.append((prev[0], *xy(*start[1:]), *xy(*prev[1:])))
            vias.append(xy(*s[1:]))
            start, prev, d = s, s, None
            continue
        nd = (s[1] - prev[1], s[2] - prev[2])
        if d is not None and nd != d:
            segs.append((prev[0], *xy(*start[1:]), *xy(*prev[1:])))
            start = prev
        d = nd
        prev = s
    if start[1:] != prev[1:]:
        segs.append((prev[0], *xy(*start[1:]), *xy(*prev[1:])))
    return segs, vias


def connected(B: Board, net: str, ref: str):
    """Tracks and vias KiCad's connectivity joins to the net's pad on ref."""
    pads = [p for p in B.b.FindFootprintByReference(ref).Pads() if p.GetNetname() == net]
    if not pads:
        return [], []
    items = list(B.conn.GetConnectedItems(pads[0]))
    return [i for i in items if i.Type() in (pcbnew.PCB_TRACE_T, pcbnew.PCB_VIA_T, pcbnew.PCB_ARC_T)], pads


def items_cells(B: Board, tracks, ymin, ymax):
    out = set()
    for t in tracks:
        if t.Type() == pcbnew.PCB_VIA_T:
            p = t.GetPosition()
            x, y = mm(p.x), mm(p.y)
            if ymin <= y <= ymax and X0 <= x <= X1:
                i, j = cell(x, y)
                for l in range(len(LAYERS)):
                    out.add((l, i, j))
            continue
        if t.GetLayer() not in B.lid:
            continue
        a, e = t.GetStart(), t.GetEnd()
        ax, ay, bx, by = mm(a.x), mm(a.y), mm(e.x), mm(e.y)
        if max(ay, by) < ymin or min(ay, by) > ymax:
            continue
        l = B.lid.index(t.GetLayer())
        for (i, j) in cells_of_seg(ax, ay, bx, by):
            if ymin <= Y0 + j * G <= ymax:
                out.add((l, i, j))
    return out


def pad_targets(B: Board, pad):
    cu = set(pad.GetLayerSet().CuStack())
    cs = pad_cells(pad)
    return {(l, i, j) for l, lid in enumerate(B.lid) if lid in cu for (i, j) in cs}


def box_around(cells_a, cells_b, margin_mm: float):
    m = int(margin_mm / G)
    xs = [i for _, i, _ in cells_a] + [i for _, i, _ in cells_b]
    ys = [j for _, _, j in cells_a] + [j for _, _, j in cells_b]
    return (max(min(xs) - m, 0), max(min(ys) - m, 0), min(max(xs) + m, NX - 1), min(max(ys) + m, NY - 1))


def near(cells, target, reach_mm: float):
    ti = sum(i for _, i, _ in target) / len(target)
    tj = sum(j for _, _, j in target) / len(target)
    r = reach_mm / G
    return {c for c in cells if abs(c[1] - ti) <= r and abs(c[2] - tj) <= r}


def route_net(B: Board, net: str, log):
    code = B.b.GetNetcodeFromNetname(net)
    inner_w, outer_w = width_for(net)
    k = WIDE if inner_w > 0.135 else NARROW
    ftracks, _ = connected(B, net, "U34")
    fpga = items_cells(B, ftracks, Y0, Y1)            # copper joined to the FPGA ball
    jtracks, j2pads = connected(B, net, "J2")
    j2side = items_cells(B, jtracks, Y0, Y1)          # copper joined to the DDR5 pin
    for p in j2pads:
        j2side |= pad_targets(B, p)
    tree = set(fpga)
    todo = []
    for ref in SOCKETS:
        f = B.b.FindFootprintByReference(ref)
        pads = [p for p in f.Pads() if p.GetNetname() == net]
        if pads:
            todo.append((ref, pad_targets(B, pads[0])))
    if j2side:                                   # the legacy-only nets have no DDR5 pin
        todo.append(("J2", j2side))
    all_segs, all_vias = [], []
    while todo:
        # the next terminal is the one nearest the tree (a chain, mostly J20 -> J2)
        def gap(t):
            ti = sum(i for _, i, _ in t[1]) / len(t[1])
            tj = sum(j for _, _, j in t[1]) / len(t[1])
            return min(abs(i - ti) + abs(j - tj) for _, i, j in tree)
        todo.sort(key=gap)
        ref, dst = todo.pop(0)
        if not tree:
            log.append(f"{net}: no FPGA-side copper in the region")
            return None
        for reach in (12.0, 20.0, 35.0, 60.0):
            src = near(tree, dst, reach)
            if not src:
                continue
            for margin in (3.0, 6.0, 12.0):
                box = box_around(src, dst, margin)
                path = astar(B, code, k, src, dst, box, (True,) * len(LAYERS))
                if path:
                    break
            if path:
                break
        else:
            path = None
        if not path:
            log.append(f"{net}: no path to {ref}")
            return None
        segs, vias = path_to_copper(path)
        vias = list(dict.fromkeys(vias))          # a cell with two layer changes: one via
        half = [inner_w / 2 for s in segs]   # F.Cu pieces are short necks to the SMD pads
        for s, hw in zip(segs, half):
            B.add_new_copper(code, [s], [], hw)
        B.add_new_copper(code, [], vias, inner_w / 2)
        all_segs += [(s, hw * 2) for s, hw in zip(segs, half)]
        all_vias += vias
        tree |= set(path) | dst
    return all_segs, all_vias


def write_copper(b, net: str, segs, vias, lid):
    nc = b.FindNet(net)
    for (l, ax, ay, bx, by), w in segs:
        t = pcbnew.PCB_TRACK(b)
        t.SetStart(pcbnew.VECTOR2I(pcbnew.FromMM(float(ax)), pcbnew.FromMM(float(ay))))
        t.SetEnd(pcbnew.VECTOR2I(pcbnew.FromMM(float(bx)), pcbnew.FromMM(float(by))))
        t.SetWidth(pcbnew.FromMM(float(w)))
        t.SetLayer(lid[l])
        t.SetNet(nc)
        b.Add(t)
    for x, y in vias:
        v = pcbnew.PCB_VIA(b)
        v.SetPosition(pcbnew.VECTOR2I(pcbnew.FromMM(float(x)), pcbnew.FromMM(float(y))))
        v.SetWidth(pcbnew.FromMM(VIA_D))
        v.SetDrill(pcbnew.FromMM(VIA_DRILL))
        v.SetViaType(pcbnew.VIATYPE_THROUGH)
        v.SetLayerPair(pcbnew.F_Cu, pcbnew.B_Cu)
        v.SetNet(nc)
        b.Add(v)


def remove_dead(b, nets: list[str]) -> int:
    """Delete bus-net tracks and vias joined to no pad (pieces the socket move cut off)."""
    b.BuildConnectivity()
    conn = b.GetConnectivity()
    live = set()
    pads = {}
    for f in b.GetFootprints():
        for p in f.Pads():
            pads.setdefault(p.GetNetname(), []).append(p)
    want = set(nets)
    for n in want:
        for p in pads.get(n, []):
            for i in conn.GetConnectedItems(p):
                live.add(i.m_Uuid.AsString())
    dead = [t for t in b.GetTracks() if t.GetNetname() in want and t.m_Uuid.AsString() not in live]
    for t in dead:
        b.Delete(t)
    return len(dead)


def _contacts(t, o) -> list:
    """Points where item o (joined to track t) touches t."""
    if o.Type() == pcbnew.PCB_VIA_T:
        q = o.GetPosition()
        return [q] if t.HitTest(q, o.GetBoundingBox().GetWidth() // 2) else []
    if o.Type() == pcbnew.PCB_PAD_T:
        return [q for q in (t.GetStart(), t.GetEnd()) if o.HitTest(q)] or \
               ([o.GetPosition()] if t.HitTest(o.GetPosition(), 0) else [])
    if o.Type() in (pcbnew.PCB_TRACE_T, pcbnew.PCB_ARC_T) and o.GetLayer() == t.GetLayer():
        return [q for q in (o.GetStart(), o.GetEnd()) if t.HitTest(q, 0)] + \
               [q for q in (t.GetStart(), t.GetEnd()) if o.HitTest(q, 0)]
    return []


def trim_stubs(b, nets: list[str], log: list[str] | None = None) -> tuple[int, int]:
    """Cut every dangling bus-net track end back to the nearest junction on its body.

    "Dangling" is KiCad's own test (CONNECTIVITY_DATA.TestTrackEndpointDangling, the
    one DRC's track_dangling uses). The cut ends of Antmicro's escapes are such ends:
    where a chain joined the piece along its body, the piece is shortened to that
    junction; where only its other end is joined, the piece is deleted and the pass
    repeats on what is left. A dangling arc with a junction on its body is reported,
    not cut. Returns (tracks deleted, tracks shortened).
    """
    want = set(nets)
    deleted = shortened = 0
    reported: set[str] = set()
    tried: set[tuple] = set()
    for _ in range(100):
        b.BuildConnectivity()
        conn = b.GetConnectivity()
        dead, cut = [], []
        for t in b.GetTracks():
            if t.Type() == pcbnew.PCB_VIA_T or t.GetNetname() not in want:
                continue
            pos = pcbnew.VECTOR2I(0, 0)
            if not conn.TestTrackEndpointDangling(t, False, pos):
                continue
            S, T = t.GetStart(), t.GetEnd()
            k = 0 if (S - pos).EuclideanNorm() <= (T - pos).EuclideanNorm() else 1
            E, F = (S, T) if k == 0 else (T, S)
            ex, ey, fx, fy = mm(E.x), mm(E.y), mm(F.x), mm(F.y)
            ln = math.hypot(fx - ex, fy - ey)
            tid = t.m_Uuid.AsString()
            best = ln
            for o in conn.GetConnectedItems(t):
                if o.m_Uuid.AsString() == tid:
                    continue
                for q in _contacts(t, o):
                    d = ((mm(q.x) - ex) * (fx - ex) + (mm(q.y) - ey) * (fy - ey)) / ln if ln else 0.0
                    if d > 1e-3:              # a touch at E itself does not join it (KiCad says)
                        best = min(best, d)
            if best >= ln - 1e-4:
                dead.append(t)
            elif t.Type() == pcbnew.PCB_ARC_T:
                if log is not None and tid not in reported:
                    reported.add(tid)
                    log.append(f"{t.GetNetname()}: arc on {t.GetLayerName()} dangles at "
                               f"({ex:.3f}, {ey:.3f}) with a junction on its body; left")
            else:
                r = best / ln
                cut.append((t, k, pcbnew.VECTOR2I(pcbnew.FromMM(ex + r * (fx - ex)),
                                                  pcbnew.FromMM(ey + r * (fy - ey)))))
        if not dead and not cut:
            return deleted, shortened
        for t in dead:
            b.Delete(t)
        moved = 0
        for t, k, q in cut:
            key = (t.m_Uuid.AsString(), k, q.x, q.y)
            if key in tried:                  # KiCad still calls it dangling: leave it
                if log is not None:
                    log.append(f"{t.GetNetname()}: track on {t.GetLayerName()} still dangles "
                               f"at ({mm(q.x):.3f}, {mm(q.y):.3f}) after a cut; left")
                continue
            tried.add(key)
            (t.SetStart if k == 0 else t.SetEnd)(q)
            moved += 1
        if not dead and not moved:
            return deleted, shortened
        deleted += len(dead)
        shortened += moved
    raise RuntimeError("trim_stubs: no fixed point after 100 passes")


def bus_nets(b) -> list[str]:
    seen = {}
    for ref in ("J20", "J19", "J18", "J2", "U34"):
        for p in b.FindFootprintByReference(ref).Pads():
            n = p.GetNetname()
            if n.startswith(PREFIX):
                seen.setdefault(n, set()).add(ref)
    # every DIMM net the FPGA drives that reaches an added socket (B.DQS4 is on
    # J20 and J2 only; MEM_A17, MEM_C2, MEM_SAVE_n are on the legacy sockets only)
    return sorted(n for n, refs in seen.items() if "U34" in refs and refs & set(SOCKETS))


def save(b, out: Path) -> None:
    """Save keeping the project file (SaveBoard rewrites it, see layout-flow)."""
    pro = PROJECT.read_bytes()
    pcbnew.SaveBoard(str(out), b)
    PROJECT.write_bytes(pro)
    print(f"wrote {out}")


def unconnected(b) -> int:
    b.BuildConnectivity()
    conn = b.GetConnectivity()
    conn.RecalculateRatsnest()
    return conn.GetUnconnectedCount(True)


def trim_only(a) -> int:
    b = pcbnew.LoadBoard(str(BOARD))
    if a.all_nets:      # every net with a dangling track end, not only the bus
        b.BuildConnectivity()
        conn = b.GetConnectivity()
        nets = sorted({t.GetNetname() for t in b.GetTracks() if t.Type() != pcbnew.PCB_VIA_T
                       and conn.TestTrackEndpointDangling(t, False, None)})
    else:
        nets = [n for n in bus_nets(b) if re.search(a.nets, n[len(PREFIX):])]
    log: list[str] = []
    before = unconnected(b)
    nd, ns = trim_stubs(b, nets, log)
    after = unconnected(b)
    print(f"open track ends on {len(nets)} nets: {nd} pieces deleted, {ns} shortened")
    for line in log:
        print("  " + line)
    print(f"unconnected (KiCad ratsnest): {before} -> {after}")
    if after > before:
        print("REFUSED: the trim disconnected something; board not written")
        return 1
    out = BOARD if a.write else (Path(a.out) if a.out else None)
    if out is None:
        print("board not written (give --out FILE or --write)")
        return 0
    pcbnew.ZONE_FILLER(b).Fill(b.Zones())
    save(b, out)
    return 0


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default=None, help="write the routed board here")
    ap.add_argument("--write", action="store_true", help="write the repo board")
    ap.add_argument("--nets", default=".*", help="regex on the short net name")
    ap.add_argument("--extra-layers", default="",
                    help="comma-separated layers also allowed (cost 4), e.g. B.Cu for a ball "
                         "whose dogbone via is boxed in on the inner layers (CTRL.MEM_C2)")
    ap.add_argument("--trim", action="store_true",
                    help="only cut the open bus track ends of the routed board (no routing)")
    ap.add_argument("--all-nets", action="store_true",
                    help="with --trim: every net with a dangling track, not only the bus")
    a = ap.parse_args()
    if a.trim:
        return trim_only(a)
    global LAYERS, LAYER_COST
    extra = tuple(x for x in a.extra_layers.split(",") if x)
    LAYERS, LAYER_COST = LAYERS + extra, LAYER_COST + (4.0,) * len(extra)
    B = Board(BOARD, prune=True)
    nets = [n for n in bus_nets(B.b) if re.search(a.nets, n[len(PREFIX):])]

    def order(n):   # by x of the nearest added socket's pin, so neighbours route in sequence
        for ref in SOCKETS:
            ps = [p for p in B.b.FindFootprintByReference(ref).Pads() if p.GetNetname() == n]
            if ps:
                return mm(ps[0].GetPosition().x)
        raise AssertionError(n)
    nets.sort(key=order)
    log, done = [], {}
    t0 = time.time()
    for n in nets:
        r = route_net(B, n, log)
        if r:
            done[n] = r
    print(f"routed {len(done)} of {len(nets)} nets in {time.time() - t0:.0f} s")
    for line in log:
        print("  " + line)
    nseg = sum(len(s) for s, _ in done.values())
    nvia = sum(len(v) for _, v in done.values())
    print(f"new copper: {nseg} segments, {nvia} vias")
    out = BOARD if a.write else (Path(a.out) if a.out else None)
    if out is None:
        print("board not written (give --out FILE or --write)")
        return 0 if len(done) == len(nets) else 1
    for n, (segs, vias) in done.items():
        write_copper(B.b, n, segs, vias, B.lid)
    trimlog: list[str] = []
    nd, ns = trim_stubs(B.b, nets, trimlog)
    print(f"open bus track ends: {nd} pieces deleted, {ns} shortened")
    for line in trimlog:
        print("  " + line)
    pcbnew.ZONE_FILLER(B.b).Fill(B.b.Zones())
    save(B.b, out)
    return 0 if len(done) == len(nets) else 1


if __name__ == "__main__":
    sys.exit(main())
