#!/usr/bin/env python3
"""TASK-004: DDR4/DDR3/DDR2 socket sub-sheets inside the DDR5 sheet.

Every socket pin gets the board net socket_nets.csv names for it:

    A.* / B.* / CTRL.*   local label, a member of the DDR5 sheet's
                         A/B/CTRL{DDR5_RDIMM} buses (one hierarchical bus label
                         per group, so the pin lands on the same net as the
                         DDR5 socket and the FPGA ball)
    VSS                  GND power symbol
    NC, RFU, MP          no-connect flag
    VDDSPD, SA0-SA2      power symbols: the socket's SPD rail (SPD_RAIL) and
                         its address strap (SPD_SA; a 1 bit ties to VDDSPD)
    SCL, SDA, EVENT_n    global labels, joined to the legacy SPD sheet
    12V, Presence        (DDR4 NVDIMM-N) global labels DDR4_12V, DDR4_PRESENCE, same sheet
                         (gen_spd_sheet.py) and the FPGA balls there
    anything else        hierarchical label = a sheet pin on the DDR5 sheet:
                         module supplies for now. Those pins are left open
                         in the parent until the supply work lands; ERC
                         lists them.

DDR4-only lines on free balls (A17, C2) are CTRL.MEM_* members: this script
adds them to the DDR5_RDIMM alias in the .kicad_pro and puts a CTRL.MEM_*
label on the FPGA ball in fpga-hp-banks.kicad_sch (replacing its no-connect
flag).

Writes kicad/generated/<gen>-socket.kicad_sch and rewrites the generated
block of ddr5-rdimm.kicad_sch (the three sheet symbols and their bus stubs,
found by their fixed uuids, so a rerun replaces rather than adds).

    python3 gen_socket_sheets.py

DDR4 uses Antmicro's symbol (Bus_DDR4_2199155-1, Apache-2.0) from their DDR4
tester, copied from references/data-center-dram-tester/DDR4.kicad_sch.
"""
from __future__ import annotations

import csv
import json
import re
import uuid
from dataclasses import dataclass
from pathlib import Path

HERE = Path(__file__).resolve().parent
KICAD = HERE.parent.parent / "kicad"
REF = HERE.parents[2] / "references" / "data-center-dram-tester"
PROJECT = "data-center-rdimm-ddr5-tester"
PARENT = KICAD / "ddr5-rdimm.kicad_sch"
GEN_DIR = KICAD / "generated"
ROOT_UUID = "1faa6543-e26a-4449-8bac-ee14b9f19e5f"
DDR5_SHEET_UUID = "00000000-0000-0000-0000-000061827943"
BUS_GROUPS = ("A", "B", "CTRL")
ALIAS = "DDR5_RDIMM"
G = 2.54


@dataclass(frozen=True)
class Sock:
    gen: str
    ref: str
    page: str
    lib_id: str
    footprint: str


SOCKS = (
    Sock("DDR4", "J18", "19", "antmicroMemoryConnectorsPCCardSockets:Bus_DDR4_2199155-1",
         "antmicro:Bus_DDR4_Socket_DIMM_2199155-1"),
    Sock("DDR3", "J19", "20", "dramtester:DIMM-240_DDR3", "dramtester:DIMM-240_DDR3_TE_1-1932000-0"),
    Sock("DDR2", "J20", "21", "dramtester:DIMM-240_DDR2", "dramtester:DIMM-240_DDR2_TE_3-1489841-1"),
)


# Legacy SPD bus (spec chapter 4): DDR3/DDR2 on the 3.3 V segment, DDR4 behind
# a PCA9517 at its 2.5 V VDDSPD. SA = 6/7 avoided (DDR4 page-select 0x36/0x37).
SPD_SA = {"DDR4": 0, "DDR3": 1, "DDR2": 2}
SPD_RAIL = {"DDR4": "+2V5_AUX", "DDR3": "+3V3", "DDR2": "+3V3"}
SPD_BUS = {"DDR4": "LSPD_2V5", "DDR3": "LSPD", "DDR2": "LSPD"}
POWER_LIB = {"GND": "antmicropower:GND", "+3V3": "antmicropower:+3V3", "+2V5_AUX": "dramtester:+2V5_AUX",
             "VDC": "antmicropower:VDC", "VDDQ": "antmicropower:VDD"}   # Antmicro's VDDQ: their VDD symbol, value VDDQ


