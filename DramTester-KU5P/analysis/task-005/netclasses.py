"""Net-class patterns for the DDR platform board (TASK-005 step 2).

Shared by set_netclasses.py (writes the .kicad_pro) and check_netclasses.py
(verifies it against KiCad's own resolution).

Policy (Micro Architect, 2026-12-17): Antmicro's classes and impedances for
all four sockets. The bus nets carry the DDR5 sheet's names because the
DDR4, DDR3 and DDR2 sockets share them, so Antmicro's DDR5 patterns already
cover the shared data, strobe, CA and clock nets. This module only
  - drops patterns that match no net on this board (Ethernet, HDMI, SD,
    HyperRAM and the pre-rename supply paths), and
  - adds the nets Antmicro left in Default that belong to a class: the
    rest of the command/control group, the DDR4-only address bits A17 and
    C2 (socket_nets.csv), and the supply rails TASK-004 added or renamed.
"""
from __future__ import annotations

import fnmatch
import re

# (netclass, pattern) added to Antmicro's list. Patterns use KiCad's
# anchored wildcard syntax.
ADDED: tuple[tuple[str, str], ...] = (
    # command/control: Antmicro's CA class (50 ohm SE) for the rest of the
    # group UG583 times together with CA (Tables 41, 44)
    ("50Ohm-se", "/DDR5 RDIMM/?.CS*"),
    ("50Ohm-se", "/DDR5 RDIMM/?.PAR"),
    ("50Ohm-se", "/DDR5 RDIMM/CTRL.MEM_A17"),
    ("50Ohm-se", "/DDR5 RDIMM/CTRL.MEM_C2"),
    # nets whose sheet was renamed; Antmicro's patterns named the old paths
    # ("/Debug FTDI/DBG_USB_?", "/HyperRAM + QSPI Flash/IO?")
    ("90Ohm-diff", "/Debug FTDI + VNA/DBG_USB_?"),
    ("50Ohm-se", "/QSPI Flash/IO?"),
    # FPGA rails renamed for the XCKU5P (TASK-004); Antmicro's +1V0,
    # +1V0_MGTAVCC, +1V1, +1V2 patterns were their Supply entries
    ("Supply", "+0V85"),
    ("Supply", "+0V9_MGTAVCC"),
    ("Supply", "+1V8_MGTVCCAUX"),
    ("Supply", "+2V5_AUX"),
    # regulator sense and local nodes, as Antmicro classed them, under the
    # sheet paths they have now
    ("Supply", "/Supply/DC-DC */*_SEN_?"),
    ("Supply", "/Supply/DC-DC */*_local"),
    # DIMM rails (TASK-004, spec chapter 4)
    ("Supply", "VDDQ"),
    ("Supply", "VDD_DIMM"),
    ("Supply", "VDD_DDR2"),
    ("Supply", "VDD_DDR3"),
    ("Supply", "VDD_DDR4"),
    ("Supply", "VPP_DDR4"),
    ("Supply", "VTT_DDR3"),
    ("Supply", "VTT_DDR4"),
    ("Supply", "VDDSPD"),
    # 12V class (0.2 mm clearance) for the new DDR4 12 V rail only; Antmicro
    # left +12V in Default and routed it at 0.15 mm, so it stays there
    ("12V", "DDR4_12V"),
)

# What the checker requires of KiCad's resolved class, by net-name regex
# (first match wins). Nets matching none are not checked.
EXPECTED: tuple[tuple[str, str], ...] = (
    (r"/DDR5 RDIMM/[AB]\.DQS\d+_[PN]", "80Ohm-diff_DQS"),
    (r"/DDR5 RDIMM/[AB]\.(DQ\d+|CB\d+)", "40Ohm-se_DQ"),
    (r"/DDR5 RDIMM/CTRL\.CK_[PN]", "100Ohm-diff"),
    (r"/DDR5 RDIMM/[AB]\.(CA\d+|CS\d+_c|PAR)", "50Ohm-se"),
    (r"/DDR5 RDIMM/CTRL\.MEM_(A17|C2)", "50Ohm-se"),
    (r"VDDQ|VDD_DIMM|VDD_DDR[234]|VPP_DDR4|VTT_DDR[34]|VDDSPD", "Supply"),
    (r"\+0V85|\+0V9_MGTAVCC|\+1V8_MGTVCCAUX|\+2V5_AUX|\+1V8|\+3V3|GND", "Supply"),
    (r"DDR4_12V", "12V"),
    (r"\+12V", "Default"),
    (r"/Debug FTDI \+ VNA/DBG_USB_[PN]", "90Ohm-diff"),
    (r"/QSPI Flash/IO\d|/FPGA Config/FLASH\..*", "50Ohm-se"),
)


def matches(pattern: str, net: str) -> bool:
    """KiCad netclass pattern match: anchored wildcard, or anchored regex.

    check_netclasses.py confirms this agrees with KiCad on every net.
    """
    if fnmatch.fnmatchcase(net, pattern):
        return True
    try:
        return re.fullmatch(pattern, net) is not None
    except re.error:
        return False


def expected_class(net: str) -> str | None:
    for rx, cls in EXPECTED:
        if re.fullmatch(rx, net):
            return cls
    return None


def resolve(patterns: list[dict], net: str) -> str:
    """Class of the first pattern matching the net, else Default."""
    for p in patterns:
        if matches(p["pattern"], net):
            return p["netclass"]
    return "Default"


def updated(patterns: list[dict], nets: set[str]) -> tuple[list[dict], list[dict]]:
    """Return (new pattern list, dropped patterns). Input is not modified."""
    kept = [p for p in patterns if any(matches(p["pattern"], n) for n in nets)]
    dropped = [p for p in patterns if p not in kept]
    have = {(p["netclass"], p["pattern"]) for p in kept}
    added = [{"netclass": c, "pattern": pat} for c, pat in ADDED if (c, pat) not in have]
    return kept + added, dropped
