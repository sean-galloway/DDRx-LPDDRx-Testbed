#!/usr/bin/python3
"""TASK-005 step 4: draft the local signal nets of the added parts.

After the bus and the plane vias, the open connections left on the board are
the signals of the parts TASK-004 added (DIMM interlock, VDD stage straps, VTT
references, I2C, LEDs) and a few of Antmicro's nets the sync cut. This script
joins each such net's islands nearest first with route_bus.py's grid A*
(0.05 mm, 45-degree moves, through vias), over the whole board, on the six
signal layers, at the netclass width (0.1 mm). Existing copper is not moved.

Beyond route_bus.py's obstacles (other-net pads, tracks, vias, copper
graphics), other nets' zone outlines on a routed layer are obstacles (a track
through a small local pour can cut a pad off it), except the VDC plane on In9,
which route_bus.py also crosses; rule areas keep tracks and vias out as
they say.

Not routed here (power, for layout by hand; see TASK-005): plane nets, the
DIMM rails, the VDD stage's power loop (SW, BOOT, SNUB, VDD5, AVIN), the 12 V
nets, DDR5_EN_RTN (Antmicro's GND stubs short it) and "unconnected-" nets.

The routed board is checked with KiCad's DRC (the project's rules); a net
whose new copper is in a clearance, short, hole, edge or dangling error is
dropped whole and the rest rebuilt, until clean. KiCad's unconnected count
must fall.

Run with KiCad's python: /usr/bin/python3 route_local.py [--nets REGEX] [--write]
Without --write the result goes to route-out/local_applied.kicad_pcb.
"""
from __future__ import annotations

import argparse
import json
import math
import re
import sys
import time
from pathlib import Path

import numpy as np
import pcbnew

import apply_planes as ap
import route_bus as rb

HERE = Path(__file__).resolve().parent
BOARD = rb.BOARD
OUT = HERE / "route-out"

# the whole board (edges x 100-265.1, y 69.5-202.8)
REGION = (84.5, 69.0, 266.0, 203.5)
LAYERS = ("F.Cu", "In2.Cu", "In4.Cu", "In6.Cu", "In9.Cu", "B.Cu")
LAYER_COST = (2.0, 1.0, 1.0, 1.0, 3.0, 2.0)
WIDTH = 0.1                      # every netclass's track width
LIMIT = 3_000_000                # A* expansions per search (a hopeless one stops)
BAD = ap.BAD + ("items_not_allowed", "via_dangling")

SKIP = re.compile(
    r"^(GND|\+3V3|\+1V8|\+2V5_AUX|VDDQ|VDC)$"                 # plane nets
    r"|^VDD_DDR\d$|^VDD_DIMM$|^VTT_DDR\d$|^VPP_DDR4$|^VDDSPD"   # DIMM rails (dimm_rails.py)
    r"|/DIMM VDD/(SW|BOOT|SNUB|VDD5|AVIN)$"                    # VDD stage power loop
    r"|VIN_BULK$|DDR4_12V$|^DDR5_EN_RTN$|^unconnected-")
# VDD_DIMM: U51's remote sense pin, a signal track into the dimm_rails.py pour
PLANE_NETS = ("GND", "+3V3", "+1V8", "VDDQ", "VDD_DIMM")
# --planes: a decoupling capacitor needs its own short via, not a long thin track
DECOUPLING = {"C8", "C338", "C363", "C365"}
ZONE_OK = (("VDC", "In9.Cu"),)   # zones a route may cross (refilled around it)


def setup() -> None:
    """Point route_bus's grid at the whole board and the six signal layers."""
    rb.X0, rb.Y0, rb.X1, rb.Y1 = REGION
    rb.NX = int(round((rb.X1 - rb.X0) / rb.G))
    rb.NY = int(round((rb.Y1 - rb.Y0) / rb.G))
    rb.LAYERS, rb.LAYER_COST = LAYERS, LAYER_COST


