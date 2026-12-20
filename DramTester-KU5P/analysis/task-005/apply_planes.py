#!/usr/bin/python3
"""TASK-005 step 4: take pcb-router's plane vias onto the board, and nothing else.

`pcb-router run route.json` (planes stage only) writes route-out/routed.kicad_pcb,
but its hotspot phase also ripped one of Antmicro's vias (INT_CB) and routed that
net again, and its courtyard step moved R142. Neither was asked for, so this
script does not take the routed board: it adds the planes stage's own new copper
(route-out/routed_0.added.json: tracks, pad stubs and vias) on the power nets to
the repo board, with no rip and no move.

Then KiCad's DRC decides. New copper is grouped per net into connected pieces (a
pad's stub, its tracks and its via); any piece in a clearance or short violation,
or a via that still joins nothing after the zone refill, is dropped whole, and
the DRC runs again until no violation touches new copper.

Run with KiCad's python: /usr/bin/python3 apply_planes.py [--out FILE | --write]
"""
from __future__ import annotations

import argparse
import json
import subprocess
import sys
import tempfile
from pathlib import Path

import pcbnew

HERE = Path(__file__).resolve().parent
BOARD = HERE.parent.parent / "kicad" / "data-center-rdimm-ddr5-tester.kicad_pcb"
PROJECT = BOARD.with_suffix(".kicad_pro")
ADDED = HERE / "route-out" / "routed_0.added.json"
NETS = ("GND", "+3V3", "+1V8", "VDDQ")      # INT_CB: the router's re-route, not taken
VIA_D, VIA_DRILL = 0.45, 0.2                  # route.json "via" (ISSUE-003)
BAD = ("clearance", "shorting_items", "hole_clearance", "copper_edge_clearance",
       "hole_to_hole", "tracks_crossing", "track_dangling")
TOL = 0.002                                   # mm, matching an item to a DRC position


def V(x: float, y: float) -> pcbnew.VECTOR2I:
    return pcbnew.VECTOR2I(pcbnew.FromMM(float(x)), pcbnew.FromMM(float(y)))


def groups(items: list[dict]) -> list[list[int]]:
    """Connected pieces of the new copper, per net (shared end points or a via)."""
    parent = list(range(len(items)))

    def find(i: int) -> int:
        while parent[i] != i:
            parent[i] = parent[parent[i]]
            i = parent[i]
        return i

    def pts(it: dict) -> list[tuple[float, float]]:
        if it["k"] == "via":
            return [(round(it["x"], 3), round(it["y"], 3))]
        return [tuple(round(v, 3) for v in it["a"]), tuple(round(v, 3) for v in it["b"])]

    seen: dict[tuple, int] = {}
    for i, it in enumerate(items):
        for p in pts(it):
            key = (it["net"], p)
            if key in seen:
                parent[find(i)] = find(seen[key])
            else:
                seen[key] = i
    out: dict[int, list[int]] = {}
    for i in range(len(items)):
        out.setdefault(find(i), []).append(i)
    return list(out.values())


