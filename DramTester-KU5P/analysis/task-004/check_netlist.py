#!/usr/bin/env python3
"""TASK-004: check the schematic netlist against pin_map.csv and socket_nets.csv.

Exports the netlist with kicad-cli and checks, for every socket pin:

    ball-mapped signal   the net holding the FPGA ball (U34) also holds the
                         socket pin, and for DDR5 the net is named after the
                         pin_map.csv DDR5 column
    VSS                  on GND
    NC / RFU / MP        on no net with anything else
    VDDSPD, SA0-SA2      on the socket's SPD rail, or GND for a 0 strap bit
    SCL, SDA, EVENT_n,   with the legacy SPD sheet's FPGA ball (DDR3/DDR2) or
    Presence, 12V        DDR4_12V for 12V;
                         the PCA9517 A side (DDR4 SCL/SDA, never a ball)
    other (module supplies until wired)  reported as OPEN, by net name

Unused GTY quad 226 (UG578 v1.4 Table 5-6): its receivers on GND, its
transmitters and MGTREFCLK1 alone (unconnected).

A negative control swaps the expected balls of DQ0 and DQ1 for DDR3 and must
report exactly 2 errors.

    python3 check_netlist.py     # exits non-zero on any error
"""
from __future__ import annotations

import csv
import re
import subprocess
import sys
import tempfile
from collections import defaultdict
from pathlib import Path

from gen_socket_sheets import KICAD, PROJECT, SOCKS, SPD_BUS, SPD_RAIL, SPD_SA, supply_label
from gen_spd_sheet import FPGA_BALLS

HERE = Path(__file__).resolve().parent
FPGA = "U34"
DDR5_SHEET = "/DDR5 RDIMM/"


def netlist() -> dict[str, set[tuple[str, str]]]:
    with tempfile.TemporaryDirectory() as d:
        out = Path(d) / "x.net"
        subprocess.run(["kicad-cli", "sch", "export", "netlist", "--format", "kicadsexpr", "-o", str(out),
                        str(KICAD / f"{PROJECT}.kicad_sch")], check=True, capture_output=True)
        text = out.read_text()
    nets = {}
    for m in re.finditer(r'\(net\s+\(code "\d+"\)\s+\(name "([^"]*)"(.*?)\n\t\t\)', text, re.S):
        nets[m.group(1)] = set(re.findall(r'\(ref "([^"]*)"\)\s+\(pin "([^"]*)"\)', m.group(2)))
    return nets


BUFFER = "U50"
BUFFER_A = {"SCL": "2", "SDA": "3"}       # PCA9517 A side (DDR4, 2.5 V)
BUFFER_B = {"SCL": "7", "SDA": "6"}       # B side, on the 3.3 V segment


def spd_expect(gen: str, net: str, sa: dict = SPD_SA) -> tuple[str, object] | None:
    """("net", name) or ("node", (ref, pin)) the SPD-side socket pin must be on; None if not SPD."""
    ball = {v: k for k, v in FPGA_BALLS.items()}
    if net == "VDDSPD":
        return "net", SPD_RAIL[gen]
    m = re.fullmatch(r"SA([0-2])", net)
    if m:
        return "net", SPD_RAIL[gen] if sa[gen] >> int(m.group(1)) & 1 else "GND"
    if net in ("SCL", "SDA"):
        return ("node", (BUFFER, BUFFER_A[net])) if SPD_BUS[gen] == "LSPD_2V5" else \
               ("node", (FPGA, ball[f"LSPD_{net}"]))
    if net == "EVENT_n":
        return "node", (FPGA, ball[f"{gen}_EVENT_n"])
    if net == "Presence":
        return "node", (FPGA, ball[f"{gen}_PRESENCE"])
    if net == "12V":
        return "net", f"{gen}_12V"
    return None


