"""Update the project's net-class patterns (TASK-005 step 2): drop the ones
that match no net, add netclasses.ADDED. Classes and their rules are
untouched (Antmicro's).

    python3 set_netclasses.py [--dry-run]

Net names come from the schematic netlist (kicad-cli). The .kicad_pro is
rewritten with json indent 2, which round-trips KiCad's file byte for byte.
Verify with check_netclasses.py.
"""
from __future__ import annotations

import argparse
import json
import sys

import netclasses as ncl
import netlist as nl

PRO = nl.KICAD / f"{nl.PROJECT}.kicad_pro"


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--dry-run", action="store_true")
    args = ap.parse_args()

    text = PRO.read_text()
    if json.dumps(json.loads(text), indent=2, ensure_ascii=False) + "\n" != text:
        sys.exit(f"{PRO.name}: does not round-trip through json; not rewriting it")
    pro = json.loads(text)

    _, nodes = nl.schematic()
    nets = set(nodes.values())
    old = pro["net_settings"]["netclass_patterns"]
    new, dropped = ncl.updated(old, nets)

    for p in dropped:
        print(f"drop  {p['netclass']:16} {p['pattern']}")
    for p in new[len(old) - len(dropped):]:
        hits = sum(ncl.matches(p["pattern"], n) for n in nets)
        print(f"add   {p['netclass']:16} {p['pattern']}  ({hits} nets)")
        if hits == 0:
            sys.exit(f"added pattern {p['pattern']!r} matches no net")
    print(f"patterns: {len(old)} -> {len(new)} ({len(dropped)} dropped)")

    if not args.dry_run:
        out = {**pro, "net_settings": {**pro["net_settings"], "netclass_patterns": new}}
        PRO.write_text(json.dumps(out, indent=2, ensure_ascii=False) + "\n")
        print(f"wrote {PRO}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
