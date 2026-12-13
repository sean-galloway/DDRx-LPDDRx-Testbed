#!/usr/bin/env python3
"""TASK-009: first-order signal-integrity model of the four-socket DDR bus.

One FPGA pin drives a shared trace past four DIMM sockets (one populated);
every empty socket is an unterminated stub, and any bus beyond the populated
socket is an open stub too. This script builds that network per frequency
(nodal analysis, lossy stripline from the board stackup, lumped socket and
die parasitics), turns it into a pulse response, runs a PRBS through it and
measures the eye, for writes (FPGA drives, DRAM terminates) and reads (DRAM
drives, FPGA terminates), per generation, per topology, per rate.

It is a pre-layout estimate: no crosstalk, no SSN, no driver nonlinearity.
Every input is a named constant below; the report lists which are measured
from the board and which are assumptions to confirm.

    .venv/bin/python si_multisocket.py [--out DIR] [--plots]

Writes results.csv (one row per generation/topology/direction/rate) and,
with --plots, eye PNGs for the headline cases.
"""
from __future__ import annotations

import argparse
import csv
import sys
from dataclasses import dataclass, field
from pathlib import Path

import numpy as np

# --- Board (measured from Antmicro's board file and SI data) ---------------
DK = 4.0            # 370HR/PR1080 core/prepreg, kicad_pcb stackup (3.92-4.04)
DF = 0.021          # loss tangent, same source
Z_DQ = 40.0         # DQ/CB target impedance, nets_information.json
Z_CA = 50.0         # CA/CK target impedance, same
W_DQ = 0.148e-3     # DQ trace width (m), same
W_CA = 0.100e-3
L0_TYP = 0.080      # FPGA to first socket (m); Antmicro DQ nets are 52-113 mm
L0_MAX = 0.115
PITCH = 0.01016     # socket pitch (m), 0.4 in, the usual DIMM pitch

# --- Parasitics (assumptions, to confirm with the connector and module data)
C_FPGA = 1.5e-12    # FPGA pad + package, lumped
C_VIA = 0.35e-12    # socket through-hole barrel in a 1.6 mm board
L_CONTACT = 1.5e-9  # DIMM contact, series, populated socket
C_CONTACT = 0.3e-12
Z_STUB = 60.0       # empty-socket contact as a short open line
L_STUB = 0.004
L_MOD_DQ = 0.015    # gold finger to DRAM on the module
L_MOD_CA = 0.020    # gold finger to RCD on an RDIMM
C_DRAM = 1.2e-12
C_RCD = 1.5e-12
C_TERM_PAD = 0.2e-12

SIGMA_CU = 5.8e7
MU0 = 4e-7 * np.pi
C0 = 299792458.0


@dataclass(frozen=True)
class Gen:
    name: str
    vddq: float
    r_fpga_drv: float   # FPGA output impedance (write)
    r_fpga_odt: float   # FPGA input termination (read)
    r_dram_drv: float   # DRAM Ron (read)
    r_dram_odt: float   # DRAM write termination
    r_series: float     # module DQ series resistor
    rates: tuple        # MT/s swept
    phy_max: int        # rate cap from the FPGA/PHY side (MT/s)


# Termination/drive are typical single-rank settings; r_series per raw card is
# an assumption until the JEDEC module standards are on hand.
GENS = (
    Gen("DDR5", 1.1, 40, 40, 34, 48, 0, (1600, 2400, 3200, 4000, 4800), 3200),
    Gen("DDR4", 1.2, 40, 40, 34, 60, 0, (1600, 2133, 2400, 2666, 3200), 2666),
    Gen("DDR3", 1.5, 40, 40, 34, 60, 15, (800, 1066, 1333, 1600, 1866, 2133), 1866),
    Gen("DDR2", 1.8, 40, 50, 18, 75, 22, (400, 533, 667, 800, 1066), 800),
)
ORDER_DEFAULT = ("DDR5", "DDR4", "DDR3", "DDR2")   # FPGA outward

# Pass criterion (placeholder until the JEDEC receiver masks are on hand):
# this model has no crosstalk, SSN or jitter, so it must leave room for them.
REQ_HEIGHT = 0.35   # eye height / single-socket DC swing
REQ_WIDTH = 0.65    # eye width at Vref, UI


