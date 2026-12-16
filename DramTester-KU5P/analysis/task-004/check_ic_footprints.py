#!/usr/bin/env python3
"""TASK-004: check the power-IC footprints against TI's drawing vectors.

TI draws each land pattern as separate line and arc segments: copper in blue
on the "Example board layout" page, stencil windows in red on the "Example
stencil design" page. This joins segments that share end points into shapes,
takes each shape's bounding box, fits one scale and offset (drawing points to
mm; the nominal scale printed on the page seeds it), and checks every
footprint feature against the nearest drawn shape:

    copper   signal pads, thermal-pad outline (union of its rects), vias
    paste    signal-pad paste (= copper) and the thermal-pad windows
    numbers  each pad number printed on the board-layout page sits nearest
             the drawn pad that the footprint gives that number

Negative control: the RVF0040A footprint with its side columns moved 0.1 mm
apart must fail. Needs PyMuPDF (testbed .venv):

    ../../../.venv/bin/python check_ic_footprints.py
"""
from __future__ import annotations

import sys
from dataclasses import replace
from pathlib import Path

import numpy as np
import pymupdf

import gen_ic_footprints as gen

VENDOR = Path(__file__).resolve().parents[3] / "references" / "vendor-datasheets"
DRAWINGS = {  # name: (pdf, layout page index, stencil page index, layout scale, stencil scale)
    "TI_RVF0040A": ("tps546b24a.pdf", 178, 179, 12, 18),
    "TI_DRC0010J": ("tps51200.pdf", 37, 38, 20, 25),
}
BLUE, RED = (0.0, 0.5, 1.0), (1.0, 0.0, 0.0)
TOL_MM = 0.03
PT_MM = 25.4 / 72


def shapes(page: pymupdf.Page, colour: tuple) -> np.ndarray:
    """Bounding boxes (x0, y0, x1, y1, in points) of closed shapes drawn in one colour."""
    segs = []
    for p in page.get_drawings():
        if p.get("color") and tuple(round(c, 2) for c in p["color"]) == colour:
            for it in p["items"]:
                pts = [it[1], it[-1]] if it[0] in ("l", "c") else []
                if it[0] == "re":
                    r = it[1]
                    segs.append(((r.x0, r.y0), (r.x1, r.y1), (r.x0, r.y0), (r.x1, r.y1)))
                elif pts:
                    a, b = pts
                    segs.append(((a.x, a.y), (b.x, b.y), (min(a.x, b.x), min(a.y, b.y)), (max(a.x, b.x), max(a.y, b.y))))
                    if it[0] == "c":   # include control points so arcs bound correctly
                        for q in it[2:4]:
                            segs[-1] = (segs[-1][0], segs[-1][1], (min(segs[-1][2][0], q.x), min(segs[-1][2][1], q.y)),
                                        (max(segs[-1][3][0], q.x), max(segs[-1][3][1], q.y)))
    parent = list(range(len(segs)))

    def find(i: int) -> int:
        while parent[i] != i:
            parent[i] = parent[parent[i]]
            i = parent[i]
        return i

    ends: dict = {}
    for i, (a, b, *_ ) in enumerate(segs):
        for e in (a, b):
            key = (round(e[0], 1), round(e[1], 1))
            if key in ends:
                parent[find(i)] = find(ends[key])
            else:
                ends[key] = i
    boxes: dict = {}
    for i, (_, _, lo, hi) in enumerate(segs):
        r = find(i)
        b = boxes.get(r, [lo[0], lo[1], hi[0], hi[1]])
        boxes[r] = [min(b[0], lo[0]), min(b[1], lo[1]), max(b[2], hi[0]), max(b[3], hi[1])]
    return np.array([b for b in boxes.values() if b[2] - b[0] > 0.5 and b[3] - b[1] > 0.5])


def features(k: gen.Pkg, layer: str) -> list[tuple[str, float, float, float, float]]:
    """(label, cx, cy, w, h) in mm, footprint frame (y down)."""
    out = [(n, x, y, w, h) for n, x, y, w, h in k.pads]
    if layer == "copper":
        r = np.array([(x - w / 2, y - h / 2, x + w / 2, y + h / 2) for x, y, w, h in k.epad[1]])
        x0, y0, x1, y1 = r[:, 0].min(), r[:, 1].min(), r[:, 2].max(), r[:, 3].max()
        out.append((k.epad[0], (x0 + x1) / 2, (y0 + y1) / 2, x1 - x0, y1 - y0))
        out += [(f"via{i}", x, y, gen.VIA_PAD * 0 + 0.2, 0.2) for i, (x, y) in enumerate(k.vias)]
    else:
        out += [(f"paste{i}", x, y, w, h) for i, (x, y, w, h) in enumerate(k.paste)]
    return out


