#!/usr/bin/env python3
"""TASK-004: remove the blocks the DDR platform drops (spec chapter 5) from Antmicro's sheets,
and turn MPM54304 U20 output 4 from +1V2 (the Ethernet PHY's) into +2V5_AUX (spec chapter 4).

    Ethernet       sheet removed (KSZ9031 U15, RJ45 J6 and their parts)
    HDMI + SD Card sheet removed (SN65DP159 U38, HDMI J4, microSD J5, I-PEX J11, ...)
    HyperRAM       the HyperRAM half of "HyperRAM + QSPI Flash" (IS66WVH16M8 U1, C1-C4, R1, R2);
                   the configuration flash stays, the sheet becomes "QSPI Flash" (qspi-flash.kicad_sch)
    FPGA banks     the dropped nets' labels, bus entries, buses and hierarchical labels; each freed
                   ball gets a no-connect flag
    MGT sheet      the HDMI lanes' AC-coupling capacitors and labels; the SI5319 paths
                   (HDMI_SI5319_*, HDMI_REC_*) stay. Quad 226 is now unused but stays powered (its
                   power supply group also feeds the PCIe quads 224/225), so UG578 v1.4 Table 5-6
                   applies: TX pairs and reference clocks left unconnected, and the receivers, which
                   will never be used, tied to GND (all four pairs; Antmicro already left RX3 open)
    HDMI_CTL       stays: it is also the SI5319's (U39) control bus. Its pull-ups were on the HDMI
                   sheet, so two 2.2k to +3V3 (R276, R277) move to the MGT sheet beside U39.
    U20 output 4   renamed +2V5_AUX (labels 1V2_* -> 2V5_*, power symbol swapped). Antmicro sets
                   every U20 output by register with FB tied to VOUT (R168 fitted, R169 DNP), so the
                   change is the MTP value, recorded on the sheet: reg 0x0B = 0x9C (Vout_Select4 = 1,
                   V_Ref4 = 0.83 V -> 2.49 V, +-1.5 %). Unprogrammed, the module starts at 1.5 V: low,
                   never over-voltage, which is why a resistor divider is not used.

Removal works on connectivity (sch_graph.py): items are removed by reference or label name, then
each wire or bus component they touched is re-examined. No surviving connection: the component
goes. Exactly one surviving symbol pin: the component goes and the pin gets a no-connect. Two or
more: only dead-end branches are trimmed. Anything else stops the script.

Re-running on an edited tree finds nothing to do. Verified by check_drop_blocks.py.

    python3 drop_blocks.py
"""
from __future__ import annotations

import re
import subprocess
import sys
from pathlib import Path

from gen_socket_sheets import KICAD, POWER_LIB, PROJECT, U, any_symbol, lib_pins, power_sym
from gen_vdd_sheet import local_label
from gen_spd_sheet import placed
from sch_graph import LABELS, SEG, Item, Sheet, block

ROOT = KICAD / f"{PROJECT}.kicad_sch"
GONE_FILES = ("ethernet.kicad_sch", "hdmi-sd-card.kicad_sch")
FLASH_OLD, FLASH_NEW = "hyperram-flash.kicad_sch", "qspi-flash.kicad_sch"

ROOT_PINS = {"FPGA banks HP": {"ETH{RGMII}", "HyperRAM{HyperBus}", "SD{SDIO}"},
             "FPGA banks HD": {"HDMI_OUT_I2C{I^{2}C}", "HDMI_IN_I2C{I^{2}C}"},
             "FPGA MGT Interface": {"HDMI_OUT{TMDS}", "HDMI_IN{TMDS}"},
             "HyperRAM + QSPI Flash": {"HyperRAM{HyperBus}"}}