def poly_mask(pts: np.ndarray):
    """Even-odd point-in-polygon over a grid (outline only; holes ignored)."""
    xs, ys = pts[:, 0], pts[:, 1]
    xe, ye = np.roll(xs, -1), np.roll(ys, -1)

    def f(X, Y):
        inside = np.zeros(X.shape, dtype=bool)
        for x1, y1, x2, y2 in zip(xs, ys, xe, ye):
            if y1 == y2:
                continue
            c = ((y1 > Y) != (y2 > Y)) & (X < (x2 - x1) * (Y - y1) / (y2 - y1) + x1)
            inside ^= c
        return inside
    return f


def _rim(r: rb.Raster, l: int, pts: np.ndarray, infl: float) -> None:
    """A rule area's outline, inflated: an item there would overlap the area."""
    for (ax, ay), (bx, by) in zip(pts, np.roll(pts, -1, axis=0)):
        rb.paint_shape(r, l, ("seg", ax, ay, bx, by, 0.0), infl, -1)


def paint_areas(B: rb.Board) -> int:
    """Other nets' zones and rule areas on the routed layers, as obstacles."""
    n = 0
    zones = list(B.b.Zones()) + [z for f in B.b.GetFootprints() for z in f.Zones()]
    for z in zones:
        rule = z.GetIsRuleArea()
        layers = [l for l in z.GetLayerSet().CuStack() if l in B.lid]
        if not layers and not (rule and z.GetDoNotAllowVias()):
            continue     # a via keepout on any copper layer stops a through via
        if rule and not (z.GetDoNotAllowTracks() or z.GetDoNotAllowVias()):
            continue
        out = z.Outline()
        for k in range(out.OutlineCount()):
            ch = out.COutline(k)
            pts = np.array([(rb.mm(ch.CPoint(i).x), rb.mm(ch.CPoint(i).y))
                            for i in range(ch.PointCount())])
            f = poly_mask(pts)
            x0, y0 = pts.min(axis=0)
            x1, y1 = pts.max(axis=0)
            for l in layers:
                if not rule and (z.GetNetname(), B.b.GetLayerName(l)) in ZONE_OK:
                    continue
                if rule and not z.GetDoNotAllowTracks():
                    continue
                code = -1 if rule else (z.GetNetCode() or -1)
                for k, r in enumerate(B.tr):
                    r.paint(B.lid.index(l), f, x0, y0, x1, y1, code)
                    if rule:     # a track's half width may not reach in either
                        _rim(r, B.lid.index(l), pts, rb.HALF[k] + rb.MARGIN)
            if rule and z.GetDoNotAllowVias():
                B.via.paint(0, f, x0, y0, x1, y1, -1)
                _rim(B.via, 0, pts, rb.VIA_D / 2 + rb.MARGIN)
            n += 1
    return n


class _Arc:
    """An Edge.Cuts arc seen through the track-arc methods rb.arc_points reads."""

    def __init__(self, d) -> None:
        self.d = d

    def GetStart(self):
        return self.d.GetStart()

    def GetMid(self):
        return self.d.GetArcMid()

    def GetEnd(self):
        return self.d.GetEnd()


