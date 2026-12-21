#!/usr/bin/python3
"""TASK-005 step 4: place the supply parts in the power strip (x 97-112).

stretch_board.py opened the strip; this moves into it, or next to their IC,
the parts that were parked far from what they serve (first-pass placement,
2026-12-18), which is why their nets never routed:

- U51's own parts: the mode resistors (MSEL1/2, VSEL, ADRSEL) and the VDD5
  capacitor on B.Cu under U51's control pins; the BOOT and BP1V5/DRTN
  capacitors on B.Cu between U51 and L11 (they were 25-36 mm away);
- U58 (the VPP_DDR4 switch, at x 162) and C385 beside J18's VPP pins (its
  left end); R274 out of the VPP pour's way;
- U53 (VTT_DDR3) and its REFIN divider, pull-ups and VTT capacitors beside
  J19's left-end VTT pins (U53 was 15 mm below the sockets, R281 54 mm off);
- U52 (VTT_DDR4) and its parts on B.Cu under J18, between its two VTT pins
  (x 183.65, mid-socket; U52 was 65 mm west, 33-37 mm below). Micro Architect, 2026-12-21:
  "accept a via in the socket pad" - two vias in J18.77, and an F.Cu link
  under the socket body to J18.221 (LINKS).

Copper on a moved part's pads is deleted (route_bus.trim_stubs cleans up);
route_local.py re-routes the signals, dimm_rails.py draws the pours (VPP,
VTT_DDR3, SW, the +2V5_AUX feed) and vias.

Run with KiCad's python: /usr/bin/python3 place_strip.py [--write]
Without --write the result goes to route-out/strip.kicad_pcb.
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

import pcbnew

import apply_planes as ap
import route_bus as rb

HERE = Path(__file__).resolve().parent
OUT = HERE / "route-out" / "strip.kicad_pcb"

# ref: (x, y, degrees, side)
PLACE = {
    # U51 (pins: MSEL1/ADRSEL/VSEL/MSEL2/VDD5 top row x 87.85-89.85, y 84.1;
    # BP1V5/DRTN/BOOT bottom row x 89.35-90.85, y 88.9)
    "R270": (87.7, 83.4, 0.0, "B"),     # MSEL1 - BP1V5
    "R268": (89.9, 83.4, 0.0, "B"),     # VSEL - BP1V5
    "R273": (87.7, 82.2, 0.0, "B"),     # ADRSEL - GND
    "R269": (89.9, 82.2, 0.0, "B"),     # VSEL - GND
    "R272": (87.7, 81.0, 0.0, "B"),     # MSEL2 - GND
    "C348": (89.9, 81.0, 0.0, "B"),     # VDD5
    "C349": (89.0, 90.6, 0.0, "B"),     # BP1V5 - DRTN
    "C347": (91.6, 90.6, 0.0, "B"),     # BOOT - SW
    # VPP_DDR4
    "U58": (103.0, 90.2, 0.0, "F"),     # input pin over the +2V5_AUX In4 feed (it ends at y 88)
    "C385": (107.2, 89.75, 0.0, "F"),
    "R274": (99.0, 85.3, 90.0, "F"),
    # VTT_DDR3 (rot 180: VTT, VLDOIN, REFIN face east, towards J19)
    "U53": (104.5, 96.0, 180.0, "F"),
    "C371": (108.0, 95.4, 90.0, "F"),
    "C372": (109.6, 95.4, 90.0, "F"),
    "C373": (111.2, 95.4, 90.0, "F"),
    "R281": (108.2, 97.5, 0.0, "F"),    # VDD_DDR3 - REFIN
    "R282": (110.8, 97.5, 0.0, "F"),    # REFIN - GND
    "C366": (110.8, 98.7, 0.0, "F"),    # REFIN
    "R283": (101.2, 95.4, 0.0, "F"),    # PG pull-up
    "R299": (101.2, 96.8, 0.0, "F"),    # EN pull-up
    # VTT_DDR4, B.Cu under J18 (rot 270: pins 1-5 REFIN, VLDOIN, VO, PGND, VOSNS
    # along the top row y 86.4, x 181.2-183.2; 6-10 REFOUT, EN, GND, PGOOD, VIN at y 89.2).
    # The footprint's four thermal vias clear CK_N's In2 escape (x + y = 271.7) by 0.25 mm
    # at this spot; at x 182.9 two of them landed on it. They are inside J18's courtyard
    # (DRC pth_inside_courtyard x4, accepted: J18 is SMD, its own VDD vias are there too).
    "U52": (182.2, 87.8, 270.0, "B"),
    "C363": (181.85, 84.0, 90.0, "B"),  # VTT pads at y 84.48, in the VTT_DDR4 B.Cu pour
    "C364": (182.9, 84.0, 90.0, "B"),
    "C365": (184.4, 84.0, 90.0, "B"),
    "R278": (179.4, 83.5, 0.0, "B"),    # VDD_DDR4 - REFIN (REFIN pads all at x 179.88)
    "R279": (179.4, 84.6, 180.0, "B"),  # REFIN - GND
    "C358": (179.4, 85.7, 180.0, "B"),  # REFIN
    "C359": (183.2, 90.8, 270.0, "B"),  # REFOUT (VREF_DDR4) at y 90.32
    "R280": (181.7, 90.8, 90.0, "B"),   # PGOOD pull-up (PGOOD at y 90.32, +3V3 at 91.28)
    "C360": (180.6, 90.8, 270.0, "B"),  # VIN (+3V3 at y 90.32)
}
# the TPS51200's VTTGND pin sits between its two VTT pins, inside the VTT pour:
# a stub to the exposed pad (pin 11)
GND_STUBS = [("U53", "4"), ("U52", "4"), ("U52", "8")]
# fixed copper for U52 (net, layer, points or a via, width): J18.77/221 and U52's
# local joins and escape vias; route_local.py routes REFOUT, EN and VIN on from them. U52's VLDOIN via is a
# rail net's: dimm_rails.py (FIXED) puts it in, since it re-makes all VDD_DDR4 copper
LINKS = [
    ("VTT_DDR4", "via", [(183.65, 85.05)], 0.0),           # in J18.77 (y 84.8-86.6)
    ("VTT_DDR4", "via", [(183.65, 85.6)], 0.0),
    ("VTT_DDR4", "F.Cu", [(183.65, 85.6), (183.65, 90.3)], 0.3),   # J18.77 - J18.221
    ("/Supply/DIMM VTT VREF/REFIN_DDR4", "B.Cu",
     [(179.88, 83.5), (179.88, 85.7), (181.2, 85.7), (181.2, 86.4)], 0.15),
    ("VREF_DDR4", "B.Cu", [(183.2, 89.2), (183.2, 90.32)], 0.15),
    # escape vias (route_local.py cannot drop a via inside VDD_DDR4's B.Cu/In8 outline):
    # clear of every inner-layer track, the J18 pads and the F.Cu link
    ("VREF_DDR4", "via", [(183.0, 90.32)], 0.0),
    ("VREF_DDR4", "B.Cu", [(183.2, 90.32), (183.0, 90.32)], 0.15),
    ("VTT_DDR4_EN", "B.Cu", [(182.7, 89.2), (182.7, 89.7), (182.5, 89.9), (182.5, 90.65)], 0.1),
    ("VTT_DDR4_EN", "via", [(182.5, 90.65)], 0.0),
    ("VTT_DDR4_PG", "B.Cu", [(181.7, 89.2), (181.7, 90.32)], 0.15),
    ("+3V3", "B.Cu", [(181.2, 89.2), (181.2, 91.28), (181.7, 91.28)], 0.15),
    ("+3V3", "B.Cu", [(181.2, 90.32), (180.6, 90.32)], 0.15),
]


def v(x: float, y: float) -> pcbnew.VECTOR2I:
    return pcbnew.VECTOR2I(pcbnew.FromMM(x), pcbnew.FromMM(y))


def strip_pad_copper(b, f) -> set[str]:
    nets = set()
    for pad in f.Pads():
        for t in list(b.GetTracks()):
            if t.GetNetname() != pad.GetNetname() or not pad.GetNetname():
                continue
            hit = pad.HitTest(t.GetPosition()) if t.Type() == pcbnew.PCB_VIA_T else \
                (pad.HitTest(t.GetStart()) or pad.HitTest(t.GetEnd()))
            if hit:
                b.Delete(t)
                nets.add(pad.GetNetname())
    return nets


def place(b, log: list[str]) -> set[str]:
    nets: set[str] = set()
    for ref, (x, y, deg, side) in PLACE.items():
        f = b.FindFootprintByReference(ref)
        old = f.GetPosition()
        if abs(rb.mm(old.x) - x) < 0.01 and abs(rb.mm(old.y) - y) < 0.01 and \
                (side == "B") == f.IsFlipped() and abs(f.GetOrientationDegrees() - deg) % 360 < 0.01:
            continue                  # placed by an earlier run: keep the copper routed to it
        nets |= strip_pad_copper(b, f)
        if (side == "B") != f.IsFlipped():
            f.Flip(f.GetPosition(), pcbnew.FLIP_DIRECTION_LEFT_RIGHT)
        f.SetPosition(v(x, y))
        f.SetOrientationDegrees(deg)
        log.append(f"{ref}: ({rb.mm(old.x):.1f}, {rb.mm(old.y):.1f}) -> ({x}, {y}) {side}.Cu")
    return nets


CONFLICT = {"shorting_items", "clearance", "hole_clearance", "hole_to_hole", "tracks_crossing"}


def clear_conflicts(b, log: list[str], fixed: set[str]) -> set[str]:
    """Other nets' tracks and vias that KiCad's DRC finds against a placed part's pads
    are deleted, for re-routing round the part."""
    tmp = OUT.with_name("strip_check.kicad_pcb")
    rb.save(b, tmp)
    ap.with_rules(tmp)
    rep = ap.drc(tmp)
    placed = {p.m_Uuid.AsString() for ref in PLACE for p in b.FindFootprintByReference(ref).Pads()}
    placed |= fixed
    bad: set[str] = set()
    for v in rep.get("violations", []):
        if v["type"] not in CONFLICT:
            continue
        ids = [i.get("uuid", "") for i in v["items"]]
        if any(i in placed for i in ids):
            bad |= {i for i in ids if i not in placed}
    nets: set[str] = set()
    for t in list(b.GetTracks()):
        if t.m_Uuid.AsString() in bad:
            nets.add(t.GetNetname())
            b.Delete(t)
    log.append(f"other nets' copper against the placed parts deleted on: {', '.join(sorted(nets)) or '-'}")
    return nets


def gnd_stubs(b, log: list[str]) -> None:
    for ref, num in GND_STUBS:
        f = b.FindFootprintByReference(ref)
        pin = next(p for p in f.Pads() if p.GetNumber() == num)
        if any(t.Type() != pcbnew.PCB_VIA_T and t.GetNetCode() == pin.GetNetCode()
               and pin.HitTest(t.GetStart()) for t in b.GetTracks()):
            continue                  # an earlier run's stub
        ep = min((p for p in f.Pads() if p.GetNumber() == "11"),
                 key=lambda p: (p.GetPosition() - pin.GetPosition()).EuclideanNorm())
        P, E = pin.GetPosition(), ep.GetPosition()
        t = pcbnew.PCB_TRACK(b)
        t.SetStart(P)                 # straight in, along the pin's own axis
        t.SetEnd(pcbnew.VECTOR2I(E.x, P.y) if abs(E.x - P.x) > abs(E.y - P.y)
                 else pcbnew.VECTOR2I(P.x, E.y))
        t.SetWidth(pcbnew.FromMM(0.2))
        t.SetLayer(pcbnew.B_Cu if f.IsFlipped() else pcbnew.F_Cu)
        t.SetNet(pin.GetNet())
        b.Add(t)
        log.append(f"{ref}.{num}: GND stub to the exposed pad")


def links(b, log: list[str]) -> set[str]:
    """LINKS, each unless an earlier run put it there (same net, same spot). Returns the
    ids of all LINKS copper on the board, for clear_conflicts."""
    ids: set[str] = set()
    n = 0
    for net, kind, pts, w in LINKS:
        code = b.GetNetcodeFromNetname(net)
        if kind == "via":
            q = v(*pts[0])
            if any(t.Type() == pcbnew.PCB_VIA_T and t.GetNetCode() == code and
                   t.GetPosition() == q for t in b.GetTracks()):
                ids |= {t.m_Uuid.AsString() for t in b.GetTracks() if t.Type() == pcbnew.PCB_VIA_T
                        and t.GetNetCode() == code and t.GetPosition() == q}
                continue
            t = pcbnew.PCB_VIA(b)
            t.SetPosition(q)
            t.SetWidth(pcbnew.FromMM(rb.VIA_D))
            t.SetDrill(pcbnew.FromMM(rb.VIA_DRILL))
            t.SetViaType(pcbnew.VIATYPE_THROUGH)
            t.SetLayerPair(pcbnew.F_Cu, pcbnew.B_Cu)
            t.SetNet(b.FindNet(net))
            b.Add(t)
            n += 1
            ids.add(t.m_Uuid.AsString())
            continue
        layer = b.GetLayerID(kind)
        for a, c in zip(pts, pts[1:]):
            A, C = v(*a), v(*c)
            old = [t for t in b.GetTracks() if t.Type() != pcbnew.PCB_VIA_T and
                   t.GetNetCode() == code and t.GetLayer() == layer and
                   {(t.GetStart().x, t.GetStart().y), (t.GetEnd().x, t.GetEnd().y)} ==
                   {(A.x, A.y), (C.x, C.y)}]
            if old:
                ids |= {t.m_Uuid.AsString() for t in old}
                continue
            t = pcbnew.PCB_TRACK(b)
            t.SetStart(A)
            t.SetEnd(C)
            t.SetWidth(pcbnew.FromMM(w))
            t.SetLayer(layer)
            t.SetNet(b.FindNet(net))
            b.Add(t)
            n += 1
            ids.add(t.m_Uuid.AsString())
    log.append(f"U52 links: {n} tracks and vias added")
    return ids


U52_BOX = (178.3, 82.9, 185.1, 92.5)   # the group under J18


def dead_copper(b, nets: set[str], fixed: set[str], log: list[str]) -> None:
    """Copper of a moved part's net that reaches no pad (an old route between vias, which
    trim_stubs leaves: its ends are on vias), and vias of those nets in U52_BOX that no
    track of the net ends on (an old route's via under a new track's body)."""
    b.BuildConnectivity()
    conn = b.GetConnectivity()
    x0, y0, x1, y1 = U52_BOX
    ends: dict[int, set] = {}
    for t in b.GetTracks():
        if t.Type() != pcbnew.PCB_VIA_T:
            ends.setdefault(t.GetNetCode(), set()).update(
                {(t.GetStart().x, t.GetStart().y), (t.GetEnd().x, t.GetEnd().y)})
    padded: dict[str, bool] = {}      # item id -> its connected group holds a pad
    dead = []
    for t in b.GetTracks():
        if t.GetNetname() not in nets or t.m_Uuid.AsString() in fixed:
            continue
        q = t.GetPosition()
        if t.Type() == pcbnew.PCB_VIA_T and x0 < rb.mm(q.x) < x1 and y0 < rb.mm(q.y) < y1 and \
                (q.x, q.y) not in ends.get(t.GetNetCode(), set()):
            dead.append(t)            # no track of its net ends on it: not a route's via
            continue
        tid = t.m_Uuid.AsString()
        if tid not in padded:
            group = conn.GetConnectedItems(t)
            has = any(i.Type() == pcbnew.PCB_PAD_T for i in group)
            for i in group:
                padded[i.m_Uuid.AsString()] = has
            padded[tid] = has
        if not padded[tid]:
            dead.append(t)
    gone = len(dead)
    for t in dead:
        b.Delete(t)
    log.append(f"dead copper on the moved parts' nets: {gone} tracks and vias deleted")


def main() -> int:
    a = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    a.add_argument("--write", action="store_true", help="write the repo board")
    args = a.parse_args()
    b = pcbnew.LoadBoard(str(rb.BOARD))
    before = rb.unconnected(b)
    log: list[str] = []
    nets = place(b, log)
    fixed = links(b, log)
    nets |= clear_conflicts(b, log, fixed)
    gnd_stubs(b, log)
    nd, ns = rb.trim_stubs(b, sorted(nets), log)
    log.append(f"stubs on the moved parts' nets: {nd} deleted, {ns} shortened")
    dead_copper(b, {p.GetNetname() for r in PLACE for p in b.FindFootprintByReference(r).Pads()}
                - {"", "GND", "+3V3", "VDD_DIMM", "VDD_DDR2", "VDD_DDR3", "VDD_DDR4"}, fixed, log)
    log.append(f"unconnected (KiCad ratsnest): {before} -> {rb.unconnected(b)}")
    for line in log:
        print("  " + line)
    out = rb.BOARD if args.write else OUT
    rb.save(b, out)
    ap.with_rules(out)
    return 0


if __name__ == "__main__":
    sys.exit(main())
