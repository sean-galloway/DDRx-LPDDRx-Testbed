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
  J19's left-end VTT pins (U53 was 15 mm below the sockets, R281 54 mm off).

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
}
# the TPS51200's VTTGND pin sits between its two VTT pins, inside the VTT pour:
# a stub to the exposed pad (pin 11)
GND_STUBS = [("U53", "4")]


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


def clear_conflicts(b, log: list[str]) -> set[str]:
    """Other nets' tracks and vias that KiCad's DRC finds against a placed part's pads
    are deleted, for re-routing round the part."""
    tmp = OUT.with_name("strip_check.kicad_pcb")
    rb.save(b, tmp)
    ap.with_rules(tmp)
    rep = ap.drc(tmp)
    placed = {p.m_Uuid.AsString() for ref in PLACE for p in b.FindFootprintByReference(ref).Pads()}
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
        t = pcbnew.PCB_TRACK(b)
        t.SetStart(pin.GetPosition())
        t.SetEnd(pcbnew.VECTOR2I(ep.GetPosition().x, pin.GetPosition().y))
        t.SetWidth(pcbnew.FromMM(0.2))
        t.SetLayer(pcbnew.F_Cu)
        t.SetNet(pin.GetNet())
        b.Add(t)
        log.append(f"{ref}.{num}: GND stub to the exposed pad")


def main() -> int:
    a = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    a.add_argument("--write", action="store_true", help="write the repo board")
    args = a.parse_args()
    b = pcbnew.LoadBoard(str(rb.BOARD))
    before = rb.unconnected(b)
    log: list[str] = []
    nets = place(b, log)
    nets |= clear_conflicts(b, log)
    gnd_stubs(b, log)
    nd, ns = rb.trim_stubs(b, sorted(nets), log)
    log.append(f"stubs on the moved parts' nets: {nd} deleted, {ns} shortened")
    log.append(f"unconnected (KiCad ratsnest): {before} -> {rb.unconnected(b)}")
    for line in log:
        print("  " + line)
    out = rb.BOARD if args.write else OUT
    rb.save(b, out)
    ap.with_rules(out)
    return 0


if __name__ == "__main__":
    sys.exit(main())