def check(nets: dict, rows: list[dict], pin_map: list[dict], sa: dict = SPD_SA) -> tuple[list[str], dict]:
    where = {node: name for name, nodes in nets.items() for node in nodes}
    errs, open_ = [], defaultdict(list)
    for r in pin_map:
        if re.match(r"(A|B|CTRL)\.", r["DDR5"]) and where.get((FPGA, r["ball"])) != DDR5_SHEET + r["DDR5"]:
            errs.append(f"DDR5 ball {r['ball']}: net {where.get((FPGA, r['ball']))}, expect {r['DDR5']}")
    refs = {s.gen: s.ref for s in SOCKS}
    for r in rows:
        node = (refs[r["socket"]], r["pin"])
        net = where.get(node)
        tag = f"{r['socket']} {node[0]} pin {r['pin']} ({r['signal']})"
        if r["ball"]:
            if net is None or (FPGA, r["ball"]) not in nets[net]:
                errs.append(f"{tag}: on {net}, not with ball {r['ball']}")
        elif r["board_net"] == "VSS":
            if net != "GND":
                errs.append(f"{tag}: on {net}, expect GND")
        elif spd_expect(r["socket"], r["board_net"], sa):
            kind, want = spd_expect(r["socket"], r["board_net"], sa)
            if (kind == "net" and net != want) or (kind == "node" and (net is None or want not in nets[net])):
                errs.append(f"{tag}: on {net}, expect {want}")
        elif supply_label(r["socket"], r["board_net"]):
            want = supply_label(r["socket"], r["board_net"])
            if net != want:
                errs.append(f"{tag}: on {net}, expect {want}")
        elif r["board_net"] in ("NC", "RFU"):
            if net is not None and len(nets[net]) > 1:
                errs.append(f"{tag}: no-connect pin shares {net}")
        else:
            open_[r["board_net"]].append(tag)
    for sig in ("SCL", "SDA"):          # the buffer's B side is on the 3.3 V segment's balls
        ball = {v: k for k, v in FPGA_BALLS.items()}[f"LSPD_{sig}"]
        if where.get((BUFFER, BUFFER_B[sig])) != where.get((FPGA, ball)) or where.get((FPGA, ball)) is None:
            errs.append(f"{BUFFER} {sig}B pin {BUFFER_B[sig]} not on the net of ball {ball}")
    return errs, open_


# The VDD sheet's external nets: the name the sheet uses -> a node already on that net in
# Antmicro's design (U19/U20 are the MPM54304s; U20's SCL is behind a DIP switch, so the bus is read at U19).
VDD_EXTERNAL = {"PWR.SCL": ("U19", "4"), "PWR.SDA": ("U19", "3"), "EN3": ("U20", "19"), "VDC": ("U20", "28")}


def check_vdd(nets: dict, parts: list, external: dict = VDD_EXTERNAL) -> list[str]:
    """Every pin of a generated sheet's connection table (VDD, VTT): one net per name, distinct
    names on distinct nets, no-connect pins alone, global labels and power pins on the net of
    that name, external names on Antmicro's existing net."""
    where = {node: name for name, nodes in nets.items() for node in nodes}
    errs, net_of = [], {}
    for ref, _, _, conn in parts:
        if ref.startswith("#"):       # PWR_FLAG and other virtual symbols are not in the netlist
            continue
        for pin, (kind, name) in conn.items():
            net = where.get((ref, pin))
            if kind == "nc":
                if net is not None and len(nets[net]) > 1:
                    errs.append(f"{ref}.{pin}: no-connect pin on {net}")
                continue
            if net is None:
                errs.append(f"{ref}.{pin} ({name}): on no net")
                continue
            if net_of.setdefault(name, net) != net:
                errs.append(f"{ref}.{pin} ({name}): on {net}, other {name} pins on {net_of[name]}")
            if kind in ("glabel", "pwr") and net != name:
                errs.append(f"{ref}.{pin}: on {net}, expect the global net {name}")
    for a, na in net_of.items():
        for b, nb in net_of.items():
            if a < b and na == nb:
                errs.append(f"{a} and {b} share net {na}")
    for name, node in external.items():
        if name in net_of and node not in nets.get(net_of[name], set()):
            errs.append(f"{name}: net {net_of[name]} does not reach {node[0]}.{node[1]}")
    if net_of.get("GND") != "GND":
        errs.append(f"GND pins on {net_of.get('GND')}")
    return errs