# label names that die, per sheet (prefix match on "X." members, exact match otherwise)
DEAD_LABELS = {
    "fpga-hp-banks.kicad_sch": ("ETH.", "ETH{RGMII}", "HyperRAM.", "HyperRAM{HyperBus}", "SD.", "SD{SDIO}"),
    "fpga-hd-banks.kicad_sch": ("HDMI_IN_I2C.", "HDMI_IN_I2C{I^{2}C}", "HDMI_OUT_I2C.", "HDMI_OUT_I2C{I^{2}C}",
                                "HDMI_IN_CD", "HDMI_IN_HPD", "HDMI_OE", "HDMI_OUT_HPD", "SD_SEL"),
    FLASH_OLD: ("HyperRAM.", "HyperRAM{HyperBus}"),
    "fpga-mgt.kicad_sch": ("HDMI_FPGA.", "HDMI_IN.", "HDMI_IN{TMDS}", "HDMI_OUT.", "HDMI_OUT{TMDS}",
                           "HDMI_IN_CLK_C_P", "HDMI_IN_CLK_C_N"),
}
MGT_CAPS = {f"C{n}" for n in (244, 245, 275, 276, 279, 289, 290, 291, 292, 293, 302, 303, 304, 305, 306, 307)}
DEAD_SYMBOLS = {"fpga-mgt.kicad_sch": MGT_CAPS}
DEAD_TEXT = {"fpga-mgt.kicad_sch": ("HDMI",), FLASH_OLD: ("HyperRAM",)}
HYPERRAM_Y = 140_000          # um: in the flash sheet the HyperRAM block is everything above this line

RX_226 = ("M1", "M2", "K1", "K2", "H1", "H2", "F1", "F2")     # MGTYRX[N,P][0..3]_226, U34 unit 11
PULLUPS = (("R276", "HDMI_CTL.SCL", (261.62, 226.06)), ("R277", "HDMI_CTL.SDA", (261.62, 236.22)))
R2K2 = "antmicroResistors0402:R_2k2_0402"

RENAMES_IO = {"1V2_local": "2V5_local", "1V2_SEN_+": "2V5_SEN_+", "1V2_SEN_-": "2V5_SEN_-"}
U20_NOTE = ("U20 buck 4 = +2V5_AUX (was +1V2, Ethernet PHY): program MTP reg 0x0B = 0x9C\\n"
            "(Vout_Select4 = 1, V_Ref4 = 0.83 V: 2.49 V). FB4 tied to VOUT4 (R168), R169 DNP.")


def dead_label(name: str, rules: tuple[str, ...]) -> bool:
    return any(name.startswith(r) if r.endswith(".") else name == r for r in rules)


def cut(text: str, spans: list[tuple[int, int]]) -> str:
    """Remove [a, b) spans (plus the newline before each) from text, last first."""
    for a, b in sorted(spans, reverse=True):
        a0 = a - 1 if text[a - 1:a] == "\t" else a
        while text[a0 - 1:a0] == "\t":
            a0 -= 1
        if text[a0 - 1:a0] == "\n":
            a0 -= 1
        text = text[:a0] + text[b:]
    return text


def prune(sh: Sheet, dead: set[int]) -> tuple[set[int], list[tuple[int, int]], list[str]]:
    """Given ids of removed items, return (all removed ids, no-connect points, problems)."""
    by_id = {id(i): i for i in sh.items}
    problems: list[str] = []

    def graph_of(it: Item) -> str:
        return "bus" if it.kind == "bus" else "wire"

    def component(seed: Item) -> set[int]:
        """Segments connected to seed within its graph (bus entries join the wire graph only)."""
        g, comp, todo = graph_of(seed), {id(seed)}, [seed]
        while todo:
            s = todo.pop()
            pts = list(s.pts)
            for it in sh.items:
                if id(it) in comp or it.kind not in SEG or graph_of(it) != g:
                    continue
                if any(p in it.pts or (it.kind != "bus_entry" and sh.on_segment(p, *it.pts)) for p in pts) or \
                        any(q in pts or (s.kind != "bus_entry" and sh.on_segment(q, *s.pts)) for q in it.pts):
                    comp.add(id(it))
                    todo.append(it)
        return comp

    def anchors(comp: set[int]) -> list[tuple[Item, str, tuple]]:
        """Non-segment connections of a component: (item, how, point)."""
        pts = set()
        for i in comp:
            pts.update(by_id[i].pts)
        out = []
        for it in sh.items:
            if it.kind in SEG or it.kind in ("junction", "no_connect"):
                continue
            if it.kind in ("symbol", "sheet"):
                for k, q in it.pins.items():
                    if q in pts or any(by_id[i].kind != "bus_entry" and sh.on_segment(q, *by_id[i].pts) for i in comp):
                        out.append((it, f"pin:{k}", q))
            elif it.pts and (it.pts[0] in pts or any(by_id[i].kind != "bus_entry" and
                                                    sh.on_segment(it.pts[0], *by_id[i].pts) for i in comp)):
                out.append((it, "anchor", it.pts[0]))
        return out

    # the segments touched by a dead item's connection points
    seeds = set()
    for i in dead:
        it = by_id[i]
        pts = list(it.pins.values()) if it.kind == "symbol" else it.pts
        for p in pts:
            for s, _ in sh.touching(p, graph=None):
                if s.kind in SEG:
                    seeds.add(id(s))
    removed, ncs, seen = set(dead), [], set()
    for sid in sorted(seeds):
        if sid in seen:
            continue
        comp = component(by_id[sid])
        seen |= comp
        live = [(a, how, q) for a, how, q in anchors(comp) if id(a) not in removed]
        pins = [(a, how, q) for a, how, q in live if how.startswith("pin:") and a.kind == "symbol"
                and not a.name.startswith("#")]
        if not live:
            removed |= comp
        elif len(live) == 1 and pins:
            removed |= comp
            ncs.append(pins[0][2])
        elif len(live) == 1:
            problems.append(f"{sh.path.name}: component left with one {live[0][0].kind} {live[0][0].name}")
        else:
            removed |= trim(sh, comp, removed, by_id)
    # junctions and no-connects on points no surviving segment reaches any more; a junction
    # left joining fewer than three branches (a wire through the point counts as two) goes too
    def branches(p, skip):
        return sum(2 if how == "mid" else 1 for s, how in sh.touching(p, skip) if s.kind in SEG)

    for it in sh.items:
        if it.kind in ("junction", "no_connect") and id(it) not in removed:
            now, was = branches(it.pts[0], removed), branches(it.pts[0], set())
            if was and (not now or (it.kind == "junction" and now < 3)):
                removed.add(id(it))
    return removed, ncs, problems


