#!/usr/bin/python3
"""TASK-005 step 4: pours for the DIMM VDD rails and VDD_DIMM.

Micro Architect, 2026-12-20: "follow all recommendations" - the DIMM rails
on two or more layers in parallel, the load switches left where they are.

One module draws up to 8.0 A on VDD (TASK-004). The load switches U62 (DDR2),
U59 (DDR3), U55 (DDR4) sit in the left column at y ~108, side by side; the
sockets' VDD pins are at x 165-199. Copper on hand:

- left column (x 100.6-113.6): In2, In4, In6, In8, In9 clear (place_parked
  chose it so); B.Cu pours are kept out there (Antmicro's rule area,
  x 100-113.6, y 100-113.2);
- socket band (x 113.6-200): In8 (the +3V3 plane; nothing else on it) and
  B.Cu (a few short tracks). In2/In4/In6/In9 carry the bus.

The rails cross in the left column (DDR4's socket is the top one, its switch
the rightmost), so each rail takes its own layers there:

| rail | column | band |
|---|---|---|
| VDD_DDR4 | In2 + In4 (x 100.6-115.2) and In6 (x 110.6-115.2), y 88.6-107 | In8 + B.Cu, y 83.3-94.35 (J18 is SMD: solid beneath) |
| VDD_DDR3 | In6 + In8 up x 108.85-112, In8 east y 101.6-104.45 | In8 + B.Cu, y 94.6-104.45 (J19's pin field) |
| VDD_DDR2 | In2, In4, In6, In8, In9 east y 109.7-113 | In8 + B.Cu, y 104.75-116.5 (J20's pin field, and a solid strip below it) |
| VDD_DIMM | F.Cu x 85.6-113.5, y 98-127 (L11 moved 15 mm west by stretch_board.py), and In9 below DDR2's strip, stitched | - |

In8 and B.Cu are stitched along each band (a via every ~2.5 mm where there is
room): without it B.Cu met In8 only at the socket pins and carried almost
nothing (rail_drop.py: DDR2 167 mV at 8 A before, 55 mV after).

Each switch output gets a small F.Cu pour and six or nine through vias to its
inner pours; DDR4 changes layers through fourteen vias at y 89-94. The rail
pours have priority 40, over VDDQ's In8 pour (21; nothing of VDDQ is in the
overlap) and the +3V3 plane (0).

After a first fill, rail pads on F.Cu that the pours do not reach (J18's VDD
pins - J18 is SMD - and the rail capacitors in the socket gaps) each get a via
within 2.5 mm, on a short 0.15 mm F.Cu track, where route_bus.py's obstacle
raster (route_local.py's whole-board set-up) has room and the via lands in
the rail's fill. The DDR2 strip on In6 gets stitching vias the same way.

Made room for: U59's +3V3 via at (105.4, 109.95) cut DDR2's In8 neck
(U59.4 is to re-join by hand: route_local.py --planes found no path). C369, C370 (DDR3 decoupling) and
R281 (VDD_DDR3 to REFIN_DDR3) sat below J20, under the DDR2 pour; moved to
the J19/J20 gap, in DDR3's pour.

Power strip (stretch_board.py, place_strip.py; 2026-12-20): pours for U51's
switch node, VPP_DDR4 (U58 to J18's left-end pins), VTT_DDR3 (U53 to J19's
left-end pins), the +2V5_AUX feed up the strip on In4, and VDD_DDR3 on In8 to
U53's VLDOIN; then a GND via beside each GND pad the pours cut off. U52
(VTT_DDR4) on B.Cu under J18 (2026-12-21): a VTT_DDR4 B.Cu pour over its
output pins, capacitors and the vias in J18.77, and FIXED (its VLDOIN via).

VDC feed (Micro Architect, 2026-12-20: "do the recommended" - a track feed):
U51's input (C339-C345, R267, U51.21-25, top left) is cut off from the VDC
plane (In9, x >= 145, below the sockets) by the socket band: rail pours on
In8/B.Cu, the bus on In2/In4/In6/In9, pin fields on F.Cu. route_local.py
--power found no 0.6 mm path in 23 min (only R322). So the feed is a 4.5 mm
strip on In9 instead, round the band: up the right edge (x 258.6-264.6) from
the VDC plane, along the top edge (y 70-74.4, under the DDR5 socket, which is
SMD) and down the left column to U51 (~1.3 A at 12 V; not yet checked with
rail_drop.py). 12V class clearance 0.2 mm; the pads get vias as the rails'
do, kept 0.2 mm off other nets. +2V5_AUX: route_local.py --power at 0.25 mm
found no path in 25 min; J18.284 is fed by feed_2v5.py, the U50 group is
left for hand routing (TASK-005).

Run with KiCad's python: /usr/bin/python3 dimm_rails.py [--write]
Without --write the result goes to route-out/rails.kicad_pcb. Re-running
replaces the zones and all copper on the four rail nets, U51's sense track
too: run route_local.py --planes after it.
"""
from __future__ import annotations