def paint_wide_clearance(B: rb.Board) -> int:
    """Items of nets whose class clearance beats route_bus's 0.1 mm (12V: 0.2 mm), again
    with their own clearance."""
    n = 0
    for f in B.b.GetFootprints():
        for pad in f.Pads():
            extra = _class_clearance(B, pad) - rb.CLR
            if extra > 0 and pad.GetNetCode():
                shape = rb.pad_shapes(pad)
                cu = set(pad.GetLayerSet().CuStack())
                for i, l in enumerate(B.lid):
                    if l in cu:
                        for k in (rb.NARROW, rb.WIDE):
                            rb.paint_shape(B.tr[k], i, shape, rb.CLR + extra + rb.HALF[k] + rb.MARGIN,
                                           pad.GetNetCode())
                rb.paint_shape(B.via, 0, shape, rb.CLR + extra + rb.VIA_D / 2 + rb.MARGIN, pad.GetNetCode())
                n += 1
    for t in B.b.GetTracks():
        extra = _class_clearance(B, t) - rb.CLR
        if extra <= 0:
            continue
        code = t.GetNetCode()
        if t.Type() == pcbnew.PCB_VIA_T:
            p = t.GetPosition()
            shape = ("seg", rb.mm(p.x), rb.mm(p.y), rb.mm(p.x), rb.mm(p.y), rb.mm(t.GetWidth(pcbnew.F_Cu)) / 2)
            ls = range(len(LAYERS))
            pts = None
        else:
            pts = rb.arc_points(t) if t.Type() == pcbnew.PCB_ARC_T else \
                [(rb.mm(q.x), rb.mm(q.y)) for q in (t.GetStart(), t.GetEnd())]
            ls = [B.lid.index(t.GetLayer())] if t.GetLayer() in B.lid else []
        shapes = [shape] if pts is None else \
            [("seg", ax, ay, bx, by, rb.mm(t.GetWidth()) / 2) for (ax, ay), (bx, by) in zip(pts, pts[1:])]
        for sh in shapes:
            for l in ls:
                for k in (rb.NARROW, rb.WIDE):
                    rb.paint_shape(B.tr[k], l, sh, rb.CLR + extra + rb.HALF[k] + rb.MARGIN, code)
            rb.paint_shape(B.via, 0, sh, rb.CLR + extra + rb.VIA_D / 2 + rb.MARGIN, code)
        n += 1
    return n


_CLR: dict[str, float] = {}


def _class_clearance(B: rb.Board, item) -> float:
    nc = item.GetNetClassName() if hasattr(item, "GetNetClassName") else "Default"
    if nc not in _CLR:
        ns = B.b.GetDesignSettings().m_NetSettings
        _CLR[nc] = rb.mm(ns.GetNetClassByName(nc).GetClearance())
    return _CLR[nc]


def paint_edges(B: rb.Board) -> int:
    """The board outline (and J10's card-edge cut) at the 0.2 mm copper-to-edge clearance."""
    shapes = [d for d in B.b.GetDrawings() if d.GetLayer() == pcbnew.Edge_Cuts]
    shapes += [d for f in B.b.GetFootprints() for d in f.GraphicalItems()
               if d.GetLayer() == pcbnew.Edge_Cuts]
    for d in shapes:
        if d.GetShape() == pcbnew.SHAPE_T_ARC:
            pts = rb.arc_points(_Arc(d))
        else:
            pts = [(rb.mm(d.GetStart().x), rb.mm(d.GetStart().y)),
                   (rb.mm(d.GetEnd().x), rb.mm(d.GetEnd().y))]
        for (ax, ay), (bx, by) in zip(pts, pts[1:]):
            shape = ("seg", ax, ay, bx, by, 0.0)
            for l in range(len(LAYERS)):
                for k in (rb.NARROW, rb.WIDE):
                    rb.paint_shape(B.tr[k], l, shape, rb.EDGE_CLR + rb.HALF[k] + rb.MARGIN, -1)
            rb.paint_shape(B.via, 0, shape, rb.EDGE_CLR + rb.VIA_D / 2 + rb.MARGIN, -1)
    return len(shapes)


def islands(B: rb.Board, net: str) -> list[tuple[list, set]]:
    """The net's pieces, each (pads, grid cells), largest first."""
    pads = [p for f in B.b.GetFootprints() for p in f.Pads() if p.GetNetname() == net]
    seen: dict[str, int] = {}
    out: list[tuple[list, set]] = []
    for p in pads:
        if p.m_Uuid.AsString() in seen:
            continue
        items = list(B.conn.GetConnectedItems(p))
        mine = list({q.m_Uuid.AsString(): q for q in
                     [p] + [i for i in items if i.Type() == pcbnew.PCB_PAD_T]}.values())
        cells: set = set()
        for q in mine:
            seen[q.m_Uuid.AsString()] = len(out)
            cells |= rb.pad_targets(B, q)
        tracks = [i for i in items if i.Type() in (pcbnew.PCB_TRACE_T, pcbnew.PCB_VIA_T,
                                                    pcbnew.PCB_ARC_T)]
        cells |= rb.items_cells(B, tracks, rb.Y0, rb.Y1)
        out.append((mine, cells))
    out = [o for o in out if o[1]]
    out.sort(key=lambda o: -len(o[0]))
    return out


