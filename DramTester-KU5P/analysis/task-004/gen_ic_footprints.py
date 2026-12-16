#!/usr/bin/env python3
"""TASK-004: footprints for the power ICs, from TI's "Example board layout" sheets.

    TI_RVF0040A   TPS546B24A, LQFN-CLIP 40 + thermal pad 41 (drawing 4222989/B, data sheet SLUSE15A p.178-180)
    TI_DRC0010J   TPS51200,   VSON 10 + thermal pad 11 (drawing 4218878/B, data sheet SLUS812E p.37-39)
    TI_DML0010A   TPS22990,   WSON 10 + VIN pad 11 (drawing 4222524/A, data sheet SLVSDK1C p.31-33)
    TI_DBV0006A   TPS22918,   SOT-23-6 (drawing 4214840/G, data sheet SLVSD76C p.27-29)
    TI_DDC0006A   TPS3700,    SOT-23-THIN 6 (drawing 4214841/E, MPDS124I p.1-3; the data sheet has none)
    Coilcraft_SLC1175   SLC1175-301ME 300 nH, Coilcraft Document 838-2 "Recommended Land Pattern"

Every number below is read off the land-pattern and stencil pages, never a
library default. Thermal vias are the drawing's (0.2 mm drill), as pads of the
thermal pad's number. Paste: signal pads 1:1; thermal pads use the drawing's
stencil windows (pads with no paste of their own, plus paste-only windows).
Solder-mask-defined pads (DML0010A's VIN pad and its pins 8-10 comb) carry the
drawing's 0.05 mm of metal under the mask: copper is the metal, and the mask and
paste margins are -0.05 mm.

    python3 gen_ic_footprints.py     # writes ../../kicad/lib/dramtester_ic.pretty/
    ../../../.venv/bin/python check_ic_footprints.py
"""
from __future__ import annotations

import uuid
from dataclasses import dataclass
from pathlib import Path

OUT = Path(__file__).resolve().parents[2] / "kicad" / "lib" / "dramtester_ic.pretty"
VIA_DRILL, VIA_PAD = 0.2, 0.45


@dataclass(frozen=True)
class Pkg:
    name: str
    descr: str
    body: tuple[float, float]                 # package body w, h
    pads: tuple[tuple[str, float, float, float, float], ...]   # number, x, y, w, h (copper, mask 1:1)
    epad: tuple[str, tuple[tuple[float, float, float, float], ...]]   # number, copper rects (x, y, w, h)
    paste: tuple[tuple[float, float, float, float], ...]       # thermal-pad stencil windows
    vias: tuple[tuple[float, float], ...]
    smd: frozenset = frozenset()           # solder-mask-defined signal pads: mask and paste margin -SMD_INSET
    strips: tuple = ()                     # extra copper (number, x, y, w, h): mask margin -SMD_INSET, no paste
    epad_smd: bool = False                 # thermal pad solder-mask defined


SMD_INSET = 0.05


def _row(first: int, n: int, x0: float, y0: float, dx: float, dy: float, w: float, h: float) -> list:
    return [(str(first + i), round(x0 + i * dx, 4), round(y0 + i * dy, 4), w, h) for i in range(n)]


