#!/usr/bin/env python3
"""TASK-004: check the power-IC footprints against TI's drawing vectors.

TI draws each land pattern as separate line and arc segments: copper (metal)
on the "Example board layout" page, stencil windows in red on the "Example
stencil design" page. The copper colour is per drawing: blue on RVF0040A,
DRC0010J, DBV0006A and DDC0006A; red on DML0010A (green there is the mask opening).
Copper that touches (DML0010A's VOUT comb: pins 8-10 and the strip joining
them) is one drawn shape and is compared as one, by its bounding box. This joins segments that share end points into shapes,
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
BLUE, RED, BLACK = (0.0, 0.5, 1.0), (1.0, 0.0, 0.0), (0.0, 0.0, 0.0)
DRAWINGS = {  # name: (pdf, layout page index, stencil page index, layout scale, stencil scale, copper colour)
    "TI_RVF0040A": ("tps546b24a.pdf", 178, 179, 12, 18, BLUE),
    "TI_DRC0010J": ("tps51200.pdf", 37, 38, 20, 25, BLUE),
    "TI_DML0010A": ("tps22990.pdf", 31, 32, 25, 35, RED),     # vias drawn in black: checked apart
    "TI_DBV0006A": ("tps22918.pdf", 27, 28, 15, 15, BLUE),
    "TI_DDC0006A": ("mpds124i.pdf", 1, 2, 15, 15, BLUE),      # TI's package drawing, not the data sheet
}
TOL_MM = 0.03
BLACK_VIAS = {"TI_DML0010A"}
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


def merged(rects: list[tuple[str, float, float, float, float]]) -> list[tuple[str, float, float, float, float]]:
    """Touching copper rects joined into one feature: label "a+b+c", bounding box."""
    groups: list[list] = []
    for r in rects:
        n, x, y, w, h = r
        hit = [g for g in groups if any(abs(x - gx) <= (w + gw) / 2 + 1e-9 and abs(y - gy) <= (h + gh) / 2 + 1e-9
                                        for _, gx, gy, gw, gh in g)]
        new = [r] + [q for g in hit for q in g]
        groups = [g for g in groups if g not in hit] + [new]
    out = []
    for g in groups:
        x0 = min(x - w / 2 for _, x, _, w, _ in g); x1 = max(x + w / 2 for _, x, _, w, _ in g)
        y0 = min(y - h / 2 for _, _, y, _, h in g); y1 = max(y + h / 2 for _, _, y, _, h in g)
        out.append(("+".join(sorted({n for n, *_ in g}, key=lambda s: (len(s), s))), (x0 + x1) / 2, (y0 + y1) / 2,
                    x1 - x0, y1 - y0))
    return out


def black_vias(page: pymupdf.Page, scale: int) -> np.ndarray:
    """Centres (mm, page frame) of 0.2 mm circles drawn in black (DML0010A draws its vias so)."""
    s = PT_MM / scale
    return np.array([((d["rect"].x0 + d["rect"].x1) / 2 * s, (d["rect"].y0 + d["rect"].y1) / 2 * s)
                     for d in page.get_drawings() if d.get("color") and tuple(round(c, 2) for c in d["color"]) == BLACK
                     and abs(d["rect"].width * s - 0.2) < 0.02 and abs(d["rect"].height * s - 0.2) < 0.02
                     and d["items"] and d["items"][0][0] == "c"])


def features(k: gen.Pkg, layer: str, vias: bool = True) -> list[tuple[str, float, float, float, float]]:
    """(label, cx, cy, w, h) in mm, footprint frame (y down)."""
    if layer == "copper":
        out = merged(list(k.pads) + list(k.strips))
        if k.epad[1]:
            r = np.array([(x - w / 2, y - h / 2, x + w / 2, y + h / 2) for x, y, w, h in k.epad[1]])
            x0, y0, x1, y1 = r[:, 0].min(), r[:, 1].min(), r[:, 2].max(), r[:, 3].max()
            out.append((k.epad[0], (x0 + x1) / 2, (y0 + y1) / 2, x1 - x0, y1 - y0))
        out += [(f"via{i}", x, y, 0.2, 0.2) for i, (x, y) in enumerate(k.vias)] if vias else []
    else:
        m = 2 * gen.SMD_INSET
        out = [(n, x, y, w - m, h - m) if n in k.smd else (n, x, y, w, h) for n, x, y, w, h in k.pads]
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
    else:                                          # equal windows: seed on the centroids of same-size shapes
        like = np.abs(wh[:, None, :] - fwh[None, :, :]).max(axis=2).min(axis=1) < 0.05
        off = c[like].mean(axis=0) - f.mean(axis=0)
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
    """Pad-number labels printed beside the land pattern: nearest drawn pad's footprint number
    (a merged copper feature carries all its numbers)."""
    bad, seen = [], 0
    s = PT_MM / scale
    pad_xy = {n: np.array((x, y)) for n, x, y, *_ in merged(list(k.pads) + list(k.strips))}
    raw_c = np.c_[(boxes[:, 0] + boxes[:, 2]) / 2, (boxes[:, 1] + boxes[:, 3]) / 2] * s
    small = (boxes[:, 2] - boxes[:, 0]) * (boxes[:, 3] - boxes[:, 1]) * s * s < 1.0   # signal pads, not thermal
    for w in page.get_text("words"):
        if not w[4].isdigit() or not any(w[4] in g.split("+") for g in pad_xy):
            continue
        p = np.array(((w[0] + w[2]) / 2, (w[1] + w[3]) / 2)) * s
        d = np.where(small, np.linalg.norm(raw_c - p, axis=1), np.inf)
        if d.min() > 1.0:          # not a pad label (dimension text, title, notes)
            continue
        seen += 1
        drawn = centres[d.argmin()]
        nearest = min(pad_xy, key=lambda n: np.linalg.norm(pad_xy[n] - drawn))
        if w[4] not in nearest.split("+"):
            bad.append(f"label {w[4]} sits by the pad the footprint numbers {nearest}")
    return bad, seen


def check(k: gen.Pkg, quiet: bool = False) -> bool:
    pdf, lp, sp, ls, ss, cu = DRAWINGS[k.name]
    doc = pymupdf.open(VENDOR / pdf)
    ok = True
    for layer, page, colour, scale in (("copper", lp, cu, ls), ("paste", sp, RED, ss)):
        boxes = shapes(doc[page], colour)
        split = layer == "copper" and k.name in BLACK_VIAS
        feats = features(k, layer, vias=not split)
        centres, errs = fit(boxes, feats, scale)
        if split:    # vias: drawn black circles, in the frame the copper fit found
            raw = black_vias(doc[page], scale)
            s = PT_MM / scale
            bc = np.c_[(boxes[:, 0] + boxes[:, 2]) / 2, (boxes[:, 1] + boxes[:, 3]) / 2] * s
            shift = (bc - centres).mean(axis=0)          # page mm minus footprint mm (scale fit ~1)
            for i, (x, y) in enumerate(k.vias):
                d = np.linalg.norm(raw - shift - np.array((x, y)), axis=1).min() if len(raw) else 9.9
                errs.append((f"via{i}", float(d), 0.0))
            if len(raw) != len(k.vias):
                errs.append((f"{len(raw)} vias drawn, {len(k.vias)} in the footprint", 9.9, 9.9))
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
    dml = next(k for k in gen.PACKAGES if k.name == "TI_DML0010A")
    narrow = tuple((n, x, y, w, h - 0.06) if n in dml.smd else (n, x, y, w, h) for n, x, y, w, h in dml.pads)
    ctl2 = check(replace(dml, pads=narrow), quiet=True)
    print(f"NEGATIVE-CONTROL (DML0010A comb teeth 0.06 mm short): {'FAILED as it must' if not ctl2 else 'PASSED - check is blind'}")
    ok &= not ctl2
    ctl3 = check(replace(dml, vias=((0, -1.0), (0, 0.1), (0, 1.0))), quiet=True)
    print(f"NEGATIVE-CONTROL (DML0010A centre via 0.1 mm off): {'FAILED as it must' if not ctl3 else 'PASSED - check is blind'}")
    ok &= not ctl3
    ddc = next(k for k in gen.PACKAGES if k.name == "TI_DDC0006A")
    dbv_spaced = tuple((n, x * 1.3 / 1.35, y, w, h) for n, x, y, w, h in ddc.pads)
    ctl4 = check(replace(ddc, pads=dbv_spaced), quiet=True)
    print(f"NEGATIVE-CONTROL (DDC0006A columns at DBV's +-1.30): {'FAILED as it must' if not ctl4 else 'PASSED - check is blind'}")
    ok &= not ctl4
    print("PASS" if ok else "FAIL")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