@dataclass(frozen=True)
class Topology:
    name: str
    order: tuple          # socket generations from the FPGA outward
    l0: float = L0_TYP
    far_end_r: float | None = None   # board termination beyond the last socket
    center_feed: bool = False        # bus enters between sockets 2 and 3
    stub_scale: float = 1.0          # sensitivity: scales empty-socket C and stub length


# --- Network ----------------------------------------------------------------
@dataclass
class Net:
    """Nodal admittance network; node 0 is ground (reference)."""
    f: np.ndarray
    n: int = 1
    stamps: list = field(default_factory=list)

    def node(self) -> int:
        self.n += 1
        return self.n - 1

    def y(self, a: int, b: int, yv: np.ndarray) -> None:
        self.stamps.append(("y", a, b, np.broadcast_to(yv, self.f.shape)))

    def r(self, a, b, r):
        self.y(a, b, np.full(self.f.shape, 1.0 / r, dtype=complex))

    def c(self, a, b, c):
        self.y(a, b, 2j * np.pi * self.f * c)

    def l(self, a, b, l):
        self.y(a, b, 1.0 / (2j * np.pi * self.f * l + 1e-3))

    def tline(self, a, b, length, z0, w):
        gam = propagation(self.f, w, z0)
        gl = gam * length
        y11 = 1.0 / (z0 * np.tanh(gl))
        y12 = -1.0 / (z0 * np.sinh(gl))
        self.stamps.append(("t", a, b, (y11, y12)))

    def solve(self, src: int, r_src: float, probe: int) -> np.ndarray:
        """V(probe)/Vs for a Thevenin source Vs, r_src at node src."""
        nf, nn = self.f.size, self.n - 1
        ymat = np.zeros((nf, nn, nn), dtype=complex)

        def add(i, j, v):
            if i and j:
                ymat[:, i - 1, j - 1] += v

        for kind, a, b, v in self.stamps:
            if kind == "y":
                add(a, a, v); add(b, b, v); add(a, b, -v); add(b, a, -v)
            else:
                y11, y12 = v
                add(a, a, y11); add(b, b, y11); add(a, b, y12); add(b, a, y12)
        add(src, src, np.full(nf, 1.0 / r_src))
        cur = np.zeros((nf, nn), dtype=complex)
        cur[:, src - 1] = 1.0 / r_src
        v = np.linalg.solve(ymat, cur[..., None])[..., 0]
        return v[:, probe - 1]


def propagation(f, w, z0):
    """Lossy stripline gamma: dielectric loss from DK/DF, skin-effect copper."""
    fz = np.maximum(f, 1e3)
    l_per_m = z0 * np.sqrt(DK) / C0
    c_per_m = np.sqrt(DK) / (z0 * C0)
    rs = np.sqrt(np.pi * fz * MU0 / SIGMA_CU)
    r_per_m = 2.0 * rs / w          # current on both faces of a stripline
    g_per_m = 2 * np.pi * fz * c_per_m * DF
    zs = r_per_m + 2j * np.pi * fz * l_per_m
    yp = g_per_m + 2j * np.pi * fz * c_per_m
    return np.sqrt(zs * yp)


def empty_socket(net: Net, tap: int, scale: float = 1.0):
    net.c(tap, 0, C_VIA * scale)
    stub_end = net.node()
    net.tline(tap, stub_end, L_STUB * scale, Z_STUB, W_DQ)
    net.c(stub_end, 0, 0.05e-12)


def populated_socket(net: Net, tap: int, sig: str, gen: Gen) -> int:
    """Returns the die node (DRAM DQ pin or RCD input)."""
    net.c(tap, 0, C_VIA + C_CONTACT)
    finger = net.node()
    net.l(tap, finger, L_CONTACT)
    mid = net.node()
    z, lm = (Z_DQ, L_MOD_DQ) if sig == "dq" else (Z_CA, L_MOD_CA)
    net.tline(finger, mid, lm, z, W_DQ)
    if sig == "dq" and gen.r_series:
        die = net.node()
        net.r(mid, die, gen.r_series)
    else:
        die = mid
    net.c(die, 0, C_DRAM if sig == "dq" else C_RCD)
    return die


