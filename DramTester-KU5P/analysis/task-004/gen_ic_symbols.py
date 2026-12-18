#!/usr/bin/env python3
"""TASK-004: symbols for the power ICs, pins from the TI data-sheet pin tables.

    TPS546B24A  SLUSE15A section 5, Figure 5-1 and Pin Functions (40 pins + thermal pad 41 = PGND)
    TPS51200    SLUS812E Table 4-1 (10 pins + thermal pad 11 = PGND)
    TPS22990    SLVSDK1C section 6, Pin Functions (10 pins + thermal pad 11 = VIN)
    TPS22918    SLVSD76C section 5, Pin Functions (DBV, 6 pins)
    TPS3700     SBVS187G section 5, Pin Functions (DDC column, 6 pins); footprint TI_DDC0006A from TI's
                package drawing MPDS124I (the data sheet carries no mechanical pages)

Writes ../../kicad/lib/dramtester_ic.kicad_sym; check_ic_symbols.py compares
every pin with the data-sheet text and the footprint pads.

    python3 gen_ic_symbols.py
"""
from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

OUT = Path(__file__).resolve().parents[2] / "kicad" / "lib" / "dramtester_ic.kicad_sym"
G = 2.54
PIN_LEN = 5.08


@dataclass(frozen=True)
class Ic:
    name: str
    footprint: str
    datasheet: str
    mpn: str
    descr: str
    left: tuple[tuple[str, str, str], ...]    # (number, name, electrical type), top to bottom
    right: tuple[tuple[str, str, str], ...]
    manufacturer: str = "Texas Instruments"
    ref: str = "U"
    width: float = 30.48


def _stack(name: str, nums, etype: str) -> list[tuple[str, str, str]]:
    return [(str(n), name, etype) for n in nums]


TPS546B24A = Ic(
    "TPS546B24A", "dramtester_ic:TI_RVF0040A", "https://www.ti.com/lit/ds/symlink/tps546b24a.pdf",
    "TPS546B24ARVFR", "20 A PMBus buck converter, 2.95-18 V in, 0.25-5.5 V out (SLUSE15A)",
    left=tuple(_stack("PVIN", range(21, 26), "power_in") + [
        ("26", "AVIN", "power_in"), ("27", "EN/UVLO", "input"), ("", "", ""),
        ("3", "PMB_CLK", "input"), ("2", "PMB_DATA", "bidirectional"), ("6", "SMB_ALRT", "open_collector"),
        ("1", "PGD/RST_B", "open_collector"), ("", "", ""),
        ("32", "MSEL1", "input"), ("29", "MSEL2", "input"), ("30", "VSEL", "input"), ("31", "ADRSEL", "input"),
        ("", "", ""), ("38", "SYNC", "bidirectional"), ("35", "VSHARE", "bidirectional"),
        ("39", "BCX_CLK", "bidirectional"), ("40", "BCX_DAT", "bidirectional")]),
    right=tuple([("7", "BOOT", "passive")] + _stack("SW", range(8, 13), "passive") + [
        ("", "", ""), ("33", "VOSNS", "input"), ("34", "GOSNS/SLAVE", "input"), ("", "", ""),
        ("28", "VDD5", "power_out"), ("4", "BP1V5", "power_out"), ("5", "DRTN", "passive"), ("", "", ""),
        ("37", "AGND", "power_in"), ("36", "NC", "passive")] + _stack("PGND", list(range(13, 21)) + [41], "power_in")),
)

TPS51200 = Ic(
    "TPS51200", "dramtester_ic:TI_DRC0010J", "https://www.ti.com/lit/ds/symlink/tps51200.pdf",
    "TPS51200DRCR", "Sink/source DDR termination regulator, VTT and buffered REFOUT (SLUS812E)",
    left=(("10", "VIN", "power_in"), ("2", "VLDOIN", "power_in"), ("1", "REFIN", "input"),
          ("7", "EN", "input"), ("", "", ""), ("8", "GND", "power_in"), ("4", "PGND", "power_in"),
          ("11", "PGND", "power_in")),
    right=(("3", "VO", "power_out"), ("5", "VOSNS", "input"), ("6", "REFOUT", "output"),
           ("9", "PGOOD", "open_collector")),
)