def rvf0040a() -> Pkg:
    """Pads 0.6 x 0.25 at 0.5 pitch; side columns at x = +-2.4 (4.8 between centres), 12 pads
    each spanning 5.5; top/bottom rows at y = +-3.4 (6.8), 8 pads spanning 3.5. Pin 1 top of the
    left column, counter-clockwise. Thermal pad 3.3 x 5.3 centred. Vias: x 0, +-1.4 on rows
    y 0, +-1.28, plus x 0 at y +-2.4 (11). Stencil: 8 windows 1.43 x 1.08 at x +-0.815,
    y +-0.64, +-1.92 (71 %)."""
    p = []
    p += _row(1, 12, -2.4, -2.75, 0, 0.5, 0.6, 0.25)      # 1-12 left, top to bottom
    p += _row(13, 8, -1.75, 3.4, 0.5, 0, 0.25, 0.6)       # 13-20 bottom, left to right
    p += _row(21, 12, 2.4, 2.75, 0, -0.5, 0.6, 0.25)      # 21-32 right, bottom to top
    p += _row(33, 8, 1.75, -3.4, -0.5, 0, 0.25, 0.6)      # 33-40 top, right to left
    vias = [(x, y) for y in (-1.28, 0, 1.28) for x in (-1.4, 0, 1.4)] + [(0, -2.4), (0, 2.4)]
    paste = [(x, y, 1.43, 1.08) for y in (-1.92, -0.64, 0.64, 1.92) for x in (-0.815, 0.815)]
    return Pkg("TI_RVF0040A", "TI RVF0040A LQFN-CLIP-40 5x7 mm, 0.5 mm pitch, thermal pad 3.3x5.3 mm "
               "(TPS546B24A); TI drawing 4222989/B example board layout and stencil",
               (5.0, 7.0), tuple(p), ("41", ((0, 0, 3.3, 5.3),)), tuple(paste), tuple(vias))


def drc0010j() -> Pkg:
    """Pads 0.6 x 0.24 at 0.5 pitch, columns at x = +-1.4 (2.8); pins 1-5 left top to bottom,
    6-10 right bottom to top. Thermal pad 1.65 x 2.4 with four tabs 0.25 wide at x +-0.25
    reaching y +-1.7 (3.4 overall). Vias (0, +-0.95), (+-0.575, 0). Stencil: 2 windows
    1.5 x 1.06 at y +-0.63, tab windows 0.25 x 0.34 at (+-0.25, +-1.53) (80 %)."""
    p = _row(1, 5, -1.4, -1.0, 0, 0.5, 0.6, 0.24) + _row(6, 5, 1.4, 1.0, 0, -0.5, 0.6, 0.24)
    tabs = tuple((x, y, 0.25, 0.5) for x in (-0.25, 0.25) for y in (-1.45, 1.45))
    paste = [(0, -0.63, 1.5, 1.06), (0, 0.63, 1.5, 1.06)] + \
            [(x, y, 0.25, 0.34) for x in (-0.25, 0.25) for y in (-1.53, 1.53)]
    return Pkg("TI_DRC0010J", "TI DRC0010J VSON-10 3x3 mm, 0.5 mm pitch, thermal pad 1.65x2.4 mm "
               "(TPS51200); TI drawing 4218878/B example board layout and stencil",
               (3.0, 3.0), tuple(p), ("11", ((0, 0, 1.65, 2.4),) + tabs), tuple(paste),
               ((0, -0.95), (0, 0.95), (-0.575, 0), (0.575, 0)))


def slc1175() -> Pkg:
    """Two pads 2.60 (x) x 3.35 (y), 7.95 between centres along the body's 10.80 length;
    body 7.50 x 10.80, 7.20 max high (Document 838-2, mm)."""
    return Pkg("Coilcraft_SLC1175", "Coilcraft SLC1175 shielded power inductor, 10.8x7.5x7.2 mm; "
               "Coilcraft Document 838-2 recommended land pattern",
               (7.5, 10.8), (("1", 0.0, -3.975, 2.6, 3.35), ("2", 0.0, 3.975, 2.6, 3.35)), ("", ()), (), ())


