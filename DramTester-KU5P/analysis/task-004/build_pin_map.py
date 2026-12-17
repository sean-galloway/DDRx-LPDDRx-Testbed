#!/usr/bin/env python3
"""TASK-004: the DDR platform's shared FPGA pin map.

One FPGA ball serves the same position on all four sockets (DDR5 RDIMM,
DDR4, DDR3, DDR2; one module installed). Antmicro's DDR5 assignment is kept
ball for ball; the other generations are laid over it:

- data by nibble lane (spec chapter 3, rule 1): DDR4/3/2 byte b in 0-3 sits
  on DDR5 subchannel A byte b, bytes 4-7 on subchannel B bytes 0-3, the
  check bits CB0-7 on A.CB0-7. Lower nibble strobe DQSb -> the DDR5 lower
  strobe, upper nibble strobe DQS(b+9) -> the DDR5 upper strobe DQS(byte+5);
  CB strobes DQS8/DQS17 -> A.DQS4/A.DQS9. On x8 UDIMMs the upper strobe's
  true pin carries DM/DBI (rule 2).
- command/address in bank 65 byte groups 1-3 (rule 4): Antmicro's DDR5 CA
  group plus the two subchannel-B check-bit nibbles, which no other
  generation uses; three low-use lines (DDR4 A17, C2, and the NVDIMM SAVE_n) on free N12
  balls.

Inputs: Antmicro usage CSV (TASK-002), the KU5P pin dump, and the per-socket
pinouts in pinouts/. Writes pin_map.csv (one row per FPGA ball used) and
socket_nets.csv (every socket pin with the board net it lands on), and runs
the placement checks; exits non-zero on any failure.

    python3 build_pin_map.py
"""
from __future__ import annotations

import csv
import re
import sys
from collections import defaultdict
from pathlib import Path

HERE = Path(__file__).resolve().parent
T002 = HERE.parent / "task-002"
PINOUTS = HERE / "pinouts"

# --- Command/address: FPGA position (bank, group, nibble pin) per DDR4 signal
# Fixed matches to Antmicro's DDR5 function first, then the rest in order.
CA_FIXED = {
    ("65", "1U", 6): "CK0_t", ("65", "1U", 7): "CK0_c",
    ("65", "1U", 11): "PAR", ("65", "1U", 12): "ALERT_n",
    ("65", "3U", 12): "RESET_n",
    ("65", "1L", 0): "CS0_n", ("65", "1L", 1): "CS1_n",
    ("65", "2L", 0): "CS2_n", ("65", "2L", 1): "CS3_n",
    ("65", "3L", 0): "CK1_t", ("65", "3L", 1): "CK1_c",
    ("65", "3U", 6): "CK2_t", ("65", "3U", 7): "CK2_c",   # DDR2 UDIMM only
    ("64", "1U", 12): "A17", ("66", "1U", 12): "C2",
    ("64", "2U", 12): "SAVE_n",     # DDR4 NVDIMM-N save request, VDD level (Antmicro DDR4 tester: a 1.2 V ball)
}
CA_FREE_ORDER = (
    [("65", "1L", n) for n in (2, 3, 4, 5)] + [("65", "1U", n) for n in (8, 9, 10)]
    + [("65", "2L", n) for n in (2, 3, 4, 5)] + [("65", "2U", n) for n in range(6, 13)]
    + [("65", "3L", n) for n in (2, 3, 4, 5)] + [("65", "3U", n) for n in (8, 9, 10, 11)]
)
CA_REST = ([f"A{i}" for i in range(14)] + ["WE_n_A14", "CAS_n_A15", "RAS_n_A16",
           "BA0", "BA1", "BG0", "BG1", "ACT_n", "CKE0", "CKE1", "ODT0", "ODT1"])

# DDR3/DDR2 command signals -> the DDR4 signal whose ball they share.
CA_EQUIV = {s: s for s in [f"A{i}" for i in range(14)] + [
    "BA0", "BA1", "CS0_n", "CS1_n", "CS2_n", "CS3_n", "CKE0", "CKE1", "ODT0",
    "ODT1", "PAR", "ALERT_n", "RESET_n", "CK0_t", "CK0_c", "CK1_t", "CK1_c",
    "CK2_t", "CK2_c"]}