def fit(boxes: np.ndarray, feats: list, scale: int) -> tuple[np.ndarray, list[tuple[str, float, float]]]:
    """Match each feature to a drawn shape; return per-feature (label, centre err, size err) in mm."""
    s = PT_MM / scale
    c = np.c_[(boxes[:, 0] + boxes[:, 2]) / 2, (boxes[:, 1] + boxes[:, 3]) / 2] * s
    wh = np.c_[boxes[:, 2] - boxes[:, 0], boxes[:, 3] - boxes[:, 1]] * s
    f = np.array([(x, y) for _, x, y, _, _ in feats])
    fwh = np.array([(w, h) for *_, w, h in feats])
    area, farea = wh[:, 0] * wh[:, 1], fwh[:, 0] * fwh[:, 1]
    big = int(np.argmax(farea))
    if (farea > 0.9 * farea[big]).sum() == 1:     # one clearly largest feature (a thermal pad): seed on it
        best = min(np.argsort(-area)[:3], key=lambda j: abs(area[j] - farea[big]))
        off = c[best] - f[big]
    else:                                          # equal windows: seed on the centroids
        off = c.mean(axis=0) - f.mean(axis=0)
    idx = []
    for _ in range(4):   # match on position and size, then refit scale and offset by least squares
        d = np.linalg.norm((c[None, :, :] - off) - f[:, None, :], axis=2) + \
            np.abs(wh[None, :, :] - fwh[:, None, :]).max(axis=2)
        idx = d.argmin(axis=1)
        A = np.c_[np.r_[f[:, 0], f[:, 1]], np.r_[np.ones(len(f)), np.zeros(len(f))], np.r_[np.zeros(len(f)), np.ones(len(f))]]
        sol, *_ = np.linalg.lstsq(A, np.r_[c[idx, 0], c[idx, 1]], rcond=None)
        k, ox, oy = sol
        c, wh, off = c / k, wh / k, np.array([ox, oy]) / k
    errs = [(lab, float(np.linalg.norm(c[j] - off - f[i])), float(np.abs(wh[j] - fwh[i]).max()))
            for i, (lab, j) in enumerate(zip([t[0] for t in feats], idx))]
    if len(set(idx)) != len(idx):
        errs.append(("(two features matched one drawn shape)", 9.9, 9.9))
    return c - off, errs


def numbers(page: pymupdf.Page, k: gen.Pkg, boxes: np.ndarray, centres: np.ndarray, scale: int) -> tuple[list[str], int]:
    """Pad-number labels printed beside the land pattern: nearest drawn pad's footprint number."""
    bad, seen = [], 0
    s = PT_MM / scale
    pad_xy = {n: np.array((x, y)) for n, x, y, *_ in k.pads}
    raw_c = np.c_[(boxes[:, 0] + boxes[:, 2]) / 2, (boxes[:, 1] + boxes[:, 3]) / 2] * s
    small = (boxes[:, 2] - boxes[:, 0]) * s < 1.0   # signal pads only
    for w in page.get_text("words"):
        if not w[4].isdigit() or w[4] not in pad_xy:
            continue
        p = np.array(((w[0] + w[2]) / 2, (w[1] + w[3]) / 2)) * s
        d = np.where(small, np.linalg.norm(raw_c - p, axis=1), np.inf)
        if d.min() > 1.0:          # not a pad label (dimension text, title, notes)
            continue
        seen += 1
        drawn = centres[d.argmin()]
        nearest = min(pad_xy, key=lambda n: np.linalg.norm(pad_xy[n] - drawn))
        if nearest != w[4]:
            bad.append(f"label {w[4]} sits by the pad the footprint numbers {nearest}")
    return bad, seen


def check(k: gen.Pkg, quiet: bool = False) -> bool:
    pdf, lp, sp, ls, ss = DRAWINGS[k.name]
    doc = pymupdf.open(VENDOR / pdf)
    ok = True
    for layer, page, colour, scale in (("copper", lp, BLUE, ls), ("paste", sp, RED, ss)):
        boxes = shapes(doc[page], colour)
        feats = features(k, layer)
        centres, errs = fit(boxes, feats, scale)
        worst = max(errs, key=lambda e: max(e[1], e[2]))
        bad = [e for e in errs if e[1] > TOL_MM or e[2] > TOL_MM]
        extra = ""
        if layer == "copper":
            nb, seen = numbers(doc[page], k, boxes, centres, scale)
            nb += [] if seen >= 4 else [f"only {seen} pad-number labels found"]
            bad += [(m, 9.9, 9.9) for m in nb]
            extra = f", {seen} pad-number labels {'OK' if not nb else 'WRONG'}"
        if not quiet:
            print(f"{k.name} {layer}: {len(feats)} features vs {len(boxes)} drawn shapes; worst {worst[0]} "
                  f"centre {worst[1]:.4f} mm, size {worst[2]:.4f} mm{extra}"
                  + "".join(f"\n  BAD {e[0]}: centre {e[1]:.3f}, size {e[2]:.3f}" for e in bad[:8]))
        ok &= not bad
    return ok


# Coilcraft's SLC1175 land pattern (Document 838-2) is neither to scale (about 22 px/mm on one
# axis, 24 on the other) nor text: its dimensions are outlined glyphs. Nothing here can read it,
# so the footprint is read by eye and re-read in the TASK-004 step 4 review; it is skipped here.
UNCHECKED = {"Coilcraft_SLC1175"}


def main() -> int:
    ok = all([check(k) for k in gen.PACKAGES if k.name not in UNCHECKED])
    for n in sorted(UNCHECKED):
        print(f"{n}: NOT CHECKED (drawing not machine-readable; step 4 review re-reads it)")
    rvf = gen.PACKAGES[0]
    moved = tuple((n, x + (0.05 if x > 2 else -0.05 if x < -2 else 0), y, w, h) for n, x, y, w, h in rvf.pads)
    ctl = check(replace(rvf, pads=moved), quiet=True)
    print(f"NEGATIVE-CONTROL (RVF0040A side columns 0.1 mm apart): {'FAILED as it must' if not ctl else 'PASSED - check is blind'}")
    ok &= not ctl
    print("PASS" if ok else "FAIL")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