def U(*parts: str) -> str:
    """Deterministic uuid, so regeneration gives no diff."""
    return str(uuid.uuid5(uuid.NAMESPACE_URL, "dramtester/sheets/" + "/".join(parts)))


def block(text: str, start: int) -> str:
    depth = 0
    for j in range(start, len(text)):
        depth += {"(": 1, ")": -1}.get(text[j], 0)
        if depth == 0:
            return text[start:j + 1]
    raise ValueError("unbalanced s-expression")


def dramtester_symbol(lib_id: str) -> str:
    """A dramtester library symbol as a lib_symbols entry, named by lib_id."""
    nick, name = lib_id.split(":")
    text = (KICAD / "lib" / f"{nick}.kicad_sym").read_text()
    body = block(text, text.index(f'(symbol "{name}"'))
    return body.replace(f'(symbol "{name}"', f'(symbol "{lib_id}"', 1)


def board_symbol(lib_id: str) -> str:
    """A symbol embedded in one of Antmicro's board sheets (the first sheet that has it)."""
    for f in sorted(KICAD.glob("*.kicad_sch")):
        text = f.read_text()
        i = text.find(f'(symbol "{lib_id}"')
        if i >= 0:
            return block(text, i)
    raise SystemExit(f"{lib_id}: in no board sheet")


def any_symbol(lib_id: str) -> str:
    return dramtester_symbol(lib_id) if lib_id.split(":")[0] in ("dramtester", "dramtester_ic") else board_symbol(lib_id)


def lib_symbol(s: Sock) -> str:
    """The lib_symbols entry, named by lib_id."""
    if s.lib_id.startswith("dramtester:"):
        return dramtester_symbol(s.lib_id)
    text = (REF / "DDR4.kicad_sch").read_text()
    body = block(text, text.index(f'(symbol "{s.lib_id}"'))
    return re.sub(r"\(id \d+\) ", "", body)


def lib_pins(libsym: str) -> dict[int, list[tuple[str, str, float, float, int]]]:
    """unit -> [(number, name, x, y, rot)] in library coordinates (y up)."""
    out: dict[int, list] = {}
    for m in re.finditer(r'\(symbol "[^"]*_(\d+)_\d+"', libsym):
        unit = int(m.group(1))
        sub = block(libsym, m.start())
        for p in re.finditer(r'\(pin \w+ \w+\s*\(at ([-\d.]+) ([-\d.]+) (\d+)\).*?\(name "([^"]*)".*?'
                             r'\(number "([^"]*)"', sub, re.S):
            out.setdefault(unit, []).append((p.group(5), p.group(4), float(p.group(1)),
                                             float(p.group(2)), int(p.group(3))))
    return out


def alias_members() -> set[str]:
    pro = json.loads((KICAD / f"{PROJECT}.kicad_pro").read_text())
    out = set()
    for m in pro["schematic"]["bus_aliases"][ALIAS]:
        r = re.fullmatch(r"(.*)\[(\d+)\.\.(\d+)\]", m)
        out |= {f"{r.group(1)}{i}" for i in range(int(r.group(2)), int(r.group(3)) + 1)} if r else {m}
    return out


def socket_nets(gen: str) -> dict[str, str]:
    return {r["pin"]: r["board_net"] for r in csv.DictReader(open(HERE / "socket_nets.csv"))
            if r["socket"] == gen}


def spd_pin(gen: str, net: str) -> tuple[str, str] | None:
    """(kind, name) for an SPD-side socket pin: ("pwr", rail) or ("glabel", net); else None."""
    if net == "VDDSPD":
        return "pwr", SPD_RAIL[gen]
    m = re.fullmatch(r"SA([0-2])", net)
    if m:
        return ("pwr", SPD_RAIL[gen]) if SPD_SA[gen] >> int(m.group(1)) & 1 else ("pwr", "GND")
    if net in ("SCL", "SDA"):
        return "glabel", f"{SPD_BUS[gen]}_{net}"
    if net == "EVENT_n":
        return "glabel", f"{gen}_EVENT_n"
    if net in NVDIMM_LABEL:            # DDR4 NVDIMM-N pins, wired on the legacy SPD sheet
        return "glabel", f"{gen}_{NVDIMM_LABEL[net]}"
    return None