import argparse
import math
import sys
from pathlib import Path

import pcbnew
from matplotlib.path import Path as MPath

import apply_planes as ap
import route_bus as rb
import route_local as rl

HERE = Path(__file__).resolve().parent
BOARD = rb.BOARD
OUT = HERE / "route-out" / "rails.kicad_pcb"
TAG = "TASK005_RAIL"
PRIO = 40
VIA_D, VIA_DRILL = rb.VIA_D, rb.VIA_DRILL


def rect(x0: float, y0: float, x1: float, y1: float) -> list[tuple[float, float]]:
    return [(x0, y0), (x1, y0), (x1, y1), (x0, y1)]


# (net, layers, outline in mm, priority)
VDC_STRIP = [(258.6, 101.0), (264.6, 101.0), (264.6, 70.0), (85.6, 70.0), (85.6, 84.3),
             (97.6, 84.3), (97.6, 74.4), (258.6, 74.4)]
DDR2_STRIP = [(104.6, 107.25), (106.2, 107.25), (106.2, 109.7), (113.5, 109.7), (113.5, 113.0),
              (104.6, 113.0)]
ZONES = [
    # VDD_DIMM: L11, C350, C356/C357, C351-C355, C380/C392 and the switches' inputs (8 mm
    # of F.Cu from L11; In9 went to DDR2)
    ("VDD_DIMM", ("F.Cu",), rect(85.6, 98.0, 113.5, 127.0), PRIO - 1),
    # (stretch_board.py moved L11 15 mm left of the switches: the strip below DDR2's)
    ("VDD_DIMM", ("In9.Cu",), rect(85.6, 113.4, 113.5, 127.0), PRIO - 1),
    # switch outputs to their vias, on F.Cu
    ("VDD_DDR2", ("F.Cu",), rect(103.98, 107.3, 106.05, 109.1), PRIO + 1),
    ("VDD_DDR3", ("F.Cu",), rect(108.18, 107.3, 110.25, 109.1), PRIO + 1),
    ("VDD_DDR4", ("F.Cu",), rect(112.38, 107.3, 115.0, 109.1), PRIO + 1),
    # DDR4: up the column on In2/In4/In6, the band on In8/B.Cu
    ("VDD_DDR4", ("In2.Cu", "In4.Cu"), [(100.6, 90.0), (110.5, 90.0), (110.5, 88.6), (115.2, 88.6),
                                        (115.2, 109.3), (112.4, 109.3), (112.4, 106.8),
                                        (100.6, 106.8)], PRIO),
    ("VDD_DDR4", ("In6.Cu",), [(110.6, 88.6), (115.2, 88.6), (115.2, 109.3), (112.4, 109.3),
                               (112.4, 101.2), (110.6, 101.2)], PRIO),
    ("VDD_DDR4", ("In8.Cu",), rect(110.5, 83.3, 200.0, 94.35), PRIO),
    ("VDD_DDR4", ("B.Cu",), rect(113.7, 83.3, 200.0, 94.35), PRIO),
    # DDR3: up and east on In6/In8 (x to 112 above U55's VDD_DIMM vias), band on In8/B.Cu
    ("VDD_DDR3", ("In6.Cu",), [(108.85, 109.3), (110.35, 109.3), (110.35, 107.1), (112.0, 107.1),
                               (112.0, 101.6), (108.85, 101.6)], PRIO),
    ("VDD_DDR3", ("In8.Cu",), [(108.85, 109.3), (110.35, 109.3), (110.35, 107.1), (112.0, 107.1),
                               (112.0, 104.45), (200.0, 104.45), (200.0, 94.6), (113.6, 94.6),
                               (113.6, 101.6), (108.85, 101.6)], PRIO),
    ("VDD_DDR3", ("B.Cu",), rect(113.7, 94.6, 200.0, 104.45), PRIO),
    # DDR2: down and east on five inner layers, the band on In8/B.Cu
    ("VDD_DDR2", ("In2.Cu", "In4.Cu", "In6.Cu", "In9.Cu"), DDR2_STRIP, PRIO),
    # (below J20 to y 116.5: a strip beside the pin field, not through it)
    ("VDD_DDR2", ("In8.Cu",), [(104.6, 107.25), (106.2, 107.25), (106.2, 109.7),
                               (113.6, 109.7), (113.6, 104.75), (200.0, 104.75),
                               (200.0, 116.5), (113.6, 116.5), (113.6, 113.0), (104.6, 113.0)], PRIO),
    ("VDD_DDR2", ("B.Cu",), rect(113.7, 104.75, 200.0, 116.5), PRIO),
    # VDC to U51 round the socket band, on In9 (over Antmicro's VDC pour, 27)
    ("VDC", ("In9.Cu",), VDC_STRIP, 28),
    # power strip (stretch_board.py, place_strip.py), 2026-12-20:
    # U51's switch node to L11 and the snubber
    ("/Supply/DIMM VDD/SW", ("F.Cu",), [(91.1, 88.55), (94.3, 88.55), (94.3, 92.2), (97.6, 92.2),
                                        (97.6, 94.0), (91.1, 94.0)], PRIO + 2),
    # U58's output to J18's VPP pins (its left end) and C385
    ("VPP_DDR4", ("F.Cu",), [(104.0, 88.5), (121.1, 88.5), (121.1, 83.9), (123.75, 83.9),
                             (123.75, 91.0), (104.0, 91.0)], PRIO + 2),
    # +2V5_AUX up the strip on In4, from Antmicro's In4 area to U58's input
    ("+2V5_AUX", ("In4.Cu",), [(97.6, 83.6), (100.3, 83.6), (100.3, 136.4), (114.5, 136.4),
                               (114.5, 139.3), (97.6, 139.3)], PRIO),
    # U53's VTT output to J19's left-end VTT pins (120, 240)
    ("VTT_DDR3", ("F.Cu",), [(105.6, 94.6), (123.6, 94.6), (123.6, 99.7), (120.5, 99.7),
                             (120.5, 96.25), (105.6, 96.25)], PRIO + 2),
    # VDD_DDR3 on In8 west to U53's VLDOIN and R281
    ("VDD_DDR3", ("In8.Cu",), rect(103.0, 96.9, 109.5, 102.2), PRIO - 2),
    # U52 (B.Cu under J18, place_strip.py): its VO and VOSNS pins, the three VTT
    # capacitors and the two vias in J18.77, cut out of VDD_DDR4's B.Cu pour
    ("VTT_DDR4", ("B.Cu",), [(181.5, 84.1), (185.0, 84.1), (185.0, 85.2), (183.9, 85.2),
                             (183.9, 86.7), (182.0, 86.7), (182.0, 85.2), (181.5, 85.2)],
     PRIO + 2),
]
ZONE_CLR = {"VDC": 0.2}          # mm: the 12V class (default 0.15)