# The interlock sheet's external nets -> a node on that net in the rest of the design.
ILK_EXTERNAL = {"VDD_DIMM": ("U51", "33"), "VDD_DIMM_PG": ("U51", "1"), "VDDQ": ("U34", "AA21"),
                "VTT_DDR4_EN": ("U52", "7"), "VTT_DDR3_EN": ("U53", "7"),
                "VDD_DDR4": ("U52", "2"), "VDD_DDR3": ("U53", "2"), "VDD_DDR2": ("U54", "2")}


def check_interlock(nets: dict, parts: list, sel: dict, ddr5_fets: dict) -> list[str]:
    """The interlock sheet's table (check_vdd), plus what it must reach outside the sheet: the
    FPGA select balls, and Antmicro's DDR5 enable FETs' sources (their gate pull-downs stay on GND)."""
    where = {node: name for name, nodes in nets.items() for node in nodes}
    errs = check_vdd(nets, parts, ILK_EXTERNAL)
    for ball, name in sel.items():
        if where.get((FPGA, ball)) != name:
            errs.append(f"ball {ball}: on {where.get((FPGA, ball))}, expect {name}")
    for ref, pull in (("Q25", "R240"), ("Q26", "R245")):
        if ref in ddr5_fets and where.get((ref, "2")) != "DDR5_EN_RTN":
            errs.append(f"{ref} source on {where.get((ref, '2'))}, expect DDR5_EN_RTN")
        if where.get((pull, "1")) != "GND":
            errs.append(f"{pull} (the {ref} gate pull-down) on {where.get((pull, '1'))}, expect GND")
    return errs