SLC1175_301 = Ic(
    "SLC1175-301ME", "dramtester_ic:Coilcraft_SLC1175", "https://www.coilcraft.com/en-us/products/power/shielded-inductors/ferrite-drum/slc/slc1175/",
    "SLC1175-301MEC", "300 nH 0.24 mOhm shielded power inductor, Isat 27 A (10 % drop), Irms 58 A (20 C rise) (Document 838-1)",
    left=(("1", "1", "passive"),), right=(("2", "2", "passive"),), manufacturer="Coilcraft", ref="L", width=7.62)

TPS22990 = Ic(
    "TPS22990", "dramtester_ic:TI_DML0010A", "https://www.ti.com/lit/ds/symlink/tps22990.pdf",
    "TPS22990DMLR", "10 A 3.9 mOhm load switch, VIN 0.6 V-VBIAS, adjustable rise time, PG, quick discharge (SLVSDK1C)",
    left=(("3", "VIN", "power_in"), ("11", "VIN", "power_in"), ("4", "VBIAS", "power_in"), ("5", "ON", "input"),
          ("1", "CT", "passive"), ("2", "NC", "no_connect")),
    right=(("8", "VOUT", "power_out"), ("9", "VOUT", "power_out"), ("10", "VOUT", "power_out"),
           ("7", "PG", "open_collector"), ("6", "GND", "power_in")),
)

TPS22918 = Ic(
    "TPS22918", "dramtester_ic:TI_DBV0006A", "https://www.ti.com/lit/ds/symlink/tps22918.pdf",
    "TPS22918DBVR", "2 A 52 mOhm load switch, VIN 1-5.5 V, adjustable rise time and quick discharge (SLVSD76C)",
    left=(("1", "VIN", "power_in"), ("3", "ON", "input"), ("4", "CT", "passive")),
    right=(("6", "VOUT", "power_out"), ("5", "QOD", "passive"), ("2", "GND", "power_in")),
    width=20.32,
)

TPS3700 = Ic(
    "TPS3700", "dramtester_ic:TI_DDC0006A", "https://www.ti.com/lit/ds/symlink/tps3700.pdf",
    "TPS3700DDCR", "Window comparator, 400 mV reference 1 %, open-drain over/undervoltage outputs (SBVS187G)",
    left=(("5", "VDD", "power_in"), ("3", "INA+", "input"), ("4", "INB-", "input"), ("2", "GND", "power_in")),
    right=(("1", "OUTA", "open_collector"), ("6", "OUTB", "open_collector")),
    width=20.32,
)

ICS = (TPS546B24A, TPS51200, SLC1175_301, TPS22990, TPS22918, TPS3700)


def _pin(num: str, name: str, etype: str, x: float, y: float, rot: int, hidden: bool) -> str:
    hide = " hide" if hidden else ""
    return (f'      (pin {etype} line (at {x:g} {y:g} {rot}) (length {PIN_LEN}){hide}\n'
            f'        (name "{name}" (effects (font (size 1.27 1.27))))\n'
            f'        (number "{num}" (effects (font (size 1.27 1.27)))))')


def layout(col: tuple) -> list[tuple[str, str, str, float]]:
    """(number, name, type, y) per pin; a blank entry is a one-row gap, and a pin with the
    name of the pin above it is stacked on the same point (same net, one wire)."""
    out, r, prev = [], 0, None
    for num, name, etype in col:
        if not num:
            r, prev = r + 1, None
            continue
        if prev and prev[0] == name:
            out.append((num, name, etype, prev[1]))
            continue
        y = -r * G
        out.append((num, name, etype, y))
        r, prev = r + 1, (name, y)
    return out