# (net, region x0, y0, x1, y1, vias, min pitch mm): picked from route_bus.py's
# obstacle raster (fixed points landed on route_local.py's column signals)
# (net, region x0, y0, x1, y1, vias, pitch mm, mode): picked from route_bus.py's
# obstacle raster (fixed points landed on route_local.py's column signals).
# "pack": the first free spots, scanning from the region's left; "spread": one
# near each point of a pitch grid over the region (stitching along a band).
VIAS = [
    ("VDD_DDR2", (104.85, 107.45, 105.95, 108.95), 6, 0.6, "pack"),    # U62 output
    ("VDD_DDR3", (109.0, 107.45, 110.05, 108.95), 6, 0.6, "pack"),     # U59 output
    ("VDD_DDR4", (113.15, 107.45, 114.8, 108.95), 9, 0.6, "pack"),     # U55 output
    ("VDD_DDR4", (110.7, 88.9, 114.95, 94.1), 14, 0.6, "pack"),        # column to band
    ("VDD_DDR3", (110.45, 101.8, 111.9, 104.3), 4, 0.6, "pack"),       # In6 back to In8
    ("VDD_DDR2", (110.5, 109.8, 113.4, 112.9), 8, 0.6, "pack"),        # strip to In8
    ("VDD_DDR2", (106.3, 109.95, 110.4, 112.9), 4, 1.5, "pack"),       # strip layers
    # In8 to B.Cu along each band
    ("VDD_DDR4", (113.9, 83.6, 199.5, 94.1), 200, 2.5, "spread"),
    ("VDD_DDR3", (113.9, 94.75, 199.5, 104.3), 200, 2.5, "spread"),
    ("VDD_DDR2", (113.9, 104.9, 199.5, 116.35), 200, 2.5, "spread"),
    ("VDD_DIMM", (86.0, 113.7, 100.5, 126.7), 40, 2.5, "spread"),    # F.Cu to In9 (strip)
]