# DDR4 NVDIMM-N pins as on Antmicro's DDR4 tester (12V and SAVE_n: SAVE_n is in pin_map.csv, AE18).
NVDIMM_LABEL = {"12V": "12V", "Presence": "PRESENCE"}


def classify(net: str, members: set[str]) -> str:
    grp, _, mem = net.partition(".")
    if grp in BUS_GROUPS and mem:
        if mem not in members:
            raise SystemExit(f"board net {net}: {mem} is not in the {ALIAS} bus alias")
        return "bus"
    if net == "VSS":
        return "gnd"
    if net in ("NC", "RFU", "") or net.startswith("NC"):
        return "nc"
    return "hier"


def _eff(justify: str = "") -> str:
    j = f" (justify {justify})" if justify else ""
    return f"(effects (font (size 1.27 1.27)){j})"


LABEL_ROT = {0: (180, "right"), 180: (0, "left"), 90: (270, "right"), 270: (90, "left")}
# GND symbol points away from the body; a pin of library angle 90 (bottom of the body) takes GND at 0,
# as on Antmicro's sheets (18 of 18); this table had 90 and 270 swapped until 2026-12-16
GND_ROT = {0: 270, 180: 90, 90: 0, 270: 180}
UP_ROT = {k: (v + 180) % 360 for k, v in GND_ROT.items()}   # arrow-up rails (+3V3) likewise


def power_sym(rail: str, x: float, y: float, rot: int, ref: str, uid: str, path: str) -> str:
    """A power symbol whose pin sits on (x, y), pointing away from a pin of library angle rot."""
    srot = (GND_ROT if rail == "GND" else UP_ROT)[rot]
    return (f'  (symbol (lib_id "{POWER_LIB[rail]}") (at {x:g} {y:g} {srot}) (unit 1)'
            f' (exclude_from_sim no) (in_bom yes) (on_board yes) (dnp no) (uuid "{U(uid)}")'
            f'\n    (property "Reference" "{ref}" (at {x:g} {y:g} 0) {_eff()} (hide yes))'
            f'\n    (property "Value" "{rail}" (at {x:g} {y:g} 0) {_eff()} (hide yes))'
            f'\n    (property "Footprint" "" (at {x:g} {y:g} 0) {_eff()} (hide yes))'
            f'\n    (property "Datasheet" "" (at {x:g} {y:g} 0) {_eff()} (hide yes))'
            f'\n    (pin "1" (uuid "{U(uid, "pin")}"))'
            f'\n    (instances (project "{PROJECT}" (path "{path}" (reference "{ref}") (unit 1)))))')


STUB = 5.08          # mm of wire between a pin end and its label or power symbol, so the text clears the pin number
OUTWARD = {0: (-1, 0), 180: (1, 0), 90: (0, 1), 270: (0, -1)}   # screen direction away from the body, by pin angle


def wire(a: tuple[float, float], b: tuple[float, float], uid: str) -> str:
    return (f'  (wire (pts (xy {a[0]:g} {a[1]:g}) (xy {b[0]:g} {b[1]:g})) (stroke (width 0) (type default))'
            f' (uuid "{U(uid)}"))')


def stub(x: float, y: float, rot: int, uid: str) -> tuple[str, float, float]:
    """A wire STUB long from a pin end at (x, y), away from the body; returns it and its far end."""
    dx, dy = OUTWARD[rot]
    ex, ey = round(x + dx * STUB, 4), round(y + dy * STUB, 4)
    return wire((x, y), (ex, ey), uid + "/stub"), ex, ey


