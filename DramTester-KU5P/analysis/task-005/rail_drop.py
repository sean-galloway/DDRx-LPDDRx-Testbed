#!/usr/bin/python3
"""TASK-005: DC voltage drop of the DIMM VDD rails, from the zone fills.

For each rail the filled copper of its zones is rasterized per layer
(0.1 mm cells); neighbouring cells on a layer conduct as copper sheet
(rho = 1.72e-8 ohm m, thickness from the board's stackup: 35 um outer,
18 um inner, plating not counted). Through vias and through-hole pads of the
net join the layers they cross where the cell is filled (barrel: 0.02 mm
plating assumed, IPC class 2 average). The switch's output vias are held at
0 V; the module current (8.0 A, TASK-004's worst module) leaves evenly
through the socket's VDD pins (through-hole: the pin; SMD J18: its join via).

Not modelled: tracks (the 0.15 mm pin joins, ~1 mV each at 0.3 A), the
F.Cu piece from the switch pad to its vias, spreading inside a cell. A
check of the copper shape, not a sign-off.

Run with KiCad's python: /usr/bin/python3 rail_drop.py [BOARD]
"""
from __future__ import annotations

import re
import sys
from pathlib import Path

import numpy as np
import pcbnew
import scipy.sparse as sp
import scipy.sparse.linalg as spla
from matplotlib.path import Path as MPath

import route_bus as rb

RHO = 1.72e-8                    # ohm m, copper
H = 0.1                          # mm, cell
PLATING = 0.02                   # mm, barrel wall
BOARD_T = 1.6                    # mm (stackup record: ISSUE-003)
CURRENT = 8.0                    # A
REGION = (100.0, 82.0, 201.0, 128.0)
PLOT = None                      # a folder: write a drop map per rail there
VIA_RING = 0.35                  # mm: a via's cell, or the fill just round it
# rail: (switch, socket, VDD tolerance in mV for the memory type)
RAILS = {
    "VDD_DDR2": ("U62", "J20", 100),   # DDR2 1.8 V +-0.1 V
    "VDD_DDR3": ("U59", "J19", 75),    # DDR3 1.5 V +-0.075 V
    "VDD_DDR4": ("U55", "J18", 60),    # DDR4 1.2 V +-0.06 V
}


def thickness(b, path: Path) -> dict[int, float]:
    """mm of copper per layer, from the file's (stackup) block (pcbnew's Python
    has no stackup accessor)."""
    out = {}
    text = path.read_text()
    blk = text[text.index("(stackup"):]
    blk = blk[:blk.index("(copper_finish")]
    for m in re.finditer(r'\(layer "([^"]+\.Cu)"\s*\(type "copper"\)\s*\(thickness ([\d.]+)\)', blk):
        out[b.GetLayerID(m.group(1))] = float(m.group(2))
    return out


def raster(b, net: str):
    """{layer: bool mask} of the net's filled zones in REGION."""
    x0, y0, x1, y1 = REGION
    nx, ny = int((x1 - x0) / H), int((y1 - y0) / H)
    xs = x0 + (np.arange(nx) + 0.5) * H
    ys = y0 + (np.arange(ny) + 0.5) * H
    X, Y = np.meshgrid(xs, ys)
    pts = np.column_stack([X.ravel(), Y.ravel()])
    masks: dict[int, np.ndarray] = {}
    for z in b.Zones():
        if z.GetNetname() != net or z.GetIsRuleArea():
            continue
        for l in z.GetLayerSet().CuStack():
            fp = z.GetFilledPolysList(l)
            for k in range(fp.OutlineCount()):
                o = fp.COutline(k)
                poly = np.array([(rb.mm(o.CPoint(i).x), rb.mm(o.CPoint(i).y)) for i in range(o.PointCount())])
                inside = MPath(poly).contains_points(pts).reshape(ny, nx)
                masks[l] = masks.get(l, np.zeros((ny, nx), bool)) | inside
    return masks, nx, ny


def cell(x: float, y: float) -> tuple[int, int]:
    return int((x - REGION[0]) / H), int((y - REGION[1]) / H)


