#!/usr/bin/env python3
"""TASK-004: check drop_blocks.py's edit by diffing the netlist against a base commit.

Exports both netlists with kicad-cli (from `git archive` of kicad/ at --base and at --after) and
checks the edit as it was made, at e4f3125; later sheets add parts and nets, so the working tree is
not the "after" side. Later edits to the freed pins (quad 226's receivers to GND) are checked by
check_netlist.py:

    gone        every part of the Ethernet and HDMI + SD sheets, the HyperRAM parts and the
                MGT sheet's HDMI capacitors is absent; nothing else is
    balls       every FPGA (U34) pin that was on a dropped net is alone on its net (no-connect),
                and the set equals the expected list (DROPPED_BALLS, by interface)
    kept        for every other surviving node, the set of surviving nodes it shares a net with
                is unchanged (net names may move with the sheet rename; contents may not), except
                the +1V2 rail, which becomes +2V5_AUX and joins the SPD sheet's +2V5_AUX
    added       R276/R277: pin 1 with U39 SCL/SDA (pins 22/23), pin 2 on +3V3

Negative controls: moving one kept node to another net must give 2 errors; leaving one dropped
ball on its old net must give 1.

    python3 check_drop_blocks.py [--base 42e211b] [--after e4f3125]
"""
from __future__ import annotations

import argparse
import re
import subprocess
import sys
import tempfile
from pathlib import Path

from gen_socket_sheets import KICAD, PROJECT

REPO = KICAD.parents[1]
FPGA = "U34"
GONE_SHEETS = ("/Ethernet/", "/HDMI + SD Card/")
HYPERRAM_PARTS = {"U1", "C1", "C2", "C3", "C4", "R1", "R2"}
MGT_CAPS = {f"C{n}" for n in (244, 245, 275, 276, 279, 289, 290, 291, 292, 293, 302, 303, 304, 305, 306, 307)}
PULLUPS = {"R276": ("U39", "22"), "R277": ("U39", "23")}       # SI5319 SCL, SDA
DROPPED_BALLS = {
    "Ethernet RGMII": "A15 A17 A18 A19 A20 A24 A25 B15 B17 B21 B24 C17 C21 C22 C23 D21 E21",
    "HyperRAM": "",            # filled from the base netlist (the HyperRAM.* nets)
    "microSD": "E20 F18 F19 F20 G20 G21 H19",
    "HDMI I2C and GPIO": "H12 J12 H13 J13 F14 B12 C12 C13 B14",
    "HDMI GTY lanes and refclk": "M1 M2 K1 K2 H1 H2 N4 N5 L4 L5 J4 J5 G4 G5 M6 M7",
}


def export(kicad_dir: Path) -> str:
    with tempfile.TemporaryDirectory() as d:
        out = Path(d) / "x.net"
        subprocess.run(["kicad-cli", "sch", "export", "netlist", "--format", "kicadsexpr", "-o", str(out),
                        str(kicad_dir / f"{PROJECT}.kicad_sch")], check=True, capture_output=True)
        return out.read_text()


def parse(text: str) -> tuple[dict[str, str], dict[str, set[tuple[str, str]]]]:
    sheet = {m.group(1): m.group(2) for m in
             re.finditer(r'\(comp\s+\(ref "([^"]+)"\).*?\(sheetpath\s+\(names "([^"]*)"\)', text, re.S)}
    nets = {}
    for m in re.finditer(r'\(net\s+\(code "\d+"\)\s+\(name "([^"]*)"(.*?)\n\t\t\)', text, re.S):
        nets[m.group(1)] = set(re.findall(r'\(ref "([^"]*)"\)\s+\(pin "([^"]*)"\)', m.group(2)))
    return sheet, nets


def base_netlist(rev: str) -> str:
    with tempfile.TemporaryDirectory() as d:
        arch = subprocess.run(["git", "-C", str(REPO), "archive", rev, "DramTester-KU5P/kicad"],
                              check=True, capture_output=True).stdout
        subprocess.run(["tar", "-x", "-C", d], input=arch, check=True)
        return export(Path(d) / "DramTester-KU5P" / "kicad")


