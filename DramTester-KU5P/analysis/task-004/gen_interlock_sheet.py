#!/usr/bin/env python3
"""TASK-004: the DIMM interlock sheet (spec chapter 4, Interlock), a child of Antmicro's Supply sheet.

Per legacy socket g (DDR4, DDR3, DDR2):

    switch     TPS22990 (SLVSDK1C): VIN VDD_DIMM, VOUT VDD_<g>, VBIAS +3V3, ON = EN_<g>.
               CT 10 nF (50 V; CT reaches 15 V, 7.3.2): rise about 0.17 ms at 1.2 V, 0.21 ms at
               1.8 V (equation 1), inrush under 3 A into 400 uF. CIN 10 uF, VBIAS 1 uF (section 11).
               PG (open drain, valid while VBIAS is up) is VTT_<g>_EN with 10k to +3V3, so VTT
               follows the switch; DDR2 has no VTT and its PG is tied to GND (pin table).
    windows    two TPS3700 (SBVS187G), VDD_DIMM and VDDQ (VCCO 64-66), each through a 0.1 % divider
               R1/R2/R3: INA+ (OUTA low below the lower edge) at R1/R2, INB- (OUTB low above the
               upper edge) at R2/R3. OUTA and OUTB of both drain EN_<g>.
    select     the FPGA's ILK_SEL_<g> (bank 84, 3.3 V) through 4.7k into EN_<g>, 47k to GND: off
               while the FPGA is unconfigured (PUDC_B is strapped high, so the pin floats).
    inhibit    a BSS138 drains EN_<g> while ILK_INH is high.
    cross      one BSS138 per other legacy socket h drains EN_<g> while ILK_SEL_<h> is high, so two
               selects at once enable neither (BUG-001). ILK_SEL_<g> has its own 47k to GND, so those
               gates are held low while the FPGA is unconfigured.

DDR4 also: TPS22918 (SLVSD76C) VPP switch, +2V5_AUX to VPP_DDR4, ON = EN_DDR4. CT open (fastest
rise, so VPP leads VDD up), QOD open (no quick discharge). CIN 1 uF, 10 uF on VPP_DDR4.
Test points TP29 VDD_DDR4, TP30 VPP_DDR4 and TP31 EN_DDR4 (trigger) for the bring-up measurement
that VPP stays at or above VDD at power-down (DramTester-KU5P ISSUE-001).

Shared:

    master     CVS-03B position 1 shorts MASTER_n to GND when on; MASTER_n has 10k to +3V3.
    inhibit    ILK_INH has 10k to +3V3; a BSS138 with gate VDD_DIMM_PG and source MASTER_n pulls
               it low only while the master switch is on and the VDD regulator reports power good.
    DDR5       a TPS3700 on VDDQ with the DDR5 window drains DDR5_ILK_OK (10k to +3V3); a BSS138
               with gate MASTER_n drains it too while the master switch is off. DDR5_ILK_OK gates
               a BSS138 in series with the sources of Antmicro's Q25 (VIN_BULK_EN) and Q26
               (VIN_MGMT_EN): the 12 V and 3.3 V management switches close only inside the window.
               Three more BSS138s drain DDR5_ILK_OK while any legacy select is high (BUG-001), so
               DDR5 is enabled only while no legacy socket is selected.

At most one socket is enabled at a time by the selects alone, whatever the voltages (DramTester-KU5P
BUG-001: the TPS3700's 1 % reference and hysteresis let adjacent windows overlap at their corners).

Windows (nominal trip points = the spec's window edges; E192 0.1 % thin film):

    DDR2  1.6982-1.8980 V  37k / 1.2k / 10.2k      DDR3  1.2797-1.5804 V  45.9k / 3.97k / 16.9k
    DDR4  1.1403-1.2593 V  28k / 1.43k / 13.7k     DDR5  1.0513-1.1493 V  34k / 1.78k / 19.1k

Each edge moves with the TPS3700's 1 % reference, the resistors' 0.1 % + 25 ppm/C over 100 C and
the input current (25 nA into under 15k): up to +-1.6 % rising, and -3.8 % to +0.6 % falling
(VIT- 387 mV min). Adjacent windows can therefore overlap; the cross-inhibit, not the windows,
keeps sockets exclusive. check_netlist.py checks the windows at every corner: each generation's
own voltage +-1.5 % (the VDDQ regulator's setpoint error) is accepted on a rising approach, and
every higher generation's voltage -1.5 % is rejected. DDR5 is 1.05-1.15 V, not 1.06-1.13 V, so that
1.1 V +1.5 % is accepted (BUG-003).

The script also edits three of Antmicro's sheets, each rerun replacing its own items by uuid:
global labels on the FPGA balls (fpga-hd-banks), Q25/Q26 sources onto DDR5_EN_RTN (ddr5-rdimm),
and the sheet block (supply).

    python3 gen_interlock_sheet.py
"""
from __future__ import annotations