def trim(sh: Sheet, comp: set[int], removed: set[int], by_id: dict) -> set[int]:
    """Dead-end branches of a component that keeps two or more live connections."""
    gone: set[int] = set()
    changed = True
    while changed:
        changed = False
        for i in sorted(comp - gone):
            s = by_id[i]
            for p in s.pts:
                others = [(t, how) for t, how in sh.touching(p, removed | gone | {i})
                          if t.kind not in ("junction", "no_connect")]
                if not others:
                    gone.add(i)
                    changed = True
                    break
    return gone


def edit_child(name: str) -> str:
    sh = Sheet(KICAD / name)
    dead = set()
    for it in sh.items:
        if it.kind in LABELS and dead_label(it.name, DEAD_LABELS.get(name, ())):
            dead.add(id(it))
        elif it.kind == "symbol" and it.name in DEAD_SYMBOLS.get(name, set()):
            dead.add(id(it))
        elif name == FLASH_OLD and any(p[1] < HYPERRAM_Y for p in (it.pts or list(it.pins.values()))):
            dead.add(id(it))
    texts = [it for it in sh.items if it.kind == "text"
             and re.match(r'\(text "([^"]*)"', it.text).group(1) in DEAD_TEXT.get(name, ())]
    if not dead and not texts:
        print(f"{name}: nothing to remove")
        return sh.text
    removed, ncs, problems = prune(sh, dead)
    if problems:
        raise SystemExit("\n".join(problems))
    spans = [(i.start, i.start + len(i.text)) for i in sh.items if id(i) in removed] + \
            [(t.start, t.start + len(t.text)) for t in texts]
    text = cut(sh.text, spans)
    end = text.rstrip().rindex("\n)")
    add = [f'\t(no_connect (at {x / 1000:g} {y / 1000:g}) (uuid "{U("DROP", name, "nc", str(x), str(y))}"))'
           for x, y in sorted(set(ncs))]
    kinds = {}
    for i in sh.items:
        if id(i) in removed:
            kinds[i.kind] = kinds.get(i.kind, 0) + 1
    refs = sorted(i.name for i in sh.items if id(i) in removed and i.kind == "symbol" and not i.name.startswith("#"))
    print(f"{name}: removed {dict(sorted(kinds.items()))}, {len(texts)} text; {len(add)} no-connects;"
          f" parts {' '.join(refs) or '-'}")
    return text[:end] + "\n" + "\n".join(add) + text[end:]


