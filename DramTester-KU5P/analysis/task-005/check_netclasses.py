"""Net classes are what TASK-005 step 2 set. Run with KiCad's python
(/usr/bin/python3).

    python3 check_netclasses.py

Checks, all against KiCad's own resolution (pcbnew loads the board with its
project):
  1. every net that netclasses.EXPECTED names resolves to the expected class;
  2. netclasses.matches() agrees with KiCad on every net (so 3 can trust it);
  3. every pattern in the project matches at least one net.
Negative control: A.DQ0's expected class is changed; check 1 must report
exactly one error.
"""
from __future__ import annotations

import json
import sys

import pcbnew

import netclasses as ncl
import netlist as nl


def kicad_classes() -> dict[str, str]:
    board = pcbnew.LoadBoard(str(nl.BOARD))
    return {str(n): str(ni.GetNetClassName())
            for n, ni in board.GetNetsByName().items() if str(n)}


def wrong_classes(got: dict[str, str], expect) -> list[str]:
    errs = []
    for net, cls in sorted(got.items()):
        want = expect(net)
        if want and cls != want:
            errs.append(f"{net}: class {cls}, expected {want}")
    return errs


def main() -> int:
    got = kicad_classes()
    patterns = json.loads((nl.KICAD / f"{nl.PROJECT}.kicad_pro").read_text())[
        "net_settings"]["netclass_patterns"]

    errs = wrong_classes(got, ncl.expected_class)
    checked = sum(ncl.expected_class(n) is not None for n in got)
    errs += [f"{n}: KiCad says {c}, netclasses.resolve says {ncl.resolve(patterns, n)}"
             for n, c in sorted(got.items()) if ncl.resolve(patterns, n) != c]
    errs += [f"pattern {p['netclass']} {p['pattern']!r} matches no net"
             for p in patterns if not any(ncl.matches(p["pattern"], n) for n in got)]

    def perturbed(net: str):
        return "50Ohm-se" if net == "/DDR5 RDIMM/A.DQ0" else ncl.expected_class(net)
    control = len(wrong_classes(got, perturbed)) - len(wrong_classes(got, ncl.expected_class))

    for e in errs:
        print(e)
    counts = {}
    for c in got.values():
        counts[c] = counts.get(c, 0) + 1
    print(f"{len(got)} nets, {len(patterns)} patterns, {checked} nets with an expected class")
    print("by class: " + ", ".join(f"{k} {v}" for k, v in sorted(counts.items())))
    print(f"NEGATIVE-CONTROL (A.DQ0 expected 50Ohm-se): {control} new errors (must be 1)")
    ok = not errs and control == 1
    print("PASS" if ok else "FAIL")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