import re

from gen_socket_sheets import KICAD, PROJECT, ROOT_UUID, U, _eff, block, global_label, lib_pins, any_symbol
from gen_spd_sheet import fpga_labels, strip
from gen_vdd_sheet import GL, LBL, NC, PWR, SUPPLY, SUPPLY_UUID, build
from sch_graph import Sheet

GEN = KICAD / "generated" / "dimm-interlock.kicad_sch"
DDR5 = KICAD / "ddr5-rdimm.kicad_sch"
SHEET_UUID = U("ILK", "sheet")
PATH = f"/{ROOT_UUID}/{SUPPLY_UUID}/{SHEET_UUID}"
PAGE = "25"
NS = "ILK"

SW = "dramtester_ic:TPS22990"
VPP_SW = "dramtester_ic:TPS22918"
WIN = "dramtester_ic:TPS3700"
FET = "antmicroTransistorsFETsMOSFETsSingle:BSS138PW"
MASTER = "antmicroSlideSwitches:CVS-03B"
R10K = "antmicroResistors0402:R_10k_0402"
R4K7 = "antmicroResistors0402:R_4k7_0402"
R47K = "antmicroResistors0402:R_47k_0402"
C10N = "antmicroCapacitors0402:C_10n_0402"
C100N = "antmicroCapacitors0402:C_100n_0402"
C1U = "antmicroCapacitors0402:C_1u_0402"
C10U = "antmicroCapacitors0402:C_10u_10V_0402"
TP = "antmicroTestPoints:TP_1mm_SMD"

GENS = ("DDR4", "DDR3", "DDR2")
WINDOW = {"DDR2": ("37k", "1k2", "10k2"), "DDR3": ("45k9", "3k97", "16k9"),
          "DDR4": ("28k", "1k43", "13k7"), "DDR5": ("34k", "1k78", "19k1")}
SEL_BALLS = {"AB15": "ILK_SEL_DDR4", "AB14": "ILK_SEL_DDR3", "AC13": "ILK_SEL_DDR2"}
FIRST = {"U": 55, "Q": 30, "SW": 6, "R": 288, "C": 379}
# parts added after the first numbering (BUG-001 cross-inhibit) take free references from here,
# so the earlier parts keep theirs: prefix "Q+" or "R+" in a row
EXTRA = {"Q+": 36, "R+": 324, "TP+": 29}
ROW_GAP = 12.7          # a row starting with this number gets that much extra space above it (mm)
# Antmicro's DDR5 enable FETs: (ref, source point on ddr5-rdimm.kicad_sch, the GND junction it was wired to)
DDR5_FETS = {"Q25": ((226.06, 55.88), (226.06, 60.96)), "Q26": ((226.06, 106.68), (226.06, 110.49))}


def two(a: tuple, b: tuple) -> dict:
    return {"1": a, "2": b}


def r(name: str) -> str:
    return f"dramtester_ic:R_{name}_0402"


def window(tag: str, rail: tuple, win: str, out: tuple) -> list[tuple[str, str, dict]]:
    """A TPS3700 on `rail` with window `win`, both outputs on `out`, and its divider and bypass."""
    a, b = (LBL, f"WA_{tag}"), (LBL, f"WB_{tag}")
    v33, gnd = (PWR, "+3V3"), (PWR, "GND")
    r1, r2, r3 = WINDOW[win]
    return [("U", WIN, {"5": v33, "2": gnd, "3": a, "4": b, "1": out, "6": out}),
            ("R", r(r1), two(rail, a)), ("R", r(r2), two(a, b)), ("R", r(r3), two(b, gnd)),
            ("C", C100N, two(v33, gnd))]


