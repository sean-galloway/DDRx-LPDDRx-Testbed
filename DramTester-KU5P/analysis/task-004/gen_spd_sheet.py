#!/usr/bin/env python3
"""TASK-004: the legacy (DDR4/DDR3/DDR2) SPD bus sheet, spec chapter 4.

    FPGA bank 84 (3.3 V)  Y16 LSPD_SCL, W16 LSPD_SDA  -- DDR3, DDR2 SPDs (VDDSPD +3V3)
                          PCA9517 U50: B side on LSPD, A side LSPD_2V5_* -- DDR4 SPD (+2V5_AUX)
                          Y13 DDR4_EVENT_n (10k to +2V5_AUX), AA13 DDR3_EVENT_n (10k to +3V3)
                          AC14 DDR4_PRESENCE (NVDIMM-N; 47k to +3V3, 0R to GND DNP)
    DDR4_12V (NVDIMM-N)   0R from VDC DNP, test point TP28

The socket sheets (gen_socket_sheets.py) put the same global labels on the
socket SCL/SDA/EVENT_n pins and tie VDDSPD and the SA straps. This script
writes kicad/generated/legacy-spd.kicad_sch, its sheet symbol in the DDR5
sheet, and global labels on the four FPGA balls in fpga-hd-banks.kicad_sch
(replacing their no-connect flags). Parts are Antmicro's library parts
(PCA9517ADP as on their DDR5 SPD segment, 0402 R/C). Reruns replace, by uuid.

    python3 gen_spd_sheet.py
"""
from __future__ import annotations

import re

from gen_socket_sheets import (DDR5_SHEET_UUID, POWER_LIB, GEN_DIR, KICAD, LABEL_ROT, PARENT, PROJECT, ROOT_UUID, U,
                               _eff, any_symbol, block, fpga_pin_xy, global_label, lib_pins, power_sym,
                               rails_items, stub)

HD_SHEET = KICAD / "fpga-hd-banks.kicad_sch"
FPGA_BALLS = {"Y16": "LSPD_SCL", "W16": "LSPD_SDA", "Y13": "DDR4_EVENT_n", "AA13": "DDR3_EVENT_n",
              "AC14": "DDR4_PRESENCE"}
PAGE = "22"
SHEET_UUID = U("SPD", "sheet")
PATH = f"/{ROOT_UUID}/{DDR5_SHEET_UUID}/{SHEET_UUID}"

R4K7 = "antmicroResistors0402:R_4k7_0402"
R10K = "antmicroResistors0402:R_10k_0402"
R47K = "antmicroResistors0402:R_47k_0402"
R0 = "antmicroResistors0402:R_0R_0402"
TP = "antmicroTestPoints:TP_1mm_SMD"
C100N = "antmicroCapacitors0402:C_100n_0402"
BUF = "antmicroLogicTranslatorsLevelShifters:PCA9517ADP"