def rails_items(pins: list[tuple[str, float, float, int, str]], next_ref, path: str) -> list[str]:
    """Power pins [(rail, x, y, pin angle, uid)]: a stub each. Horizontal stubs of one rail whose ends
    fall in one column at 2.54 mm pitch are joined by a vertical wire with one symbol at the end of the
    run (GND at the bottom, pointing down; a supply at the top, pointing up); other pins get their own.
    next_ref() gives the next #PWR reference."""
    items, runs = [], {}
    for rail, x, y, rot, uid in pins:
        w, ex, ey = stub(x, y, rot, uid)
        items.append(w)
        if rot in (0, 180):
            runs.setdefault((rail, rot, ex), []).append((ey, uid))
        else:
            items.append(power_sym(rail, ex, ey, rot, next_ref(), uid + "/pwr", path))
    for (rail, rot, ex), pts in sorted(runs.items()):
        pts.sort()
        groups, cur = [], [pts[0]]
        for p in pts[1:]:
            if round(p[0] - cur[-1][0], 3) == 2.54:
                cur.append(p)
            else:
                groups.append(cur)
                cur = [p]
        groups.append(cur)
        for g in groups:
            if len(g) == 1:
                items.append(power_sym(rail, ex, g[0][0], rot, next_ref(), g[0][1] + "/pwr", path))
                continue
            for (y0, u0), (y1, _) in zip(g, g[1:]):
                items.append(wire((ex, y0), (ex, y1), u0 + "/join"))
            for y, u in g[1:-1]:
                items.append(f'  (junction (at {ex:g} {y:g}) (diameter 0) (color 0 0 0 0) (uuid "{U(u + "/jn")}"))')
            y, u = (g[-1] if rail == "GND" else g[0])
            items.append(power_sym(rail, ex, y, 90 if rail == "GND" else 270, next_ref(), u + "/pwr", path))
    return items


def label_length(name: str) -> float:
    """Approximate length (mm) of a bidirectional global label at 1.27 mm text, shape included: a fit to
    the 62 input/output labels on Antmicro's sheets (KiCad's stored Intersheetrefs offsets, worst error
    1.6 mm), plus 1.0 mm for the second arrow and 0.5 mm so the page reference never overlaps the text."""
    t = name.replace("~{", "").replace("}", "")
    w = sum(1.275 if c.isupper() else 1.148 if c.islower() else 1.181 if c.isdigit() else 0.691 if c == "_"
            else 0.174 for c in t)
    return round(2.11 + w + 1.0 + 0.5, 2)


def global_label(name: str, x: float, y: float, rot: int, uid: str) -> str:
    """A global label whose connection point sits on a pin end of library angle rot. KiCad draws the
    project's intersheet reference (Pg. n) at the stored property position, whatever its hide flag, so
    it goes past the end of the label text."""
    lrot, just = LABEL_ROT[rot]
    dx, dy = {0: (1, 0), 180: (-1, 0), 90: (0, -1), 270: (0, 1)}[lrot]
    off = label_length(name)
    px, py = round(x + dx * off, 4), round(y + dy * off, 4)
    return (f'  (global_label "{name}" (shape bidirectional) (at {x:g} {y:g} {lrot}) (fields_autoplaced yes)'
            f' {_eff(just)} (uuid "{U(uid)}")'
            f'\n    (property "Intersheetrefs" "${{INTERSHEET_REFS}}" (at {px:g} {py:g} {lrot % 180})'
            f' {_eff(just)} (hide yes)))')


