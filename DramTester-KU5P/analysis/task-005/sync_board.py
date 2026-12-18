"""Bring the board up to the TASK-004 schematic: what KiCad's "Update PCB from Schematic" does, as a
script, because kicad-cli has no such command. Run with KiCad's python (/usr/bin/python3).

    python3 sync_board.py [--dry-run] [--board OUT.kicad_pcb]

From the schematic's netlist (netlist.schematic()):
- parts no longer in the schematic are deleted;
- a part whose footprint changed is replaced in place (same position, rotation and side);
- new parts are loaded from the project's footprint libraries and parked in rows below the board
  outline, one row per schematic sheet, for placement (place_parts.py);
- every pad gets its schematic net; reference, value and the symbol path are set, so KiCad's own
  update later matches every part.
Copper (tracks, vias, zones) on a net the schematic no longer has: if every kept pad of that net moved
to one new net (a rename, e.g. "/HyperRAM + QSPI Flash/IO0" -> "/QSPI Flash/IO0") the copper follows
it; otherwise it is deleted. Copper left shorting a pad that changed net is for the DRC to find
(check_board.py lists it); it is not guessed at here.
"""
from __future__ import annotations

import argparse
import collections
import re
import sys
from pathlib import Path

import netlist as nl

PARK_Y0 = 30.0          # mm below the board's lowest edge where the parking rows start
PARK_ROW = 25.0         # mm between parking rows
PARK_GAP = 2.0          # mm between parked parts in a row


def lib_dirs() -> dict[str, Path]:
    tbl = (nl.KICAD / "fp-lib-table").read_text()
    return {n: Path(u.replace("${KIPRJMOD}", str(nl.KICAD)))
            for n, u in re.findall(r'\(name "([^"]+)"\)\(type "KiCad"\)\(uri "([^"]+)"', tbl)}


def load_fp(pcbnew, dirs: dict[str, Path], fpid: str):
    lib, name = fpid.split(":")
    fp = pcbnew.FootprintLoad(str(dirs[lib]), name)
    if fp is None:
        raise SystemExit(f"footprint {fpid} not found in {dirs[lib]}")
    fp.SetFPIDAsString(fpid)
    return fp


def net_of(pcbnew, board, cache: dict, name: str):
    if name not in cache:
        n = board.FindNet(name)
        if n is None:
            n = pcbnew.NETINFO_ITEM(board, name)
            board.Add(n)
        cache[name] = n
    return cache[name]


def sheet_of(path: str) -> str:
    return path.rsplit("/", 1)[0] or "/"


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--source", type=Path, default=nl.BOARD, help="board to start from (default: the project's)")
    ap.add_argument("--board", type=Path, default=nl.BOARD, help="where to write (default: in place)")
    a = ap.parse_args()

    import pcbnew
    sparts, snodes = nl.schematic()
    board = pcbnew.LoadBoard(str(a.source))
    dirs = lib_dirs()
    fps = {f.GetReference(): f for f in board.GetFootprints()}
    log = collections.Counter()

    # old net -> new nets of its kept pads, for the copper below
    old_to_new = collections.defaultdict(set)
    for ref, f in fps.items():
        if ref not in sparts:
            continue
        for p in f.Pads():
            if p.GetNetname():
                old_to_new[p.GetNetname()].add(snodes.get((ref, p.GetNumber()), ""))

    for ref in sorted(set(fps) - set(sparts)):
        board.Delete(fps.pop(ref))
        log["parts deleted"] += 1

    for ref, f in list(fps.items()):
        want = sparts[ref].footprint
        if f.GetFPIDAsString().split(":")[-1] != want.split(":")[1]:
            new = load_fp(pcbnew, dirs, want)
            board.Add(new)              # before Flip: flipping a footprint with no board crashes pcbnew
            new.SetPosition(f.GetPosition())
            if f.IsFlipped():
                new.Flip(new.GetPosition(), pcbnew.FLIP_DIRECTION_TOP_BOTTOM)
            new.SetOrientation(f.GetOrientation())
            board.Delete(f)
            fps[ref] = new
            log["footprints replaced"] += 1

    box = board.GetBoardEdgesBoundingBox()
    x0, y = pcbnew.ToMM(box.GetLeft()), pcbnew.ToMM(box.GetBottom()) + PARK_Y0
    new_refs = sorted(set(sparts) - set(fps), key=lambda r: (sheet_of(sparts[r].path), r))
    for sheet, refs in __import__("itertools").groupby(new_refs, key=lambda r: sheet_of(sparts[r].path)):
        x = x0
        for ref in refs:
            f = load_fp(pcbnew, dirs, sparts[ref].footprint)
            board.Add(f)
            bb = f.GetBoundingBox(False)
            w = pcbnew.ToMM(bb.GetWidth())
            f.SetPosition(pcbnew.VECTOR2I_MM(x + w / 2, y))
            x += w + PARK_GAP
            fps[ref] = f
            log["parts added"] += 1
        y += PARK_ROW

    cache: dict = {}
    for ref, f in fps.items():
        p_ = sparts[ref]
        f.SetReference(ref)
        f.SetValue(p_.value)
        f.SetPath(pcbnew.KIID_PATH(p_.path))
        for name, value in p_.fields:
            if name != "Footprint" and f.GetFieldText(name) != value if f.HasField(name) else value:
                f.SetField(name, value)
                log["fields set"] += 1
        f.SetExcludedFromBOM("exclude_from_bom" in p_.flags)
        f.SetDNP("dnp" in p_.flags)
        for p in f.Pads():
            name = snodes.get((ref, p.GetNumber()))
            if name is None:
                if p.GetNetname():
                    p.SetNetCode(0)
                    log["pads cleared"] += 1
                continue
            if p.GetNetname() != name:
                p.SetNet(net_of(pcbnew, board, cache, name))
                log["pads renetted"] += 1

    live = set(snodes.values())
    for item in list(board.GetTracks()) + list(board.Zones()):
        old = item.GetNetname()
        if not old or old in live:
            continue
        new = old_to_new.get(old, set()) - {""}
        if len(new) == 1:
            item.SetNet(net_of(pcbnew, board, cache, next(iter(new))))
            log["copper renamed"] += 1
        else:
            board.Delete(item)
            log["copper deleted (net gone)"] += 1

    for k, v in sorted(log.items()):
        print(f"{k}: {v}")
    if a.dry_run:
        print("dry run: nothing written")
        return 0
    board.BuildConnectivity()
    # SaveBoard also rewrites the .kicad_pro beside the board, dropping the schematic settings and
    # the DRC exclusions (seen 2026-12-17): keep the project file as it was
    pro = a.board.with_suffix(".kicad_pro")
    kept = pro.read_bytes() if pro.exists() else None
    pcbnew.SaveBoard(str(a.board), board)
    if kept is not None:
        pro.write_bytes(kept)
    print(f"wrote {a.board}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