def check(before: tuple, after: tuple) -> list[str]:
    (bsheet, bnets), (asheet, anets) = before, after
    errs = []
    gone = {r for r, s in bsheet.items() if s in GONE_SHEETS} | HYPERRAM_PARTS | MGT_CAPS
    missing = set(bsheet) - set(asheet)
    if missing != gone:
        errs.append(f"parts gone {sorted(missing - gone)} unexpectedly, kept {sorted(gone - missing)}")
    if set(asheet) - set(bsheet) != set(PULLUPS):
        errs.append(f"parts added: {sorted(set(asheet) - set(bsheet))}, expect {sorted(PULLUPS)}")
    bwhere = {n: k for k, v in bnets.items() for n in v}
    awhere = {n: k for k, v in anets.items() for n in v}
    hyper = {p for k, v in bnets.items() if "HyperRAM." in k for r, p in v if r == FPGA}
    expect = {p for s in DROPPED_BALLS.values() for p in s.split()} | hyper
    # a ball is dropped when its net reached a dropped part and nothing but the ball survives on it
    dropped = {p for k, v in bnets.items() for r, p in v
               if r == FPGA and ({x for x, _ in v} & gone) and {n for n in v if n[0] not in gone} == {(FPGA, p)}}
    if dropped != expect:
        errs.append(f"dropped balls differ from the list: extra {sorted(dropped - expect)},"
                    f" missing {sorted(expect - dropped)}")
    for p in sorted(expect):
        net = awhere.get((FPGA, p))
        if net is not None and len(anets[net]) > 1:
            errs.append(f"ball {p} still on {net} with {sorted(anets[net] - {(FPGA, p)})[:3]}")
    # kept nodes: same surviving neighbours, with +1V2 renamed into +2V5_AUX
    keep = {n for n in bwhere if n[0] not in gone and not (n[0] == FPGA and n[1] in expect)}

    def peers(nets, where, node, rail_merge):
        name = where.get(node)
        if name is None:
            return frozenset()
        group = set(nets[name])
        if rail_merge and name in ("+1V2", "+2V5_AUX"):
            group = set(nets.get("+1V2", set())) | set(nets.get("+2V5_AUX", set()))
        return frozenset(group & keep)

    for n in sorted(keep):
        b, a = peers(bnets, bwhere, n, True), peers(anets, awhere, n, False)
        if b != a:
            errs.append(f"{n[0]}.{n[1]}: was with {sorted(b - a)[:3]} (net {bwhere.get(n)}), now with"
                        f" {sorted(a - b)[:3]} (net {awhere.get(n)})")
    if "+1V2" in anets:
        errs.append("+1V2 still exists")
    for ref, node in PULLUPS.items():
        if awhere.get((ref, "1")) != awhere.get(node) or awhere.get(node) is None:
            errs.append(f"{ref} pin 1 not with {node}")
        if awhere.get((ref, "2")) != "+3V3":
            errs.append(f"{ref} pin 2 on {awhere.get((ref, '2'))}, expect +3V3")
    return errs


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--base", default="42e211b", help="commit before drop_blocks.py ran")
    ap.add_argument("--after", default="e4f3125", help="commit drop_blocks.py's edit landed in")
    args = ap.parse_args()
    before, after = parse(base_netlist(args.base)), parse(base_netlist(args.after))
    errs = check(before, after)
    print(f"netlist {args.after} vs {args.base}: {len(before[0])} -> {len(after[0])} parts, {len(errs)} errors"
          + "".join(f"\n  {e}" for e in errs[:40]))
    # negative controls on copies of the after netlist
    sheet, nets = after
    nets1 = {k: set(v) for k, v in nets.items()}
    node = ("U39", "22")
    src = next(k for k, v in nets1.items() if node in v)
    nets1[src].discard(node)
    nets1["+3V3"].add(node)
    n1 = len(check(before, (sheet, nets1)))
    nets2 = {k: set(v) for k, v in nets.items()}
    ball = next(k for k, v in nets2.items() if (FPGA, "A15") in v)
    nets2[ball].discard((FPGA, "A15"))
    nets2["+3V3"].add((FPGA, "A15"))
    n2 = len(check(before, (sheet, nets2)))
    print(f"NEGATIVE-CONTROL (U39 SCL moved to +3V3): {n1} errors (must be >= 2)")
    print(f"NEGATIVE-CONTROL (dropped ball A15 left on a net): {n2} errors (must be 1)")
    ok = not errs and n1 >= 2 and n2 == 1
    print("PASS" if ok else "FAIL")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
