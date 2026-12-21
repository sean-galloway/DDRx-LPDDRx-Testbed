"""The board matches the schematic: same parts, same footprints, every pad on its schematic net.
Run with KiCad's python (/usr/bin/python3).

    python3 check_board.py [BOARD.kicad_pcb]

Also runs kicad-cli's DRC with the schematic parity check and prints its counts by type.
Negative control: one pad's expected net is changed; the comparison must report it.
"""
from __future__ import annotations

import collections
import json
import subprocess
import sys
import tempfile
from pathlib import Path

import netlist as nl


def compare(sparts: dict, snodes: dict, bparts: dict, bnodes: dict) -> list[str]:
    errs = [f"{r}: in the schematic, not on the board" for r in sorted(set(sparts) - set(bparts))]
    errs += [f"{r}: on the board, not in the schematic" for r in sorted(set(bparts) - set(sparts))]
    for r in sorted(set(sparts) & set(bparts)):
        if sparts[r].footprint.split(":")[1] != bparts[r].footprint.split(":")[1]:
            errs.append(f"{r}: footprint {bparts[r].footprint}, schematic {sparts[r].footprint}")
        if sparts[r].path != bparts[r].path:
            errs.append(f"{r}: symbol path {bparts[r].path}, schematic {sparts[r].path}")
    for k, v in sorted(snodes.items()):
        if k[0] in bparts and bnodes.get(k) != v:
            errs.append(f"{k[0]}.{k[1]}: board net {bnodes.get(k)!r}, schematic {v!r}")
    errs += [f"{k[0]}.{k[1]}: board net {v!r}, no schematic net" for k, v in sorted(bnodes.items())
             if k not in snodes and k[0] in sparts]
    return errs


def drc(board: Path) -> collections.Counter:
    with tempfile.TemporaryDirectory() as d:
        out = Path(d) / "drc.json"
        subprocess.run(["kicad-cli", "pcb", "drc", "--refill-zones", "--format", "json", "--severity-all", "--schematic-parity",
                        "-o", str(out), str(board)], check=True, capture_output=True)
        r = json.loads(out.read_text())
    c = collections.Counter(v["type"] for v in r.get("violations", []))
    c["unconnected_items"] = len(r.get("unconnected_items", []))
    c.update(f"parity:{v['type']}" for v in r.get("schematic_parity", []))
    return c


def main() -> int:
    board = Path(sys.argv[1]) if len(sys.argv) > 1 else nl.BOARD
    sparts, snodes = nl.schematic()
    bparts, bnodes = nl.board(board)
    errs = compare(sparts, snodes, bparts, bnodes)
    print(f"{board.name}: {len(bparts)} parts, {len(bnodes)} pads on nets; schematic {len(sparts)} parts, "
          f"{len(snodes)} nodes; {len(errs)} differences")
    for e in errs[:30]:
        print("  ERROR", e)
    k = next(iter(sorted(k for k in snodes if k[0] == "U34")))
    ctl = compare(sparts, {**snodes, k: snodes[k] + "_X"}, bparts, bnodes)
    print(f"NEGATIVE-CONTROL ({k[0]}.{k[1]} expected on another net): {len(ctl) - len(errs)} new errors (must be 1)")
    counts = drc(board)
    print("DRC: " + ", ".join(f"{t} {n}" for t, n in counts.most_common()))
    ok = not errs and len(ctl) - len(errs) == 1 and not any(t.startswith("parity:") for t in counts)
    print("PASS" if ok else "FAIL")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
