#!/usr/bin/env python3
"""TASK-004: KiCad symbols for the 240-pin DDR3 and DDR2 sockets.

Pin numbers and names come from socket_nets.csv (the merged, typo-checked
pinout that build_pin_map.py writes), never retyped. Three units per socket:

    A  data: DQ, CB, DQS byte lanes (lane n = DQ8n..8n+7, DQSn, DQS(n+9))
    B  command, address, control, clocks, SPD
    C  power: VDD/VDDQ/VTT/VREF on the left, VSS on the right

    python3 gen_dimm_symbols.py     # writes ../../kicad/lib/dramtester.kicad_sym

The output is generated; never hand-edit it. check_dimm_symbols.py reads it
back and compares every pin with socket_nets.csv.
"""
from __future__ import annotations

import csv
import re
from pathlib import Path

import gen_dimm_footprints as fp

HERE = Path(__file__).resolve().parent
OUT = HERE.parent.parent / "kicad" / "lib" / "dramtester.kicad_sym"
GRID = 2.54
PIN_LEN = 3.81
BODY_W = 30.48

FOOTPRINT = {"DDR3": fp.SOCKETS[0], "DDR2": fp.SOCKETS[1]}


def socket_pins(gen: str) -> dict[int, str]:
    pins = {int(r["pin"]): r["signal"] for r in csv.DictReader(open(HERE / "socket_nets.csv"))
            if r["socket"] == gen}
    if sorted(pins) != list(range(1, 241)):
        raise SystemExit(f"{gen}: socket_nets.csv does not have pins 1-240 exactly once")
    return pins


def _num(name: str) -> int:
    m = re.search(r"\d+", name)
    return int(m.group()) if m else -1


def is_power(name: str) -> bool:
    return bool(re.fullmatch(r"V(DD|DDQ|DDSPD|SS|TT|REF\w*)", name))


def lane(name: str) -> int | None:
    """Byte lane of a data-unit pin (8 = the ECC lane), else None."""
    m = re.fullmatch(r"(DQ|CB|DQS)(\d+)(_[tc])?", name)
    if not m:
        return None
    kind, n = m.group(1), int(m.group(2))
    if kind == "DQ":
        return n // 8
    if kind == "CB":
        return 8
    return n if n < 9 else n - 9


def data_key(name: str) -> tuple:
    m = re.fullmatch(r"(DQ|CB|DQS)(\d+)(_[tc])?", name)
    kind, n, tc = m.group(1), int(m.group(2)), m.group(3) or ""
    return (lane(name), {"DQ": 0, "CB": 0, "DQS": 1}[kind], n, tc != "_t")


CTRL_ORDER = ("CK", "A", "BA", "RAS_n", "CAS_n", "WE_n", "CS", "CKE", "ODT", "PAR",
              "ALERT_n", "EVENT_n", "RESET_n", "SA", "SCL", "SDA", "NC")


def ctrl_key(name: str) -> tuple:
    base = re.sub(r"\d+", "", name.split("/")[0]).replace("_t", "").replace("_c", "")
    base = {"CS_n": "CS"}.get(base, base)
    group = CTRL_ORDER.index(base) if base in CTRL_ORDER else len(CTRL_ORDER)
    return (group, _num(name), name.endswith("_c"), name)


def split_units(pins: dict[int, str]) -> dict[int, tuple[list, list]]:
    """unit -> (left column, right column), each a list of (pin, name)."""
    data = sorted(((p, n) for p, n in pins.items() if lane(n) is not None), key=lambda t: data_key(t[1]))
    power = [(p, n) for p, n in pins.items() if is_power(n)]
    ctrl = sorted(((p, n) for p, n in pins.items() if lane(n) is None and not is_power(n)),
                  key=lambda t: ctrl_key(t[1]))
    left_data = [t for t in data if lane(t[1]) < 4]
    right_data = [t for t in data if lane(t[1]) >= 4]
    half = (len(ctrl) + 1) // 2
    vss = sorted((t for t in power if t[1] == "VSS"), key=lambda t: t[0])
    supplies = sorted((t for t in power if t[1] != "VSS"), key=lambda t: (t[1], t[0]))
    return {1: (left_data, right_data), 2: (ctrl[:half], ctrl[half:]), 3: (supplies, vss)}


def _pin(p: int, name: str, x: float, y: float, rot: int) -> str:
    etype = "no_connect" if name.startswith("NC") else "passive"
    style = "non_logic" if etype == "no_connect" else "line"
    return (f'      (pin {etype} {style} (at {x:g} {y:g} {rot}) (length {PIN_LEN})\n'
            f'        (name "{name}" (effects (font (size 1.27 1.27))))\n'
            f'        (number "{p}" (effects (font (size 1.27 1.27)))))')