def interlock_logic(nets: dict, parts: list) -> list[str]:
    """Evaluate the interlock from the netlist for every input combination and compare with the
    spec (chapter 4): EN_<g> high exactly when the master switch is on, VDD_DIMM reports power
    good, the FPGA selects g and no other legacy socket, and VDD_DIMM and VDDQ are both inside g's
    window; the DDR5 enable FETs' sources reach GND exactly when the master switch is on, no legacy
    socket is selected and VDDQ is inside DDR5's window (BUG-001 cross-inhibit).

    Node model (open-drain wired-AND): a net is high when a resistor ties it to +3V3 or to a high
    select ball and nothing pulls it low; pull-downs are a TPS3700 output whose window is violated,
    a BSS138 drain whose gate is high and source low, the master switch (pin 1 to pin 6 = GND) when
    on, and the TPS546B24A PGD pin when power is bad. 47k to GND only holds an undriven net low."""
    import itertools
    where = {node: name for name, nodes in nets.items() for node in nodes}
    lib = {ref: l for ref, l, _, _ in parts}
    tbl = {ref: c for ref, _, _, c in parts}
    refs_on = defaultdict(set)
    for name, nodes in nets.items():
        for ref, pin in nodes:
            refs_on[name].add((ref, pin))
    fets = [ref for ref in lib if lib[ref].endswith("BSS138PW")] + ["Q25", "Q26"]
    # the logic nets: every net an interlock part or Antmicro's Q25/Q26 touches, plus VDD_DIMM_PG;
    # resistors from the whole design (R274, VDD_DIMM_PG's pull-up, is on the VDD sheet)
    logic = {where.get((ref, pin)) for ref, _, _, c in parts for pin in c} | \
            {where.get((q, p)) for q in ("Q25", "Q26") for p in "123"} | {"VDD_DIMM_PG"}
    logic.discard(None)
    rrefs = {ref for name in logic for ref, _ in nets[name] if re.fullmatch(r"R\d+", ref)}
    res = [(ref, where.get((ref, "1")), where.get((ref, "2"))) for ref in sorted(rrefs)]
    wins = {ref: tbl[ref]["3"][1] for ref in lib if lib[ref].endswith("TPS3700")}       # WA_<rail>_<g>
    sw = next(ref for ref in lib if lib[ref].endswith("TPS22990") and tbl[ref]["8"][1] == "VDD_DDR4")
    en = {g: where[(ref, "5")] for ref in lib if lib[ref].endswith("TPS22990")
          for g in [tbl[ref]["8"][1].split("_")[1]]}
    vpp = next(where[(ref, "3")] for ref in lib if lib[ref].endswith("TPS22918"))
    master = next(where[(ref, "1")] for ref in lib if lib[ref].endswith("CVS-03B"))
    errs = []
    gens = ("DDR4", "DDR3", "DDR2")
    if vpp != en["DDR4"]:
        errs.append(f"VPP switch ON on {vpp}, not on {en['DDR4']} (with {sw})")
    for bits in itertools.product((0, 1), repeat=12):
        m_on, pg = bits[0], bits[1]
        sel = dict(zip(gens, bits[2:5])); vdd_ok = dict(zip(gens, bits[5:8])); vcco_ok = dict(zip(gens, bits[8:11]))
        ok5 = bits[11]
        good = {f"VDD_{g}": vdd_ok[g] for g in gens} | {f"VCCO_{g}": vcco_ok[g] for g in gens} | {"VCCO_DDR5": ok5}
        high = {"+3V3": 1, "GND": 0} | {f"ILK_SEL_{g}": sel[g] for g in gens}
        val: dict = {}
        for _ in range(8):                       # to a fixed point
            new = {}
            for net in logic:
                if net in high:
                    new[net] = high[net]
                    continue
                up = any((a == net and val.get(b, high.get(b, 0)) and b != "GND") or
                         (b == net and val.get(a, high.get(a, 0)) and a != "GND") for _, a, b in res
                         if (a == net or b == net) and "GND" not in (a, b))
                down = False
                for ref, pin in refs_on[net]:
                    if ref in wins and pin in ("1", "6") and not good[wins[ref][3:]]:
                        down = True
                    if ref in fets and pin == "3":
                        g_, s_ = where.get((ref, "1")), where.get((ref, "2"))
                        if val.get(g_, high.get(g_, 0)) and not val.get(s_, high.get(s_, 0)):
                            down = True
                    if net == master and m_on:
                        down = True
                    if (ref, pin) == ("U51", "1") and not pg:
                        down = True
                new[net] = int(up and not down)
            if new == val:
                break
            val = new
        for g in gens:
            alone = not any(sel[h] for h in gens if h != g)
            want = m_on and pg and sel[g] and alone and vdd_ok[g] and vcco_ok[g]
            if bool(val[en[g]]) != bool(want):
                errs.append(f"{bits}: EN {g} {val[en[g]]}, expect {int(bool(want))}")
        rtn = val.get(where.get(("Q25", "2")), 0) == 0 and any(
            where.get((q, "3")) == where.get(("Q25", "2")) and val.get(where.get((q, "1")), 0) and
            where.get((q, "2")) == "GND" for q in fets)
        want5 = bool(m_on and ok5 and not any(sel.values()))
        if rtn != want5:
            errs.append(f"{bits}: DDR5 enable return {'grounded' if rtn else 'open'}, expect "
                        f"{'grounded' if want5 else 'open'}")
    return errs


# TPS3700 SBVS187G Electrical Characteristics: VIT+ 396-404 mV, VIT- 387-400 mV, I(INA+) +-25 nA,
# I(INB-) +-15 nA. Dividers: Yageo RT0402BRD07 thin film, 0.1 % and 25 ppm/C (RT ordering code "D"),
# each taken independently over 100 C from 25 C (-40 to 125 C, the range the TPS3700 is specified over).
VIT_RISE, VIT_FALL, I_A, I_B = (0.396, 0.404), (0.387, 0.400), 25e-9, 15e-9
R_TOL = 0.001 + 25e-6 * 100
# Each generation's supply (V) and its setpoint error. The windows watch VDDQ (MPM54304 buck 3:
# VFB3 +-1.5 %, Rev. 1.0 p. 7) and VDD_DIMM (TPS546B24A: VOUT(ACC) 0.992-1.008 V at 1 V, SLUSE15A p. 8);
# one divider serves both, so the larger, 1.5 %, is checked.
GEN_V = {"DDR5": (1.1,), "DDR4": (1.2,), "DDR3": (1.35, 1.5), "DDR2": (1.8,)}
V_MARGIN = 0.015


