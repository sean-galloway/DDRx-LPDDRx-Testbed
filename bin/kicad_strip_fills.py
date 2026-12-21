#!/usr/bin/env python3
"""Git clean filter: drop zone fills from a .kicad_pcb (stdin -> stdout).

The DDR platform's board is ~89 MB with its zone fills and ~1/4 of that
without (GitHub refuses files over 100 MB). Fills are derived data: KiCad
refills them (B in pcbnew, or kicad-cli pcb drc --refill-zones). The working
copy keeps its fills; only what git stores is stripped.

A fill is a `(filled_polygon` block inside a zone, two tabs deep in KiCad
10's format, closed by the next line that is exactly two tabs and `)`.
Stops (exit 1, nothing written) if a block is left open.

Install once per clone: python3 bin/kicad_strip_fills.py --install
"""
from __future__ import annotations

import subprocess
import sys

OPEN = "\t\t(filled_polygon"
CLOSE = "\t\t)"


def strip(lines):
    inside = False
    for line in lines:
        bare = line.rstrip("\r\n")
        if inside:
            if bare == CLOSE:
                inside = False
            continue
        if bare == OPEN:
            inside = True
            continue
        yield line
    if inside:
        raise SystemExit("kicad_strip_fills: a filled_polygon block is not closed")


def install() -> int:
    for key, val in (("filter.kicad-nofill.clean", "python3 bin/kicad_strip_fills.py"),
                     ("filter.kicad-nofill.smudge", "cat"),
                     ("filter.kicad-nofill.required", "true")):
        subprocess.run(["git", "config", key, val], check=True)
    print("git filter kicad-nofill installed (see .gitattributes)")
    return 0


def main() -> int:
    if sys.argv[1:] == ["--install"]:
        return install()
    out = list(strip(sys.stdin))
    sys.stdout.writelines(out)
    return 0


if __name__ == "__main__":
    sys.exit(main())