def dml0010a() -> Pkg:
    """Read from the drawing's vectors (scale 25 and 35). Pins 1-7 0.45 x 0.24, columns x = +-0.975
    (1.95), 1-5 left top to bottom at 0.5 pitch, 7 and 6 right at y +0.5, +1.0. Pins 8-10 (VOUT) are
    one solder-mask-defined comb: openings 0.45 x 0.28 at y -0.02, -0.58, -1.14 (0.56 pitch) joined
    by a 0.125 strip at x 0.75-0.875; metal 0.05 beyond the opening. VIN pad 11: opening 1.1 x 2.6,
    metal 1.2 x 2.7. Vias (0, -1/0/+1). Stencil: pins 1:1 (8-10 at the opening), VIN 2 windows
    1.038 x 1.148 at y +-0.674 (83 %)."""
    m = 2 * SMD_INSET
    p = _row(1, 5, -0.975, -1.0, 0, 0.5, 0.45, 0.24) + [("6", 0.975, 1.0, 0.45, 0.24), ("7", 0.975, 0.5, 0.45, 0.24)]
    p += [(n, 0.975, y, 0.45 + m, 0.28 + m) for n, y in (("8", -0.02), ("9", -0.58), ("10", -1.14))]
    strip = ("9", 0.8125, -0.58, 0.125 + m, 1.4 + m)
    return Pkg("TI_DML0010A", "TI DML0010A WSON-10 3x2 mm, 0.5 mm pitch, VIN pad 1.1x2.6 mm, VOUT comb "
               "(TPS22990); TI drawing 4222524/A example board layout and stencil",
               (2.0, 3.0), tuple(p), ("11", ((0, 0, 1.1 + m, 2.6 + m),)),
               ((0, -0.674, 1.038, 1.148), (0, 0.674, 1.038, 1.148)), ((0, -1.0), (0, 0.0), (0, 1.0)),
               smd=frozenset({"8", "9", "10"}), strips=(strip,), epad_smd=True)


def dbv0006a() -> Pkg:
    """Pads 1.1 x 0.6 at 0.95 pitch, columns x = +-1.3 (2.6); 1-3 left top to bottom, 4-6 right
    bottom to top. Stencil 1:1."""
    p = _row(1, 3, -1.3, -0.95, 0, 0.95, 1.1, 0.6) + _row(4, 3, 1.3, 0.95, 0, -0.95, 1.1, 0.6)
    return Pkg("TI_DBV0006A", "TI DBV0006A SOT-23-6, 0.95 mm pitch (TPS22918); TI drawing 4214840/G "
               "example board layout and stencil", (1.6, 2.9), tuple(p), ("", ()), (), ())


def ddc0006a() -> Pkg:
    """Pads 1.1 x 0.6 at 0.95 pitch, columns x = +-1.35 (2.7); 1-3 left top to bottom, 4-6 right
    bottom to top. Stencil 1:1."""
    p = _row(1, 3, -1.35, -0.95, 0, 0.95, 1.1, 0.6) + _row(4, 3, 1.35, 0.95, 0, -0.95, 1.1, 0.6)
    return Pkg("TI_DDC0006A", "TI DDC0006A SOT-23-THIN 6, 0.95 mm pitch (TPS3700); TI drawing 4214841/E "
               "(MPDS124I) example board layout and stencil", (1.75, 3.05), tuple(p), ("", ()), (), ())


PACKAGES = (rvf0040a(), drc0010j(), slc1175(), dml0010a(), dbv0006a(), ddc0006a())