def build(f, topo: Topology, gen: Gen, sig: str):
    """Network for one populated generation. Returns net, fpga node, die node."""
    net = Net(f)
    z, w = (Z_DQ, W_DQ) if sig == "dq" else (Z_CA, W_CA)
    fpga = net.node()
    net.c(fpga, 0, C_FPGA)
    order = topo.order
    taps = [net.node() for _ in order]
    if topo.center_feed and len(order) == 4:
        entry = net.node()
        net.tline(fpga, entry, topo.l0 + 1.5 * PITCH, z, w)
        net.tline(entry, taps[1], PITCH / 2, z, w)
        net.tline(entry, taps[2], PITCH / 2, z, w)
        net.tline(taps[1], taps[0], PITCH, z, w)
        net.tline(taps[2], taps[3], PITCH, z, w)
    else:
        net.tline(fpga, taps[0], topo.l0, z, w)
        for a, b in zip(taps, taps[1:]):
            net.tline(a, b, PITCH, z, w)
    die = None
    for g, tap in zip(order, taps):
        if g == gen.name:
            die = populated_socket(net, tap, sig, gen)
        else:
            empty_socket(net, tap, topo.stub_scale)
    if topo.far_end_r:
        end = net.node()
        net.tline(taps[-1], end, 0.005, z, w)
        net.c(end, 0, C_TERM_PAD)
        net.r(end, 0, topo.far_end_r)
    return net, fpga, die


def channel(f, topo, gen, sig, direction):
    """H(f) = V_rx / V_source, and the DC swing ratio for the same setup."""
    net, fpga, die = build(f, topo, gen, sig)
    if sig == "ca":                       # RCD input: high-Z, no ODT
        return net.solve(fpga, gen.r_fpga_drv, die)
    if direction == "write":
        net.r(die, 0, gen.r_dram_odt)
        return net.solve(fpga, gen.r_fpga_drv, die)
    net.r(fpga, 0, gen.r_fpga_odt)
    return net.solve(die, gen.r_dram_drv, fpga)


# --- Time domain --------------------------------------------------------------
SPU = 64                     # samples per UI
NBITS = 2 ** 9 - 1           # PRBS9 period


def prbs9(n):
    reg, out = 0x1FF, []
    for _ in range(n):
        b = ((reg >> 8) ^ (reg >> 4)) & 1
        reg = ((reg << 1) | b) & 0x1FF
        out.append(b)
    return np.array(out)


def eye(h_fn, rate_mts, tr_frac=0.3):
    """PRBS eye through H. Returns (height_V_norm, width_UI, waveform, ui)."""
    ui = 1.0 / (rate_mts * 1e6)
    dt = ui / SPU
    n = NBITS * SPU
    f = np.fft.rfftfreq(n, dt)
    h = h_fn(f)
    # driver edge: Gaussian low-pass with 20-80% rise ~ tr
    tr = max(tr_frac * ui, 60e-12)
    sig = tr / 1.683            # Gaussian step: 20-80% rise = 1.683 sigma
    hg =np.exp(-0.5 * (2 * np.pi * f * sig) ** 2)
    bits = prbs9(NBITS)
    x = np.repeat(bits * 2.0 - 1.0, SPU)
    y = np.fft.irfft(np.fft.rfft(x) * h * hg, n)
    dc = np.real(h[0])
    y = y / dc if dc else y
    # align to the transmitted bits (channel delay is several UI at speed):
    # circular cross-correlation peak puts each bit back in its own UI, then fold
    lag = int(np.argmax(np.fft.irfft(np.fft.rfft(y) * np.conj(np.fft.rfft(x)), n)))
    y = np.roll(y, -lag)
    m = y.reshape(NBITS, SPU)
    best_h, open_phases = -np.inf, 0
    for p in range(SPU):
        ones = m[bits == 1, p]
        zeros = m[bits == 0, p]
        hgt = ones.min() - zeros.max()
        best_h = max(best_h, hgt)
        if ones.min() > 0 and zeros.max() < 0:
            open_phases += 1
    return best_h / 2.0, open_phases / SPU, y, dc


def dc_ratio(topo, gen, sig, direction):
    f = np.array([1e3])
    return abs(channel(f, topo, gen, sig, direction)[0])