RAILS = ("VDD_DIMM", "VDD_DDR2", "VDD_DDR3", "VDD_DDR4")
JOIN_REACH = 2.5                 # mm, pad to its via
JOIN_W = 0.15                    # mm, within route_bus's WIDE raster (half 0.074 + margin)
# (net, x, y): a via to take away, with the track that only fed it
REMOVE = [("+3V3", 105.4, 109.95)]
# rail copper this script keeps putting back after clear_old: U52's VLDOIN (U52.2, B.Cu
# under J18), boxed in by its REFIN track and the VTT_DDR4 pour, to In8 by a via
# (net, via x, y, track end x, y, width)
FIXED = [("VDD_DDR4", 181.7, 85.65, 181.7, 86.4, 0.2)]
# ref: (x, y, degrees), from below J20 (DDR2's pour) to the J19/J20 gap (DDR3's)
MOVES = {"C370": (174.5, 103.3, 0.0), "C369": (177.0, 103.3, 0.0)}   # R281: place_strip.py


def clear_old(b) -> tuple[int, int]:
    """This script's zones, and all copper on the rail nets (none was there before it)."""
    zs = [z for z in b.Zones() if z.GetZoneName().startswith(TAG)]
    for z in zs:
        b.Delete(z)
    ts = [t for t in b.GetTracks() if t.GetNetname() in RAILS]
    # VDC copper this script put in its strip (no VDC there before it, above y 99.5)
    strip = MPath(VDC_STRIP)
    for t in b.GetTracks():
        if t.GetNetname() != "VDC":
            continue
        ends = [t.GetPosition()] if t.Type() == pcbnew.PCB_VIA_T else [t.GetStart(), t.GetEnd()]
        if all(rb.mm(q.y) < 99.5 and strip.contains_point((rb.mm(q.x), rb.mm(q.y))) for q in ends):
            ts.append(t)
    for t in ts:
        b.Delete(t)
    return len(zs), len(ts)


def _at(p, x: float, y: float, tol: float = 0.01) -> bool:
    return abs(rb.mm(p.x) - x) < tol and abs(rb.mm(p.y) - y) < tol


def make_room(b) -> list[str]:
    log = []
    for net, x, y in REMOVE:
        for t in list(b.GetTracks()):
            if t.GetNetname() != net:
                continue
            ends = [t.GetPosition()] if t.Type() == pcbnew.PCB_VIA_T else [t.GetStart(), t.GetEnd()]
            if any(_at(q, x, y) for q in ends):
                kind = "via" if t.Type() == pcbnew.PCB_VIA_T else "track"
                b.Delete(t)
                log.append(f"removed {net} {kind} at ({x}, {y})")
    for ref, (x, y, deg) in MOVES.items():
        f = b.FindFootprintByReference(ref)
        if _at(f.GetPosition(), x, y):
            continue
        for pad in f.Pads():          # copper that joined the pads where they were
            for t in list(b.GetTracks()):
                if t.Type() != pcbnew.PCB_VIA_T and t.GetNetname() == pad.GetNetname() and \
                        (pad.HitTest(t.GetStart()) or pad.HitTest(t.GetEnd())):
                    b.Delete(t)
        old = f.GetPosition()
        f.SetPosition(pcbnew.VECTOR2I(pcbnew.FromMM(x), pcbnew.FromMM(y)))
        f.SetOrientationDegrees(deg)
        log.append(f"moved {ref} ({rb.mm(old.x):.1f}, {rb.mm(old.y):.1f}) -> ({x}, {y})")
    return log


