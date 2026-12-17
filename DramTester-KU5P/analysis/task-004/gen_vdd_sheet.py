#!/usr/bin/env python3
"""TASK-004: the DIMM VDD regulator sheet (TPS546B24A), a child of Antmicro's Supply sheet.

One TPS546B24A makes VDD_DIMM (1.2-1.8 V, 8.0 A worst case) from VDC (12 V), the
rail the per-socket load switches share. Values, all from SLUSE15A:

    straps   VSEL 7.15k/4.64k: boot 1.2 V, VOUT_SCALE_LOOP 0.25 (1-3 V)       Tables 7-12/13
             ADRSEL 10.0k to AGND: PMBus 0x14, SYNC auto                       Tables 7-14/15
             MSEL2 10.0k to AGND: stand-alone, OC 15/19 A, TON_RISE 3 ms       Tables 7-10/11
             MSEL1 17.8k/26.1k: 650 kHz, compensation 9 (I 3, V 4)             Tables 7-8/9
    power    TI's 12 V example (section 8.2): SLC1175-301ME 300 nH; out 2 x 330 uF T520B +
             6 x 100 uF; in 4 x 22 uF 25 V + 3 x 10 nF; BOOT 100 nF; VDD5 4.7 uF; BP1V5 1 uF to
             DRTN; AVIN 10 ohm + 1 uF; SW snubber 1 ohm (0.5 W, 94 mW dissipated) + 1 nF  8.2.2.8
    pins     stand-alone per Table 7-5: BCX_CLK/DAT to PGND, VSHARE and SYNC open, GOSNS to ground
             at the regulation point; EN/UVLO on the sequencer's EN3 (the IO rails' enable)

Connects to the Supply sheet by sheet pins PWR.SCL, PWR.SDA (the power I2C bus) and EN3;
VDD_DIMM, VDD_DIMM_PG and VDD_DIMM_ALERT_n leave on global labels.

    python3 gen_vdd_sheet.py
"""
from __future__ import annotations

from gen_socket_sheets import (KICAD, LABEL_ROT, POWER_LIB, PROJECT, ROOT_UUID, U, _eff, any_symbol, global_label,
                               lib_pins, power_sym, rails_items, stub)
from gen_spd_sheet import placed, strip

GEN = KICAD / "generated" / "dimm-vdd.kicad_sch"
SUPPLY = KICAD / "supply.kicad_sch"
SUPPLY_UUID = "00000000-0000-0000-0000-000060225b0c"
SHEET_UUID = U("VDD", "sheet")
PATH = f"/{ROOT_UUID}/{SUPPLY_UUID}/{SHEET_UUID}"
PAGE = "23"
NS = "VDD"

IC = "dramtester_ic:TPS546B24A"
L = "dramtester_ic:SLC1175-301ME"
C22U = "antmicroCapacitorsmisc:C_22u_25V_0805"
C10N = "antmicroCapacitors0402:C_10n_0402"
C100N = "antmicroCapacitors0402:C_100n_0402"
C1U25 = "antmicroCapacitors0402:C_1u_25V_0402"
C1U = "antmicroCapacitors0402:C_1u_0402"
C4U7 = "antmicroCapacitors0402:C_4u7_25V_0402"
C100U = "antmicroCapacitorsmisc:C_100u_0805"
C330U = "antmicroCapacitorspol:C_Pol_330u_6.3V_KEMET-T520-B"
R10 = "antmicroResistors0402:R_10R_0402"
R10K = "antmicroResistors0402:R_10k_0402"

PWR, GL, LBL, HIER, NC = "pwr", "glabel", "label", "hier", "nc"
OUT = "VDD_DIMM"


def two(a: tuple, b: tuple) -> dict:
    return {"1": a, "2": b}


