#!/usr/bin/env python3
"""Generate vmov_cmp.gds -- layout of the lock detector's VCTRL-ripple sensor
(design/netlist/lock_detector.spice `vmov_cmp`, issue #377, slice of #366).

vmov_cmp = two NMOS source followers (A reads VCTRL, B reads it through a
5-unit `rppd` low-pass with a 20 x 20 um `cap_cmim`), two PMOS-input OTAs
with replica readers, two `inv_lv` and a NOR that makes STILL.

    half A, half B   one plan, `half()`: follower MF + load MS, OTA tail MT,
                     input pair M1/M2, mirror load ML1/ML2, replica reader
                     QPR/QNR and QPS/QNS.  It is drawn ONCE (a child cell)
                     and placed twice: as drawn (A) and as its mirror image
                     about a vertical axis (B).  `matched.check_mirror_pair`
                     asserts the two placements.  The halves differ only in
                     what the top level ties to their pins: the input pair
                     is cross-wired (A: M1 gate = vsb, M2 gate = vsa; B: M1
                     gate = vsa, M2 gate = vsb), MF.S of B is vsb0.
    digital          two inv_lv (sa_n, sb_n) and the NOR, one `common.Leaf`
    RC               one `klt gen res_array` row of 5 rppd (series) and one
                     `klt gen cap_array` 20 x 20 um MiM unit, its two plates
                     stacked down to Metal2 (Via4/Metal4/Via3/Metal3/Via2)

Routing model (layout/common.py): every horizontal run is a Metal2 track at
a net-unique y; every vertical connection is a Metal1 stub or channel run;
the layers join only at drawn Via1s.

Pins, for the lock-detector block (#378).  Metal2 pin labels on full-width
tracks (the cell's whole width, x0..x1); the left margin (3 um) holds no
Metal1 at all, so each pin rises through a Metal1-free riser column placed
as for a `common.Block` flat cell (`risers`, see RISERS below).

Run from the repo root:

    uv run --with klayout==0.30.13 python3 layout/vmov_cmp/generate.py
"""

from __future__ import annotations

import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))

import klayout.db as kdb  # noqa: E402

from common import (Cell, Leaf, Part, U, inv, write_flat_reference,  # noqa: E402
                    M1, W1, VIA)
from matched import check_mirror_pair  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "vmov_cmp.gds")
PARTS = os.path.join(HERE, "parts")

M3, M4, M5 = (30, 0), (50, 0), (67, 0)
VIA2, VIA3, VIA4 = (29, 0), (49, 0), (66, 0)
TV1 = (125, 0)

# --- half cell: bottom band (S/D nets) and top band (gate nets) ---------------------
BOTTOM = ["VSS", "VDD", "vs", "tl", "d", "o", "r", "s"]
Y_B = {n: -1.0 - 0.8 * k for k, n in enumerate(BOTTOM)}
TOP = ["p", "q", "d", "o", "r", "VCTRL", "VDD", "VSS"]
Y_T = {n: 6.0 + 0.8 * k for k, n in enumerate(TOP)}
CH_PITCH = 0.8
MIN_GAP = 4.5
# channel columns per gap (after block index)
GAPS = {1: ["VDD", "VSS"], 4: ["d", "o"], 5: ["r"]}

# --- top level: tracks above the half's top band ------------------------------------
TOPLVL = ["vsa", "sa", "sb", "STILL", "VCTRL", "VDD", "VSS", "vsb0", "vsb"]
Y_X = {n: 12.8 + 0.8 * k for k, n in enumerate(TOPLVL)}
Y_LAD = Y_X["vsb"] + 1.3          # ladder row (pads at Y_LAD .. +0.5)
UNIT_PITCH = 9.34


def mos(name, flavor, w, l, cols):
    return Part(name, "mos_array",
                {"rows": 1, "cols": cols, "dummy": 1, "flavor": flavor,
                 "w_um": w, "l_um": l, "topology": "array",
                 "gate_contact": True}, HERE)