def symbol(ic: Ic) -> str:
    left, right = layout(ic.left), layout(ic.right)
    w = ic.width
    top, bottom = G, min(p[3] for p in left + right) - G
    eff = "(effects (font (size 1.27 1.27)) hide)"
    out = [f'  (symbol "{ic.name}" (pin_names (offset 1.016)) (in_bom yes) (on_board yes)',
           f'    (property "Reference" "{ic.ref}" (at {PIN_LEN:g} {top + G:g} 0) (effects (font (size 1.27 1.27)) (justify left)))',
           f'    (property "Value" "{ic.name}" (at {PIN_LEN:g} {bottom - G:g} 0) (effects (font (size 1.27 1.27)) (justify left)))',
           f'    (property "Footprint" "{ic.footprint}" (at 0 0 0) {eff})',
           f'    (property "Datasheet" "{ic.datasheet}" (at 0 0 0) {eff})',
           f'    (property "Description" "{ic.descr}" (at 0 0 0) {eff})',
           f'    (property "MPN" "{ic.mpn}" (at 0 0 0) {eff})',
           f'    (property "Manufacturer" "{ic.manufacturer}" (at 0 0 0) {eff})',
           f'    (symbol "{ic.name}_1_1"',
           f'      (rectangle (start {PIN_LEN:g} {top:g}) (end {PIN_LEN + w:g} {bottom:g})'
           ' (stroke (width 0.254) (type default)) (fill (type background)))']
    for col, x, rot in ((left, 0.0, 0), (right, 2 * PIN_LEN + w, 180)):
        out += [_pin(num, name, etype, x, y, rot, False) for num, name, etype, y in col]
    out += ["    )", "  )"]
    return "\n".join(out)


# 1 % 0402 resistors not in Antmicro's library: their R_10k_0402 symbol (Apache-2.0) with the value
# and the Bourns CR0402-FX part number changed. Part-number code = 3 significant digits + multiplier,
# as Antmicro's own entries use it (4k99 = 4991, 12k1 = 1212, 60k4 = 6042).
RESISTORS = {"7k15": ("7.15 kohm", "7151"), "4k64": ("4.64 kohm", "4641"),
             "17k8": ("17.8 kohm", "1782"), "26k1": ("26.1 kohm", "2612")}


def resistor(name: str, text: str, code: str) -> str:
    import re
    from gen_socket_sheets import board_symbol
    b = board_symbol("antmicroResistors0402:R_10k_0402")
    new = f"R_{name}_0402"
    b = b.replace('(symbol "antmicroResistors0402:R_10k_0402"', f'(symbol "{new}"', 1)
    b = b.replace("R_10k_0402_", f"{new}_").replace('"R_10k_0402"', f'"{new}"')
    b = b.replace("10 kohm", text).replace("CR0402-FX-1002GLF", f"CR0402-FX-{code}GLF")
    b = re.sub(r'\(property "Val" "10k"', f'(property "Val" "{name}"', b)
    return "  " + b


# Ceramic capacitors not in Antmicro's library: their C_100n_0402 symbol (Apache-2.0, Murata
# GRM155R61H104KE14D) with value, dielectric and Murata part number changed.
CAPACITORS = {"1n": ("1000 pF", "1n", "X7R", "GRM155R71H102KA01D")}


def capacitor(name: str, text: str, val: str, diel: str, mpn: str) -> str:
    import re
    from gen_socket_sheets import board_symbol
    b = board_symbol("antmicroCapacitors0402:C_100n_0402")
    new = f"C_{name}_0402"
    b = b.replace('(symbol "antmicroCapacitors0402:C_100n_0402"', f'(symbol "{new}"', 1)
    b = b.replace("C_100n_0402_", f"{new}_").replace('"C_100n_0402"', f'"{new}"')
    b = b.replace("GRM155R61H104KE14", mpn[:-1]).replace("0.1 µF", text).replace(", X5R,", f", {diel},")
    b = re.sub(r'\(property "Val" "100n"', f'(property "Val" "{val}"', b)
    b = re.sub(r'\(property "Dielectric" "X5R"', f'(property "Dielectric" "{diel}"', b)
    return "  " + b


# 0.1 % 0402 thin-film resistors for the interlock's window dividers: Antmicro's R_3k4_0402 symbol
# (Apache-2.0, Yageo RT0402BRD073K4L, thin film 0.1 %) with the value and the Yageo code changed
# (RT0402BRD07 + value + L, as in Antmicro's entry). E192 values.
PRECISION = {"37k": "37 kohm", "1k2": "1.2 kohm", "10k2": "10.2 kohm", "45k9": "45.9 kohm",
             "3k97": "3.97 kohm", "16k9": "16.9 kohm", "28k": "28 kohm", "1k43": "1.43 kohm",
             "13k7": "13.7 kohm", "34k": "34 kohm", "1k78": "1.78 kohm", "19k1": "19.1 kohm"}