def sheet(s: Sock, members: set[str]) -> tuple[str, list[str]]:
    """The child schematic text and its hierarchical label names (sheet pins)."""
    libsym = lib_symbol(s)
    units = lib_pins(libsym)
    nets = socket_nets(s.gen)
    sheet_uuid = U(s.gen, "sheet")
    path = f"/{ROOT_UUID}/{DDR5_SHEET_UUID}/{sheet_uuid}"
    items, hier, buses_used, power, rails = [], [], set(), [], set()
    x0 = 40.64
    for unit in sorted(units):
        pins = units[unit]
        xs = [p[2] for p in pins]
        ys = [p[3] for p in pins]
        X, Y = x0 - min(xs) + 25.4, 38.1 + max(ys)
        X, Y = round(X / G) * G, round(Y / G) * G
        x0 = X + max(xs) + 50.8
        sid = U(s.gen, "sym", str(unit))
        props = [("Reference", s.ref, False), ("Value", s.lib_id.split(":")[1], False),
                 ("Footprint", s.footprint, True), ("Datasheet", "", True)]
        ptxt = "".join(f'\n    (property "{k}" "{v}" (at {X + max(xs) / 2:g} {Y - max(ys) - 5.08 - 2.54 * i:g} 0)'
                       f' {_eff()}{" (hide yes)" if hide else ""})' for i, (k, v, hide) in enumerate(props))
        pin_uuids = "".join(f'\n    (pin "{n}" (uuid "{U(s.gen, "pin", n)}"))' for n, *_ in pins)
        items.append(f'  (symbol (lib_id "{s.lib_id}") (at {X:g} {Y:g} 0) (unit {unit})'
                     f' (exclude_from_sim no) (in_bom yes) (on_board yes) (dnp no)'
                     f' (uuid "{sid}"){ptxt}{pin_uuids}\n'
                     f'    (instances (project "{PROJECT}" (path "{path}" (reference "{s.ref}") (unit {unit})))))')
        for num, name, px, py, rot in pins:
            x, y = round(X + px, 4), round(Y - py, 4)
            net = nets.get(num, "NC" if num.startswith("MP") else None)
            if net is None:
                raise SystemExit(f"{s.gen} pin {num} ({name}) has no row in socket_nets.csv")
            kind = classify(net, members)
            lrot, just = LABEL_ROT[rot]
            spd = spd_pin(s.gen, net)
            if (spd and spd[0] != "glabel") or (not spd and kind == "gnd"):
                rails.add(spd[1] if spd else "GND")
                power.append((spd[1] if spd else "GND", x, y, rot, f"{s.gen}/{'pwr' if spd else 'gnd'}/{num}"))
                continue
            if not spd and kind not in ("bus", "hier"):
                items.append(f'  (no_connect (at {x:g} {y:g}) (uuid "{U(s.gen, "nc", num)}"))')
                continue
            w, x, y = stub(x, y, rot, f"{s.gen}/pin/{num}")
            items.append(w)
            if spd:
                items.append(global_label(spd[1], x, y, rot, f"{s.gen}/glbl/{num}"))
            elif kind == "bus":
                buses_used.add(net.split(".")[0])
                items.append(f'  (label "{net}" (at {x:g} {y:g} {lrot}) {_eff(just + " bottom")}'
                             f' (uuid "{U(s.gen, "lbl", num)}"))')
            else:
                hier.append(net)
                items.append(f'  (hierarchical_label "{net}" (shape passive) (at {x:g} {y:g} {lrot})'
                             f' {_eff(just)} (uuid "{U(s.gen, "hl", num)}"))')
    refs = (f"#PWR{9000 + 100 * SOCKS.index(s) + k:05d}" for k in range(1, 100))
    items += rails_items(power, lambda: next(refs), path)
    # one hierarchical bus label per group, on a short bus stub, top left
    for i, grp in enumerate(sorted(buses_used)):
        y = 15.24 + i * G * 2
        items.append(f'  (bus (pts (xy 25.4 {y:g}) (xy 50.8 {y:g})) (stroke (width 0) (type default))'
                     f' (uuid "{U(s.gen, "bus", grp)}"))')
        items.append(f'  (hierarchical_label "{grp}{{{ALIAS}}}" (shape input) (at 25.4 {y:g} 180) {_eff("right")}'
                     f' (uuid "{U(s.gen, "bhl", grp)}"))')
    pins = [f"{g}{{{ALIAS}}}" for g in sorted(buses_used)] + sorted(set(hier))
    head = [f'(kicad_sch (version 20231120) (generator "gen_socket_sheets.py")',
            f'  (uuid "{U(s.gen, "file")}")', '  (paper "A3")',
            f'  (title_block (title "{s.gen} socket") (comment 1 "Generated by '
            f'analysis/task-004/gen_socket_sheets.py; do not hand-edit"))',
            '  (lib_symbols', "    " + libsym, *("    " + any_symbol(POWER_LIB[r]) for r in sorted(rails)), "  )"]
    return "\n".join(head + items + [")"]) + "\n", pins


# Module supply sheet pins -> the per-socket rail's global label in the DDR5 sheet. VDDQ is VDD on
# every legacy module; DDR3's VREFCA and VREFDQ share one buffered reference (TPS51200 REFOUT).
SUPPLY_LABEL = {"VDD": "VDD_{g}", "VDDQ": "VDD_{g}", "VTT": "VTT_{g}", "VREFCA": "VREF_{g}",
                "VREFDQ": "VREF_{g}", "VPP": "VPP_{g}"}