def socket(g: str) -> list[list[tuple[str, str, dict]]]:
    """Rows of (prefix, lib, connections) for one legacy socket: ICs first in each row."""
    en, v33, gnd = (LBL, f"EN_{g}"), (PWR, "+3V3"), (PWR, "GND")
    vin, vout, ct = (GL, "VDD_DIMM"), (GL, f"VDD_{g}"), (LBL, f"CT_{g}")
    pg = (GL, f"VTT_{g}_EN") if g != "DDR2" else gnd
    sw = {"3": vin, "11": vin, "4": v33, "5": en, "1": ct, "2": (NC, ""), "8": vout, "9": vout, "10": vout,
          "7": pg, "6": gnd}
    row1 = [("U", SW, sw), ("C", C10N, two(ct, gnd)), ("C", C10U, two(vin, gnd)), ("C", C1U, two(v33, gnd)),
            ("R", R4K7, two((GL, f"ILK_SEL_{g}"), en)), ("R", R47K, two(en, gnd)),
            ("Q", FET, {"1": (LBL, "ILK_INH"), "3": en, "2": gnd})]
    if g != "DDR2":
        row1.append(("R", R10K, two(v33, pg)))
    # on the VCCO row, columns 5-7: nothing above them, so the FETs' drain labels run up clear
    q1, q2 = [("Q+", FET, {"1": (GL, f"ILK_SEL_{h}"), "3": en, "2": gnd}) for h in GENS if h != g]
    cross = [q1, ("R+", R47K, two((GL, f"ILK_SEL_{g}"), gnd)), q2]
    rows = [row1, window(f"VDD_{g}", vin, g, en), window(f"VCCO_{g}", (PWR, "VDDQ"), g, en) + cross]
    if g == "DDR4":
        rows.append([("U", VPP_SW, {"1": (PWR, "+2V5_AUX"), "2": gnd, "3": en, "4": (NC, ""), "5": (NC, ""),
                                    "6": (GL, "VPP_DDR4")}),
                     ("C", C1U, two((PWR, "+2V5_AUX"), gnd)), ("C", C10U, two((GL, "VPP_DDR4"), gnd)),
                     # probe points for the VPP >= VDD power-down measurement (ISSUE-001), EN_DDR4 to trigger
                     ("TP+", TP, {"1": vout}), ("TP+", TP, {"1": (GL, "VPP_DDR4")}), ("TP+", TP, {"1": en})])
    return rows


def shared() -> list[list[tuple[str, str, dict]]]:
    v33, gnd, mn = (PWR, "+3V3"), (PWR, "GND"), (LBL, "MASTER_n")
    inh, ok = (LBL, "ILK_INH"), (LBL, "DDR5_ILK_OK")
    master = [("SW", MASTER, {"1": mn, "6": gnd, "2": (NC, ""), "5": (NC, ""), "3": (NC, ""), "4": (NC, ""),
                              "7": gnd}),
              ("R", R10K, two(v33, mn)),
              ("Q", FET, {"1": (GL, "VDD_DIMM_PG"), "3": inh, "2": mn}), ("R", R10K, two(v33, inh))]
    ddr5 = window("VCCO_DDR5", (PWR, "VDDQ"), "DDR5", ok) + [
        ("R", R10K, two(v33, ok)), ("Q", FET, {"1": mn, "3": ok, "2": gnd}),
        ("Q", FET, {"1": ok, "3": (GL, "DDR5_EN_RTN"), "2": gnd})]
    # a row with ROW_GAP of extra headroom: the drain labels run up past the window row above
    # None leaves column 0 (the IC column) empty: a FET's gate label there would cross the border
    ddr5_cross = [ROW_GAP, None] + [("Q+", FET, {"1": (GL, f"ILK_SEL_{h}"), "3": ok, "2": gnd}) for h in GENS]
    return [master, ddr5, ddr5_cross]


def parts() -> list[tuple[str, str, tuple[float, float], dict]]:
    """Placed parts: one band per socket (then the shared band), one row per group, passives 58.42 mm apart."""
    nxt = dict(FIRST) | dict(EXTRA)
    out = []
    bands = [socket(g) for g in GENS] + [shared()]
    y = 30.48
    for band in bands:
        for row in band:
            if row and row[0] == ROW_GAP:
                y += ROW_GAP
                row = row[1:]
            for j, item in enumerate(row):
                if item is None:
                    continue
                pre, lib, conn = item
                x = 38.1 if j == 0 else 127.0 + 58.42 * (j - 1)   # room for 5.08 mm stubs and labels
                out.append((f"{pre.rstrip('+')}{nxt[pre]}", lib, (x, y), conn))
                nxt[pre] += 1
            y += 25.4
        y += 7.62
    return out


