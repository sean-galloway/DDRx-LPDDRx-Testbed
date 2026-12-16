#!/usr/bin/env python3
"""TASK-004: the VTT/VREF sheet, one TI TPS51200 per legacy socket, a child of Antmicro's Supply sheet.

Each TPS51200 tracks its own socket's switched VDD (VDD_DDR4/3/2, the load-switch outputs), so a
socket that is off gets neither VTT nor VREF. Values from TI's 3.3 V-input DDR3 example
(SLUS812E Figure 7-1, Table 7-1, sections 7.2.2 and 7.4):

    REFIN    10k/10k from VDD_<gen>, 1000 pF to GND (R1, R2, C4)
    VLDOIN   VDD_<gen>, 2 x 10 uF (C7, C8; 7.4: 2 x 10 uF)
    VO       VTT_<gen>, 3 x 10 uF (C1-C3; 7.2.2.3: more than 20 uF); VOSNS on VTT_<gen> (layout:
             a separate trace from the DIMM end, 7.5.1)
    REFOUT   VREF_<gen> (the module's VREFCA, and DDR3's VREFDQ), 0.1 uF (C5)
    VIN      +3V3, 4.7 uF (C6; 7.4)
    PGOOD    VTT_<gen>_PG, 10k to +3V3 (TI: 100k; the board's 100k left with the HDMI sheet, and
             PGOOD is open drain, so 10k only costs 0.33 mA)
    EN       VTT_<gen>_EN: the socket's TPS22990 PG, 10k to +3V3 on the interlock sheet. PG is open
             drain and low while the switch is off (and valid whenever +3V3 is up, which also
             feeds VIN here), so VTT comes on only once VDD_<gen> is switched on and settled

DDR2 modules have no VTT pin: that TPS51200 makes VREF only. EN is tied low (REFOUT stays on with
EN low while REFIN is above 0.39 V, SLUS812E 6.4.2), PGOOD is not connected, VO keeps one 10 uF and
VLDOIN one 10 uF.

    python3 gen_vtt_sheet.py
"""
from __future__ import annotations

from gen_socket_sheets import KICAD, PROJECT, ROOT_UUID, U, _eff
from gen_spd_sheet import strip
from gen_vdd_sheet import GL, LBL, NC, PWR, SUPPLY, SUPPLY_UUID, build

GEN = KICAD / "generated" / "dimm-vtt.kicad_sch"
SHEET_UUID = U("VTT", "sheet")
PATH = f"/{ROOT_UUID}/{SUPPLY_UUID}/{SHEET_UUID}"
PAGE = "24"
NS = "VTT"

IC = "dramtester_ic:TPS51200"
C10U = "antmicroCapacitors0402:C_10u_10V_0402"
C1N = "dramtester_ic:C_1n_0402"
C100N = "antmicroCapacitors0402:C_100n_0402"
C4U7 = "antmicroCapacitors0402:C_4u7_0402"
R10K = "antmicroResistors0402:R_10k_0402"

GENS = ("DDR4", "DDR3", "DDR2")
FIRST = {"U": 52, "C": 358, "R": 278}       # first free references on the board


def two(a: tuple, b: tuple) -> dict:
    return {"1": a, "2": b}


def socket(gen: str) -> tuple[dict, list[tuple[str, str, dict]]]:
    """The TPS51200's connections and its passives (prefix, lib, pins) for one socket."""
    vdd, vtt, ref, refin = (GL, f"VDD_{gen}"), (GL, f"VTT_{gen}"), (GL, f"VREF_{gen}"), (LBL, f"REFIN_{gen}")
    gnd, v33 = (PWR, "GND"), (PWR, "+3V3")
    vtt_used = gen != "DDR2"
    vo = vtt if vtt_used else (LBL, f"VO_{gen}")
    ic = {"1": refin, "2": vdd, "3": vo, "4": gnd, "5": vo, "6": ref, "8": gnd, "10": v33, "11": gnd,
          "7": (GL, f"VTT_{gen}_EN") if vtt_used else gnd,
          "9": (GL, f"VTT_{gen}_PG") if vtt_used else (NC, "")}
    p = [("R", R10K, two(vdd, refin)), ("R", R10K, two(refin, gnd)), ("C", C1N, two(refin, gnd)),
         ("C", C100N, two(ref, gnd)), ("C", C4U7, two(v33, gnd))]
    p += [("C", C10U, two(vdd, gnd))] * (2 if vtt_used else 1)
    p += [("C", C10U, two(vo, gnd))] * (3 if vtt_used else 1)
    if vtt_used:
        p += [("R", R10K, two(v33, ic["9"]))]
    return ic, p


def parts() -> list[tuple[str, str, tuple[float, float], dict]]:
    nxt = dict(FIRST)
    out = []
    for i, gen in enumerate(GENS):
        ic, passives = socket(gen)
        y0 = 45.72 + 88.9 * i
        out.append((f"U{nxt['U']}", IC, (50.8, y0), ic))
        nxt["U"] += 1
        for j, (pre, lib, conn) in enumerate(passives):
            out.append((f"{pre}{nxt[pre]}", lib, (132.08 + 60.96 * (j % 4), y0 - 22.86 + 15.24 * (j // 4)), conn))
            nxt[pre] += 1
    return out


def sheet_block() -> str:
    X, Y, W, H = 364.49, 246.38, 30.48, 5.08
    return "\n".join([
        f'\t(sheet (at {X:g} {Y:g}) (size {W:g} {H:g}) (exclude_from_sim no) (in_bom yes) (on_board yes)'
        f' (dnp no) (fields_autoplaced yes) (stroke (width 0) (type solid)) (fill (color 0 0 0 0))'
        f' (uuid "{SHEET_UUID}")',
        f'\t\t(property "Sheetname" "DIMM VTT VREF" (at {X:g} {Y - 0.71:g} 0) {_eff("left bottom")})',
        f'\t\t(property "Sheetfile" "generated/dimm-vtt.kicad_sch" (at {X:g} {Y + H + 0.6:g} 0)'
        f' {_eff("left top")})',
        f'\t\t(instances (project "{PROJECT}" (path "/{ROOT_UUID}/{SUPPLY_UUID}" (page "{PAGE}"))))',
        "\t)"])


def main() -> None:
    text, hier = build(parts(), NS, PATH, "DIMM VTT and VREF (TPS51200 x 3)", "gen_vtt_sheet.py", 9700)
    if hier:
        raise SystemExit(f"unexpected hierarchical labels {hier}")
    GEN.write_text(text)
    sup = strip(SUPPLY.read_text(), "sheet", {SHEET_UUID})
    end = sup.rstrip().rindex("\n)")
    SUPPLY.write_text(sup[:end] + "\n" + sheet_block() + sup[end:])
    print(f"wrote {GEN} ({len(parts())} parts), sheet symbol in {SUPPLY.name}")


if __name__ == "__main__":
    main()