SUPPLY_PINS = tuple(SUPPLY_LABEL)


def supply_label(gen: str, pin: str) -> str | None:
    return SUPPLY_LABEL[pin].format(g=gen) if pin in SUPPLY_LABEL else None


def sheet_block(s: Sock, pins: list[str], i: int) -> str:
    """The sheet symbol in ddr5-rdimm.kicad_sch plus bus stubs for its bus pins."""
    X, Y, W = 30.48 + i * 127.0, 309.88, 76.2
    H = (len(pins) + 2) * G
    out = [f'\t(sheet (at {X:g} {Y:g}) (size {W:g} {H:g}) (exclude_from_sim no) (in_bom yes) (on_board yes)'
           f' (dnp no) (fields_autoplaced yes) (stroke (width 0) (type solid)) (fill (color 0 0 0 0))'
           f' (uuid "{U(s.gen, "sheet")}")',
           f'\t\t(property "Sheetname" "{s.gen} socket" (at {X:g} {Y - 0.71:g} 0) {_eff("left bottom")})',
           f'\t\t(property "Sheetfile" "generated/{s.gen.lower()}-socket.kicad_sch" (at {X:g} {Y + H + 0.6:g} 0)'
           f' {_eff("left top")})']
    stubs = []
    for k, name in enumerate(pins):
        y = Y + (k + 1) * G
        bus = name.endswith(f"{{{ALIAS}}}")
        out.append(f'\t\t(pin "{name}" {"input" if bus else "passive"} (at {X + W:g} {y:g} 0)'
                   f' (uuid "{U(s.gen, "spin", name)}") {_eff("right")})')
        if bus:
            stubs.append(f'\t(bus (pts (xy {X + W:g} {y:g}) (xy {X + W + 12.7:g} {y:g}))'
                         f' (stroke (width 0) (type default)) (uuid "{U(s.gen, "pbus", name)}"))')
            stubs.append(f'\t(label "{name}" (at {X + W + 2.54:g} {y:g} 0) {_eff("left bottom")}'
                         f' (uuid "{U(s.gen, "plbl", name)}"))')
        elif supply_label(s.gen, name):
            stubs.append("\t" + global_label(supply_label(s.gen, name), X + W, y, 180, f"{s.gen}/slbl/{name}").lstrip())
    out.append(f'\t\t(instances (project "{PROJECT}" (path "/{ROOT_UUID}/{DDR5_SHEET_UUID}" (page "{s.page}"))))')
    out.append("\t)")
    return "\n".join(out + stubs)


def strip_generated(text: str) -> str:
    """Remove the top-level items this script added on an earlier run (matched by uuid)."""
    ours = {U(s.gen, "sheet") for s in SOCKS}
    ours |= {U(s.gen, k, f"{g}{{{ALIAS}}}") for s in SOCKS for k in ("pbus", "plbl") for g in BUS_GROUPS}
    out, i = [], 0
    ours |= {U(f"{s.gen}/slbl/{n}") for s in SOCKS for n in SUPPLY_PINS}
    for m in re.finditer(r"^\t\((sheet|bus|label|global_label) ", text, re.M):
        if m.start() < i:
            continue
        blk = block(text, m.start() + 1)
        if set(re.findall(r'\(uuid "([^"]+)"\)', blk)) & ours:
            out.append(text[i:m.start()])
            i = m.start() + 1 + len(blk) + 1     # the block and its newline
    out.append(text[i:])
    return "".join(out)


EXTRA_CTRL = ("MEM_A17", "MEM_C2", "MEM_SAVE_n")
FPGA_SHEET = KICAD / "fpga-hp-banks.kicad_sch"
FPGA_LIB = "antmicroFPGAChips:XCAU25P-2FFVB676I"


def ensure_alias() -> None:
    path = KICAD / f"{PROJECT}.kicad_pro"
    pro = json.loads(path.read_text())
    members = pro["schematic"]["bus_aliases"][ALIAS]
    missing = [m for m in EXTRA_CTRL if m not in members]
    if missing:
        members += missing
        path.write_text(json.dumps(pro, indent=2) + "\n")