def _rows(col: list) -> list[float | None]:
    """y per entry, with a one-grid gap between groups (byte lanes / signal kinds)."""
    ys, y, prev = [], 0.0, None
    for _, n in col:
        g = lane(n) if lane(n) is not None else ctrl_key(n)[0] if not is_power(n) else n
        if prev is not None and g != prev:
            y -= GRID
        ys.append(y)
        y -= GRID
        prev = g
    return ys


def symbol(gen: str) -> str:
    s = FOOTPRINT[gen]
    sym = f"DIMM-240_{gen}"
    units = split_units(socket_pins(gen))
    out = [f'  (symbol "{sym}" (in_bom yes) (on_board yes)',
           f'    (property "Reference" "J" (at 0 {2 * GRID:g} 0) (effects (font (size 1.27 1.27)) (justify left)))',
           f'    (property "Value" "{sym}" (at 0 {3 * GRID:g} 0) (effects (font (size 1.27 1.27)) (justify left)))',
           f'    (property "Footprint" "dramtester:{s.name}" (at 0 0 0) (effects (font (size 1.27 1.27)) hide))',
           f'    (property "Datasheet" "TE customer drawing {s.drawing}" (at 0 0 0) (effects (font (size 1.27 1.27)) hide))',
           f'    (property "Description" "{s.description}. Pinout from socket_nets.csv." (at 0 0 0)'
           ' (effects (font (size 1.27 1.27)) hide))',
           f'    (property "MPN" "{s.part.split()[1]}" (at 0 0 0) (effects (font (size 1.27 1.27)) hide))',
           '    (property "Manufacturer" "TE Connectivity" (at 0 0 0) (effects (font (size 1.27 1.27)) hide))']
    for unit, (left, right) in units.items():
        yl, yr = _rows(left), _rows(right)
        bottom = min(yl + yr) - GRID
        body = [f'    (symbol "{sym}_{unit}_1"',
                f'      (rectangle (start {PIN_LEN:g} {GRID:g}) (end {PIN_LEN + BODY_W:g} {bottom:g})'
                ' (stroke (width 0.254) (type default)) (fill (type background)))']
        body += [_pin(p, n, 0, y, 0) for (p, n), y in zip(left, yl)]
        body += [_pin(p, n, 2 * PIN_LEN + BODY_W, y, 180) for (p, n), y in zip(right, yr)]
        out += body + ["    )"]
    return "\n".join(out + ["  )"])


# Board rails the Antmicro power library has no symbol for: name -> description
POWER = {"+2V5_AUX": "2.5 V auxiliary rail, always on (MPM54304 U20 output 4): DDR4 VPP and DDR4 VDDSPD"}


def power_symbol(name: str, desc: str) -> str:
    """A global power-net symbol drawn like Antmicro's +3V3 (arrow up, pin at the origin)."""
    eff = "(effects (font (size 1.27 1.27)) hide)"
    line = "(stroke (width 0) (type default)) (fill (type none))"
    return "\n".join([
        f'  (symbol "{name}" (power) (pin_names (offset 0) hide) (in_bom yes) (on_board yes)',
        f'    (property "Reference" "#PWR" (at 0 -3.81 0) {eff})',
        f'    (property "Value" "{name}" (at 0 3.556 0) (effects (font (size 1.27 1.27))))',
        f'    (property "Footprint" "" (at 0 0 0) {eff})',
        f'    (property "Datasheet" "" (at 0 0 0) {eff})',
        f'    (property "Description" "Power symbol: {desc}" (at 0 0 0) {eff})',
        f'    (symbol "{name}_0_1"',
        f'      (polyline (pts (xy -0.762 1.27) (xy 0 2.54)) {line})',
        f'      (polyline (pts (xy 0 0) (xy 0 2.54)) {line})',
        f'      (polyline (pts (xy 0 2.54) (xy 0.762 1.27)) {line}))',
        f'    (symbol "{name}_1_1"',
        f'      (pin power_in line (at 0 0 90) (length 0) hide',
        f'        (name "{name}" (effects (font (size 1.27 1.27))))',
        '        (number "1" (effects (font (size 1.27 1.27))))))',
        '  )'])


def main() -> None:
    lib = ['(kicad_symbol_lib (version 20231120) (generator "gen_dimm_symbols.py")']
    lib += [symbol(g) for g in FOOTPRINT]
    lib += [power_symbol(n, d) for n, d in POWER.items()]
    OUT.write_text("\n".join(lib + [")"]) + "\n")
    for g in FOOTPRINT:
        u = split_units(socket_pins(g))
        print(g, {k: (len(a), len(b)) for k, (a, b) in u.items()})
    print(f"wrote {OUT}")


if __name__ == "__main__":
    main()