def route_net(B: rb.Board, net: str, log: list[str], reaches=(8.0, 25.0, 80.0),
              k: int = rb.NARROW, width: float = WIDTH):
    code = B.b.GetNetcodeFromNetname(net)
    parts = islands(B, net)
    if len(parts) < 2:
        return None
    tree = set(parts[0][1])
    todo = parts[1:]
    if net in PLANE_NETS:
        left = [t for t in todo if {q.GetParentFootprint().GetReference() for q in t[0]} <= DECOUPLING]
        for t in left:
            log.append(f"{net}: {','.join(q.GetParentFootprint().GetReference() + '.' + q.GetNumber() for q in t[0])}"
                       " left for a via by hand (decoupling)")
        todo = [t for t in todo if t not in left]
    segs_all, vias_all = [], []
    while todo:
        def gap(t):
            ti = sum(i for _, i, _ in t[1]) / len(t[1])
            tj = sum(j for _, _, j in t[1]) / len(t[1])
            return min(abs(i - ti) + abs(j - tj) for _, i, j in tree)
        todo.sort(key=gap)
        pads, dst = todo.pop(0)
        path = None
        for reach in reaches:
            src = rb.near(tree, dst, reach)
            if not src:
                continue
            for margin in (3.0, 10.0):
                box = rb.box_around(src, dst, margin)
                path = rb.astar(B, code, k, src, dst, box, (True,) * len(LAYERS), LIMIT)
                if path:
                    break
            if path:
                break
        if not path:
            who = ",".join(f"{p.GetParentFootprint().GetReference()}.{p.GetNumber()}" for p in pads)
            log.append(f"{net}: no path to {who}")
            continue
        segs, vias = rb.path_to_copper(path)
        vias = list(dict.fromkeys(vias))
        if net in PLANE_NETS or width != WIDTH:
            ln = sum(math.hypot(bx - ax, by - ay) for _, ax, ay, bx, by in segs)
            who = ",".join(f"{p.GetParentFootprint().GetReference()}.{p.GetNumber()}" for p in pads)
            log.append(f"{net}: {who} joined, {ln:.1f} mm, {len(vias)} vias")
        B.add_new_copper(code, segs, [], width / 2)
        B.add_new_copper(code, [], vias, width / 2)
        segs_all += [(s, width) for s in segs]
        vias_all += vias
        tree |= set(path) | dst
    return (segs_all, vias_all) if segs_all or vias_all else None


def build(done: dict, keep: set[str], out: Path) -> tuple[dict[str, str], int]:
    """The repo board plus the kept nets' copper; returns (item uuid -> net, unconnected)."""
    b = pcbnew.LoadBoard(str(BOARD))
    lid = [b.GetLayerID(n) for n in LAYERS]
    before = {t.m_Uuid.AsString() for t in b.GetTracks()}
    for n in keep:
        segs, vias = done[n]
        rb.write_copper(b, n, segs, vias, lid)
    uuids = {t.m_Uuid.AsString(): t.GetNetname() for t in b.GetTracks()
             if t.m_Uuid.AsString() not in before}
    pcbnew.ZONE_FILLER(b).Fill(b.Zones())
    nu = rb.unconnected(b)
    rb.save(b, out)
    ap.with_rules(out)
    return uuids, nu