def _ohms(name: str) -> float:
    return float(name.replace("k", ".")) * 1000


def window_edges(rs: tuple[str, str, str]) -> dict[str, tuple[float, float]]:
    """(min, max) over every corner of: lower edge rising/falling, upper edge rising/falling (volts).
    OUTA releases when INA+ > VIT+ and asserts when INA+ < VIT-; OUTB asserts when INB- > VIT+ and
    releases when INB- < VIT- (Table 1)."""
    import itertools
    edges = defaultdict(list)
    nom = [_ohms(x) for x in rs]
    for k in itertools.product((-1, 1), repeat=5):
        r1, r2, r3 = (v * (1 + R_TOL * d) for v, d in zip(nom, k[:3]))
        rt = r1 + r2 + r3
        ia, ib = I_A * k[3], I_B * k[4]
        tha, thb = r1 * (r2 + r3) / rt, (r1 + r2) * r3 / rt
        for tag, vits in (("rise", VIT_RISE), ("fall", VIT_FALL)):
            for vit in vits:
                edges[f"lower_{tag}"].append((vit + ia * tha) * rt / (r2 + r3))
                edges[f"upper_{tag}"].append((vit + ib * thb) * rt / r3)
    return {k: (min(v), max(v)) for k, v in edges.items()}


def window_corners(windows: dict) -> tuple[list[str], list[str]]:
    """Each window accepts its generation's supplies +-V_MARGIN on a rising approach at every corner,
    and rejects every higher generation's supply -V_MARGIN. Returns (errors, notes)."""
    errs, notes = [], []
    top = max(v for vs in GEN_V.values() for v in vs)
    for g, rs in windows.items():
        e = window_edges(rs)
        for v in GEN_V[g]:
            lo, hi = v * (1 - V_MARGIN), v * (1 + V_MARGIN)
            if not lo > e["lower_rise"][1]:
                errs.append(f"{g}: {lo:.4f} V not above the lower edge's worst rising point {e['lower_rise'][1]:.4f}")
            if not hi < e["upper_rise"][0]:
                errs.append(f"{g}: {hi:.4f} V not below the upper edge's worst rising point {e['upper_rise'][0]:.4f}")
            if hi >= e["upper_fall"][0]:
                notes.append(f"{g}: from above, {hi:.4f} V may stay rejected (upper edge releases as low as "
                             f"{e['upper_fall'][0]:.4f} V): approach it from below")
        own = max(GEN_V[g])
        for h, vs in GEN_V.items():
            for v in vs:
                if own < v <= top and not v * (1 - V_MARGIN) > e["upper_rise"][1]:
                    errs.append(f"{g}: {h} at {v * (1 - V_MARGIN):.4f} V not above the upper edge's worst "
                                f"point {e['upper_rise'][1]:.4f}")
    return errs, notes


TX_226 = ("N4", "N5", "L4", "L5", "J4", "J5", "G4", "G5", "M6", "M7")    # TX pairs and MGTREFCLK1_226


def check_gty(nets: dict, rx: tuple[str, ...]) -> list[str]:
    where = {n: k for k, v in nets.items() for n in v}
    errs = [f"quad 226 receiver {b} on {where.get((FPGA, b))}, expect GND" for b in rx
            if where.get((FPGA, b)) != "GND"]
    return errs + [f"quad 226 {b} on {where[(FPGA, b)]} with others, expect unconnected" for b in TX_226
                   if (FPGA, b) in where and len(nets[where[(FPGA, b)]]) > 1]


