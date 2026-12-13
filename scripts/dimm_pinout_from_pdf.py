#!/usr/bin/env python3
"""Extract a 240-pin DIMM pin-assignment table from a Micron module data sheet.

Micron's tables print 30 rows of eight (pin, symbol) pairs: row r holds pins
r, r+30, ..., r+210. Footnote markers are glued to the pin number ("683" is
pin 68, note 3) and long symbols wrap onto a continuation line ("NC/" then
"PAR_IN"). Both are resolved from the expected pin number of each column and
from character position.

    dimm_pinout_from_pdf.py DATASHEET.pdf -o pins.csv [--table-regex RE]

Needs pdftotext (poppler). Writes pin,symbol for pins 1-240; exits non-zero if
any pin is missing or the table cannot be found. DramTester-KU5P TASK-004.
"""
from __future__ import annotations

import argparse
import csv
import re
import subprocess
import sys

ROWS, COLS = 30, 8


def table_lines(pdf: str, table_re: str) -> list[str]:
    text = subprocess.run(["pdftotext", "-layout", pdf, "-"], check=True,
                          capture_output=True, text=True).stdout.splitlines()
    for i, line in enumerate(text):
        if re.search(table_re, line):
            start = next(j for j in range(i, len(text))
                         if re.match(r"\s*Pin\s+Symbol", text[j]))
            return text[start + 1:start + 1 + 3 * ROWS]
    raise SystemExit(f"no table matching {table_re!r} in {pdf}")


def parse(lines: list[str]) -> dict[int, str]:
    pins: dict[int, str] = {}
    last_cols: list[tuple[int, int]] = []     # (char pos of symbol, pin)
    row = 0
    for line in lines:
        toks = [(m.start(), m.group()) for m in re.finditer(r"\S+", line)]
        if not toks:
            continue
        first = toks[0][1]
        if row < ROWS and first.isdigit() and first.startswith(str(row + 1)):
            row += 1
            last_cols = []
            k, i = 0, 0
            while k < COLS and i + 1 < len(toks):
                want = str(row + 30 * k)
                pos, ptok = toks[i]
                if not (ptok.isdigit() and ptok.startswith(want)):
                    raise SystemExit(f"row {row}: expected pin {want}, got {ptok!r}")
                spos, sym = toks[i + 1]
                pins[int(want)] = sym
                last_cols.append((spos, int(want)))
                k += 1
                i += 2
            if k != COLS:
                raise SystemExit(f"row {row}: {k} columns parsed")
        elif last_cols and row <= ROWS:
            if re.match(r"\s*(Notes?:|PDF:)", line):
                break
            for pos, tok in toks:             # continuation of a wrapped symbol
                pin = min(last_cols, key=lambda c: abs(c[0] - pos))[1]
                if pins[pin].endswith("/"):
                    pins[pin] += tok
        if row == ROWS and not toks:
            break
    return pins


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("pdf")
    ap.add_argument("-o", "--output", required=True)
    ap.add_argument("--table-regex", default=r"Table \d+:\s+Pin Assignments")
    a = ap.parse_args(argv)
    pins = parse(table_lines(a.pdf, a.table_regex))
    missing = [p for p in range(1, 241) if p not in pins]
    if missing:
        print(f"missing pins: {missing}", file=sys.stderr)
        return 1
    with open(a.output, "w", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(["pin", "symbol"])
        for p in range(1, 241):
            w.writerow([p, pins[p]])
    print(f"{a.output}: 240 pins")
    return 0


if __name__ == "__main__":
    sys.exit(main())
