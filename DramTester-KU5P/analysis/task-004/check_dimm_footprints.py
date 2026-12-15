#!/usr/bin/env python3
"""TASK-004: check the generated DIMM footprints against TE's drawing vectors.

Reads the circles drawn on the "Recommended PCB layout" sheet of each TE
customer drawing, fits one scale and offset (drawing units to mm), and
reports how far each generated hole is from the nearest drawn one.

The drawings are vendor documents and stay out of git, in
references/vendor-datasheets/. Needs PyMuPDF (in the testbed .venv):

    ../../../.venv/bin/python check_dimm_footprints.py

Exits non-zero if any hole is off by more than TOL_MM or a count is wrong.
"""
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import pymupdf

import gen_dimm_footprints as gen

VENDOR = Path(__file__).resolve().parents[3] / "references" / "vendor-datasheets"
DRAWINGS = {   # footprint name: (pdf, sheet index of the PCB layout)
    gen.SOCKETS[0].name: ("ENG_CD_1932000_H7.pdf", 2),
    gen.SOCKETS[1].name: ("ENG_CD_1489841_B4.pdf", 2),
}
TOL_MM = 0.05


def _loops(items: list) -> list[list[tuple[float, float]]]:
    """Split a path's segments into closed chains (end of one = start of the next).
    TE plots circles as 12 line segments (1932000) or 4 Bezier arcs (1489841),
    often many circles in one path."""
    loops = []
    for kind in ("c", "l"):           # a circle is a closed run of one segment kind
        chain: list[tuple[float, float]] = []
        for it in items:
            if it[0] != kind:
                chain = []
                continue
            a, b = it[1], it[-1]
            if chain and abs(a.x - chain[-1][0]) + abs(a.y - chain[-1][1]) > 1e-3:
                chain = []
            if not chain:
                chain = [(a.x, a.y)]
            chain.append((b.x, b.y))
            if len(chain) > 4 and abs(b.x - chain[0][0]) + abs(b.y - chain[0][1]) < 1e-3:
                loops.append(chain)
                chain = []
    return loops


def drawn_circles(pdf: Path, sheet: int) -> np.ndarray:
    """(x, y, d) of every closed, round loop on the top half of the sheet
    (the recommended PCB layout; the module layout is the bottom half)."""
    page = pymupdf.open(pdf)[sheet]
    out = []
    for p in page.get_drawings():
        for loop in _loops(p["items"]):
            xy = np.array(loop)
            lo, hi = xy.min(axis=0), xy.max(axis=0)
            c, (w, h) = (lo + hi) / 2, hi - lo
            if c[1] > page.rect.height / 2 or w == 0 or abs(w - h) > 0.1 * w:
                continue
            r = np.hypot(*(xy - c).T)      # every vertex on the circle, not a square
            if r.max() - r.min() > 0.1 * r.max():
                continue
            out.append((c[0], c[1], w))
    return np.array(out)


def expected(s: gen.Socket) -> tuple[np.ndarray, np.ndarray]:
    pins = np.array([gen.pin_xy(s, p) for p in range(1, 241)])
    pegs = np.array([(x, 0.0) for x in gen.PEG_X])
    return pins, pegs


def check(s: gen.Socket) -> bool:
    pdf, sheet = DRAWINGS[s.name]
    c = drawn_circles(VENDOR / pdf, sheet)
    # contact holes are the most common small diameter
    ds = np.round(c[:, 2], 1)
    vals, counts = np.unique(ds, return_counts=True)
    d_pin = vals[np.argmax(counts)]
    holes = c[np.abs(c[:, 2] - d_pin) < 0.15][:, :2]
    pins, pegs = expected(s)
    ok = len(holes) == 240
    print(f"{s.name}: {len(holes)} contact holes drawn (expect 240)")
    if not ok:
        return False
    # fit drawing -> mm: x_mm = a*X + b, y_mm = a*Y + c, matched by sorted order
    hx = holes[np.lexsort((holes[:, 0], holes[:, 1]))]
    ex = pins[np.lexsort((pins[:, 0], pins[:, 1]))]
    A = np.vstack([np.r_[hx[:, 0], hx[:, 1]],
                   np.r_[np.ones(240), np.zeros(240)],
                   np.r_[np.zeros(240), np.ones(240)]]).T
    (a, b, cc), *_ = np.linalg.lstsq(A, np.r_[ex[:, 0], ex[:, 1]], rcond=None)
    mm = np.c_[a * holes[:, 0] + b, a * holes[:, 1] + cc]
    err = np.array([np.min(np.hypot(*(mm - p).T)) for p in pins])
    print(f"  scale {a:.5f} mm/unit, contact hole drawn {d_pin * abs(a):.2f} mm (spec {gen.DRILL}),"
          f" worst position error {err.max():.3f} mm")
    ok &= err.max() <= TOL_MM
    # pegs: the two largest circles on the centreline
    allmm = np.c_[a * c[:, 0] + b, a * c[:, 1] + cc, c[:, 2] * abs(a)]
    for px, py in pegs:
        dist = np.hypot(allmm[:, 0] - px, allmm[:, 1] - py)
        i = np.argmin(dist)
        print(f"  peg at x={px}: nearest drawn circle {dist[i]:.3f} mm away, d={allmm[i, 2]:.2f} mm"
              f" (spec {gen.PEG_D})")
        ok &= dist[i] <= TOL_MM and abs(allmm[i, 2] - gen.PEG_D) <= 0.1
    print("  PASS" if ok else "  FAIL")
    return ok


def main() -> int:
    results = [check(s) for s in gen.SOCKETS]
    return 0 if all(results) else 1


if __name__ == "__main__":
    sys.exit(main())