# name, flavor, w, l, cols
SPEC = [("vm_mf", "nfet", 2.0, 1.0, 1), ("vm_ms", "nfet", 0.5, 1.0, 1),
        ("vm_mt", "pfet", 1.5, 1.0, 1), ("vm_m12", "pfet", 4.0, 1.0, 2),
        ("vm_ml", "nfet", 1.0, 0.5, 2), ("vm_qp", "pfet", 4.0, 1.0, 2),
        ("vm_qnr", "nfet", 2.0, 0.5, 1), ("vm_qns", "nfet", 1.73, 0.5, 1)]

# bottom S/D stubs: net -> (block, unit, terminal)
BOT = {
    "VSS": [(1, 0, "s"), (4, 0, "s"), (4, 1, "s"), (6, 0, "s"), (7, 0, "s")],
    "VDD": [(0, 0, "d"), (2, 0, "s"), (5, 0, "s"), (5, 1, "s")],
    "vs": [(0, 0, "s"), (1, 0, "d")],
    "tl": [(2, 0, "d"), (3, 0, "s"), (3, 1, "s")],
    "d": [(3, 0, "d"), (4, 0, "d")],
    "o": [(3, 1, "d"), (4, 1, "d")],
    "r": [(5, 0, "d"), (6, 0, "d")],
    "s": [(5, 1, "d"), (7, 0, "d")],
}
TOPG = {
    "VCTRL": [(0, 0)], "VDD": [(1, 0)], "VSS": [(2, 0)],
    "p": [(3, 0)], "q": [(3, 1)],
    "d": [(4, 0), (4, 1), (6, 0)], "o": [(7, 0)], "r": [(5, 0), (5, 1)],
}


def pc(pl, i, term):
    a, b = pl.pad(i, term)
    return (a + b) / 2


def half():
    """The one matched plan. Returns (cell, geometry) with geometry the x
    positions the top level wires to (all in the half's own frame)."""
    c = Cell("vm_half")
    blk, col = [], {}
    cur = 0.0
    for k, (name, fl, w, l, cols) in enumerate(SPEC):
        p = mos(name, fl, w, l, cols)
        pl = c.place(p, cur - p.bbox["x0"], 0.0)
        blk.append(pl)
        bb = pl.bbox()
        gs = bb[2] + 2.4
        nxt = bb[2] + MIN_GAP
        for j, net in enumerate(GAPS.get(k, [])):
            col[net] = gs + CH_PITCH * j
            nxt = max(nxt, col[net] + 2.5)
        if SPEC[k][1] == "pfet":
            nxt = max(nxt, bb[2] + 4.5)
        cur = nxt
    B = blk
    for net, items in BOT.items():
        for b, i, t in items:
            c.stub_sd_dn(net, B[b], i, t, Y_B[net])
        xs = [pc(B[b], i, t) for b, i, t in items]
        if net in col:
            xs.append(col[net])
        if net == "VDD":   # the well-tie island right of the last pfet block
            xs.append(B[5].bbox()[2] + 0.75)
        c.m2(net, Y_B[net], min(xs), max(xs))
    for net, items in TOPG.items():
        for b, i in items:
            c.stub_g_up(net, B[b], i, Y_T[net])
        xs = [pc(B[b], i, "g") for b, i in items]
        if net in col:
            xs.append(col[net])
        c.m2(net, Y_T[net], min(xs), max(xs))
    for net in ("VDD", "VSS", "d", "o", "r"):
        c.vlink(net, col[net], Y_B[net], Y_T[net])
    # body ties
    for k in (2, 3, 5):
        c.well_tie(B[k], "VDD", Y_B["VDD"])
    for k in (0, 4, 7):
        c.psub_tap(B[k].bbox()[0] - 2.2, -0.5, "VSS", Y_B["VSS"])
    geo = {
        "right": B[7].bbox()[2],
        "vs_x": pc(B[0], 0, "s"),
        "s_x": pc(B[7], 0, "d"),
        "mf_g": pc(B[0], 0, "g"), "ms_g": pc(B[1], 0, "g"),
        "mt_g": pc(B[2], 0, "g"),
        "p_g": pc(B[3], 0, "g"), "q_g": pc(B[3], 1, "g"),
        "left": B[0].bbox()[0],
    }
    path = os.path.join(PARTS, "vm_half.gds")
    c.write(path)
    return path, geo


