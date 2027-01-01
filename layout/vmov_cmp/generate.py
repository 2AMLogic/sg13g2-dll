#!/usr/bin/env python3
"""Generate vmov_cmp.gds -- layout of the lock detector's VCTRL-ripple sensor
(design/netlist/lock_detector.spice `vmov_cmp`, issue #377, slice of #366).

Decision 0031 compares the filtered middle tap of follower B against the
two ends of follower A's threshold string. Both halves use the same cell
(follower, two 1 x 1 um rppd units, sink, balanced OTA and ratio-1 reader).
Cell.check_mirror_pair checks the placements and every drawn layer in the
two windows. The shared Vgs-referenced bias, five-unit low-pass, 34 x 34 um
MiM, two output inverters and NOR are wired outside the matched halves.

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

from common import (Cell, Leaf, Part, U, inv, mos_part, write_flat_reference,  # noqa: E402
                    M1, VIA)

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "vmov_cmp.gds")
PARTS = os.path.join(HERE, "parts")

M3, M4, M5 = (30, 0), (50, 0), (67, 0)
VIA2, VIA3, VIA4 = (29, 0), (49, 0), (66, 0)
TV1 = (125, 0)

# --- half cell: bottom band (S/D nets) and top band (gate nets) ---------------------
BOTTOM = ["VSS", "VDD", "hi", "mid", "lo", "tl", "d", "o", "r", "s"]
Y_B = {n: -1.0 - 0.8 * k for k, n in enumerate(BOTTOM)}
TOP = ["p", "q", "d", "o", "r", "VCTRL", "nbias", "VSS"]
Y_T = {n: 10.0 + 0.8 * k for k, n in enumerate(TOP)}
CH_PITCH = 0.8
MIN_GAP = 4.5
# channel columns per gap (after block index)
GAPS = {1: ["VDD", "VSS"], 4: ["d", "o"], 5: ["r"]}

# --- top level: tracks above the half's top band ------------------------------------
# The block aligns to VDD. Put it first so its VSS rail clears the bottom band.
TOPLVL = ["VDD", "vsah", "vsal", "sa", "sb", "STILL", "VCTRL", "VSS",
          "nbias", "kp", "kg", "ks", "vsb0", "vsb"]
Y_X = {n: 16.8 + 0.8 * k for k, n in enumerate(TOPLVL)}
Y_LAD = Y_X["vsb"] + 1.3          # ladder row (pads at Y_LAD .. +0.5)


def mos(name, flavor, w, l, cols):
    return mos_part(name, flavor, w, l, cols, HERE)


# name, flavor, w, l, cols
SPEC = [("vm_mf", "nfet", 8.0, 1.0, 1), ("vm_ms", "nfet", 8.0, 2.0, 1),
        ("vm_mt", "pfet", 1.5, 1.0, 1), ("vm_m12", "pfet", 4.0, 1.0, 2),
        ("vm_ml", "nfet", 1.0, 0.5, 2), ("vm_qp", "pfet", 4.0, 1.0, 2),
        ("vm_qn", "nfet", 2.0, 0.5, 2)]

# bottom S/D stubs: net -> (block, unit, terminal)
BOT = {
    "VSS": [(1, 0, "s"), (4, 0, "s"), (4, 1, "s"), (6, 0, "s"), (6, 1, "s")],
    "VDD": [(0, 0, "d"), (2, 0, "s"), (5, 0, "s"), (5, 1, "s")],
    "hi": [(0, 0, "s")], "mid": [], "lo": [(1, 0, "d")],
    "tl": [(2, 0, "d"), (3, 0, "s"), (3, 1, "s")],
    "d": [(3, 0, "d"), (4, 0, "d")],
    "o": [(3, 1, "d"), (4, 1, "d")],
    "r": [(5, 0, "d"), (6, 0, "d")],
    "s": [(5, 1, "d"), (6, 1, "d")],
}
TOPG = {
    "VCTRL": [(0, 0)], "nbias": [(1, 0)], "VSS": [(2, 0)],
    "p": [(3, 0)], "q": [(3, 1)],
    "d": [(4, 0), (4, 1), (6, 0)], "o": [(6, 1)], "r": [(5, 0), (5, 1)],
}


def resistor_string(name, count, length, width=0.5):
    # klayout-tools#9799 corrected the SG13G2 pSD and SalBlock masks and
    # contact spacing. Use the fixed generator for every sensor resistor.
    return Part(name, "res_array",
                {"num": count, "dummy": 0, "flavor": "rppd", "length_um": length,
                 "width_um": width, "series": True}, HERE, klt_version="0.10.9")


def half():
    """The one matched plan. Returns (cell, geometry) with geometry the x
    positions the top level wires to (all in the half's own frame)."""
    c = Cell("vm_half", mos_endcaps=True)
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
        if k == 5:  # separate the r link from the substrate tap beside vm_qn
            nxt += 1.0
        cur = nxt
    B = blk
    # The threshold pair sits beside the follower. Its series link is
    # centred between the two end ports. Bring all three taps to the edge
    # so the asymmetric OTA/RC connections start outside the matched window.
    threshold = resistor_string("vm_threshold", 2, 1.0, 1.0)
    rx = B[0].bbox()[0] - 4.0 - threshold.bbox["x1"]
    left = rx + threshold.bbox["x0"]
    c.place(threshold, rx, 0.0)
    hi = rx + threshold.ports["R0_A"]["x_um"]
    lo = rx + threshold.ports["R1_B"]["x_um"]
    taps = {"hi": hi, "mid": (hi + lo) / 2, "lo": lo}
    for net, items in BOT.items():
        for b, i, t in items:
            c.stub_sd_dn(net, B[b], i, t, Y_B[net])
        xs = [B[b].pad_centre(i, t) for b, i, t in items]
        if net in col:
            xs.append(col[net])
        if net in taps:
            xp = taps[net]
            c.vrun(net, xp, Y_B[net], threshold.ports["R0_A"]["y_um"])
            c.via(net, xp, Y_B[net])
            xs.extend((left, xp))
        if net == "VSS":
            xs.append(B[0].bbox()[0] - 1.9)  # first substrate tap centre
        if net == "VDD":   # the well-tie island right of the last pfet block
            xs.append(B[5].bbox()[2] + 0.75)
        c.m2(net, Y_B[net], min(xs), max(xs))
    for net, items in TOPG.items():
        for b, i in items:
            c.stub_g_up(net, B[b], i, Y_T[net])
        xs = [B[b].pad_centre(i, "g") for b, i in items]
        if net in col:
            xs.append(col[net])
        c.m2(net, Y_T[net], min(xs), max(xs))
    for net in ("VSS", "d", "o", "r"):
        c.vlink(net, col[net], Y_B[net], Y_T[net])
    # body ties
    for k in (2, 3, 5):
        c.well_tie(B[k], "VDD", Y_B["VDD"])
    for k in (0, 4, 6):
        c.psub_tap(B[k].bbox()[0] - 2.2, -0.5, "VSS", Y_B["VSS"])
    geo = {
        "right": B[6].bbox()[2],
        "vdd_x": col["VDD"],
        "s_x": B[6].pad_centre(1, "d"),
        "mf_g": B[0].pad_centre(0, "g"), "ms_g": B[1].pad_centre(0, "g"),
        "mt_g": B[2].pad_centre(0, "g"),
        "p_g": B[3].pad_centre(0, "g"), "q_g": B[3].pad_centre(1, "g"),
        "left": left,
    }
    path = os.path.join(PARTS, "vm_half.gds")
    c.write(path)
    return path, geo


HALF_GDS, G = half()
AXIS = G["right"] + 7.0


def mx(x):
    """x in half B's frame (the mirror image of half A's x)."""
    return 2 * AXIS - x


c = Cell("vmov_cmp", mos_endcaps=True)
src = kdb.Layout()
src.read(HALF_GDS)
stop = src.top_cell()
stop.flatten(-1, True)
hcell = c.ly.create_cell("vm_half")
for li in src.layer_indexes():
    hcell.shapes(c.ly.layer(src.get_info(li))).insert(stop.shapes(li))
INST_A = kdb.CellInstArray(hcell.cell_index(), kdb.Trans(kdb.Trans.R0, 0, 0))
INST_B = kdb.CellInstArray(hcell.cell_index(),
                           kdb.Trans(kdb.Trans.M90, U(2 * AXIS), 0))
c.top.insert(INST_A)
c.top.insert(INST_B)

# --- left/right extents ------------------------------------------------------------
X_VL = G["left"] - 3.6            # column for A's high tap and, mirrored, B's midpoint
X_VLB = mx(X_VL)
X_LO = X_VL - 0.8
PX0 = X_LO - 3.0                  # cell left edge: a Metal1-free margin

# --- gate/source links to the top-level tracks -----------------------------------
xs_sa = AXIS - 2.0
xs_sb = mx(xs_sa)
for x_of in (lambda x: x, mx):
    c.vlink("VCTRL", x_of(G["mf_g"]), Y_T["VCTRL"], Y_X["VCTRL"])
    c.vlink("nbias", x_of(G["ms_g"]), Y_T["nbias"], Y_X["nbias"])
    c.vlink("VDD", x_of(G["vdd_x"]), Y_B["VDD"], Y_X["VDD"])
    c.vlink("VSS", x_of(G["mt_g"]), Y_T["VSS"], Y_X["VSS"])

# A.q senses A's high tap, B.p senses A's low tap. A.p and B.q both
# sense the low-pass output. Only B's middle tap drives the filter.
for net, tap, x_edge, x_link in (("vsah", "hi", G["left"], X_VL),
                                 ("vsal", "lo", G["left"], X_LO),
                                 ("vsb0", "mid", mx(G["left"]), X_VLB)):
    c.m2(net, Y_B[tap], x_edge, x_link)
    c.vlink(net, x_link, Y_B[tap], Y_X[net])
c.vlink("vsah", G["q_g"], Y_T["q"], Y_X["vsah"])
c.vlink("vsal", mx(G["p_g"]), Y_T["p"], Y_X["vsal"])
c.vlink("vsb", G["p_g"], Y_T["p"], Y_X["vsb"])
c.vlink("vsb", mx(G["q_g"]), Y_T["q"], Y_X["vsb"])
# replica reader outputs -> the digital leaf
c.m2("s", Y_B["s"], G["s_x"], xs_sa)
c.m2("s", Y_B["s"], xs_sb, mx(G["s_x"]))
c.vlink("sa", xs_sa, Y_B["s"], Y_X["sa"])
c.vlink("sb", xs_sb, Y_B["s"], Y_X["sb"])

# --- digital leaf -----------------------------------------------------------------
dig = Leaf("vm_dig", ["sa", "sb", "STILL", "VDD", "VSS"], HERE, mos_endcaps=True)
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
assert Y_LVDD < min(Y_X.values()) - 1.0, Y_LVDD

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

# RK1..6 feeds kg from VDD. RS1..6 connects ks to VSS. Keep the
# strings side by side above the mirrored windows.
left = G["left"]
resistor_x = {}
for name, length, first, last in (("vm_rk", 16.0, "VDD", "kg"),
                                  ("vm_rs", 8.6, "ks", "VSS")):
    r = resistor_string(name, 6, length)
    rx = left - r.bbox["x0"]
    placed = c.place(r, rx, Y_LAD)
    for net, port in ((first, r.ports["R0_A"]), (last, r.ports["R5_B"])):
        xp = rx + port["x_um"]
        resistor_x[net] = xp
        c.vrun(net, xp, Y_X[net], Y_LAD + port["y_um"])
        c.via(net, xp, Y_X[net])
    left = placed.bbox()[2] + 2.0

# --- Shared sink bias. MK1, MK2 and MBD form one NMOS row, MKP1/MKP2
# one PMOS mirror. Gates rise to the upper tracks, S/D pads drop below.
bn_part = mos("vm_bias_n", "nfet", 8.0, 2.0, 3)
bp_part = mos("vm_bias_p", "pfet", 8.0, 2.0, 2)
bn = c.place(bn_part, LEAF_X1 + 5.0 - bn_part.bbox["x0"], 0.0)
bp = c.place(bp_part, bn.bbox()[2] + 7.0 - bp_part.bbox["x0"], 0.0)
bias_gate = {"ks": [(bn, 0)], "kg": [(bn, 1)], "kp": [(bp, 0), (bp, 1)],
             "nbias": [(bn, 2)]}
bias_sd = {"VSS": [(bn, 0, "s"), (bn, 2, "s")], "VDD": [(bp, 0, "s"), (bp, 1, "s")],
           "ks": [(bn, 1, "s")], "kg": [(bn, 0, "d")],
           "kp": [(bn, 1, "d"), (bp, 0, "d")], "nbias": [(bn, 2, "d"), (bp, 1, "d")]}
for i, (net, pads) in enumerate(bias_sd.items()):
    y = -1.0 - 0.8 * i
    xc = bn.bbox()[2] + 1.0 + 0.8 * i
    xs = [xc]
    for part, unit, term in pads:
        c.stub_sd_dn(net, part, unit, term, y)
        xs.append(part.pad_centre(unit, term))
    if net == "VDD":
        c.well_tie(bp, net, y)
        xs.append(bp.bbox()[2] + 0.75)
    if net == "VSS":
        tap = bn.bbox()[0] - 2.2
        c.psub_tap(tap, -0.5, net, y)
        xs.append(tap + 0.3)
    c.m2(net, y, min(xs), max(xs))
    c.vlink(net, xc, y, Y_X[net])
    # Rails have full-width upper tracks. The four bias nets also reach
    # the gates, resistor ends and, for nbias, both follower sinks.
    if net in bias_gate:
        xs = [xc]
        for part, unit in bias_gate[net]:
            c.stub_g_up(net, part, unit, Y_X[net])
            xs.append(part.pad_centre(unit, "g"))
        if net == "nbias":
            xs.append(G["ms_g"])
        if net in resistor_x:
            xs.append(resistor_x[net])
        c.m2(net, Y_X[net], min(xs), max(xs))

# --- Low-pass filter from B's middle tap to both OTAs.
RES = resistor_string("vm_res", 5, 8.0)
CAP = Part("vm_cap", "cap_array", {"num": 1, "plate_w_um": 34.0, "plate_h_um": 34.0},
           HERE)
res_a, res_b = RES.ports["R0_A"], RES.ports["R4_B"]
X_A = X_VLB + 3.0
X_LAD = X_A - res_a["x_um"]
X_B = X_LAD + res_b["x_um"]
c.place(RES, X_LAD, Y_LAD)
for net, xp, port in (("vsb0", X_A, res_a), ("vsb", X_B, res_b)):
    c.vrun(net, xp, Y_X[net], Y_LAD + port["y_um"])
    c.via(net, xp, Y_X[net])

CAP_OX = max(X_B, bp.bbox()[2] + 1.75) + 4.0
cap_port = CAP.ports["C0_TOP"]
CAP_OY = Y_X["vsb"] - cap_port["y_um"]
CAP_X = CAP_OX + cap_port["x_um"]
VSS_X, VSS_Y = CAP_OX - 0.8, Y_B["VSS"]
c.place(CAP, CAP_OX, CAP_OY)


def stack(x, y):
    """Via4 .. Via2 from a Metal5 pad at (x, y) up to Metal2 (already drawn)."""
    for layer, half_w in ((M4, 0.25), (M3, 0.25)):
        c.rect(layer, x - half_w, y - half_w, x + half_w, y + half_w)
    for layer in (VIA4, VIA3, VIA2):
        c.rect(layer, x - VIA / 2, y - VIA / 2, x + VIA / 2, y + VIA / 2)


# top plate (TopMetal1 strip) -> TopVia1 -> own Metal5 pad -> stack -> vsb track
Y_TV = Y_X["vsb"]
c.rect(TV1, CAP_X - 0.21, Y_TV - 0.21, CAP_X + 0.21, Y_TV + 0.21)
c.rect(M5, CAP_X - 0.5, Y_TV - 0.5, CAP_X + 0.5, Y_TV + 0.5)
stack(CAP_X, Y_TV)
# bottom plate (Metal5) -> tab -> stack -> bottom VSS track
c.rect(M5, CAP_OX - 1.6, VSS_Y - 0.6, CAP_OX + 0.5, VSS_Y + 0.6)
stack(VSS_X, VSS_Y)  # VSS

# --- Metal2 tracks of the top level ------------------------------------------------
PX1 = CAP_OX + CAP.bbox["x1"] + 3.0
for net in ("VCTRL", "STILL", "VDD", "VSS"):
    c.m2(net, Y_X[net], PX0 + 0.3, PX1 - 0.3)
c.m2("vsah", Y_X["vsah"], X_VL, G["q_g"])
c.m2("vsal", Y_X["vsal"], X_LO, mx(G["p_g"]))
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