def solve(b, path: Path, net: str, switch: str, socket: str) -> tuple[float, float, int]:
    masks, nx, ny = raster(b, net)
    t = thickness(b, path)
    assert set(masks) <= set(t), (sorted(masks), sorted(t))
    layers = sorted(masks)
    order = list(b.GetEnabledLayers().CuStack())
    zpos = {l: order.index(l) / (len(order) - 1) * BOARD_T for l in order}
    index = {}
    for l in layers:
        jj, ii = np.nonzero(masks[l])
        for j, i in zip(jj, ii):
            index[(l, i, j)] = len(index)
    n = len(index)
    rows, cols, vals = [], [], []

    def link(a: int, c: int, g: float) -> None:
        rows.extend([a, c, a, c])
        cols.extend([a, c, c, a])
        vals.extend([g, g, -g, -g])

    for l in layers:
        g = t[l] * 1e-3 / RHO          # one square of sheet
        m = masks[l]
        jj, ii = np.nonzero(m[:, :-1] & m[:, 1:])
        for j, i in zip(jj, ii):
            link(index[(l, i, j)], index[(l, i + 1, j)], g)
        jj, ii = np.nonzero(m[:-1, :] & m[1:, :])
        for j, i in zip(jj, ii):
            link(index[(l, i, j)], index[(l, i, j + 1)], g)

    extra = [n]

    def new_node() -> int:
        extra[0] += 1
        return extra[0] - 1

    def barrel(x: float, y: float, drill: float, ring: float) -> list[int]:
        """A node per layer the hole reaches, joined down the barrel; return them.

        A via is flooded (its cell is in the fill); a through-hole pin with a thermal
        relief is not: it reaches the fill within `ring` mm through two spokes
        (0.5 mm wide, 0.3 mm long), shared by the fill cells there."""
        i, j = cell(x, y)
        r = int(np.ceil(ring / H))
        nodes = []
        for l in order:
            if (l, i, j) in index:
                nodes.append((l, index[(l, i, j)]))
                continue
            near = [index[(l, i + di, j + dj)] for di in range(-r, r + 1) for dj in range(-r, r + 1)
                    if (l, i + di, j + dj) in index and di * di + dj * dj <= r * r]
            if not near:
                continue
            k = new_node()
            g = 2 * (t[l] * 1e-3 / RHO) * 0.5 / 0.3 / len(near)
            for c in near:
                link(k, c, g)
            nodes.append((l, k))
        r_full = RHO * BOARD_T * 1e-3 / (np.pi * drill * 1e-3 * PLATING * 1e-3)
        for (la, a), (lc, c) in zip(nodes, nodes[1:]):
            link(a, c, 1.0 / (r_full * abs(zpos[lc] - zpos[la]) / BOARD_T))
        return [k for _, k in nodes]

    holes = [(rb.mm(v.GetPosition().x), rb.mm(v.GetPosition().y), rb.mm(v.GetDrillValue()), VIA_RING)
             for v in b.GetTracks() if v.Type() == pcbnew.PCB_VIA_T and v.GetNetname() == net]
    for f in b.GetFootprints():
        for p in f.Pads():
            if p.GetNetname() == net and p.GetDrillSize().x > 0:
                ring = max(rb.mm(p.GetSize().x), rb.mm(p.GetSize().y)) / 2 + 0.3 + H
                holes.append((rb.mm(p.GetPosition().x), rb.mm(p.GetPosition().y), rb.mm(p.GetDrillSize().x), ring))
    via_nodes = {(x, y): barrel(x, y, d, ring) for x, y, d, ring in holes}
    n = extra[0]

    # source: the vias within 2 mm of the switch's output pads
    sw = b.FindFootprintByReference(switch)
    outs = [p for p in sw.Pads() if p.GetNetname() == net]
    sx = np.mean([rb.mm(p.GetPosition().x) for p in outs])
    sy = np.mean([rb.mm(p.GetPosition().y) for p in outs])
    src = sorted({k for (x, y), ks in via_nodes.items() if np.hypot(x - sx, y - sy) < 2.0 for k in ks})
    # sinks: the socket's VDD pins (through-hole) or the via nearest each SMD pin
    sinks = []
    for p in b.FindFootprintByReference(socket).Pads():
        if p.GetNetname() != net:
            continue
        px, py = rb.mm(p.GetPosition().x), rb.mm(p.GetPosition().y)
        near = min(via_nodes, key=lambda q: np.hypot(q[0] - px, q[1] - py))
        if via_nodes[near] and np.hypot(near[0] - px, near[1] - py) < 3.0:
            sinks.append(via_nodes[near])
    G = sp.csr_matrix((vals, (rows, cols)), shape=(n, n))
    I = np.zeros(n)
    for ks in sinks:
        for k in ks:
            I[k] -= CURRENT / len(sinks) / len(ks)
    fixed = np.zeros(n, bool)
    fixed[src] = True
    free = ~fixed
    # V_src = 0: solve G_ff V_f = I_f; the island(s) not reaching the source are dropped
    Gff = G[free][:, free]
    ncomp, lab = sp.csgraph.connected_components(G, directed=False)
    main = lab[src[0]]
    keep = (lab == main)[free]
    Vf = np.zeros(free.sum())
    idx = np.nonzero(keep)[0]
    Vf[idx] = spla.spsolve(Gff[idx][:, idx].tocsc(), I[free][idx])
    V = np.zeros(n)
    V[free] = Vf
    if PLOT:
        import matplotlib
        matplotlib.use("Agg")
        import matplotlib.pyplot as plt
        fig, axs = plt.subplots(len(layers), 1, figsize=(16, 4 * len(layers)))
        for ax, l in zip(np.atleast_1d(axs), layers):
            img = np.full(masks[l].shape, np.nan)
            for (ll, i, j), k in index.items():
                if ll == l:
                    img[j, i] = -V[k] * 1e3
            im = ax.imshow(img, extent=(REGION[0], REGION[2], REGION[3], REGION[1]), cmap="viridis")
            ax.set_title(f"{net} {b.GetLayerName(l)} drop mV")
            fig.colorbar(im, ax=ax)
        fig.savefig(PLOT / f"drop_{net}.png", dpi=80, bbox_inches="tight")
    drops = [-np.mean(V[ks]) for ks in sinks if lab[ks[0]] == main]
    lost = sum(1 for ks in sinks if lab[ks[0]] != main)
    return 1e3 * max(drops), 1e3 * float(np.mean(drops)), lost


def main() -> int:
    global PLOT
    args = sys.argv[1:]
    if "--plot" in args:
        k = args.index("--plot")
        PLOT = Path(args[k + 1])
        del args[k:k + 2]
    path = Path(args[0]) if args else rb.BOARD
    b = pcbnew.LoadBoard(str(path))
    print(f"{path.name}: {CURRENT} A per rail, spread over the socket's VDD pins")
    for net, (sw, sock, tol) in RAILS.items():
        worst, mean, lost = solve(b, path, net, sw, sock)
        print(f"  {net}: {sw} to {sock} worst pin {worst:.1f} mV, mean {mean:.1f} mV "
              f"(tolerance +-{tol} mV){'; pins not reached: ' + str(lost) if lost else ''}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
