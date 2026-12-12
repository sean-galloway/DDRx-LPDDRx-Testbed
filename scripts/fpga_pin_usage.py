#!/usr/bin/env python3
"""Per-ball usage of the FPGA in a KiCad design, as CSV.

Exports the schematic netlist with kicad-cli, finds the FPGA by its value,
and writes one row per ball: ball, the symbol's pin function, the bank parsed
from it, the net, and a usage class (DIMM data / ECC / command, power,
ground, configuration, transceiver, other signal, unconnected).

DramTester-KU5P TASK-002 uses it for the XCAU25P side of the drop-in table:

    scripts/fpga_pin_usage.py references/rdimm-ddr5-tester/data-center-rdimm-ddr5-tester.kicad_sch \
        --fpga XCAU25P -o DramTester-KU5P/analysis/task-002/xcau25p_antmicro_usage.csv
"""
import argparse
import csv
import re
import subprocess
import sys
import tempfile
import xml.etree.ElementTree as ET
from collections import Counter
from pathlib import Path


def export_netlist(sch: Path) -> ET.Element:
    with tempfile.TemporaryDirectory() as d:
        out = Path(d) / "net.xml"
        print(f"exporting netlist from {sch} ...", file=sys.stderr, flush=True)
        r = subprocess.run(["kicad-cli", "sch", "export", "netlist", "--format", "kicadxml",
                            "-o", str(out), str(sch)], capture_output=True, text=True)
        if r.returncode != 0 or not out.is_file():
            sys.exit(f"kicad-cli failed ({r.returncode}): {r.stderr.strip()}")
        return ET.parse(out).getroot()


def bank_of(func: str) -> str:
    m = re.search(r"_(\d{2,3})(?:_[A-Z]{1,2}\d{1,2})?$", func)
    if m and (func.startswith("IO_") or func.startswith("VCCO_")):
        return m.group(1)
    m = re.match(r"MGT\w*?_(\d{3})", func)
    return m.group(1) if m else ""


def classify(net: str, func: str) -> str:
    if net.startswith("unconnected") or net.startswith("Net-("):
        return "unconnected"
    if func.startswith("GND") or re.search(r"\bGND\b|^/?GND", net):
        return "ground"
    if re.match(r"(VCC|MGTAV|MGTVCC|VBATT|VREF)", func):
        return "power"
    if func.startswith("MGT"):
        return "transceiver"
    if "RDIMM" in net:
        if re.search(r"\.CB\d|DQS[89]_", net):
            return "dimm-ecc"
        if re.search(r"\.DQS?\d", net):
            return "dimm-data"
        return "dimm-ca-ctrl"
    if not func.startswith("IO_"):
        return "config-dedicated"
    return "other-signal"


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("schematic", type=Path)
    ap.add_argument("--fpga", required=True, help="substring of the FPGA symbol's value, e.g. XCAU25P")
    ap.add_argument("-o", "--output", type=Path, required=True)
    a = ap.parse_args()

    root = export_netlist(a.schematic)
    refs = [c.get("ref") for c in root.iter("comp") if a.fpga in (c.findtext("value") or "")]
    if len(refs) != 1:
        sys.exit(f"expected one FPGA matching {a.fpga!r}, found {refs}")
    ref = refs[0]
    rows = []
    for n in root.iter("net"):
        for x in n.iter("node"):
            if x.get("ref") == ref:
                func = x.get("pinfunction") or ""
                rows.append({"ball": x.get("pin"), "function": func, "bank": bank_of(func),
                             "net": n.get("name"), "class": classify(n.get("name"), func)})
    if not rows:
        sys.exit(f"{ref} has no pins in the netlist")
    rows.sort(key=lambda r: (re.sub(r"\d", "", r["ball"]).rjust(2), int(re.sub(r"\D", "", r["ball"]) or 0)))
    a.output.parent.mkdir(parents=True, exist_ok=True)
    with a.output.open("w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)
    print(f"{ref}: {len(rows)} balls -> {a.output}", file=sys.stderr)
    for k, v in sorted(Counter(r["class"] for r in rows).items()):
        print(f"  {k:18} {v}", file=sys.stderr)
    return 0


if __name__ == "__main__":
    sys.exit(main())
