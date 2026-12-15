#!/usr/bin/env python3
"""TASK-004: check the generated DIMM symbols against socket_nets.csv and the footprints.

Reads dramtester.kicad_sym back as text (not through the generator) and checks,
per socket: every pin 1-240 appears exactly once, each pin's name equals the
socket_nets.csv signal, every pin end is on the 1.27 mm grid, and the symbol's
pin numbers equal the footprint's numbered pads. A negative control swaps two
pin names and must fail.

    python3 check_dimm_symbols.py     # exits non-zero on any failure
"""
from __future__ import annotations

import csv
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
KICAD = HERE.parent.parent / "kicad"
LIB = KICAD / "lib" / "dramtester.kicad_sym"
PRETTY = KICAD / "lib" / "dramtester.pretty"

PIN_RE = re.compile(r'\(pin \w+ \w+ \(at ([-\d.]+) ([-\d.]+) \d+\).*?\(name "([^"]*)".*?\(number "([^"]*)"', re.S)


def symbols(text: str) -> dict[str, str]:
    """Top-level symbol name -> its body text."""
    out, starts = {}, [m for m in re.finditer(r'^  \(symbol "([^"]+)"', text, re.M)]
    for i, m in enumerate(starts):
        end = starts[i + 1].start() if i + 1 < len(starts) else len(text)
        out[m.group(1)] = text[m.start():end]
    return out


def check(gen: str, body: str, expect: dict[int, str]) -> list[str]:
    errs = []
    pins = PIN_RE.findall(body)
    nums = [int(n) for *_, n in pins]
    if sorted(nums) != list(range(1, 241)):
        errs.append(f"pin numbers are not 1-240 exactly once ({len(nums)} pins)")
    for x, y, name, num in pins:
        if expect.get(int(num)) != name:
            errs.append(f"pin {num}: symbol '{name}', socket_nets '{expect.get(int(num))}'")
        if any(abs(float(v) / 1.27 - round(float(v) / 1.27)) > 1e-6 for v in (x, y)):
            errs.append(f"pin {num} off the 1.27 mm grid at ({x}, {y})")
    fpname = re.search(r'"Footprint" "dramtester:([^"]+)"', body).group(1)
    pads = {int(p) for p in re.findall(r'\(pad "(\d+)"', (PRETTY / f"{fpname}.kicad_mod").read_text())}
    if pads != set(nums):
        errs.append(f"footprint {fpname} pads differ from symbol pins: {sorted(pads ^ set(nums))[:10]}")
    return errs


def main() -> int:
    nets: dict[str, dict[int, str]] = {}
    for r in csv.DictReader(open(HERE / "socket_nets.csv")):
        nets.setdefault(r["socket"], {})[int(r["pin"])] = r["signal"]
    syms = symbols(LIB.read_text())
    ok = True
    for gen in ("DDR3", "DDR2"):
        body = syms.get(f"DIMM-240_{gen}")
        errs = ["symbol missing"] if body is None else check(gen, body, nets[gen])
        print(f"DIMM-240_{gen}: {len(PIN_RE.findall(body or ''))} pins, {len(errs)} errors"
              + "".join(f"\n  {e}" for e in errs[:10]))
        ok &= not errs
    # negative control: DQ0 and DQ1 swapped in the expectation must be caught
    bad = dict(nets["DDR3"])
    p0, p1 = (p for p, s in bad.items() if s in ("DQ0", "DQ1"))
    bad[p0], bad[p1] = bad[p1], bad[p0]
    ctl = check("DDR3", syms["DIMM-240_DDR3"], bad)
    print(f"NEGATIVE-CONTROL (DQ0/DQ1 swapped): {len(ctl)} errors (must be 2)")
    ok &= len(ctl) == 2
    print("PASS" if ok else "FAIL")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