def main() -> int:
    a = argparse.ArgumentParser()
    a.add_argument("--nets", default=".*", help="regex on the net name")
    a.add_argument("--write", action="store_true", help="write the repo board")
    a.add_argument("--planes", action="store_true",
                   help=f"join the open pads of {', '.join(PLANE_NETS)} to their plane copper "
                        "within 25 mm (decoupling capacitors excepted)")
    a.add_argument("--power", action="store_true",
                   help="feed the nets given by --nets (power ones too) with --width tracks, "
                        "searching up to 160 mm")
    a.add_argument("--width", type=float, default=0.6, help="--power track width, mm")
    a.add_argument("--clearance", type=float, default=0.1,
                   help="--power net's class clearance, mm (12V: 0.2)")
    a.add_argument("--via-cost", type=float, default=None,
                   help="--power: grid steps a via costs (route_bus default 30)")
    a.add_argument("--reach", type=float, nargs="+", default=None,
                   help="search reaches, mm (default 8 25 80; 8 25 with --planes; 8 25 80 160 with --power)")
    args = a.parse_args()
    setup()
    if args.power:
        # the wide raster keeps a track of this width and clearance off everything;
        # it is painted with route_bus's 0.1 mm clearance plus HALF
        rb.HALF = (rb.HALF[0], args.width / 2 + max(0.0, args.clearance - rb.CLR))
        if args.via_cost is not None:
            rb.VIA_COST = args.via_cost
    t0 = time.time()
    B = rb.Board(BOARD)
    print(f"zones and rule areas painted: {paint_areas(B)} outlines, "
          f"edge shapes: {paint_edges(B)}, wide-clearance items: {paint_wide_clearance(B)} "
          f"({time.time() - t0:.0f} s)", flush=True)
    base = rb.unconnected(B.b)
    nets = sorted({p.GetNetname() for f in B.b.GetFootprints() for p in f.Pads()
                   if p.GetNetname() and re.search(args.nets, p.GetNetname())
                   and (args.power or ((p.GetNetname() in PLANE_NETS) if args.planes
                                       else not SKIP.search(p.GetNetname())))})
    reaches = (8.0, 25.0) if args.planes else (8.0, 25.0, 80.0, 160.0) if args.power \
        else (8.0, 25.0, 80.0)
    if args.reach:
        reaches = tuple(args.reach)
    k, width = (rb.WIDE, args.width) if args.power else (rb.NARROW, WIDTH)
    log: list[str] = []
    done = {}
    for n in nets:
        t1 = time.time()
        r = route_net(B, n, log, reaches, k, width)
        if r:
            done[n] = r
        if time.time() - t1 > 5:
            print(f"  {n}: {time.time() - t1:.0f} s", flush=True)
    print(f"nets with new copper: {len(done)} ({time.time() - t0:.0f} s)")
    for line in log:
        print("  " + line)
    OUT.mkdir(exist_ok=True)
    tmp = OUT / "local_trial.kicad_pcb"
    keep = set(done)
    for rnd in range(1, 10):
        uuids, nu = build(done, keep, tmp)
        bad: set[str] = set()
        counts: dict[str, int] = {}
        rep = ap.drc(tmp)
        (OUT / f"local_drc_{rnd}.json").write_text(json.dumps(rep))
        for v in rep["violations"]:
            mine = {uuids[i["uuid"]] for i in v["items"] if i.get("uuid") in uuids}
            if mine and v["type"] in BAD:
                bad |= mine
                counts[v["type"]] = counts.get(v["type"], 0) + 1
        if not bad:
            break
        print(f"round {rnd}: {counts} -> nets dropped: {', '.join(sorted(bad))}")
        keep -= bad
    else:
        print("no clean set after 9 rounds; board not written")
        return 1
    nseg = sum(len(done[n][0]) for n in keep)
    nvia = sum(len(done[n][1]) for n in keep)
    print(f"kept {len(keep)} nets: {nseg} segments, {nvia} vias; unconnected {base} -> {nu}")
    if nu >= base:
        print("REFUSED: unconnected did not fall; repo board not written")
        return 1
    out = BOARD if args.write else OUT / "local_applied.kicad_pcb"
    tmp.replace(out)
    ap.with_rules(out)
    print(f"wrote {out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
