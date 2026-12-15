#!/usr/bin/env python3
"""TASK-004: KiCad footprints for the 240-pin DDR3 and DDR2 vertical THT sockets.

Every dimension is from the TE customer drawing's "Recommended PCB layout"
(sheet 3), cited per constant below:

    DDR3  TE 1-1932000-0  drawing C-1932000 rev H7  (2.67 mm tail, 1.6 mm PCB)
    DDR2  TE 3-1489841-1  drawing C-1489841 rev B4  (2.67 mm tail, 1.6 mm PCB)

Origin: pin 1, on the connector centreline. +x runs from pin 1 to pin 120,
+y is towards the pin 1/2 rows (KiCad y points down, so the drawing's
"viewed from connector side" layout is reproduced as printed).

    python3 gen_dimm_footprints.py     # writes ../../kicad/lib/dramtester.pretty/

The output directory is generated; never hand-edit it.
"""
from __future__ import annotations

import uuid
from dataclasses import dataclass
from pathlib import Path

HERE = Path(__file__).resolve().parent
OUT = HERE.parent.parent / "kicad" / "lib" / "dramtester.pretty"

ROW_INNER = 0.95       # "0.95" rows either side of the centreline
ROW_OUTER = 2.85       # "2.85"
DRILL = 0.70           # "240X 0.70 +/-0.08", finished hole (note 3/4)
PAD = 1.00             # 0.15 max annular ring (note 3/4): 0.70 + 2 x 0.15
PEG_X = (-7.50, 130.50)  # DDR3: 57.00 and 81.00 from the key; DDR2: 73.00 and 65.00
PEG_D = 2.45           # "2X 2.45 +/-0.05", non-plated (DDR2 note 3)
SLOT_W, SLOT_H = 1.80, 2.45   # "1.80 +/-0.05" x "2.45" key-peg slot, R full
BODY_X = (-9.50, 132.50)      # "142.00 MAX PCB FOOTPRINT", 2.00 beyond each peg
BODY_HALF_Y = 7.75 / 2        # "7.75 MAX" keep-out height
EXTRACTOR = 11.50             # "2X 11.50" extractor shadow beyond each end
EXTRACTOR_MAX_H = 6.85        # max component height in the shadow area


@dataclass(frozen=True)
class Socket:
    name: str
    part: str
    drawing: str
    split: int        # last pin before the key (48 DDR3, 64 DDR2)
    description: str

    @property
    def key_x(self) -> float:
        return self.split - 1 + 2.50     # "2.50" from the last pin before the key


SOCKETS = (
    Socket("DIMM-240_DDR3_TE_1-1932000-0", "TE 1-1932000-0", "C-1932000 rev H7", 48,
           "240-pin DDR3 DIMM socket, vertical, through-hole, 2.67 mm tail for 1.6 mm PCB"),
    Socket("DIMM-240_DDR2_TE_3-1489841-1", "TE 3-1489841-1", "C-1489841 rev B4", 64,
           "240-pin DDR2 DIMM socket, vertical, through-hole, 2.67 mm tail for 1.6 mm PCB"),
)


def pin_xy(s: Socket, pin: int) -> tuple[float, float]:
    """Hole centre of a module pin. Pins 1-120 are the module front, 121-240 the back;
    pin n+120 sits on the same x as pin n. Front: odd inner, even outer (pin 1 at
    -0.95, pin 2 at -2.85 on the drawing); back: odd outer, even inner."""
    k = pin if pin <= 120 else pin - 120
    x = (k - 1) + (4.0 if k > s.split else 0.0)   # 5.00 across the key, 1.00 pitch else
    odd = k % 2 == 1
    if pin <= 120:
        y = ROW_INNER if odd else ROW_OUTER
    else:
        y = -ROW_OUTER if odd else -ROW_INNER
    return round(x, 3), y