def fpga_pin_xy(text: str, ball: str) -> tuple[float, float, int]:
    """Schematic position and library rotation of an FPGA ball's pin end."""
    lib = block(text, text.index(f'(symbol "{FPGA_LIB}"'))
    name = FPGA_LIB.split(":")[1]
    for u in re.finditer(rf'\(symbol "{re.escape(name)}_(\d+)_1"', lib):
        sub = block(lib, u.start())
        p = re.search(r'\(pin \w+ \w+\s*\(at ([-\d.]+) ([-\d.]+) (\d+)\)(?:(?!\(pin ).)*?\(number "%s"' % ball,
                      sub, re.S)
        if not p:
            continue
        for m in re.finditer(r"^\t\(symbol\n", text, re.M):
            inst = block(text, m.start() + 1)
            if f'(lib_id "{FPGA_LIB}")' in inst and re.search(rf"\(unit {u.group(1)}\)", inst):
                at = re.search(r"\(at ([-\d.]+) ([-\d.]+) (\d+)\)", inst)
                if at.group(3) != "0" or "(mirror" in inst[:400]:
                    raise SystemExit("FPGA unit is rotated or mirrored; extend fpga_pin_xy")
                return (round(float(at.group(1)) + float(p.group(1)), 4),
                        round(float(at.group(2)) - float(p.group(2)), 4), int(p.group(3)))
    raise SystemExit(f"FPGA ball {ball} not found on {FPGA_SHEET.name}")


def fpga_labels() -> list[str]:
    """CTRL.MEM_* labels on their FPGA balls; drops a no-connect flag on the same point."""
    rows = [r for r in csv.DictReader(open(HERE / "socket_nets.csv"))
            if r["board_net"].startswith("CTRL.MEM_") and r["ball"]]
    text = FPGA_SHEET.read_text()
    ours = {U("fpga", r["ball"]) for r in rows}
    for m in list(re.finditer(r"^\t\(label ", text, re.M))[::-1]:
        blk = block(text, m.start() + 1)
        if set(re.findall(r'\(uuid "([^"]+)"\)', blk)) & ours:
            text = text[:m.start()] + text[m.start() + 1 + len(blk) + 1:]
    done = []
    for r in rows:
        x, y, rot = fpga_pin_xy(text, r["ball"])
        for m in list(re.finditer(r"^\t\(no_connect\n?\s*\(at ([-\d.]+) ([-\d.]+)\)", text, re.M)):
            if abs(float(m.group(1)) - x) < 1e-3 and abs(float(m.group(2)) - y) < 1e-3:
                blk = block(text, m.start() + 1)
                text = text[:m.start()] + text[m.start() + 1 + len(blk) + 1:]
        lrot, just = LABEL_ROT[rot]
        lbl = (f'\t(label "{r["board_net"]}" (at {x:g} {y:g} {lrot}) {_eff(just + " bottom")}'
               f' (uuid "{U("fpga", r["ball"])}"))\n')
        end = text.rstrip().rindex("\n)")
        text = text[:end + 1] + lbl + text[end + 1:]
        done.append(f'{r["ball"]}={r["board_net"]}')
    FPGA_SHEET.write_text(text)
    return done


def main() -> None:
    ensure_alias()
    print("FPGA labels:", ", ".join(fpga_labels()))
    members = alias_members()
    GEN_DIR.mkdir(exist_ok=True)
    for old in GEN_DIR.glob("*-socket.kicad_sch"):
        old.unlink()
    blocks = []
    for i, s in enumerate(SOCKS):
        text, pins = sheet(s, members)
        (GEN_DIR / f"{s.gen.lower()}-socket.kicad_sch").write_text(text)
        blocks.append(sheet_block(s, pins, i))
        print(f"{s.gen}: {s.ref}, sheet pins: {', '.join(pins)}")
    parent = strip_generated(PARENT.read_text())
    parent = parent.replace('(paper "A3")', '(paper "A2")', 1)
    end = parent.rstrip().rindex("\n)")          # before the file's closing paren
    parent = parent[:end] + "\n" + "\n".join(blocks) + parent[end:]
    PARENT.write_text(parent)
    print(f"wrote {len(SOCKS)} sheets in {GEN_DIR} and their sheet symbols in {PARENT.name}")


if __name__ == "__main__":
    main()