def add_zone(b, net: str, layers, pts, prio: int, k: int) -> None:
    z = pcbnew.ZONE(b)
    ls = pcbnew.LSET()
    for name in layers:
        ls.AddLayer(b.GetLayerID(name))
    z.SetLayerSet(ls)
    z.SetNet(b.FindNet(net))
    z.SetZoneName(f"{TAG}_{net}_{k}")
    o = z.Outline()
    o.NewOutline()
    for x, y in pts:
        o.Append(pcbnew.FromMM(x), pcbnew.FromMM(y))
    z.SetAssignedPriority(prio)
    z.SetPadConnection(pcbnew.ZONE_CONNECTION_THT_THERMAL)   # SMD solid, through-hole thermal
    z.SetMinThickness(pcbnew.FromMM(0.25))
    z.SetLocalClearance(pcbnew.FromMM(ZONE_CLR.get(net, 0.15)))
    z.SetThermalReliefGap(pcbnew.FromMM(0.3))
    z.SetThermalReliefSpokeWidth(pcbnew.FromMM(0.5))
    z.SetIslandRemovalMode(pcbnew.ISLAND_REMOVAL_MODE_ALWAYS)
    b.Add(z)


def add_track(b, net: str, ax: float, ay: float, bx: float, by: float, w: float,
              layer: int = pcbnew.F_Cu) -> None:
    t = pcbnew.PCB_TRACK(b)
    t.SetStart(pcbnew.VECTOR2I(pcbnew.FromMM(ax), pcbnew.FromMM(ay)))
    t.SetEnd(pcbnew.VECTOR2I(pcbnew.FromMM(bx), pcbnew.FromMM(by)))
    t.SetWidth(pcbnew.FromMM(w))
    t.SetLayer(layer)
    t.SetNet(b.FindNet(net))
    b.Add(t)


def add_via(b, net: str, x: float, y: float) -> None:
    v = pcbnew.PCB_VIA(b)
    v.SetPosition(pcbnew.VECTOR2I(pcbnew.FromMM(x), pcbnew.FromMM(y)))
    v.SetWidth(pcbnew.FromMM(VIA_D))
    v.SetDrill(pcbnew.FromMM(VIA_DRILL))
    v.SetViaType(pcbnew.VIATYPE_THROUGH)
    v.SetLayerPair(pcbnew.F_Cu, pcbnew.B_Cu)
    v.SetNet(b.FindNet(net))
    b.Add(v)


def raster(path: Path) -> rb.Board:
    """route_bus.py's obstacle raster over the whole board, as route_local.py sets it up."""
    rl.setup()
    B = rb.Board(path)
    rl.paint_areas(B)
    rl.paint_edges(B)
    rl.paint_wide_clearance(B)
    return B


def in_fill(b, net: str, x: float, y: float) -> bool:
    """The point is in a filled rail pour of the net on an inner or bottom layer."""
    q = pcbnew.VECTOR2I(pcbnew.FromMM(x), pcbnew.FromMM(y))
    for z in b.Zones():
        if z.GetNetname() != net or not z.GetZoneName().startswith(TAG):
            continue
        for l in z.GetLayerSet().CuStack():
            if l != pcbnew.F_Cu and z.HitTestFilledArea(l, q):
                return True
    return False


def via_free(B: rb.Board, code: int, x: float, y: float, extra: float = 0.0) -> bool:
    """A via fits at (x, y); extra mm of clearance past route_bus's (the 12V class's 0.2)."""
    pts = [(x, y)]
    if extra > 0:
        pts += [(x + r * math.cos(a), y + r * math.sin(a))
                for r in (extra / 2, extra + rb.MARGIN)
                for a in (k * math.pi / 8 for k in range(16))]
    for px, py in pts:
        i, j = rb.cell(px, py)
        v = B.via.o[0, j, i]
        if v not in (0, code):
            return False
    return True


def path_free(B: rb.Board, code: int, ax: float, ay: float, bx: float, by: float,
              layer: str = "F.Cu") -> bool:
    l = rl.LAYERS.index(layer)
    for i, j in rb.cells_of_seg(ax, ay, bx, by):
        v = B.tr[rb.WIDE].o[l, j, i]
        if v not in (0, code):
            return False
    return True


def spots(cx: float, cy: float, reach: float):
    """Grid points round (cx, cy), nearest first."""
    n = int(reach / rb.G)
    pts = [(cx + i * rb.G, cy + j * rb.G) for i in range(-n, n + 1) for j in range(-n, n + 1)
           if 0 < i * i + j * j <= n * n]
    pts.sort(key=lambda p: (p[0] - cx) ** 2 + (p[1] - cy) ** 2)
    return pts


