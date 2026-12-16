#!/usr/bin/env python3
"""TASK-004: check the schematic netlist against pin_map.csv and socket_nets.csv.

Exports the netlist with kicad-cli and checks, for every socket pin:

    ball-mapped signal   the net holding the FPGA ball (U34) also holds the
                         socket pin, and for DDR5 the net is named after the
                         pin_map.csv DDR5 column
    VSS                  on GND
    NC / RFU / MP        on no net with anything else
    VDDSPD, SA0-SA2      on the socket's SPD rail, or GND for a 0 strap bit
    SCL, SDA, EVENT_n    with the legacy SPD sheet's FPGA ball (DDR3/DDR2) or
                         the PCA9517 A side (DDR4 SCL/SDA, never a ball)
    other (module supplies until wired)  reported as OPEN, by net name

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
    import gen_vtt_sheet
    tparts = gen_vtt_sheet.parts()
    terrs = check_vdd(nets, tparts, {})
    print(f"VTT sheet: {sum(len(p[3]) for p in tparts)} pins of {len(tparts)} parts checked; {len(terrs)} errors"
          + "".join(f"\n  ERROR {e}" for e in terrs[:20]))
    bad_t = [(r, l, xy, {**c, "6": ("glabel", "VTT_DDR4")} if r == "U52" else c) for r, l, xy, c in tparts]
    tctl = check_vdd(nets, bad_t, {})
    print(f"NEGATIVE-CONTROL (U52 REFOUT expected on VTT_DDR4): {len(tctl) - len(terrs)} new errors (must be >= 1)")
    ok = (not errs and len(ctl) - len(errs) == 2 and len(ctl2) - len(errs) == 1
          and not verrs and len(vctl) > len(verrs) and not terrs and len(tctl) > len(terrs))
    print("PASS" if ok else "FAIL")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
