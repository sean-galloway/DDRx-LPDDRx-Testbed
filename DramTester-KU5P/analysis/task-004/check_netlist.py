#!/usr/bin/env python3
"""TASK-004: check the schematic netlist against pin_map.csv and socket_nets.csv.

Exports the netlist with kicad-cli and checks, for every socket pin:

    ball-mapped signal   the net holding the FPGA ball (U34) also holds the
                         socket pin, and for DDR5 the net is named after the
                         pin_map.csv DDR5 column
    VSS                  on GND
    NC / RFU / MP        on no net with anything else
    other (supplies, SPD, A17/C2 until wired)  reported as OPEN, by net name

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

from gen_socket_sheets import KICAD, PROJECT, SOCKS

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


def check(nets: dict, rows: list[dict], pin_map: list[dict]) -> tuple[list[str], dict]:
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
        elif r["board_net"] in ("NC", "RFU"):
            if net is not None and len(nets[net]) > 1:
                errs.append(f"{tag}: no-connect pin shares {net}")
        else:
            open_[r["board_net"]].append(tag)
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
    ok = not errs and len(ctl) - len(errs) == 2
    print("PASS" if ok else "FAIL")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