TOPOLOGIES = (
    Topology("single-socket", ("DDR5",)),          # replaced per generation
    Topology("4-sock 5-4-3-2", ORDER_DEFAULT),
    Topology("4-sock 2-3-4-5", tuple(reversed(ORDER_DEFAULT))),
    Topology("4-sock 4-5-3-2", ("DDR4", "DDR5", "DDR3", "DDR2")),
    Topology("4-sock 5-4-3-2 +far-end 50R", ORDER_DEFAULT, far_end_r=50.0),
    Topology("4-sock center-feed 5-4-3-2", ORDER_DEFAULT, center_feed=True),
    Topology("4-sock 5-4-3-2 L0=115mm", ORDER_DEFAULT, l0=L0_MAX),
    Topology("4-sock 2-3-4-5 L0=115mm", tuple(reversed(ORDER_DEFAULT)), l0=L0_MAX),
    Topology("4-sock 2-3-4-5 stubs x2", tuple(reversed(ORDER_DEFAULT)), stub_scale=2.0),
)


def run(out: Path, plots: bool) -> int:
    rows = []
    for gen in GENS:
        for topo in TOPOLOGIES:
            if topo.name == "single-socket":
                topo = Topology("single-socket", (gen.name,))
            for sig, dirs in (("dq", ("write", "read")), ("ca", ("write",))):
                for d in dirs:
                    swing_single = dc_ratio(Topology("s", (gen.name,)), gen, sig, d)
                    for rate in gen.rates:
                        eff = rate / 2 if sig == "ca" else rate   # CA is SDR
                        hgt, wid, _, _ = eye(
                            lambda f: channel(f, topo, gen, sig, d), eff)
                        swing = dc_ratio(topo, gen, sig, d)
                        h_rel = hgt * swing / swing_single
                        ok = h_rel >= REQ_HEIGHT and wid >= REQ_WIDTH
                        rows.append(dict(gen=gen.name, topology=topo.name,
                                         signal=sig, direction=d, rate=rate,
                                         eye_height_rel=round(h_rel, 3),
                                         eye_height_mV=round(1000 * hgt * swing * gen.vddq, 1),
                                         eye_width_ui=round(wid, 3),
                                         passes=int(ok)))
                        print(f"{gen.name} {topo.name:30s} {sig} {d:5s} "
                              f"{rate:5d}  h={h_rel:5.2f} w={wid:4.2f} "
                              f"{'ok' if ok else '--'}", flush=True)
    out.mkdir(parents=True, exist_ok=True)
    with open(out / "results.csv", "w", newline="") as fh:
        wr = csv.DictWriter(fh, fieldnames=list(rows[0]))
        wr.writeheader()
        wr.writerows(rows)
    if plots:
        plot_eyes(out)
    return 0


def plot_eyes(out: Path):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    cases = [("DDR4", 2400), ("DDR3", 1600), ("DDR5", 3200), ("DDR2", 800)]
    tops = (Topology("single", ()), TOPOLOGIES[1], TOPOLOGIES[2])
    labels = ("single socket", "four sockets 5-4-3-2", "four sockets 2-3-4-5")
    fig, axes = plt.subplots(len(cases), 3, figsize=(13, 2.4 * len(cases)))
    for r, (gname, rate) in enumerate(cases):
        gen = next(g for g in GENS if g.name == gname)
        for c, topo in enumerate(tops):
            if not topo.order:
                topo = Topology("single", (gname,))
            hgt, wid, y, _ = eye(lambda f: channel(f, topo, gen, "dq", "write"), rate)
            ax = axes[r, c]
            t = np.arange(2 * SPU) / SPU
            seg = y[: (len(y) // (2 * SPU)) * 2 * SPU].reshape(-1, 2 * SPU)
            for s in seg[:200]:
                ax.plot(t, s, color="tab:blue", lw=0.3, alpha=0.4)
            ax.set_title(f"{gname}-{rate} write, {labels[c]}"
                         f"\nheight {hgt:.2f}, width {wid:.2f} UI", fontsize=8)
            ax.set_ylim(-1.5, 1.5)
            ax.tick_params(labelsize=7)
            ax.set_xlabel("UI", fontsize=7)
    fig.tight_layout()
    fig.savefig(out / "eyes_write.png", dpi=150)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--out", type=Path, default=Path(__file__).parent / "out")
    ap.add_argument("--plots", action="store_true")
    a = ap.parse_args(argv)
    return run(a.out, a.plots)


if __name__ == "__main__":
    sys.exit(main())
