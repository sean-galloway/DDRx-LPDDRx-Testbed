#!/usr/bin/python3
"""TASK-005 step 4: the +2V5_AUX feeds route_local.py --power did not find.

J18.284 (DDR4 VDDSPD, an SMD socket pin) is boxed in on F.Cu by the VPP_DDR4
pour (dimm_rails.py) and sits over VDD_DDR4 pours on B.Cu and In8, so the
router (other nets' zone outlines are its obstacles) has no via spot. The feed
here: a 0.25 mm F.Cu stub south off the pad to a via at (125.0, 91.75), clear
of the pin row; on In4 north to y 87.0 (between J18's VDD_DDR4 via rows at
y 86.1 and 88.6), west to x 119.7, north to y 84.7 (between the rows at
y 83.75 and 86.1: J18's MP3 peg, 1.8 x 3.05 mm, flashes on In4 at y 86.5-89.5
and MASTER_n runs on In4 at y 87.8), west to x 102.6, and by a via up to
F.Cu and south into U58.1 from the east (U58.1 is on the strip by its own
via). Not into the strip on In4: MASTER_n (In4, y 87.8) and VDD_DIMM_PG's vias
cut the strip's top 4.6 mm off from the rest of its fill. The load is J18's
SPD hub, milliamps.

Re-running replaces this script's own copper (matched by its end points).
The trial board is checked with KiCad's DRC: any violation on the new copper
refuses the write, as does an unconnected count that does not fall.

Run with KiCad's python: /usr/bin/python3 feed_2v5.py [--write]
Without --write the result goes to route-out/feed_2v5.kicad_pcb.
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

import pcbnew

import apply_planes as ap
import dimm_rails as dr
import route_bus as rb

HERE = Path(__file__).resolve().parent
NET = "+2V5_AUX"
W = 0.25
BAD = ap.BAD + ("items_not_allowed", "via_dangling", "track_dangling")

# (layer, polyline) and via points
TRACKS = [
    ("F.Cu", [(125.0, 90.3), (125.0, 91.75)]),
    ("In4.Cu", [(125.0, 91.75), (125.0, 87.0), (119.7, 87.0), (119.7, 84.7), (102.6, 84.7)]),
    ("F.Cu", [(102.6, 84.7), (102.6, 89.25), (101.7, 89.25)]),
]
VIAS = [(125.0, 91.75), (102.6, 84.7)]


def _pts() -> set[tuple[float, float]]:
    return {p for _, line in TRACKS for p in line} | set(VIAS)


def _on(q, pts) -> bool:
    return any(abs(rb.mm(q.x) - x) < 0.01 and abs(rb.mm(q.y) - y) < 0.01 for x, y in pts)


def clear_mine(b) -> int:
    pts = _pts()
    old = []
    for t in b.GetTracks():
        if t.GetNetname() != NET:
            continue
        ends = [t.GetPosition()] if t.Type() == pcbnew.PCB_VIA_T else [t.GetStart(), t.GetEnd()]
        if all(_on(q, pts) for q in ends):
            old.append(t)
    for t in old:
        b.Delete(t)
    return len(old)


def add_mine(b) -> None:
    for layer, line in TRACKS:
        lid = b.GetLayerID(layer)
        for (ax, ay), (bx, by) in zip(line, line[1:]):
            dr.add_track(b, NET, ax, ay, bx, by, W, lid)
    for x, y in VIAS:
        dr.add_via(b, NET, x, y)


def main() -> int:
    a = argparse.ArgumentParser()
    a.add_argument("--write", action="store_true", help="write the repo board")
    args = a.parse_args()
    b = pcbnew.LoadBoard(str(rb.BOARD))
    pcbnew.ZONE_FILLER(b).Fill(b.Zones())
    n_old = clear_mine(b)
    base = rb.unconnected(b)
    before = {t.m_Uuid.AsString() for t in b.GetTracks()}
    add_mine(b)
    new = {t.m_Uuid.AsString() for t in b.GetTracks()} - before
    pcbnew.ZONE_FILLER(b).Fill(b.Zones())
    nu = rb.unconnected(b)
    out = HERE / "route-out" / "feed_2v5.kicad_pcb"
    out.parent.mkdir(exist_ok=True)
    rb.save(b, out)
    ap.with_rules(out)
    rep = ap.drc(out)
    hits: dict[str, int] = {}
    for v in rep["violations"]:
        if v["type"] in BAD and any(i.get("uuid") in new for i in v["items"]):
            hits[v["type"]] = hits.get(v["type"], 0) + 1
            print("  ", v["type"], [i["description"] for i in v["items"]])
    print(f"replaced {n_old} items of an earlier run; unconnected {base} -> {nu}; "
          f"violations on the new copper: {hits or 'none'}")
    if hits or nu >= base:
        print("REFUSED: board not written")
        return 1
    if args.write:
        out.replace(rb.BOARD)
        ap.with_rules(rb.BOARD)
        print(f"wrote {rb.BOARD}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