HALF_GDS, G = half()
AXIS = G["right"] + 7.0


def mx(x):
    """x in half B's frame (the mirror image of half A's x)."""
    return 2 * AXIS - x


c = Cell("vmov_cmp")
src = kdb.Layout()
src.read(HALF_GDS)
stop = src.top_cell()
stop.flatten(-1, True)
hcell = c.ly.create_cell("vm_half")
for li in src.layer_indexes():
    hcell.shapes(c.ly.layer(src.get_info(li))).insert(stop.shapes(li))
TA = (False, 0, 0)
TB = (True, U(2 * AXIS), 0)
INST_A = kdb.CellInstArray(hcell.cell_index(), kdb.Trans(kdb.Trans.R0, 0, 0))
INST_B = kdb.CellInstArray(hcell.cell_index(),
                           kdb.Trans(kdb.Trans.M90, TB[1], TB[2]))
c.top.insert(INST_A)
c.top.insert(INST_B)
check_mirror_pair(("vm_half", TA), ("vm_half", TB), AXIS)

# --- left/right extents ------------------------------------------------------------
X_VL = G["left"] - 3.6            # vs link column of A; B's is the mirror image
X_VLB = mx(X_VL)
PX0 = X_VL - 3.0                  # cell left edge: a Metal1-free margin


def both(fn):
    """fn(x_of) once per half; x_of maps A's frame x to the half's x."""
    fn(lambda x: x)
    fn(mx)


# --- gate/source links to the top-level tracks -----------------------------------
xs_sa = AXIS - 2.0
xs_sb = mx(xs_sa)
# VCTRL: MF gate of both halves, VDD (MS gate) and VSS (MT gate) of both halves
for x_of in (lambda x: x, mx):
    c.vlink("VCTRL", x_of(G["mf_g"]), Y_T["VCTRL"], Y_X["VCTRL"])
    c.vlink("VDD", x_of(G["ms_g"]), Y_T["VDD"], Y_X["VDD"])
    c.vlink("VSS", x_of(G["mt_g"]), Y_T["VSS"], Y_X["VSS"])
# input pair, cross-wired: vsa = A.q + B.p (+ A's follower source), vsb = A.p + B.q
c.vlink("vsa", G["q_g"], Y_T["q"], Y_X["vsa"])
c.vlink("vsa", mx(G["p_g"]), Y_T["p"], Y_X["vsa"])
c.vlink("vsb", G["p_g"], Y_T["p"], Y_X["vsb"])
c.vlink("vsb", mx(G["q_g"]), Y_T["q"], Y_X["vsb"])
# follower sources: A -> vsa, B -> vsb0
c.m2("vs", Y_B["vs"], X_VL, G["vs_x"])
c.m2("vs", Y_B["vs"], mx(G["vs_x"]), X_VLB)
c.vlink("vsa", X_VL, Y_B["vs"], Y_X["vsa"])
c.vlink("vsb0", X_VLB, Y_B["vs"], Y_X["vsb0"])
# replica reader outputs -> the digital leaf
c.m2("s", Y_B["s"], G["s_x"], xs_sa)
c.m2("s", Y_B["s"], xs_sb, mx(G["s_x"]))
c.vlink("sa", xs_sa, Y_B["s"], Y_X["sa"])
c.vlink("sb", xs_sb, Y_B["s"], Y_X["sb"])