def parts() -> list[tuple[str, str, tuple[float, float], dict]]:
    ic = {**{str(n): (PWR, "VDC") for n in range(21, 26)},
          **{str(n): (PWR, "GND") for n in list(range(13, 21)) + [41, 36, 37, 34, 39, 40]},
          **{str(n): (LBL, "SW") for n in range(8, 13)},
          "26": (LBL, "AVIN"), "27": (HIER, "EN3"), "3": (HIER, "PWR.SCL"), "2": (HIER, "PWR.SDA"),
          "6": (GL, "VDD_DIMM_ALERT_n"), "1": (GL, "VDD_DIMM_PG"), "32": (LBL, "MSEL1"),
          "29": (LBL, "MSEL2"), "30": (LBL, "VSEL"), "31": (LBL, "ADRSEL"), "38": (NC, ""), "35": (NC, ""),
          "7": (LBL, "BOOT"), "33": (GL, OUT), "28": (LBL, "VDD5"), "4": (LBL, "BP1V5"), "5": (LBL, "DRTN")}
    out = [("U51", IC, (63.5, 50.8), ic), ("L11", L, (160.02, 45.72), two((LBL, "SW"), (GL, OUT))),
           # AVIN is fed through R267 only: the flag tells ERC the net is driven
           ("#FLG0951", "antmicropower:PWR_FLAG", (196.85, 101.6), {"1": (LBL, "AVIN")}),
           # VDD_DIMM leaves the regulator through L11 (passive): the flag marks it driven for the
           # load switches' VIN pins on the interlock sheet
           ("#FLG0952", "antmicropower:PWR_FLAG", (180.34, 88.9), {"1": (GL, OUT)})]
    col = []
    col += [(f"C{339 + i}", C22U, two((PWR, "VDC"), (PWR, "GND"))) for i in range(4)]
    col += [(f"C{343 + i}", C10N, two((PWR, "VDC"), (PWR, "GND"))) for i in range(3)]
    col += [("R267", R10, two((PWR, "VDC"), (LBL, "AVIN"))), ("C346", C1U25, two((LBL, "AVIN"), (PWR, "GND"))),
            ("C347", C100N, two((LBL, "BOOT"), (LBL, "SW"))), ("C348", C4U7, two((LBL, "VDD5"), (PWR, "GND"))),
            ("C349", C1U, two((LBL, "BP1V5"), (LBL, "DRTN")))]
    col += [(f"C{350 + i}", C100U, two((GL, OUT), (PWR, "GND"))) for i in range(6)]
    col += [(f"C{356 + i}", C330U, two((GL, OUT), (PWR, "GND"))) for i in range(2)]
    col += [("R268", "dramtester_ic:R_7k15_0402", two((LBL, "BP1V5"), (LBL, "VSEL"))),
            ("R269", "dramtester_ic:R_4k64_0402", two((LBL, "VSEL"), (PWR, "GND"))),
            ("R270", "dramtester_ic:R_17k8_0402", two((LBL, "BP1V5"), (LBL, "MSEL1"))),
            ("R271", "dramtester_ic:R_26k1_0402", two((LBL, "MSEL1"), (PWR, "GND"))),
            ("R272", R10K, two((LBL, "MSEL2"), (PWR, "GND"))),
            ("R273", R10K, two((LBL, "ADRSEL"), (PWR, "GND"))),
            ("R274", R10K, two((PWR, "+3V3"), (GL, "VDD_DIMM_PG"))),
            ("R275", R10K, two((PWR, "+3V3"), (GL, "VDD_DIMM_ALERT_n")))]
    # switch-node snubber, SW -> 1 ohm -> 1 nF -> PGND (SLUSE15A 8.2.2.8; DramTester-KU5P BUG-002)
    col += [("R323", "dramtester_ic:R_1R_0805", two((LBL, "SW"), (LBL, "SNUB"))),
            ("C397", "dramtester_ic:C_1n_0402", two((LBL, "SNUB"), (PWR, "GND")))]
    for i, (ref, lib, conn) in enumerate(col):          # passives in three columns right of the IC
        out.append((ref, lib, (215.9 + 50.8 * (i // 12), 30.48 + 10.16 * (i % 12)), conn))
    return out


def local_label(name: str, x: float, y: float, rot: int, uid: str) -> str:
    lrot, just = LABEL_ROT[rot]
    return f'  (label "{name}" (at {x:g} {y:g} {lrot}) {_eff(just + " bottom")} (uuid "{U(uid)}"))'


def hier_label(name: str, x: float, y: float, rot: int, uid: str) -> str:
    lrot, just = LABEL_ROT[rot]
    return (f'  (hierarchical_label "{name}" (shape input) (at {x:g} {y:g} {lrot}) {_eff(just)}'
            f' (uuid "{U(uid)}"))')


def build(plist: list, ns: str, path: str, title: str, generator: str, pwr_base: int,
          paper: str = "A3") -> tuple[str, list[str]]:
    """A generated child sheet from a parts list [(ref, lib_id, (X, Y), {pin: (kind, name)})]:
    each part placed at rotation 0 with a power symbol, label or no-connect on every pin.
    Returns the sheet text and its hierarchical label names. Shared by the VDD and VTT sheets."""
    syms = {lib: any_symbol(lib) for lib in sorted({p[1] for p in plist})}
    items, rails, hier, power, done = [], set(), [], [], set()
    for ref, lib, (X, Y), conn in plist:
        items.append(placed(ref, lib, syms[lib], X, Y, path, ns))
        pins = {n: (px, py, rot) for u in lib_pins(syms[lib]).values() for n, _, px, py, rot in u}   # unit 0 = common
        if set(pins) != set(conn):
            raise SystemExit(f"{ref}: connection table {sorted(conn)} != symbol pins {sorted(pins)}")
        for n, (kind, name) in sorted(conn.items()):
            px, py, rot = pins[n]
            x, y = round(X + px, 4), round(Y - py, 4)
            if (x, y) in done:          # stacked pins share one point: one label or symbol serves all
                continue
            done.add((x, y))
            uid = f"{ns}/{ref}/{n}"
            if kind == NC:
                items.append(f'  (no_connect (at {x:g} {y:g}) (uuid "{U(uid)}"))')
                continue
            if kind not in (GL, LBL, HIER):
                rails.add(name)
                power.append((name, x, y, rot, uid))
                continue
            w, x, y = stub(x, y, rot, uid)
            items.append(w)
            if kind == GL:
                items.append(global_label(name, x, y, rot, uid))
            elif kind == LBL:
                items.append(local_label(name, x, y, rot, uid))
            else:
                hier.append(name)
                items.append(hier_label(name, x, y, rot, uid))
    refs = (f"#PWR{pwr_base + k:05d}" for k in range(1, 10_000))
    items += rails_items(power, lambda: next(refs), path)
    for r in sorted(rails):
        syms[r] = any_symbol(POWER_LIB[r])
    head = [f'(kicad_sch (version 20231120) (generator "{generator}")',
            f'  (uuid "{U(ns, "file")}")', f'  (paper "{paper}")',
            f'  (title_block (title "{title}") (comment 1 "Generated by '
            f'analysis/task-004/{generator}; do not hand-edit"))',
            '  (lib_symbols', *("    " + s for s in syms.values()), "  )"]
    return "\n".join(head + items + [")"]) + "\n", sorted(set(hier))


def sheet() -> tuple[str, list[str]]:
    return build(parts(), NS, PATH, "DIMM VDD regulator (TPS546B24A)", "gen_vdd_sheet.py", 9500)


def sheet_block(pins: list[str]) -> str:
    X, Y, W = 364.49, 226.06, 30.48
    H = (len(pins) + 1) * 2.54
    out = [f'\t(sheet (at {X:g} {Y:g}) (size {W:g} {H:g}) (exclude_from_sim no) (in_bom yes) (on_board yes)'
           f' (dnp no) (fields_autoplaced yes) (stroke (width 0) (type solid)) (fill (color 0 0 0 0))'
           f' (uuid "{SHEET_UUID}")',
           f'\t\t(property "Sheetname" "DIMM VDD" (at {X:g} {Y - 0.71:g} 0) {_eff("left bottom")})',
           f'\t\t(property "Sheetfile" "generated/dimm-vdd.kicad_sch" (at {X:g} {Y + H + 0.6:g} 0)'
           f' {_eff("left top")})']
    labels = []
    for k, name in enumerate(pins):
        y = Y + (k + 1) * 2.54
        out.append(f'\t\t(pin "{name}" input (at {X:g} {y:g} 180) (uuid "{U(NS, "spin", name)}") {_eff("left")})')
        labels.append(f'\t(label "{name}" (at {X:g} {y:g} 180) {_eff("right bottom")} (uuid "{U(NS, "plbl", name)}"))')
    out.append(f'\t\t(instances (project "{PROJECT}" (path "/{ROOT_UUID}/{SUPPLY_UUID}" (page "{PAGE}"))))')
    out.append("\t)")
    return "\n".join(out + labels)


def main() -> None:
    text, pins = sheet()
    GEN.write_text(text)
    ours = {SHEET_UUID} | {U(NS, "plbl", p) for p in pins}
    sup = strip(strip(SUPPLY.read_text(), "sheet", ours), "label", ours)
    end = sup.rstrip().rindex("\n)")
    SUPPLY.write_text(sup[:end] + "\n" + sheet_block(pins) + sup[end:])
    print(f"wrote {GEN} ({len(parts())} parts), sheet pins {', '.join(pins)}, sheet symbol in {SUPPLY.name}")


if __name__ == "__main__":
    main()