def precision(name: str, text: str) -> str:
    import re
    from gen_socket_sheets import board_symbol
    b = board_symbol("antmicroResistors0402:R_3k4_0402")
    new = f"R_{name}_0402"
    b = b.replace('(symbol "antmicroResistors0402:R_3k4_0402"', f'(symbol "{new}"', 1)
    b = b.replace("R_3k4_0402_", f"{new}_").replace('"R_3k4_0402"', f'"{new}"')
    b = b.replace("3.4 kohm", text).replace("RT0402BRD073K4L", f"RT0402BRD07{name.upper()}L")
    b = re.sub(r'\(property "Val" "3k4"', f'(property "Val" "{name}"', b)
    if f"RT0402BRD07{name.upper()}L" not in b or text not in b:
        raise SystemExit(f"{new}: clone did not take")
    return "  " + b


# The TPS546B24A switch-node snubber resistor (SLUSE15A 8.2.2.8: 1 ohm, "power rating ... larger than
# the power dissipation ... with sufficient margin"). It dissipates about C * V^2 * f = 1 nF * (12 V)^2
# * 650 kHz = 94 mW, so TI's 0.125 W 0805 has too little margin. Panasonic ERJ-P6WJ1R0V: 1 ohm 5 %,
# 0.5 W, 0805 anti-surge thick film (ERJ-P6W series; the part listing, the Datasheet field below,
# was checked 2026-12-17). Antmicro's R_0R002_0805 symbol (Apache-2.0, footprint
# R_0805_2012Metric) with the part changed.
SNUBBER_R = ("R_1R_0805", "1R", "5%", "ERJ-P6WJ1R0V", "Panasonic",
             "Anti-surge thick film chip resistor 1 ohm 5 % 0.5 W 0805",
             "https://www.futureelectronics.com/p/passives--resistors--fixed-resistors/erj-p6wj1r0v-panasonic-7091524")


def snubber_resistor() -> str:
    import re
    from gen_socket_sheets import board_symbol
    new, val, tol, mpn, mfr, descr, ds = SNUBBER_R
    old = "antmicroResistorsmisc:R_0R002_0805"
    b = board_symbol(old)
    b = b.replace(f'(symbol "{old}"', f'(symbol "{new}"', 1)
    b = b.replace("R_0R002_0805_", f"{new}_").replace('"R_0R002_0805"', f'"{new}"')
    b = b.replace("PA0805FRE470R002L", mpn).replace('"YAGEO"', f'"{mfr}"')
    b = re.sub(r'\(property "Description" "[^"]*"', f'(property "Description" "{descr}"', b)
    b = re.sub(r'\(property "Datasheet" "[^"]*"', f'(property "Datasheet" "{ds}"', b)
    b = re.sub(r'\(property "Val" "0R002"', f'(property "Val" "{val}"', b)
    b = re.sub(r'\(property "Tolerance" "[^"]*"', f'(property "Tolerance" "{tol}"', b)
    if mpn not in b or f'"{new}"' not in b or "0R002" in b or f'"Tolerance" "{tol}"' not in b:
        raise SystemExit(f"{new}: clone did not take")
    return "  " + b


def main() -> None:
    lib = ['(kicad_symbol_lib (version 20231120) (generator "gen_ic_symbols.py")']
    lib += [symbol(ic) for ic in ICS]
    lib += [resistor(n, txt, code) for n, (txt, code) in RESISTORS.items()]
    lib += [capacitor(n, *v) for n, v in CAPACITORS.items()]
    lib += [precision(n, txt) for n, txt in PRECISION.items()]
    lib += [snubber_resistor()]
    OUT.write_text("\n".join(lib + [")"]) + "\n")
    for ic in ICS:
        print(f"{ic.name}: {sum(1 for p in ic.left + ic.right if p[0])} pins")
    print(f"wrote {OUT}")


if __name__ == "__main__":
    main()
