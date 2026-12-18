"""Place the four DIMM sockets (TASK-005 step 3). Run with KiCad's python.

    /usr/bin/python3 place_sockets.py [--dry-run]

Order from the FPGA outward, DDR2, DDR3, DDR4, DDR5 (spec chapter 6), at
the 10.16 mm pitch; the board's top edge already grew by three pitches
(grow_outline.py). Two moves:

1. Everything above CUT (just below Antmicro's DDR5 socket J2) moves up by
   three pitches, so J2 and the parts and copper around it keep their
   relative layout: footprints whose position is above the cut, tracks and
   vias wholly above it, zones wholly above it, and graphics that are not
   board edge. Tracks that straddle the cut are deleted (they are re-routed
   in step 4). Planes that span the cut stay.
2. DDR4 J18, DDR3 J19 and DDR2 J20 go into the vacated band at J2's
   orientation (180 deg: the pads of the shared nets then sit 6-7 mm from
   J2's on average, against 62 mm at 0 deg), each at the x that best lines
   its shared-net pads up with J2's (median), centred on J2's pad-row
   centroid minus 1, 2 and 3 pitches from the old J2 line.

3. Antmicro's vias inside the DDR2 socket J20's footprint (the escape vias
   of the old J2 position, in the strip just below the cut) are deleted.
   Zones are refilled.

The board is saved through pcbnew (the file was normalised by one plain
load-and-save first); the .kicad_pro bytes are kept.
"""
from __future__ import annotations

import argparse
import statistics as st
import sys

import pcbnew

import netlist as nl

PITCH = 10.16
SHIFT = 3 * PITCH
CUT = 111.7          # mm: below J2's pad rows (106.0-110.6), crosses 1 footprint
BUS = "/DDR5 RDIMM/"
NEW = (("J20", 0), ("J19", 1), ("J18", 2))   # DDR2, DDR3, DDR4: pitches above old J2 line
MM = pcbnew.FromMM
NUDGE = ((), 0.0)   # none: the bracket-LED resistor row is left for hand placement


def y_mm(p) -> float:
    return pcbnew.ToMM(p.y)


def bus_pads(fp) -> dict[str, tuple[float, float]]:
    pads: dict[str, list] = {}
    for p in fp.Pads():
        if p.GetNetname().startswith(BUS):
            pads.setdefault(p.GetNetname(), []).append(p.GetPosition())
    return {n: (st.mean(pcbnew.ToMM(q.x) for q in v), st.mean(pcbnew.ToMM(q.y) for q in v))
            for n, v in pads.items()}


def lift(board) -> dict[str, int]:
    up = pcbnew.VECTOR2I(0, -MM(SHIFT))
    counts = {"footprints": 0, "tracks": 0, "vias": 0, "zones": 0, "graphics": 0, "deleted": 0}
    for fp in board.GetFootprints():
        if y_mm(fp.GetPosition()) < CUT:
            fp.Move(up)
            counts["footprints"] += 1
    doomed = []
    for t in board.GetTracks():
        if t.Type() == pcbnew.PCB_VIA_T:
            if y_mm(t.GetPosition()) < CUT:
                t.Move(up)
                counts["vias"] += 1
            continue
        ys = (y_mm(t.GetStart()), y_mm(t.GetEnd()))
        if max(ys) < CUT:
            t.Move(up)
            counts["tracks"] += 1
        elif min(ys) < CUT:
            doomed.append(t)
    for t in doomed:
        board.Delete(t)
    counts["deleted"] = len(doomed)
    for z in board.Zones():
        if pcbnew.ToMM(z.GetBoundingBox().GetBottom()) < CUT:
            z.Move(up)
            counts["zones"] += 1
    for d in board.GetDrawings():
        if d.GetLayer() != pcbnew.Edge_Cuts and pcbnew.ToMM(d.GetBoundingBox().GetBottom()) < CUT:
            d.Move(up)
            counts["graphics"] += 1
    return counts


def place(board, ref: str, steps: int, j2_old_y: float, j2: dict) -> str:
    fp = board.FindFootprintByReference(ref)
    fp.SetOrientationDegrees(180.0)
    pads = bus_pads(fp)
    common = [n for n in pads if n in j2]
    dx = st.median(j2[n][0] - pads[n][0] for n in common)
    dy = (j2_old_y - steps * PITCH) - st.mean(pads[n][1] for n in common)
    fp.Move(pcbnew.VECTOR2I(MM(dx), MM(dy)))
    after = bus_pads(fp)
    err = st.mean(abs(j2[n][0] - after[n][0]) for n in common)
    cy = st.mean(after[n][1] for n in common)
    return f"{ref} {fp.GetValue()}: pad-row centroid y {cy:.3f}, mean |x - J2| {err:.2f} mm over {len(common)} nets"


def clear_j20(board) -> int:
    bb = board.FindFootprintByReference("J20").GetBoundingBox(False)
    bb.Inflate(MM(0.3))
    vias = [t for t in board.GetTracks() if t.Type() == pcbnew.PCB_VIA_T
            and bb.Contains(t.GetPosition())]
    for v in vias:
        board.Delete(v)
    refs, dy = NUDGE
    for r in refs:
        board.FindFootprintByReference(r).Move(pcbnew.VECTOR2I(0, MM(dy)))
    return len(vias)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--dry-run", action="store_true")
    args = ap.parse_args()
    board = pcbnew.LoadBoard(str(nl.BOARD))
    j2 = board.FindFootprintByReference("J2")
    j2_old_y = st.mean(y for _, y in bus_pads(j2).values())
    print(f"J2 pad-row centroid {j2_old_y:.3f} mm; cut at {CUT} mm; shift {SHIFT:.2f} mm")
    print("lifted:", lift(board))
    j2_pads = {n: (x, y) for n, (x, y) in bus_pads(j2).items()}
    for ref, steps in NEW:
        print(place(board, ref, steps, j2_old_y, j2_pads))
    print(f"J2: pad-row centroid y {st.mean(y for _, y in j2_pads.values()):.3f}")
    print(f"vias deleted inside J20: {clear_j20(board)}; nudged {NUDGE[0]} by {NUDGE[1]} mm")
    if not pcbnew.ZONE_FILLER(board).Fill(board.Zones()):
        sys.exit("zone fill failed")
    if args.dry_run:
        return 0
    pro = nl.KICAD / f"{nl.PROJECT}.kicad_pro"
    keep = pro.read_bytes()
    pcbnew.SaveBoard(str(nl.BOARD), board)
    pro.write_bytes(keep)
    print(f"wrote {nl.BOARD}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