def add_pullups(text: str) -> str:
    """R276/R277 on HDMI_CTL.SCL/SDA to +3V3, beside U39, in the MGT sheet (re-placed on every run)."""
    ours = {U("DROP", ref) for ref, _, _ in PULLUPS} | \
           {U(f"DROP/{ref}/{k}") for ref, _, _ in PULLUPS for k in ("1", "pwr")}
    for m in list(re.finditer(r"^  \((symbol|label) ", text, re.M))[::-1]:
        b = block(text, m.start() + 2)
        if set(re.findall(r'\(uuid "([^"]+)"\)', b)) & ours:
            text = text[:m.start() - 1] + text[m.start() + 2 + len(b):]
    path = re.search(r'\(path "([^"]+)"', text).group(1)
    sym = any_symbol(R2K2)
    pins = {n: (px, py, rot) for n, _, px, py, rot in lib_pins(sym)[1]}
    items = []
    for k, (ref, net, (X, Y)) in enumerate(PULLUPS):
        items.append(placed(ref, R2K2, sym, X, Y, path, "DROP"))
        px, py, rot = pins["1"]
        items.append(local_label(net, X + px, Y - py, rot, f"DROP/{ref}/1"))
        px, py, rot = pins["2"]
        items.append(power_sym("+3V3", X + px, Y - py, rot, f"#PWR{9600 + k:05d}", f"DROP/{ref}/pwr", path))
    text = add_lib(text, R2K2)
    text = add_lib(text, "antmicropower:+3V3")
    end = text.rstrip().rindex("\n)")
    return text[:end] + "\n" + "\n".join(items) + text[end:]


def ground_rx(text: str) -> str:
    """Quad 226's receivers to GND (UG578 Table 5-6: a receiver never used goes to GND), replacing their
    no-connects; re-placed on every run."""
    ours = {U(f"DROP/RX226/{b}") for b in RX_226}
    for m in list(re.finditer(r"^  \(symbol ", text, re.M))[::-1]:
        b = block(text, m.start() + 2)
        if set(re.findall(r'\(uuid "([^"]+)"\)', b)) & ours:
            text = text[:m.start() - 1] + text[m.start() + 2 + len(b):]
    u34 = [it for it in Sheet(KICAD / "fpga-mgt.kicad_sch").items       # pin positions only; U34 is not edited
           if it.kind == "symbol" and it.name == "U34" and RX_226[0] in it.pins]
    if len(u34) != 1 or "(mirror y)" not in u34[0].text[:400]:
        raise SystemExit("U34 unit 11 not found as expected (mirrored: pins point right, library angle 180)")
    pins = {b: u34[0].pins[b] for b in RX_226}
    for m in list(re.finditer(r"^\t\(no_connect\s+\(at ([-\d.]+) ([-\d.]+)\)", text, re.M))[::-1]:
        if (round(float(m.group(1)) * 1000), round(float(m.group(2)) * 1000)) in pins.values():
            end = m.start() + 1 + len(block(text, m.start() + 1))
            text = text[:m.start()] + text[end + 1:]          # the line and its newline
    path = re.search(r'\(path "([^"]+)"', text).group(1)
    items = [power_sym("GND", x / 1000, y / 1000, 180, f"#PWR{9610 + k:05d}", f"DROP/RX226/{b}", path)
             for k, (b, (x, y)) in enumerate(pins.items())]
    text = add_lib(text, POWER_LIB["GND"])
    end = text.rstrip().rindex("\n)")
    return text[:end] + "\n" + "\n".join(items) + text[end:]


def add_lib(text: str, lib_id: str) -> str:
    if f'(symbol "{lib_id}"' in text[:text.index("\n\t)", text.index("(lib_symbols"))]:
        return text
    i = text.index("(lib_symbols") + len("(lib_symbols")
    return text[:i] + "\n\t\t" + any_symbol(lib_id) + text[i:]


