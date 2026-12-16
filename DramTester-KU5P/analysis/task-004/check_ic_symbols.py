#!/usr/bin/env python3
"""TASK-004: check the power-IC symbols against the TI pin tables and the footprints.

Reads dramtester_ic.kicad_sym back as text and, per symbol:

    every pin's (number, name) appears in the data sheet's pin table text
    (pdftotext -layout of the vendor PDF): single pins as one table row, stacked
    pins (SW, PGND, PVIN) as a run of rows carrying the name once, the thermal
    pad as the table's "Thermal pad" row naming that ground;
    the pin numbers equal the footprint's numbered pads.

Negative control: SMB_ALRT and PGD/RST_B swapped must give 2 errors.

    python3 check_ic_symbols.py
"""
from __future__ import annotations

import re
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
KICAD = HERE.parents[1] / "kicad"
VENDOR = HERE.parents[2] / "references" / "vendor-datasheets"
LIB = KICAD / "lib" / "dramtester_ic.kicad_sym"
PRETTY = KICAD / "lib" / "dramtester_ic.pretty"
SOURCES = {"TPS546B24A": ("tps546b24a.pdf", "3", "5", "num_first", "41"),
           "TPS51200": ("tps51200.pdf", "3", "3", "name_first", "11")}
PIN_RE = re.compile(r'\(pin \w+ \w+ \(at [-\d.]+ [-\d.]+ \d+\).*?\(name "([^"]*)".*?\(number "([^"]*)"', re.S)


def table_text(pdf: str, first: str, last: str) -> list[str]:
    out = subprocess.run(["pdftotext", "-layout", "-f", first, "-l", last, str(VENDOR / pdf), "-"],
                         check=True, capture_output=True, text=True).stdout
    return out.splitlines()


NAME_COL = 25     # pdftotext -layout: the NO./NAME columns end before here; descriptions start later


def thermal_row(lines: list[str], name: str) -> bool:
    """The thermal pad is tied to `name`: a "Thermal pad" row with the name within 3 lines either side, or
    the name's table row carries a footnote marker whose footnote says "Thermal pad"."""
    for i, l in enumerate(lines):
        if "Thermal pad" in l and any(name in x for x in lines[max(i - 3, 0):i + 4]):
            return True
    for m in (re.search(rf"^\s*{re.escape(name)}\((\d)\)", l) for l in lines):
        if m and any(re.match(rf"^\s*\({m.group(1)}\)\s+Thermal pad", l) for l in lines):
            return True
    return False


def check_pins(pins: list[tuple[str, str]], lines: list[str], order: str, epad: str) -> list[str]:
    errs = []
    by_name: dict[str, list[str]] = {}
    for name, num in pins:
        by_name.setdefault(name, []).append(num)
    for name, nums in by_name.items():
        singles = [n for n in nums if n != epad]
        if epad in nums and not thermal_row(lines, name):
            errs.append(f"pin {epad} ({name}): no thermal-pad row naming {name}")
        if len(singles) == 1:
            n = singles[0]
            pat = (rf"^\s*{re.escape(n)}\s+{re.escape(name)}\b" if order == "num_first"
                   else rf"^\s*{re.escape(name)}(\(\d\))?\s+{re.escape(n)}\b")
            if not any(re.search(pat, l) for l in lines):
                errs.append(f"pin {n} ({name}): no pin-table row")
        elif singles:
            # stacked: rows lo..hi are each a bare number, and the name sits in that run once
            lo, hi = min(map(int, singles)), max(map(int, singles))
            idx = [i for i, l in enumerate(lines) if re.match(rf"^\s*({'|'.join(map(str, range(lo, hi + 1)))})\b", l)]
            run = lines[min(idx):max(idx) + 1] if idx else []
            have = {int(m) for l in run for m in re.findall(r"^\s*(\d+)\b", l)}
            in_name_col = sum(1 for l in run for m in re.finditer(rf"(?<!\S){re.escape(name)}(?!\S)", l)
                              if m.start() < NAME_COL)
            if set(range(lo, hi + 1)) - have or in_name_col != 1 \
                    or sorted(map(int, singles)) != list(range(lo, hi + 1)):
                errs.append(f"pins {lo}-{hi} ({name}): not one contiguous pin-table group")
    return errs


def main() -> int:
    text = LIB.read_text()
    ok = True
    for sym, (pdf, a, b, order, epad) in SOURCES.items():
        i = text.index(f'(symbol "{sym}"')
        body = text[i:text.find('\n  (symbol "', i + 1)]
        pins = PIN_RE.findall(body)
        lines = table_text(pdf, a, b)
        errs = check_pins(pins, lines, order, epad)
        fp = re.search(r'"Footprint" "dramtester_ic:([^"]+)"', body).group(1)
        pads = set(re.findall(r'\(pad "(\d+)"', (PRETTY / f"{fp}.kicad_mod").read_text()))
        if pads != {n for _, n in pins}:
            errs.append(f"footprint {fp} pads {sorted(pads ^ {n for _, n in pins})} differ from symbol pins")
        if len({n for _, n in pins}) != len(pins):
            errs.append("duplicate pin numbers")
        print(f"{sym}: {len(pins)} pins vs {pdf} pin table and {fp}: {len(errs)} errors"
              + "".join(f"\n  {e}" for e in errs))
        ok &= not errs
        if sym == "TPS546B24A":
            swap = {"SMB_ALRT": "PGD/RST_B", "PGD/RST_B": "SMB_ALRT"}
            ctl = check_pins([(swap.get(nm, nm), n) for nm, n in pins], lines, order, epad)
            print(f"NEGATIVE-CONTROL (SMB_ALRT/PGD/RST_B swapped): {len(ctl)} errors (must be 2)")
            ok &= len(ctl) == 2
    print("PASS" if ok else "FAIL")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