def footprint(s: Socket) -> str:
    seq = iter(range(10_000))

    def _u() -> str:   # deterministic per footprint, so regeneration gives no diff
        return str(uuid.uuid5(uuid.NAMESPACE_URL, f"dramtester/{s.name}/{next(seq)}"))

    x0, x1 = BODY_X
    hy = BODY_HALF_Y
    L = [f'(footprint "{s.name}"',
         '  (version 20240108) (generator "gen_dimm_footprints.py")',
         '  (layer "F.Cu")',
         f'  (descr "{s.description}. {s.part}, drawing {s.drawing}, recommended PCB layout. '
         f'Extractor shadow {EXTRACTOR} mm each end: components {EXTRACTOR_MAX_H} mm max.")',
         '  (tags "DIMM DDR socket 240 THT vertical")',
         '  (attr through_hole)',
         f'  (fp_text reference "REF**" (at {x0} {-hy - 1.2}) (layer "F.SilkS") (uuid "{_u()}")'
         ' (effects (font (size 1 1) (thickness 0.15)) (justify left)))',
         f'  (fp_text value "{s.name}" (at {x0} {hy + 1.2}) (layer "F.Fab") (uuid "{_u()}")'
         ' (effects (font (size 1 1) (thickness 0.15)) (justify left)))',
         f'  (fp_text user "${{REFERENCE}}" (at {s.key_x} 0) (layer "F.Fab") (uuid "{_u()}")'
         ' (effects (font (size 1 1) (thickness 0.15))))']

    def rect(layer: str, xa: float, ya: float, xb: float, yb: float, w: float) -> None:
        L.append(f'  (fp_rect (start {xa} {ya}) (end {xb} {yb}) (stroke (width {w}) (type solid))'
                 f' (fill none) (layer "{layer}") (uuid "{_u()}"))')

    rect("F.Fab", x0, -hy, x1, hy, 0.10)
    rect("F.SilkS", x0 - 0.12, -hy - 0.12, x1 + 0.12, hy + 0.12, 0.12)
    rect("F.CrtYd", x0 - 0.25, -hy - 0.25, x1 + 0.25, hy + 0.25, 0.05)
    for xa, xb in ((x0 - EXTRACTOR, x0), (x1, x1 + EXTRACTOR)):
        rect("Cmts.User", xa, -hy, xb, hy, 0.10)
    L.append(f'  (fp_text user "extractor shadow, {EXTRACTOR_MAX_H} mm max" (at {x0 - EXTRACTOR / 2} {hy + 2.8})'
             f' (layer "Cmts.User") (uuid "{_u()}") (effects (font (size 0.8 0.8) (thickness 0.12))))')
    # pin-1 marker on silk, outside the pad, below the outer row
    L.append(f'  (fp_circle (center -1.2 {ROW_OUTER + 0.2}) (end -1.0 {ROW_OUTER + 0.2})'
             f' (stroke (width 0.12) (type solid)) (fill solid) (layer "F.SilkS") (uuid "{_u()}"))')
    for pin in range(1, 241):
        x, y = pin_xy(s, pin)
        shape = "rect" if pin == 1 else "circle"
        L.append(f'  (pad "{pin}" thru_hole {shape} (at {x} {y}) (size {PAD} {PAD}) (drill {DRILL})'
                 f' (layers "*.Cu" "*.Mask") (uuid "{_u()}"))')
    for x in PEG_X:
        L.append(f'  (pad "" np_thru_hole circle (at {x} 0) (size {PEG_D} {PEG_D}) (drill {PEG_D})'
                 f' (layers "*.Cu" "*.Mask") (uuid "{_u()}"))')
    L.append(f'  (pad "" np_thru_hole oval (at {s.key_x} 0) (size {SLOT_W} {SLOT_H})'
             f' (drill oval {SLOT_W} {SLOT_H}) (layers "*.Cu" "*.Mask") (uuid "{_u()}"))')
    L.append(")")
    return "\n".join(L) + "\n"


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    for old in OUT.glob("*.kicad_mod"):
        old.unlink()
    for s in SOCKETS:
        (OUT / f"{s.name}.kicad_mod").write_text(footprint(s))
        print(f"{s.name}: pins 1-{s.split} | key x={s.key_x} | pins {s.split + 1}-120;"
              f" pin 120 at x={pin_xy(s, 120)[0]}")
    print(f"wrote {len(SOCKETS)} footprints in {OUT}")


if __name__ == "__main__":
    main()