def main() -> int:
    nets = netlist()
    rows = list(csv.DictReader(open(HERE / "socket_nets.csv")))
    pin_map = list(csv.DictReader(open(HERE / "pin_map.csv")))
    errs, open_ = check(nets, rows, pin_map)
    nball = sum(1 for r in rows if r["ball"]) + sum(1 for r in pin_map if re.match(r"(A|B|CTRL)\.", r["DDR5"]))
    print(f"{len(nets)} nets; {nball} ball-mapped socket pins checked; {len(errs)} errors")
    for e in errs[:30]:
        print("  ERROR", e)
    print("OPEN (not yet wired beyond the socket sheet): " + ", ".join(
        f"{k} x{len(v)}" for k, v in sorted(open_.items())))
    bad = [dict(r) for r in rows]
    dq = {r["signal"]: r for r in bad if r["socket"] == "DDR3" and r["signal"] in ("DQ0", "DQ1")}
    dq["DQ0"]["ball"], dq["DQ1"]["ball"] = dq["DQ1"]["ball"], dq["DQ0"]["ball"]
    ctl, _ = check(nets, bad, pin_map)
    print(f"NEGATIVE-CONTROL (DDR3 DQ0/DQ1 balls swapped): {len(ctl) - len(errs)} new errors (must be 2)")
    ctl2, _ = check(nets, rows, pin_map, {**SPD_SA, "DDR4": 1})
    print(f"NEGATIVE-CONTROL (DDR4 strap expected SA=1): {len(ctl2) - len(errs)} new errors (must be 1)")
    import gen_vdd_sheet
    parts = gen_vdd_sheet.parts()
    verrs = check_vdd(nets, parts)
    print(f"VDD sheet: {sum(len(p[3]) for p in parts)} pins of {len(parts)} parts checked; {len(verrs)} errors"
          + "".join(f"\n  ERROR {e}" for e in verrs[:20]))
    bad_parts = [(r, l, xy, {**c, "1": c["2"]} if r == "R269" else c) for r, l, xy, c in parts]   # VSEL bottom to GND twice
    vctl = check_vdd(nets, bad_parts)
    print(f"NEGATIVE-CONTROL (R269 expected GND-GND): {len(vctl) - len(verrs)} new errors (must be >= 1)")
    # BUG-002: the SW snubber must be on the netlist; expecting its capacitor on VDC must fail
    bad_snub = [(r, l, xy, {**c, "2": ("pwr", "VDC")} if r == "C397" else c) for r, l, xy, c in parts]
    sctl_v = check_vdd(nets, bad_snub)
    print(f"NEGATIVE-CONTROL (snubber C397 expected on VDC): {len(sctl_v) - len(verrs)} new errors (must be >= 1)")
    import gen_vtt_sheet
    tparts = gen_vtt_sheet.parts()
    terrs = check_vdd(nets, tparts, {})
    print(f"VTT sheet: {sum(len(p[3]) for p in tparts)} pins of {len(tparts)} parts checked; {len(terrs)} errors"
          + "".join(f"\n  ERROR {e}" for e in terrs[:20]))
    bad_t = [(r, l, xy, {**c, "6": ("glabel", "VTT_DDR4")} if r == "U52" else c) for r, l, xy, c in tparts]
    tctl = check_vdd(nets, bad_t, {})
    print(f"NEGATIVE-CONTROL (U52 REFOUT expected on VTT_DDR4): {len(tctl) - len(terrs)} new errors (must be >= 1)")
    import gen_interlock_sheet as ilk
    iparts = ilk.parts()
    ierrs = check_interlock(nets, iparts, ilk.SEL_BALLS, ilk.DDR5_FETS)
    print(f"Interlock sheet: {sum(len(p[3]) for p in iparts)} pins of {len(iparts)} parts checked; {len(ierrs)} errors"
          + "".join(f"\n  ERROR {e}" for e in ierrs[:20]))
    # a divider resistor expected on the other window's tap, and the DDR2 select on the DDR3 ball
    r1 = next(r for r, l, _, c in iparts if l.endswith("R_28k_0402"))
    bad_i = [(r, l, xy, {**c, "2": ("label", "WB_VDD_DDR4")} if r == r1 else c) for r, l, xy, c in iparts]
    ictl = check_interlock(nets, bad_i, {**ilk.SEL_BALLS, "AB14": "ILK_SEL_DDR2"}, ilk.DDR5_FETS)
    print(f"NEGATIVE-CONTROL ({r1} on the wrong tap, DDR2 select expected on AB14): "
          f"{len(ictl) - len(ierrs)} new errors (must be >= 2)")
    import gen_spd_sheet
    sparts = list(gen_spd_sheet.PARTS)
    serrs = check_vdd(nets, sparts, {"VDC": ("U20", "28")})
    print(f"SPD sheet: {sum(len(p[3]) for p in sparts)} pins of {len(sparts)} parts checked; {len(serrs)} errors"
          + "".join(f"\n  ERROR {e}" for e in serrs[:20]))
    bad_s = [(r, l, xy, {**c, "1": ("pwr", "GND")} if r == "R320" else c) for r, l, xy, c in sparts]
    sctl = check_vdd(nets, bad_s, {"VDC": ("U20", "28")})
    print(f"NEGATIVE-CONTROL (R320 presence pull-up expected on GND): {len(sctl) - len(serrs)} new errors (must be >= 1)")
    lerrs = interlock_logic(nets, iparts)
    print(f"Interlock logic: 4096 input combinations; {len(lerrs)} errors" + "".join(f"\n  ERROR {e}" for e in lerrs[:8]))
    # negative control: the inhibit FET's source on GND instead of MASTER_n (the master switch bypassed)
    qpg = next(r for r, l, _, c in iparts if l.endswith("BSS138PW") and c["1"][1] == "VDD_DIMM_PG")
    mn = next(k for k, v in nets.items() if (qpg, "2") in v)
    bad_n = {k: set(v) for k, v in nets.items()}
    bad_n[mn].discard((qpg, "2")); bad_n["GND"].add((qpg, "2"))
    lctl = interlock_logic(bad_n, iparts)
    print(f"NEGATIVE-CONTROL ({qpg} source on GND, master switch bypassed): {len(lctl)} errors (must be > 0)")
    # negative control: one cross-inhibit FET's drain on GND instead of EN_DDR4 (DDR3 select no longer inhibits DDR4)
    qx = next(r for r, l, _, c in iparts if l.endswith("BSS138PW") and c["1"][1] == "ILK_SEL_DDR3"
              and c["3"][1] == "EN_DDR4")
    en4 = next(k for k, v in nets.items() if (qx, "3") in v)
    bad_x = {k: set(v) for k, v in nets.items()}
    bad_x[en4].discard((qx, "3")); bad_x["GND"].add((qx, "3"))
    xctl = interlock_logic(bad_x, iparts)
    print(f"NEGATIVE-CONTROL ({qx} drain on GND, cross-inhibit removed): {len(xctl)} errors (must be > 0)")
    cerrs, cnotes = window_corners(ilk.WINDOW)
    print(f"Window corners: {len(ilk.WINDOW)} windows, every resistor/threshold/input-current corner; "
          f"{len(cerrs)} errors" + "".join(f"\n  ERROR {e}" for e in cerrs) + "".join(f"\n  NOTE {n}" for n in cnotes))
    cctl, _ = window_corners({**ilk.WINDOW, "DDR5": ("37k", "1k78", "19k1")})
    print(f"NEGATIVE-CONTROL (DDR5 R1 37k instead of 34k): {len(cctl) - len(cerrs)} new errors (must be >= 2)")
    from drop_blocks import RX_226
    gerrs = check_gty(nets, RX_226)
    print(f"GTY quad 226: {len(RX_226)} receiver and {len(TX_226)} TX/refclk balls checked; {len(gerrs)} errors"
          + "".join(f"\n  ERROR {e}" for e in gerrs))
    gctl = check_gty(nets, RX_226 + ("N4",))
    print(f"NEGATIVE-CONTROL (TX ball N4 expected on GND): {len(gctl) - len(gerrs)} new errors (must be 1)")
    ok = (not gerrs and len(gctl) - len(gerrs) == 1 and not errs and len(ctl) - len(errs) == 2 and len(ctl2) - len(errs) == 1
          and not verrs and len(vctl) > len(verrs) and len(sctl_v) > len(verrs) and not terrs and len(tctl) > len(terrs)
          and not ierrs and len(ictl) - len(ierrs) >= 2 and not lerrs and len(lctl) > 0 and len(xctl) > 0
          and not cerrs and len(cctl) - len(cerrs) >= 2
          and not serrs and len(sctl) > len(serrs))
    print("PASS" if ok else "FAIL")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