def sheet_block() -> str:
    X, Y, W, H = 364.49, 259.08, 30.48, 5.08
    return "\n".join([
        f'\t(sheet (at {X:g} {Y:g}) (size {W:g} {H:g}) (exclude_from_sim no) (in_bom yes) (on_board yes)'
        f' (dnp no) (fields_autoplaced yes) (stroke (width 0) (type solid)) (fill (color 0 0 0 0))'
        f' (uuid "{SHEET_UUID}")',
        f'\t\t(property "Sheetname" "DIMM interlock" (at {X:g} {Y - 0.71:g} 0) {_eff("left bottom")})',
        f'\t\t(property "Sheetfile" "generated/dimm-interlock.kicad_sch" (at {X:g} {Y + H + 0.6:g} 0)'
        f' {_eff("left top")})',
        f'\t\t(instances (project "{PROJECT}" (path "/{ROOT_UUID}/{SUPPLY_UUID}" (page "{PAGE}"))))',
        "\t)"])


def _p(xy: tuple[float, float]) -> tuple[int, int]:
    return round(xy[0] * 1000), round(xy[1] * 1000)


def edit_ddr5() -> list[str]:
    """Q25/Q26 sources off GND onto DDR5_EN_RTN: drop the source stub wire and the junction it made,
    put a global label on the source pin. The gate pull-downs (R240/R245) keep the GND wire."""
    text = DDR5.read_text()
    text = strip(text, "global_label", {U(NS, "ddr5", ref) for ref in DDR5_FETS})
    DDR5.write_text(text)
    s = Sheet(DDR5)
    done, cut = [], []
    for ref, (src, junc) in DDR5_FETS.items():
        sym = next(it for it in s.items if it.kind == "symbol" and it.name == ref)
        if sym.pins["2"] != _p(src):
            raise SystemExit(f"{ref} source not at {src}: {sym.pins['2']}")
        stub = [it for it in s.items if it.kind == "wire" and set(it.pts) == {_p(src), _p(junc)}]
        jn = [it for it in s.items if it.kind == "junction" and it.pts[0] == _p(junc)]
        if stub:
            others = [it for it, how in s.touching(_p(junc), {id(stub[0])}) if it.kind == "wire"]
            cut += stub + (jn if len(others) == 2 else [])
        done.append(ref)
    for it in sorted(cut, key=lambda it: -it.start):
        text = text[:it.start - 1] + text[it.start + len(it.text) + 1:]
    sym = any_symbol("antmicroTransistorsFETsMOSFETsSingle:BSS138PW")
    rot = next(rt for n, _, _, _, rt in lib_pins(sym)[1] if n == "2")
    end = text.rstrip().rindex("\n)")
    labels = "".join(global_label("DDR5_EN_RTN", *src, rot, f"{NS}/ddr5/{ref}").replace("  (", "\t(", 1) + "\n"
                     for ref, (src, _) in DDR5_FETS.items())
    DDR5.write_text(text[:end + 1] + labels + text[end + 1:])
    return [f"{r}.S" for r in done] + [f"cut {len(cut)} items"]


def main() -> None:
    text, hier = build(parts(), NS, PATH, "DIMM interlock: load switches, windows, master enable",
                       "gen_interlock_sheet.py", 9800, paper="A2")
    if hier:
        raise SystemExit(f"unexpected hierarchical labels {hier}")
    GEN.write_text(text)
    sup = strip(SUPPLY.read_text(), "sheet", {SHEET_UUID})
    end = sup.rstrip().rindex("\n)")
    SUPPLY.write_text(sup[:end] + "\n" + sheet_block() + sup[end:])
    print("FPGA labels:", ", ".join(fpga_labels(SEL_BALLS, NS)))
    print("DDR5 sheet:", ", ".join(edit_ddr5()))
    print(f"wrote {GEN} ({len(parts())} parts), sheet symbol in {SUPPLY.name}")


if __name__ == "__main__":
    main()