def snap(v: float) -> float:
    return round(v / rb.G) * rb.G


def place_vias(b, B: rb.Board, log: list[str]) -> None:
    for net, (x0, y0, x1, y1), n, pitch, mode in VIAS:
        code = b.GetNetcodeFromNetname(net)
        got: list[tuple[float, float]] = []
        if mode == "spread":
            gx = x0
            while gx <= x1 and len(got) < n:
                gy = y0
                while gy <= y1 and len(got) < n:
                    for px, py in [(snap(gx), snap(gy))] + spots(snap(gx), snap(gy), pitch / 3):
                        if x0 <= px <= x1 and y0 <= py <= y1 and via_free(B, code, px, py) and \
                                all(math.hypot(px - a, py - c) >= pitch / 2 for a, c in got):
                            got.append((px, py))
                            break
                    gy += pitch
                gx += pitch
            x = x1 + 1                    # skip the packing scan
        else:
            x = x0
        while x <= x1 and len(got) < n:
            y = y0
            while y <= y1 and len(got) < n:
                px, py = snap(x), snap(y)
                if via_free(B, code, px, py) and all(math.hypot(px - a, py - c) >= pitch for a, c in got):
                    got.append((px, py))
                y += rb.G * 2
            x += rb.G * 2
        for px, py in got:
            add_via(b, net, px, py)
            B.add_new_copper(code, [], [(px, py)], VIA_D / 2)
        log.append(f"{net}: {len(got)} of {n} vias in ({x0}, {y0})-({x1}, {y1})")


def join_pads(b, B: rb.Board, log: list[str]) -> None:
    """A via beside each F.Cu rail pad the pours missed, in the rail's fill."""
    b.BuildConnectivity()
    conn = b.GetConnectivity()
    for net in RAILS[1:] + ("VDC", "+2V5_AUX"):
        code = b.GetNetcodeFromNetname(net)
        pads = [p for f in b.GetFootprints() for p in f.Pads() if p.GetNetname() == net]
        groups: list[list] = []
        seen: set[str] = set()
        for p in pads:
            if p.m_Uuid.AsString() in seen:
                continue
            g = {p.m_Uuid.AsString(): p}
            g.update({i.m_Uuid.AsString(): i for i in conn.GetConnectedItems(p) if i.Type() == pcbnew.PCB_PAD_T})
            seen |= set(g)
            groups.append(list(g.values()))
        groups.sort(key=len, reverse=True)
        for g in groups[1:]:
            p = g[0]
            if p.GetAttribute() != pcbnew.PAD_ATTRIB_SMD or not p.IsOnLayer(pcbnew.F_Cu):
                continue
            cx, cy = rb.mm(p.GetPosition().x), rb.mm(p.GetPosition().y)
            for x, y in spots(snap(cx), snap(cy), JOIN_REACH):
                if via_free(B, code, x, y, ZONE_CLR.get(net, rb.CLR) - rb.CLR) and path_free(B, code, cx, cy, x, y) and in_fill(b, net, x, y):
                    add_via(b, net, x, y)
                    add_track(b, net, cx, cy, x, y, JOIN_W)
                    B.add_new_copper(code, [], [(x, y)], VIA_D / 2)
                    B.add_new_copper(code, [(rl.LAYERS.index("F.Cu"), cx, cy, x, y)], [], JOIN_W / 2)
                    break
            else:
                ref = p.GetParentFootprint().GetReference()
                log.append(f"{net}: no via spot within {JOIN_REACH} mm of {ref}.{p.GetNumber()}")


GND_REACH = 1.5                  # mm, a GND pad to its via


