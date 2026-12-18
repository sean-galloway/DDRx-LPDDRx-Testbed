"""Write UG583's DIMM matching rules into the board's .kicad_dru (TASK-005
step 2), between marker lines, so a re-run replaces only its own block.
Antmicro's width and gap rules above the block are untouched.

    python3 gen_length_rules.py [--dry-run]

Sources: UG583 v1.29 Tables 40-41 and 43-44 (DDR3 and DDR4 DIMM: the
matching rules are the same for both), mil values as UG583 prints them.
KiCad's skew constraint bounds the spread of the matched nets' lengths
(longest minus each), which is at least as tight as UG583's "+-" to the
strobe or clock. U34's pads carry pad-to-die lengths (Antmicro's, from the
package delays at UG583's 169.5 ps/in; identical for the XCKU5P), so the
lengths include the package, as UG583 requires.

Byte groups follow the FPGA byte lanes (Vivado PIN_FUNC T0-T3, U/L): a
byte is DQ 8i..8i+7 with strobes DQSi (lower nibble) and DQS(i+5) (upper);
the ECC byte is CB0-7 with DQS4 and DQS9.

Absolute lengths (UG583's totals; TASK-009's 115 mm to the first socket)
are not KiCad rules: KiCad measures a whole net, and a net here runs on
through all four sockets. The step 5 length report measures to each socket.
"""
from __future__ import annotations

import argparse
import sys

import netlist as nl

DRU = nl.KICAD / f"{nl.PROJECT}.kicad_dru"
BEGIN = "# --- BEGIN TASK-005 UG583 length rules (gen_length_rules.py) ---"
END = "# --- END TASK-005 UG583 length rules ---"
MIL = 0.0254  # mm

DQ_TO_DQS = 58 * MIL     # +-10 ps, Tables 40 and 43
PAIR = 12 * MIL          # DQS P to N and CK P to N, 2 ps, Tables 40-41, 43-44
CA_TO_CK = 47 * MIL      # +-8 ps, Tables 41 and 44
SHEET = "/DDR5 RDIMM/"
CA = [f"{s}.{n}" for s in "AB" for n in [f"CA{i}" for i in range(7)] + ["CS0_c", "CS1_c", "PAR"]]
CA += ["CTRL.MEM_A17", "CTRL.MEM_C2"]   # DDR4 A17 and C2 (socket_nets.csv)
CK = ["CTRL.CK_P", "CTRL.CK_N"]


def byte_groups() -> dict[str, list[str]]:
    groups = {}
    for sub in "AB":
        for i in range(4):
            dq = [f"{sub}.DQ{8 * i + b}" for b in range(8)]
            groups[f"{sub}_byte{i}"] = dq + _strobes(sub, i)
        groups[f"{sub}_ecc"] = [f"{sub}.CB{b}" for b in range(8)] + _strobes(sub, 4)
    return groups


def _strobes(sub: str, i: int) -> list[str]:
    return [f"{sub}.DQS{k}_{pn}" for k in (i, i + 5) for pn in "PN"]


def _cond(nets: list[str]) -> str:
    return " || ".join(f"A.NetName == '{SHEET}{n}'" for n in nets)


def _rule(name: str, nets: list[str], skew: float, pairs: bool = False, why: str = "") -> str:
    opt = " (within_diff_pairs)" if pairs else ""
    return (f"(rule \"{name}\"\n# {why}\n\t(condition \"{_cond(nets)}\")\n"
            f"\t(constraint skew (max {skew:.4f}mm){opt}))\n")


def rules() -> str:
    out = [BEGIN, ""]
    for name, nets in byte_groups().items():
        out.append(_rule(f"UG583_DQ_DQS_{name}", nets, DQ_TO_DQS,
                         why="DQ/DM to DQS within the byte: 58 mil (UG583 Tables 40, 43)"))
    strobes = [f"{s}.DQS{k}_{pn}" for s in "AB" for k in range(10) for pn in "PN"]
    out.append(_rule("UG583_DQS_pairs", strobes, PAIR, pairs=True,
                     why="DQS P to N: 12 mil (UG583 Tables 40, 43)"))
    out.append(_rule("UG583_CK_pair", CK, PAIR, pairs=True,
                     why="CK P to N: 12 mil (UG583 Tables 41, 44)"))
    out.append(_rule("UG583_CA_CK", CA + CK, CA_TO_CK,
                     why="address/command/control to CK: 47 mil (UG583 Tables 41, 44)"))
    out.append(END)
    return "\n".join(out) + "\n"


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--dry-run", action="store_true")
    args = ap.parse_args()
    text = DRU.read_text()
    if BEGIN in text:
        head, _, rest = text.partition(BEGIN)
        _, _, tail = rest.partition(END + "\n")
    else:
        head, tail = text.rstrip("\n") + "\n\n", ""
    new = head + rules() + tail
    n = new.count("(rule ")
    print(f"{DRU.name}: {text.count('(rule ')} rules -> {n}")
    if not args.dry_run:
        DRU.write_text(new)
        print(f"wrote {DRU}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