def edit_root() -> str:
    sh = Sheet(ROOT)
    spans, fake = [], []
    for it in sh.items:
        if it.kind != "sheet":
            continue
        f = re.search(r'\(property "Sheetfile" "([^"]*)"', it.text).group(1)
        if f in GONE_FILES:
            spans.append((it.start, it.start + len(it.text)))
            fake += [Item("pin", 0, "", name=n, pts=[q]) for n, q in it.pins.items()]
            continue
        for n in sorted(ROOT_PINS.get(it.name, ())):
            if n in it.pin_blocks:
                off, pb = it.pin_blocks[n]
                spans.append((it.start + off, it.start + off + len(pb)))
                fake.append(Item("pin", 0, "", name=n, pts=[it.pins[n]]))
    if not spans:
        print(f"{ROOT.name}: nothing to remove")
        return sh.text
    # dead sheet pins stand in as dead anchors: hide them from the live set by removing them from their sheet
    for it in sh.items:
        if it.kind == "sheet":
            for p in fake:
                for k, q in list(it.pins.items()):
                    if q == p.pts[0] and k == p.name:
                        del it.pins[k]
    sh.items += fake
    removed, ncs, problems = prune(sh, {id(p) for p in fake})
    if problems or ncs:
        raise SystemExit("\n".join(problems) + f" no-connects in root: {ncs}")
    spans += [(i.start, i.start + len(i.text)) for i in sh.items if id(i) in removed and i.kind != "pin"]
    print(f"{ROOT.name}: removed 2 sheet blocks, {len(fake)} sheet pins (incl. the dropped sheets'),"
          f" {sum(1 for i in sh.items if id(i) in removed and i.kind == 'bus')} bus segments,"
          f" {sum(1 for i in sh.items if id(i) in removed and i.kind in LABELS)} labels,"
          f" {sum(1 for i in sh.items if id(i) in removed and i.kind == 'junction')} junctions")
    text = cut(sh.text, spans)
    return (text.replace('"Sheetname" "HyperRAM + QSPI Flash"', '"Sheetname" "QSPI Flash"')
                .replace(f'"Sheetfile" "{FLASH_OLD}"', f'"Sheetfile" "{FLASH_NEW}"'))


def edit_dc_dc_io(text: str) -> str:
    if U("DROP", "u20-note") in text:
        print("dc-dc-io.kicad_sch: nothing to rename")
        return text
    for a, b in RENAMES_IO.items():
        text = text.replace(f'(label "{a}"', f'(label "{b}"')
    n_text = text.count('(text "+1V2"')
    m = re.search(r'\(text "\+1V2"\s*(?:\(exclude_from_sim \w+\)\s*)?\(at ([-\d.]+) ([-\d.]+)', text)
    x, y = float(m.group(1)), float(m.group(2))
    text = text.replace('(text "+1V2"', '(text "+2V5_AUX"')
    n_sym = text.count('(lib_id "antmicropower:+1V2")')
    text = text.replace('(lib_id "antmicropower:+1V2")', '(lib_id "dramtester:+2V5_AUX")')
    text = re.sub(r'(\(lib_id "dramtester:\+2V5_AUX"\).*?\(property "Value" )"\+1V2"', r'\1"+2V5_AUX"', text,
                  flags=re.S)
    # the library copy of +1V2 goes; +2V5_AUX's comes in
    i = text.index('\t\t(symbol "antmicropower:+1V2"')
    from sch_graph import block
    text = text[:i] + text[i + len(block(text, i + 2)) + 2:]
    text = add_lib(text, "dramtester:+2V5_AUX")
    note = (f'\t(text "{U20_NOTE}" (exclude_from_sim no) (at {x:g} {y + 7.62:g} 0)'
            f' (effects (font (size 1.27 1.27)) (justify left bottom)) (uuid "{U("DROP", "u20-note")}"))')
    end = text.rstrip().rindex("\n)")
    print(f"dc-dc-io.kicad_sch: labels {', '.join(f'{a}->{b}' for a, b in RENAMES_IO.items())};"
          f" {n_sym} power symbol(s) +1V2 -> +2V5_AUX; {n_text} text; MTP note added")
    return text[:end] + "\n" + note + text[end:]


def git(*args: str) -> None:
    subprocess.run(["git", "-C", str(KICAD), *args], check=True)


def main() -> int:
    ROOT.write_text(edit_root())
    for name in ("fpga-hp-banks.kicad_sch", "fpga-hd-banks.kicad_sch", "fpga-mgt.kicad_sch"):
        text = edit_child(name)
        if name == "fpga-mgt.kicad_sch":
            text = ground_rx(add_pullups(text))
        (KICAD / name).write_text(text)
    if (KICAD / FLASH_OLD).exists():
        (KICAD / FLASH_OLD).write_text(edit_child(FLASH_OLD))
        git("mv", FLASH_OLD, FLASH_NEW)
    io = KICAD / "dc-dc-io.kicad_sch"
    io.write_text(edit_dc_dc_io(io.read_text()))
    for f in GONE_FILES:
        if (KICAD / f).exists():
            git("rm", "-q", f)
            print(f"{f}: removed")
    return 0


if __name__ == "__main__":
    sys.exit(main())