def gnd_vias(b, log: list[str]) -> None:
    """A via beside each GND pad the pours cut off (the VTT and VPP capacitors, parts
    beside the switches). A GND via may sit in another net's pour (the fill clears
    round it), so the raster here has copper and edges only, no zone outlines."""
    tmp = OUT.with_name("rails_stage2.kicad_pcb")
    rb.save(b, tmp)
    rl.setup()
    B = rb.Board(tmp)
    rl.paint_edges(B)
    rl.paint_wide_clearance(B)
    code = b.GetNetcodeFromNetname("GND")
    b.BuildConnectivity()
    conn = b.GetConnectivity()
    pads = [p for f in b.GetFootprints() for p in f.Pads()
            if p.GetNetCode() == code and p.GetAttribute() == pcbnew.PAD_ATTRIB_SMD]
    seen: set[str] = set()
    n = 0
    for p in pads:
        if p.m_Uuid.AsString() in seen:
            continue
        items = conn.GetConnectedItems(p)
        seen |= {i.m_Uuid.AsString() for i in items}
        if any(i.Type() in (pcbnew.PCB_VIA_T, pcbnew.PCB_ZONE_T) or
               (i.Type() == pcbnew.PCB_PAD_T and i.GetAttribute() == pcbnew.PAD_ATTRIB_PTH)
               for i in items):
            continue                  # reaches a plane already
        layer = pcbnew.B_Cu if p.IsOnLayer(pcbnew.B_Cu) else pcbnew.F_Cu
        lname = "B.Cu" if layer == pcbnew.B_Cu else "F.Cu"
        cx, cy = rb.mm(p.GetPosition().x), rb.mm(p.GetPosition().y)
        ref = p.GetParentFootprint().GetReference()
        for x, y in spots(snap(cx), snap(cy), GND_REACH):
            if via_free(B, code, x, y) and path_free(B, code, cx, cy, x, y, lname):
                add_via(b, "GND", x, y)
                add_track(b, "GND", cx, cy, x, y, JOIN_W, layer)
                B.add_new_copper(code, [], [(x, y)], VIA_D / 2)
                B.add_new_copper(code, [(rl.LAYERS.index(lname), cx, cy, x, y)], [], JOIN_W / 2)
                n += 1
                break
        else:
            log.append(f"GND: no via spot within {GND_REACH} mm of {ref}.{p.GetNumber()}")
    log.append(f"GND vias beside cut-off pads: {n}")
    pcbnew.ZONE_FILLER(b).Fill(b.Zones())


def rail_report(b) -> dict[str, int]:
    """Pads of each rail not joined to the rest of the rail (pad islands - 1, summed)."""
    b.BuildConnectivity()
    conn = b.GetConnectivity()
    out = {}
    for net in ("VDD_DIMM", "VDD_DDR2", "VDD_DDR3", "VDD_DDR4"):
        pads = [p for f in b.GetFootprints() for p in f.Pads() if p.GetNetname() == net]
        seen: set[str] = set()
        groups = 0
        for p in pads:
            u = p.m_Uuid.AsString()
            if u in seen:
                continue
            groups += 1
            seen.add(u)
            for i in conn.GetConnectedItems(p):
                if i.Type() == pcbnew.PCB_PAD_T:
                    seen.add(i.m_Uuid.AsString())
        out[net] = groups - 1
    return out


def build(out: Path) -> dict[str, int]:
    b = pcbnew.LoadBoard(str(BOARD))
    nz, nv = clear_old(b)
    if nz or nv:
        print(f"replaced {nz} zones and {nv} rail tracks and vias of an earlier run")
    log = make_room(b)
    for net, vx, vy, tx, ty, w in FIXED:
        add_via(b, net, vx, vy)
        add_track(b, net, vx, vy, tx, ty, w, pcbnew.B_Cu)
    for k, (net, layers, pts, prio) in enumerate(ZONES):
        add_zone(b, net, layers, pts, prio, k)
    nets = sorted({p.GetNetname() for r in MOVES for p in b.FindFootprintByReference(r).Pads()})
    nd, ns = rb.trim_stubs(b, nets)
    log.append(f"stubs on the moved parts' nets: {nd} deleted, {ns} shortened")
    pcbnew.ZONE_FILLER(b).Fill(b.Zones())
    tmp = OUT.with_name("rails_stage1.kicad_pcb")   # route-out, also with --write
    rb.save(b, tmp)
    B = raster(tmp)
    place_vias(b, B, log)
    join_pads(b, B, log)
    pcbnew.ZONE_FILLER(b).Fill(b.Zones())
    gnd_vias(b, log)
    for line in log:
        print("  " + line)
    rep = rail_report(b)
    nu = rb.unconnected(b)
    rb.save(b, out)
    ap.with_rules(out)
    rep["unconnected"] = nu
    return rep


def main() -> int:
    a = argparse.ArgumentParser()
    a.add_argument("--write", action="store_true", help="write the repo board")
    args = a.parse_args()
    out = BOARD if args.write else OUT
    print(build(out))
    return 0


if __name__ == "__main__":
    sys.exit(main())