CA_EQUIV.update({"RAS_n": "RAS_n_A16", "CAS_n": "CAS_n_A15", "WE_n": "WE_n_A14",
                 "BA2": "BG0", "A14": "BG1", "A15": "ACT_n"})

# Socket pins that are not FPGA signals.
NON_FPGA = re.compile(r"^(VSS|VDD|VDDQ|VPP|VTT|VREF\w*|VDDSPD|12V\S*|NC|NF|NU|RFU|MP|"
                      r"SA[0-2]|SCL|SDA|EVENT_n|Presence)$")


def canon(sym: str, gen: str) -> list[str]:
    """Socket symbol -> canonical signal names (several for shared pins)."""
    s = sym.strip()
    s = re.sub(r"^(NC|NF)/", "", s)
    s = re.sub(r"^(BA2|A1[3-5])\d$", r"\1", s)        # footnote digit glued on
    s = {"DQ23#": "DQ23", "Par_In": "PAR", "PAR_IN": "PAR", "PARITY": "PAR",
         "Err_Out#": "ALERT_n", "ERR_OUT": "ALERT_n", "EVENT#": "EVENT_n",
         "RESET#": "RESET_n", "Vdd": "VDD", "Vss": "VSS", "VREF": "VREFCA",
         "WE_n/A14": "WE_n_A14", "CAS_n/A15": "CAS_n_A15", "RAS_n/A16": "RAS_n_A16",
         "A12/BC_n": "A12", "A10/AP": "A10", "C0/CS2_n": "CS2_n",
         "CS3_n/C1": "CS3_n", "NC/A17": "A17", "NC/C2": "C2", "C2": "C2",
         "A17": "A17", "12V/NC": "12V"}.get(s, s)
    m = re.fullmatch(r"(DQS|CK)(\d+)(#?)", s)
    if m:
        return [f"{m.group(1)}{m.group(2)}_{'c' if m.group(3) else 't'}"]
    m = re.fullmatch(r"S(\d)#", s)
    if m:
        return [f"CS{m.group(1)}_n"]
    m = re.fullmatch(r"(RAS|CAS|WE)#", s)
    if m:
        return [f"{m.group(1)}_n"]
    m = re.fullmatch(r"(DM\d)/TDQS\d+", s)
    if m:
        return [m.group(1)]
    if re.fullmatch(r"TDQS\d+#?", s):
        return ["TDQS"]                      # x8 termination strobe: the DQS ball
    if re.fullmatch(r"DM\d", s):
        return [s]
    return [s]


def load_pinout(name: str) -> dict[int, str]:
    with open(PINOUTS / name) as fh:
        return {int(r["pin"]): r["symbol"] for r in csv.DictReader(fh)}


VALID = re.compile(r"^(DQ\d+|CB\d|DQS\d+_[tc]|DM\d|CK\d_[tc]|A\d+|BA\d|BG\d|CS\d_n|"
                   r"CKE\d|ODT\d|PAR|ALERT_n|RESET_n|SAVE_n|ACT_n|C2|RAS_n|CAS_n|WE_n|"
                   r"(WE|CAS|RAS)_n_A1[456])$")
WARNINGS: list[str] = []


def merged(gen: str, files: list[str]) -> dict[int, set[str]]:
    """Union of every table's signal per pin (RDIMM, UDIMM, quad-rank...).

    Files are in priority order. A strobe name from an earlier table wins
    over a DM/TDQS alias from a later one (Micron's quad-rank sheet labels
    pin 134 "DM0/TDQS9" where the other tables have DQS10), and a name that
    is not a valid signal (the dual-rank UDIMM sheet prints "2.26" for pin
    94) is dropped with a warning.
    """
    pins: dict[int, set[str]] = defaultdict(set)
    for f in files:
        for p, sym in load_pinout(f).items():
            for c in canon(sym, gen):
                if c == "TDQS":                  # x8 termination strobe: same ball as DQS
                    continue
                if not (VALID.match(c) or NON_FPGA.match(c)):
                    WARNINGS.append(f"{gen} {f} pin {p}: '{sym}' is not a signal name; ignored")
                    continue
                if c.startswith("TDQS") or (c.startswith("DM") and any(
                        n.startswith("DQS") for n in pins[p])):
                    continue
                pins[p].add(c)
    for p, names in pins.items():          # drop NC once a real name exists
        real = {n for n in names if n not in ("NC", "NF", "NU", "RFU")}
        if real:
            pins[p] = real
    return pins