# ref, lib_id, (x, y) of the symbol origin, {pin number: ("pwr"|"glabel", name)}
PARTS = (
    ("U50", BUF, (101.6, 63.5), {"1": ("pwr", "+2V5_AUX"), "2": ("glabel", "LSPD_2V5_SCL"),
                                 "3": ("glabel", "LSPD_2V5_SDA"), "4": ("pwr", "GND"),
                                 "5": ("pwr", "+2V5_AUX"), "6": ("glabel", "LSPD_SDA"),
                                 "7": ("glabel", "LSPD_SCL"), "8": ("pwr", "+3V3")}),
    ("R261", R4K7, (50.8, 101.6), {"1": ("pwr", "+3V3"), "2": ("glabel", "LSPD_SCL")}),
    ("R262", R4K7, (50.8, 111.76), {"1": ("pwr", "+3V3"), "2": ("glabel", "LSPD_SDA")}),
    ("R263", R4K7, (50.8, 121.92), {"1": ("pwr", "+2V5_AUX"), "2": ("glabel", "LSPD_2V5_SCL")}),
    ("R264", R4K7, (50.8, 132.08), {"1": ("pwr", "+2V5_AUX"), "2": ("glabel", "LSPD_2V5_SDA")}),
    ("R265", R10K, (127.0, 101.6), {"1": ("pwr", "+2V5_AUX"), "2": ("glabel", "DDR4_EVENT_n")}),
    ("R266", R10K, (127.0, 111.76), {"1": ("pwr", "+3V3"), "2": ("glabel", "DDR3_EVENT_n")}),
    ("C337", C100N, (127.0, 121.92), {"1": ("pwr", "+2V5_AUX"), "2": ("pwr", "GND")}),
    ("C338", C100N, (127.0, 132.08), {"1": ("pwr", "+3V3"), "2": ("pwr", "GND")}),
    # DDR4 NVDIMM-N pins, as on Antmicro's DDR4 tester (R186 100k pull-up, R185 0R pull-down DNP,
    # R157 0R from the 12 V input DNP, TP10); 47k for 100k, a value already on this board.
    ("R320", R47K, (177.8, 101.6), {"1": ("pwr", "+3V3"), "2": ("glabel", "DDR4_PRESENCE")}),
    ("R321", R0, (177.8, 111.76), {"1": ("glabel", "DDR4_PRESENCE"), "2": ("pwr", "GND")}),
    ("R322", R0, (177.8, 121.92), {"1": ("pwr", "VDC"), "2": ("glabel", "DDR4_12V")}),
    ("TP28", TP, (177.8, 132.08), {"1": ("glabel", "DDR4_12V")}),
)
DNP = {"R321", "R322"}     # fitted only for an NVDIMM-N: R321 forces presence, R322 feeds 12 V around the interlock


def placed(ref: str, lib_id: str, libsym: str, X: float, Y: float, path: str = PATH, ns: str = "SPD",
           dnp: bool = False) -> str:
    props = re.findall(r'\(property "(Value|Footprint|Datasheet|MPN|Manufacturer)" "([^"]*)"', libsym)
    ptxt = "".join(f'\n    (property "{k}" "{v}" (at {X:g} {Y - 3.81 - 2.54 * i:g} 0) {_eff()}'
                   f'{"" if k == "Value" else " (hide yes)"})' for i, (k, v) in enumerate(props))
    nums = dict.fromkeys(p[0] for u in sorted(lib_pins(libsym)) for p in lib_pins(libsym)[u])
    pins = "".join(f'\n    (pin "{n}" (uuid "{U(ns, ref, "pin", n)}"))' for n in nums)
    ry = Y + 2.54 if len(nums) <= 2 else Y - 6.35      # an IC's pins start below its origin: reference above the value
    return (f'  (symbol (lib_id "{lib_id}") (at {X:g} {Y:g} 0) (unit 1) (exclude_from_sim no)'
            f' (in_bom {"no" if dnp else "yes"}) (on_board yes) (dnp {"yes" if dnp else "no"}) (uuid "{U(ns, ref)}")'
            f'\n    (property "Reference" "{ref}" (at {X:g} {ry:g} 0) {_eff()}){ptxt}{pins}'
            f'\n    (instances (project "{PROJECT}" (path "{path}" (reference "{ref}") (unit 1)))))')


def sheet() -> str:
    used = sorted({lib for _, lib, _, _ in PARTS})
    syms = {lib: any_symbol(lib) for lib in used}
    items, rails, power = [], set(), []
    for ref, lib, (X, Y), conn in PARTS:
        items.append(placed(ref, lib, syms[lib], X, Y, dnp=ref in DNP))
        pins = {n: (px, py, rot) for n, _, px, py, rot in lib_pins(syms[lib])[1]}
        if set(pins) != set(conn):
            raise SystemExit(f"{ref}: connection table {sorted(conn)} != symbol pins {sorted(pins)}")
        for n, (kind, name) in conn.items():
            px, py, rot = pins[n]
            x, y = round(X + px, 4), round(Y - py, 4)
            if kind == "glabel":
                w, x, y = stub(x, y, rot, f"SPD/{ref}/{n}")
                items += [w, global_label(name, x, y, rot, f"SPD/{ref}/{n}")]
            else:
                rails.add(name)
                power.append((name, x, y, rot, f"SPD/{ref}/pwr/{n}"))
    refs = (f"#PWR{9400 + k:05d}" for k in range(1, 100))
    items += rails_items(power, lambda: next(refs), PATH)
    for r in sorted(rails):
        syms[f"rail {r}"] = any_symbol(POWER_LIB[r])
    head = ['(kicad_sch (version 20231120) (generator "gen_spd_sheet.py")',
            f'  (uuid "{U("SPD", "file")}")', '  (paper "A4")',
            '  (title_block (title "Legacy SPD bus (DDR4/DDR3/DDR2)") (comment 1 "Generated by '
            'analysis/task-004/gen_spd_sheet.py; do not hand-edit"))',
            '  (lib_symbols', *("    " + s for s in syms.values()), "  )"]
    return "\n".join(head + items + [")"]) + "\n"