# --- digital leaf -----------------------------------------------------------------
dig = Leaf("vm_dig", ["sa", "sb", "STILL", "VDD", "VSS"], HERE)
x = 0.0
x = inv(dig, x, "sa", "sa_n", "XISA")
x = inv(dig, x, "sb", "sb_n", "XISB")
# NOR2: series pfets (XMNORP1 on VDD, XMNORP2 on STILL), parallel nfets. One
# column per input: a two-unit pfet block would put the two stubs of the
# series node 0.1 um apart.
dig.add(dig.mos("nfet", 1.0, 0.13), x, [("XMNORN1", "VSS", "STILL", "sa_n")])
p1 = dig.mos("pfet", 2.0, 0.13)
dig.add(p1, x, [("XMNORP1", "VDD", "still_p", "sa_n")])
x = dig.activ_x1(p1, x) + 1.5
dig.add(dig.mos("nfet", 1.0, 0.13), x, [("XMNORN2", "VSS", "STILL", "sb_n")])
dig.add(p1, x, [("XMNORP2", "still_p", "STILL", "sb_n")])
DIG_GDS = os.path.join(PARTS, "vm_dig.gds")
dig.write(DIG_GDS)
dx0, dx1, dy_vss, dy_vdd = dig.bounds
LEAF_X0 = X_VLB + 2.5
x_leaf = LEAF_X0 - dx0
LEAF_X1 = dx1 + x_leaf
LEAF_DY = -1.0 - dy_vss           # leaf VSS rail on the half's bottom VSS track
Y_LVDD = dy_vdd + LEAF_DY
assert Y_LVDD < Y_X["vsa"] - 1.0, Y_LVDD

src2 = kdb.Layout()
src2.read(DIG_GDS)
stop2 = src2.top_cell()
stop2.flatten(-1, True)
dcell = c.ly.create_cell("vm_dig")
for li in src2.layer_indexes():   # shapes only: this cell labels its own pins
    for sh in stop2.shapes(li).each():
        if not sh.is_text():
            dcell.shapes(c.ly.layer(src2.get_info(li))).insert(sh)
c.top.insert(kdb.CellInstArray(dcell.cell_index(),
                               kdb.Trans(kdb.Trans.R0, U(x_leaf), U(LEAF_DY))))
c.m2_h.append(("VSS", -1.2, -0.8, LEAF_X0, LEAF_X1))
c.m2_h.append(("VDD", Y_LVDD - 0.2, Y_LVDD + 0.2, LEAF_X0, LEAF_X1))
for net, y_dig in (("sa", dig.track_y["sa"]), ("sb", dig.track_y["sb"])):
    xc = LEAF_X0 + (0.35 if net == "sa" else 0.95)
    c.vlink(net, xc, y_dig + LEAF_DY, Y_X[net])
c.vlink("STILL", LEAF_X1 - 1.55, dig.track_y["STILL"] + LEAF_DY, Y_X["STILL"])
c.vlink("VDD", LEAF_X1 - 0.35, Y_LVDD, Y_X["VDD"])
c.vlink("VSS", LEAF_X1 - 0.95, -1.0, Y_X["VSS"])

# --- RC: 5 rppd in series and the 20 x 20 um MiM --------------------------------------
RES = Part("vm_res", "res_array",
           {"num": 5, "dummy": 0, "flavor": "rppd", "length_um": 8.0,
            "width_um": 0.5, "series": True}, HERE)
CAP = Part("vm_cap", "cap_array", {"num": 1, "plate_w_um": 20.0, "plate_h_um": 20.0},
           HERE)
X_A = X_VLB + 3.0                                  # R0.A pad
X_LAD = X_A - RES.ports["R0_A"]["x_um"]
X_B = X_LAD + RES.ports["R4_B"]["x_um"]            # R4.B pad
c.place(RES, X_LAD - RES.bbox["x0"], Y_LAD)
for net, xp in (("vsb0", X_A), ("vsb", X_B)):
    yt = Y_X[net]
    c._m1(net, xp - W1 / 2, yt - 0.15, xp + W1 / 2, Y_LAD + 0.30)
    c.via(net, xp, yt)