SOCKETS = {
    "DDR4": ["ddr4_dimm_antmicro_2199155.csv"],
    "DDR3": ["ddr3_rdimm_micron_MT36JSZF.csv", "ddr3_rdimm_micron_MT36KDZS.csv",
             "ddr3_rdimm_qr_micron_MT36JSZF_PDZ.csv", "ddr3_udimm_micron_MT9JSF.csv",
             "ddr3_udimm_dr_micron_MT18JSF.csv"],
    "DDR2": ["ddr2_rdimm_micron_MT18HTF.csv", "ddr2_udimm_micron_MT18HTF_AY.csv"],
}
# Pins the module sheets on hand do not show. DDR2 pin 173 is A15 (4 Gb devices; NC on smaller
# modules): Micron TN-47-03 "DDR2 Module Pinout Decode Tables" Rev. B 8/04, derived from the DDR2
# industry standards, Table 8 (240-pin RDIMM back, "A15/NC") and Table 13 (UDIMM back, "A15").
# The Micron MT18HTF sheets show NC: none of their modules uses 4 Gb parts. (ISSUE-002)
PIN_OVERRIDES = {("DDR2", 173): "A15"}


def fpga_balls():
    """(bank, group, pin) -> ball, function, DDR5 net."""
    fn = {}
    with open(T002 / "xcku5p-ffvb676-2-e.tsv") as fh:
        for r in csv.DictReader(fh, delimiter="\t"):
            fn[r["ball"]] = (r["function"], r["bank"])
    pos = {}
    with open(T002 / "xcau25p_antmicro_usage.csv") as fh:
        for r in csv.DictReader(fh):
            f, bank = fn[r["ball"]]
            m = re.search(r"_T(\d)([UL])_N(\d+)", f)
            if bank in ("64", "65", "66") and m:
                net = r["net"].split("/")[-1]
                if net.startswith("unconnected"):
                    net = ""
                pos[(bank, m.group(1) + m.group(2), int(m.group(3)))] = (r["ball"], f, net)
    return pos


def data_target(sig: str) -> str | None:
    """DDR4/3/2 data signal -> the DDR5 net on the same ball."""
    m = re.fullmatch(r"DQ(\d+)", sig)
    if m:
        k = int(m.group(1))
        return f"{'A' if k < 32 else 'B'}.DQ{k % 32}"
    m = re.fullmatch(r"CB(\d)", sig)
    if m:
        return f"A.CB{m.group(1)}"
    m = re.fullmatch(r"(?:DQS|DM|DBI)(\d+)(?:_([tc]))?", sig)
    if m:
        n, pol = int(m.group(1)), m.group(2) or "t"
        if sig.startswith("DM"):            # x8 UDIMM DM at upper-strobe true pin
            n, pol = n + 9, "t"
        byte, upper = (n, False) if n < 9 else (n - 9, True)
        if byte == 8:
            ddr5 = "A.DQS9" if upper else "A.DQS4"
        else:
            sub = "A" if byte < 4 else "B"
            b = byte % 4
            ddr5 = f"{sub}.DQS{b + 5 if upper else b}"
        return f"{ddr5}_{'P' if pol == 't' else 'N'}"
    return None


