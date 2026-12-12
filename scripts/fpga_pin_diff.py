#!/usr/bin/env python3
"""Ball-by-ball diff of two AMD parts in the same package, against a design's usage.

Inputs: the two Vivado dumps from fpga_pin_dump.tcl (old part, new part) and
the usage CSV from fpga_pin_usage.py for the design built on the old part.
Writes a CSV with one row per ball (ball, old function/bank/type, new
function/bank/type, the design's net and class, verdict) and prints a summary.

Verdicts:
  same          identical function and bank type
  io-renamed    both I/O in a bank of the same type, the name differs only in
                the clock/byte-group suffixes (check the QBC/DBC/GC roles)
  CHANGED       anything else on a ball the design uses -> an action item
  changed-free  different, but the design leaves the ball unconnected

DramTester-KU5P TASK-002:

    scripts/fpga_pin_diff.py DramTester-KU5P/analysis/task-002/xcau25p-ffvb676-2-i.tsv \
        DramTester-KU5P/analysis/task-002/xcku5p-ffvb676-2-e.tsv \
        DramTester-KU5P/analysis/task-002/xcau25p_antmicro_usage.csv \
        -o DramTester-KU5P/analysis/task-002/pin_diff.csv
"""
import argparse
import csv
import re
import sys
from collections import Counter
from pathlib import Path

ROLE = re.compile(r"_(T\d[LU]?_N\d+|GC|HDGC|QBC|DBC|AD\d+[PN]|PERSTN\d|[A-Z]+\d*_B)")


def load_tsv(p: Path) -> dict:
    with p.open() as f:
        return {r["ball"]: r for r in csv.DictReader(f, delimiter="\t")}


def roles(func: str) -> set:
    return set(ROLE.findall(func))


def verdict(o: dict, n: dict, used: bool) -> str:
    if o["function"] == n["function"] and o["bank_type"] == n["bank_type"]:
        return "same"
    if (o["function"].startswith("IO_") and n["function"].startswith("IO_")
            and o["bank_type"] == n["bank_type"] and o["bank"] == n["bank"]
            and {"QBC", "DBC", "GC", "HDGC"} & roles(o["function"]) <= roles(n["function"])):
        return "io-renamed"
    return "CHANGED" if used else "changed-free"


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("old_dump", type=Path)
    ap.add_argument("new_dump", type=Path)
    ap.add_argument("usage", type=Path)
    ap.add_argument("-o", "--output", type=Path, required=True)
    a = ap.parse_args()

    old, new = load_tsv(a.old_dump), load_tsv(a.new_dump)
    with a.usage.open() as f:
        usage = {r["ball"]: r for r in csv.DictReader(f)}
    if set(old) != set(new):
        print(f"WARNING: ball sets differ: only old {sorted(set(old) - set(new))[:10]}, "
              f"only new {sorted(set(new) - set(old))[:10]}", file=sys.stderr)
    rows = []
    for ball in sorted(set(old) & set(new)):
        o, n, u = old[ball], new[ball], usage.get(ball, {})
        used = u.get("class", "unconnected") != "unconnected"
        rows.append({"ball": ball,
                     "old_function": o["function"], "old_bank": o["bank"], "old_type": o["bank_type"],
                     "new_function": n["function"], "new_bank": n["bank"], "new_type": n["bank_type"],
                     "net": u.get("net", ""), "class": u.get("class", ""),
                     "verdict": verdict(o, n, used)})
    a.output.parent.mkdir(parents=True, exist_ok=True)
    with a.output.open("w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)
    c = Counter(r["verdict"] for r in rows)
    print(f"{len(rows)} balls -> {a.output}")
    for k in ("same", "io-renamed", "changed-free", "CHANGED"):
        print(f"  {k:13} {c.get(k, 0)}")
    for r in rows:
        if r["verdict"] == "CHANGED":
            print(f"  CHANGED {r['ball']:5} {r['old_function']:32} -> {r['new_function']:32} [{r['class']}] {r['net']}")
    return 1 if c.get("CHANGED") else 0


if __name__ == "__main__":
    sys.exit(main())