CAP_OX = max(X_B, LEAF_X1) + 4.0
CAP_OY = Y_X["vsb"] - 22.1
CAP_X = CAP_OX + 10.6                    # top-plate stack x
VSS_X, VSS_Y = CAP_OX - 0.8, -1.0   # bottom-plate stack, on the bottom VSS track
cap_cell = c.ly.create_cell("vm_cap")
cs = kdb.Layout()
cs.read(CAP.gds)
ctop = cs.top_cell()
ctop.flatten(-1, True)
for li in cs.layer_indexes():
    cap_cell.shapes(c.ly.layer(cs.get_info(li))).insert(ctop.shapes(li))
c.top.insert(kdb.CellInstArray(cap_cell.cell_index(),
                               kdb.Trans(kdb.Trans.R0, U(CAP_OX), U(CAP_OY))))


def stack(net, x, y):
    """Via4 .. Via2 from a Metal5 pad at (x, y) up to Metal2 (already drawn)."""
    for layer, half_w in ((M4, 0.25), (M3, 0.25)):
        c.rect(layer, x - half_w, y - half_w, x + half_w, y + half_w)
    for layer in (VIA4, VIA3, VIA2):
        c.rect(layer, x - VIA / 2, y - VIA / 2, x + VIA / 2, y + VIA / 2)


# top plate (TopMetal1 strip) -> TopVia1 -> own Metal5 pad -> stack -> vsb track
Y_TV = CAP_OY + 22.52
c.rect(TV1, CAP_X - 0.21, Y_TV - 0.21, CAP_X + 0.21, Y_TV + 0.21)
c.rect(M5, CAP_X - 0.6, CAP_OY + 21.85, CAP_X + 0.6, CAP_OY + 22.95)
stack("vsb", CAP_X, CAP_OY + 22.1)
# bottom plate (Metal5) -> tab -> stack -> bottom VSS track
c.rect(M5, CAP_OX - 1.6, VSS_Y - 0.6, CAP_OX + 0.5, VSS_Y + 0.6)
stack("VSS", VSS_X, VSS_Y)

# --- Metal2 tracks of the top level ------------------------------------------------
PX1 = CAP_OX + 21.2 + 3.0
for net in ("VCTRL", "STILL", "VDD", "VSS"):
    c.m2(net, Y_X[net], PX0 + 0.3, PX1 - 0.3)
c.m2("vsa", Y_X["vsa"], X_VL, mx(G["p_g"]))
c.m2("sa", Y_X["sa"], xs_sa, LEAF_X0 + 0.35)
c.m2("sb", Y_X["sb"], xs_sb, LEAF_X0 + 0.95)
c.m2("vsb0", Y_X["vsb0"], X_VLB, X_A)
c.m2("vsb", Y_X["vsb"], G["p_g"], CAP_X)
c.m2("VSS", -1.0, LEAF_X1 - 0.95, VSS_X)

# --- pin labels (Metal2) ---------------------------------------------------------------
for net, xl in (("VCTRL", PX0 + 0.35), ("STILL", PX0 + 0.95), ("VDD", PX0 + 1.55),
                ("VSS", PX0 + 2.15)):
    c.label(net, xl, Y_X[net])
RISERS = {"VCTRL": PX0 + 0.35, "STILL": PX0 + 0.95, "VDD": PX0 + 1.55,
          "VSS": PX0 + 2.15}

# --- self-checks on the drawn Metal1 ---------------------------------------------------
m1 = kdb.Region(c.top.begin_shapes_rec(c.ly.layer(*M1)))
y_top = Y_LAD + 1.0
for net, xr in RISERS.items():
    band = kdb.Box(U(xr - 0.30), U(Y_X[net] - 0.15), U(xr + 0.30), U(y_top))
    assert m1.interacting(kdb.Region(band)).is_empty(), f"riser column of {net}"
assert m1.interacting(kdb.Region(kdb.Box(U(PX0), U(-10), U(PX0 + 2.8), U(y_top)))).is_empty()

# the drawn stream, not just the transforms: both halves' shapes mirror
c.check_mirror_pair(INST_A, INST_B, AXIS)

c.write(OUT)
write_flat_reference(HERE, "vmov_cmp", "design/netlist/lock_detector.spice")
print("wrote", OUT, "risers", RISERS)