def main() -> int:
    pos = fpga_balls()
    by_net = {v[2]: (k, v) for k, v in pos.items() if v[2]}
    ca_pos = dict(CA_FIXED)
    if len(CA_FREE_ORDER) != len(CA_REST):
        raise SystemExit(f"CA plan: {len(CA_FREE_ORDER)} balls for {len(CA_REST)} signals")
    ca_pos.update(dict(zip(CA_FREE_ORDER, CA_REST)))
    ca_ball = {sig: k for k, sig in ca_pos.items()}

    rows: dict[tuple, dict] = {}
    for k, (ball, f, net) in pos.items():
        rows[k] = dict(ball=ball, bank=k[0], byte_group=k[1], nibble_pin=k[2],
                       function=f, DDR5=net, DDR4="", DDR3="", DDR2="")
    for k, sig in ca_pos.items():
        rows[k]["DDR4"] = sig
    errors, socket_rows = [], []
    for gen, files in SOCKETS.items():
        pins = merged(gen, files)
        for (g, p), sig in PIN_OVERRIDES.items():
            if g == gen:
                pins[p] = {sig}
        for p in sorted(pins):
            names = sorted(pins[p])
            fpga_names = [n for n in names if not NON_FPGA.match(n)]
            if not fpga_names:
                socket_rows.append(dict(socket=gen, pin=p, signal="/".join(names),
                                        ball="", board_net=names[0]))
                continue
            for n in fpga_names:
                tgt = data_target(n)
                if tgt:
                    if tgt not in by_net:
                        errors.append(f"{gen} pin {p} {n}: no ball for {tgt}"); continue
                    k = by_net[tgt][0]
                else:
                    d4 = n if gen == "DDR4" else CA_EQUIV.get(n)
                    if d4 is None or d4 not in ca_ball:
                        errors.append(f"{gen} pin {p} {n}: no CA ball"); continue
                    k = ca_ball[d4]
                if gen != "DDR4":
                    prev = rows[k][gen]
                    if prev and n not in prev.split("/"):
                        n = prev + "/" + n
                    rows[k][gen] = n
                elif tgt:
                    rows[k]["DDR4"] = rows[k]["DDR4"] or n
                    if n not in rows[k]["DDR4"].split("/"):
                        rows[k]["DDR4"] += "/" + n
                socket_rows.append(dict(socket=gen, pin=p, signal=n, ball=rows[k]["ball"],
                                        board_net=rows[k]["DDR5"] or f"CTRL.MEM_{rows[k]['DDR4']}"))
    errors += check(rows)
    used = [r for r in rows.values() if any(r[g] for g in ("DDR5", "DDR4", "DDR3", "DDR2"))]
    used.sort(key=lambda r: (r["bank"], r["byte_group"], r["nibble_pin"]))
    with open(HERE / "pin_map.csv", "w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=list(used[0]))
        w.writeheader(); w.writerows(used)
    with open(HERE / "socket_nets.csv", "w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=list(socket_rows[0]))
        w.writeheader(); w.writerows(socket_rows)
    summary(used)
    for w_ in WARNINGS:
        print("WARNING", w_)
    for e in errors:
        print("ERROR", e)
    return 1 if errors else 0


def check(rows) -> list[str]:
    """Strobes on byte-group clock pins; one strobe and four DQ per nibble."""
    errs = []
    for k, r in rows.items():
        for gen in ("DDR4", "DDR3", "DDR2"):
            for sig in r[gen].split("/"):
                if re.fullmatch(r"DQS\d+_[tc]", sig) and k[2] not in (0, 1, 6, 7):
                    errs.append(f"{gen} {sig} on {r['ball']} is not a byte-group strobe pin")
                if re.fullmatch(r"DQS\d+_[tc]", sig) and not re.search(r"[DQ]BC", r["function"]):
                    errs.append(f"{gen} {sig} on {r['ball']} lacks DBC/QBC")
    nib = defaultdict(lambda: defaultdict(set))
    for k, r in rows.items():
        for gen in ("DDR4", "DDR3", "DDR2"):
            for sig in r[gen].split("/"):
                m = re.fullmatch(r"DQ(\d+)", sig)
                if m:
                    nib[gen][(k[0], k[1])].add(int(m.group(1)) // 4)
    for gen, groups in nib.items():
        for g, lanes in groups.items():
            if len(lanes) != 1:
                errs.append(f"{gen}: FPGA nibble {g} mixes DIMM nibbles {sorted(lanes)}")
    return errs


def summary(used):
    for gen in ("DDR5", "DDR4", "DDR3", "DDR2"):
        n = sum(1 for r in used if r[gen])
        print(f"{gen}: {n} FPGA balls")
    shared = sum(1 for r in used if all(r[g] for g in ("DDR5", "DDR4", "DDR3", "DDR2")))
    print(f"balls used by all four: {shared}; balls used in total: {len(used)}")


if __name__ == "__main__":
    sys.exit(main())