def build(items: list[dict], keep: set[int], out: Path) -> tuple[dict[str, int], set[int]]:
    """Repo board + the kept new items -> out. Returns (uuid -> item index, the new
    vias whose copper reaches no zone after the refill - the project turns KiCad's
    via_dangling off, so this is the check - or that sit within a via diameter of
    an existing via)."""
    b = pcbnew.LoadBoard(str(BOARD))
    lid = {b.GetLayerName(l): l for l in b.GetEnabledLayers().CuStack()}
    uuids = {}
    for i in sorted(keep):
        it = items[i]
        net = b.FindNet(it["net"])
        if it["k"] == "via":
            o = pcbnew.PCB_VIA(b)
            o.SetPosition(V(it["x"], it["y"]))
            o.SetWidth(pcbnew.FromMM(VIA_D))
            o.SetDrill(pcbnew.FromMM(VIA_DRILL))
            o.SetViaType(pcbnew.VIATYPE_THROUGH)
            o.SetLayerPair(pcbnew.F_Cu, pcbnew.B_Cu)
        else:
            o = pcbnew.PCB_TRACK(b)
            o.SetStart(V(*it["a"]))
            o.SetEnd(V(*it["b"]))
            o.SetWidth(pcbnew.FromMM(it["w"]))
            o.SetLayer(lid[it["layer"]])
        o.SetNet(net)
        b.Add(o)
        uuids[o.m_Uuid.AsString()] = i
    pcbnew.ZONE_FILLER(b).Fill(b.Zones())
    b.BuildConnectivity()
    conn = b.GetConnectivity()
    floating = set()
    old_vias = [o.GetPosition() for o in b.GetTracks()
                if o.Type() == pcbnew.PCB_VIA_T and o.m_Uuid.AsString() not in uuids]
    for o in b.GetTracks():
        i = uuids.get(o.m_Uuid.AsString())
        if i is not None and items[i]["k"] == "via":
            if not any(c.Type() == pcbnew.PCB_ZONE_T for c in conn.GetConnectedItems(o)):
                floating.add(i)
            # a new via on top of an old one (0.43 mm apart, 2026-12-19): DRC then
            # blames the old via against the refilled plane, not the new copper
            q = o.GetPosition()
            if any((q - v).EuclideanNorm() < pcbnew.FromMM(VIA_D) for v in old_vias):
                floating.add(i)
    pro = PROJECT.read_bytes()
    pcbnew.SaveBoard(str(out), b)
    PROJECT.write_bytes(pro)
    with_rules(out)
    return uuids, floating


def with_rules(out: Path) -> None:
    """A board away from the repo needs its project and custom rules beside it, or
    kicad-cli checks it against KiCad's defaults (2026-12-19: 499 false clearances)."""
    if out.resolve() == BOARD.resolve():
        return
    for suf in (".kicad_pro", ".kicad_dru"):
        out.with_suffix(suf).write_bytes(BOARD.with_suffix(suf).read_bytes())


def drc(board: Path) -> dict:
    with tempfile.TemporaryDirectory() as td:
        rep = Path(td) / "drc.json"
        subprocess.run(["kicad-cli", "pcb", "drc", "--format", "json", "--severity-all",
                        "-o", str(rep), str(board)], check=False, capture_output=True)
        return json.loads(rep.read_text())


def offenders(rep: dict, uuids: dict[str, int]) -> tuple[set[int], dict[str, int]]:
    hit: set[int] = set()
    counts: dict[str, int] = {}
    for v in rep["violations"]:
        mine = [uuids[i["uuid"]] for i in v["items"] if i.get("uuid") in uuids]
        if mine and v["type"] in BAD:
            hit.update(mine)
            counts[v["type"]] = counts.get(v["type"], 0) + 1
    return hit, counts


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default=None)
    ap.add_argument("--write", action="store_true", help="write the repo board")
    a = ap.parse_args()
    data = json.loads(ADDED.read_text())
    items = [it for it in data["added"] if it.get("stage") == "planes" and it["net"] in NETS]
    gs = groups(items)
    of = {i: g for g in gs for i in g}
    keep = set(range(len(items)))
    print(f"new copper on {', '.join(NETS)}: {len(items)} items in {len(gs)} pieces")
    out = BOARD if a.write else Path(a.out or (HERE / "route-out" / "planes_applied.kicad_pcb"))
    tmp = HERE / "route-out" / "planes_trial.kicad_pcb"
    for rnd in range(1, 10):
        uuids, floating = build(items, keep, tmp)
        hit, counts = offenders(drc(tmp), uuids)
        if floating:
            hit |= floating
            counts["via joins no zone, or sits on an old via"] = len(floating)
        if not hit:
            break
        drop = {j for i in hit for j in of[i]}
        keep -= drop
        npieces = len({id(of[i]) for i in hit})
        print(f"round {rnd}: {counts} -> {npieces} pieces dropped ({len(drop)} items)")
    else:
        print("no clean set after 9 rounds; board not written")
        return 1
    kept = [items[i] for i in keep]
    nv = sum(1 for it in kept if it["k"] == "via")
    print(f"kept {len(keep)} items ({nv} vias) in {len({id(of[i]) for i in keep})} pieces")
    tmp.replace(out)
    with_rules(out)
    print(f"wrote {out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