def sheet_block() -> str:
    X, Y, W, H = 411.48, 309.88, 76.2, 10.16
    return "\n".join([
        f'\t(sheet (at {X:g} {Y:g}) (size {W:g} {H:g}) (exclude_from_sim no) (in_bom yes) (on_board yes)'
        f' (dnp no) (fields_autoplaced yes) (stroke (width 0) (type solid)) (fill (color 0 0 0 0))'
        f' (uuid "{SHEET_UUID}")',
        f'\t\t(property "Sheetname" "Legacy SPD" (at {X:g} {Y - 0.71:g} 0) {_eff("left bottom")})',
        f'\t\t(property "Sheetfile" "generated/legacy-spd.kicad_sch" (at {X:g} {Y + H + 0.6:g} 0)'
        f' {_eff("left top")})',
        f'\t\t(instances (project "{PROJECT}" (path "/{ROOT_UUID}/{DDR5_SHEET_UUID}" (page "{PAGE}"))))',
        "\t)"])


def strip(text: str, kinds: str, ours: set[str]) -> str:
    """Remove top-level blocks of the given kinds whose uuids are ours."""
    for m in list(re.finditer(rf"^\t\(({kinds})\b", text, re.M))[::-1]:
        blk = block(text, m.start() + 1)
        if set(re.findall(r'\(uuid "([^"]+)"\)', blk)) & ours:
            text = text[:m.start()] + text[m.start() + 1 + len(blk) + 1:]
    return text


def fpga_labels(balls: dict[str, str] = FPGA_BALLS, ns: str = "SPD") -> list[str]:
    """Global labels on FPGA balls in fpga-hd-banks.kicad_sch, replacing their no-connect flags;
    uuids U(ns, "fpga", ball), so a rerun replaces its own. Also used by gen_interlock_sheet.py."""
    text = strip(HD_SHEET.read_text(), "global_label", {U(ns, "fpga", b) for b in balls})
    done = []
    for ball, net in balls.items():
        x, y, rot = fpga_pin_xy(text, ball)
        for m in list(re.finditer(r"^\t\(no_connect\n?\s*\(at ([-\d.]+) ([-\d.]+)\)", text, re.M))[::-1]:
            if abs(float(m.group(1)) - x) < 1e-3 and abs(float(m.group(2)) - y) < 1e-3:
                text = text[:m.start()] + text[m.start() + 1 + len(block(text, m.start() + 1)) + 1:]
        lbl = global_label(net, x, y, rot, f"{ns}/fpga/{ball}").replace("  (", "\t(", 1)   # uuid = U(ns,"fpga",ball)
        end = text.rstrip().rindex("\n)")
        text = text[:end + 1] + lbl + "\n" + text[end + 1:]
        done.append(f"{ball}={net}")
    HD_SHEET.write_text(text)
    return done


def main() -> None:
    print("FPGA labels:", ", ".join(fpga_labels()))
    (GEN_DIR / "legacy-spd.kicad_sch").write_text(sheet())
    parent = strip(PARENT.read_text(), "sheet", {SHEET_UUID})
    end = parent.rstrip().rindex("\n)")
    PARENT.write_text(parent[:end] + "\n" + sheet_block() + parent[end:])
    print(f"wrote {GEN_DIR / 'legacy-spd.kicad_sch'} ({len(PARTS)} parts) and its sheet symbol in {PARENT.name}")


if __name__ == "__main__":
    main()