def footprint(k: Pkg) -> str:
    seq = iter(range(10_000))

    def _u() -> str:
        return str(uuid.uuid5(uuid.NAMESPACE_URL, f"dramtester/{k.name}/{next(seq)}"))

    bw, bh = k.body
    ext_x = max(abs(x) + w / 2 for _, x, _, w, _ in k.pads + k.strips)
    ext_y = max(abs(y) + h / 2 for _, _, y, _, h in k.pads + k.strips)
    cx, cy = max(ext_x, bw / 2) + 0.25, max(ext_y, bh / 2) + 0.25
    eff = "(effects (font (size 0.8 0.8) (thickness 0.12)))"
    L = [f'(footprint "{k.name}"', '  (version 20240108) (generator "gen_ic_footprints.py")',
         '  (layer "F.Cu")', f'  (descr "{k.descr}")', '  (attr smd)',
         f'  (fp_text reference "REF**" (at 0 {-cy - 0.8}) (layer "F.SilkS") (uuid "{_u()}") {eff})',
         f'  (fp_text value "{k.name}" (at 0 {cy + 0.8}) (layer "F.Fab") (uuid "{_u()}") {eff})',
         f'  (fp_rect (start {-bw / 2} {-bh / 2}) (end {bw / 2} {bh / 2}) (stroke (width 0.1) (type solid))'
         f' (fill none) (layer "F.Fab") (uuid "{_u()}"))',
         f'  (fp_rect (start {-cx} {-cy}) (end {cx} {cy}) (stroke (width 0.05) (type solid))'
         f' (fill none) (layer "F.CrtYd") (uuid "{_u()}"))']
    # silk: corner marks outside the body, pin-1 dot off the first pad
    sx, sy = bw / 2 + 0.12, bh / 2 + 0.12
    for ax, ay in ((-1, -1), (1, -1), (1, 1), (-1, 1)):
        L.append(f'  (fp_line (start {ax * sx} {ay * sy}) (end {ax * (sx - 0.4)} {ay * sy})'
                 f' (stroke (width 0.12) (type solid)) (layer "F.SilkS") (uuid "{_u()}"))')
        L.append(f'  (fp_line (start {ax * sx} {ay * sy}) (end {ax * sx} {ay * (sy - 0.4)})'
                 f' (stroke (width 0.12) (type solid)) (layer "F.SilkS") (uuid "{_u()}"))')
    _, x1, y1, w1, _ = k.pads[0]
    L.append(f'  (fp_circle (center {round(x1 - w1 / 2 - 0.35, 3)} {y1}) (end {round(x1 - w1 / 2 - 0.25, 3)} {y1})'
             f' (stroke (width 0.1) (type solid)) (fill solid) (layer "F.SilkS") (uuid "{_u()}"))')
    inset = f" (solder_mask_margin {-SMD_INSET}) (solder_paste_margin {-SMD_INSET})"
    for n, x, y, w, h in k.pads:
        shape = f"roundrect (at {x} {y}) (size {w} {h})" if min(w, h) < 1 else f"rect (at {x} {y}) (size {w} {h})"
        rr = f" (roundrect_rratio {round(0.05 / min(w, h), 4)})" if min(w, h) < 1 else ""
        L.append(f'  (pad "{n}" smd {shape} (layers "F.Cu" "F.Paste" "F.Mask"){rr}'
                 f'{inset if n in k.smd else ""} (uuid "{_u()}"))')
    for n, x, y, w, h in k.strips:
        L.append(f'  (pad "{n}" smd rect (at {x} {y}) (size {w} {h}) (layers "F.Cu" "F.Mask")'
                 f' (solder_mask_margin {-SMD_INSET}) (uuid "{_u()}"))')
    num, rects = k.epad
    for x, y, w, h in rects:      # (none for parts without a thermal pad)
        L.append(f'  (pad "{num}" smd rect (at {x} {y}) (size {w} {h}) (layers "F.Cu" "F.Mask")'
                 f'{f" (solder_mask_margin {-SMD_INSET})" if k.epad_smd else ""} (zone_connect 2) (uuid "{_u()}"))')
    for x, y, w, h in k.paste:
        L.append(f'  (pad "" smd roundrect (at {x} {y}) (size {w} {h}) (layers "F.Paste")'
                 f' (roundrect_rratio {round(0.05 / min(w, h), 4)}) (uuid "{_u()}"))')
    for x, y in k.vias:
        L.append(f'  (pad "{num}" thru_hole circle (at {x} {y}) (size {VIA_PAD} {VIA_PAD}) (drill {VIA_DRILL})'
                 f' (layers "*.Cu") (zone_connect 2) (uuid "{_u()}"))')
    L.append(")")
    return "\n".join(L) + "\n"


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    for old in OUT.glob("*.kicad_mod"):
        old.unlink()
    for k in PACKAGES:
        (OUT / f"{k.name}.kicad_mod").write_text(footprint(k))
        print(f"{k.name}: {len(k.pads)} pads + thermal {k.epad[0] or '-'} ({len(k.epad[1])} rects, "
              f"{len(k.vias)} vias, {len(k.paste)} paste windows)")
    print(f"wrote {len(PACKAGES)} footprints in {OUT}")


if __name__ == "__main__":
    main()
