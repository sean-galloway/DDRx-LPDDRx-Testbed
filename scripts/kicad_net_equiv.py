#!/usr/bin/env python3
"""Compare the connectivity of two KiCad schematics, net by net.

Exports each root schematic's netlist with kicad-cli and compares every net
as a set of (reference, pin) nodes, keyed by net name. Net codes are ignored
(KiCad renumbers them on any save). Exits 1 if any net differs.

Use it after any change that should not alter connectivity: a format upgrade,
a sheet reorganisation, a symbol swap. The KiCad 10 upgrade of the DDR
platform working copy (TASK-001) showed why: `kicad-cli sch upgrade` dropped
the root sheet's bus aliases and split 275 nets, with no error.

    scripts/kicad_net_equiv.py references/rdimm-ddr5-tester/data-center-rdimm-ddr5-tester.kicad_sch \
        DramTester-KU5P/kicad/data-center-rdimm-ddr5-tester.kicad_sch
"""
import argparse
import re
import subprocess
import sys
import tempfile
from pathlib import Path


def netlist(sch: Path, out: Path) -> dict:
    print(f"exporting netlist from {sch} ...", file=sys.stderr, flush=True)
    r = subprocess.run(["kicad-cli", "sch", "export", "netlist", "--format", "kicadsexpr",
                        "-o", str(out), str(sch)], capture_output=True, text=True)
    if r.returncode != 0 or not out.is_file():
        sys.exit(f"kicad-cli failed on {sch} ({r.returncode}): {r.stderr.strip()}")
    text = out.read_text()
    start = text.find("(nets")
    if start < 0:
        sys.exit(f"no (nets ...) section in the netlist of {sch}")
    nets = {}
    for blk in re.split(r"\n\t\t\(net\b", text[start:])[1:]:
        name = re.search(r'\(name "([^"]*)"\)', blk)
        if name:
            nets[name.group(1)] = frozenset(re.findall(r'\(ref "([^"]+)"\)\s*\(pin "([^"]+)"\)', blk))
    return nets


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("old", type=Path, help="root .kicad_sch of the reference")
    ap.add_argument("new", type=Path, help="root .kicad_sch to check")
    ap.add_argument("--show", type=int, default=20, help="differing nets to list (default 20)")
    a = ap.parse_args()
    with tempfile.TemporaryDirectory() as d:
        old = netlist(a.old, Path(d) / "old.net")
        new = netlist(a.new, Path(d) / "new.net")
    diff = sorted(k for k in set(old) | set(new) if old.get(k) != new.get(k))
    print(f"nets: {len(old)} old, {len(new)} new, {len(diff)} differ")
    for k in diff[:a.show]:
        o, n = old.get(k), new.get(k)
        what = "only old" if n is None else "only new" if o is None else f"nodes -{len(o - n)} +{len(n - o)}"
        print(f"  {k}: {what}")
    return 1 if diff else 0


if __name__ == "__main__":
    sys.exit(main())
