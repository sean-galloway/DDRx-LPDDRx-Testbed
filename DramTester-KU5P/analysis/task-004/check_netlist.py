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

from gen_socket_sheets import KICAD, PROJECT, SOCKS, SPD_BUS, SPD_RAIL, SPD_SA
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
    ok = not errs and len(ctl) - len(errs) == 2 and len(ctl2) - len(errs) == 1
    print("PASS" if ok else "FAIL")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
