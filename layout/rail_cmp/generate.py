#!/usr/bin/env python3
"""Generate rail_cmp.gds -- layout of the supervisor's rail comparator
(design/netlist/supervisor.spice `rail_cmp`, issue #376, slice of #366).

rail_cmp = a 24-unit equal `rppd` ladder (VDD - 1u - REFH - 22u - REFL - 1u -
VSS), two OTAs that compare VCTRL with REFH (NHI) and REFL (NLO) through
source followers, and two inverter chains plus a NAND (NEAR = ~(~NHI & ~NLO)).

    ladder   one `klt gen res_array` row: 24 rppd units 0.5 um x 8 um in
             series (series=true), 9.34 um pitch; the 23 joints are the taps
             VDD|refh, lad1..lad21, refl|VSS ends
    OTA hi   N_SH [SH1 TH SH2]  N_H [H1 H2]  N_FH [FH1 FH2]  P_LH [LH1 LH2]
    OTA lo   N_LL [LL1 LL2]  P_PL [PL1 PL2]  P_FL [FL1 FL2]  P_SL [SL1 TL SL2]
    digital  six inv_lv and one nand2_lv, drawn as one `common.Leaf`
             (layout/rail_cmp/parts/rail_dig.gds, regenerated) and placed as
             a child cell; its VDD/VSS rails join this cell's rails

Every matched pair (followers, source-current sources, input pair, mirror
load, switches, mirror) is ONE mos_array row with a dummy column at each
end, so both devices of a pair see the same neighbours; the tail device
sits between its pair's two sources (symmetric about the tail). The whole
row is drawn in one orientation (gate tabs up, sources and drains down).

Routing model (layout/common.py): every horizontal run is a Metal2 track at
a net-unique y; every vertical connection is a Metal1 stub or channel run;
the two layers join only at drawn Via1s. Bottom band: S/D tracks; top band:
gate tracks; a net with both has one track in each, linked in a channel
column in a gap between blocks. The ladder sits above the bands; each tap
has its own Metal2 track above it.

Run from the repo root:

    uv run --with klayout==0.30.13 python3 layout/rail_cmp/generate.py
"""

from __future__ import annotations

import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))

import klayout.db as kdb  # noqa: E402

from common import (Cell, Leaf, Part, U, inv, nand2, write_flat_reference,  # noqa: E402
                    M1, M2, VIA1, W1, ACTIV)

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "rail_cmp.gds")

# --- bottom band: Metal2 tracks for S/D nets (y < 0) -----------------------------
BOTTOM = ["VSS", "VDD", "vsh", "rsh", "tlh", "dh", "oh", "vsl", "rsl", "tll",
          "dl", "ol"]
Y_B = {n: -1.0 - 0.8 * k for k, n in enumerate(BOTTOM)}
# --- top band: Metal2 tracks for gate nets ----------------------------------------
TOP = ["VDD", "VSS", "vsh", "rsh", "dh", "VCTRL", "refh", "refl", "vsl", "rsl",
       "dl"]
Y_T = {n: 10.0 + 0.8 * k for k, n in enumerate(TOP)}
# --- ladder band ---------------------------------------------------------------------
Y_VDD_L, Y_VSS_L = 20.4, 21.2     # tracks the two ladder ends drop onto
Y_LAD = 22.5                      # ladder row (Metal1 pads 22.5 .. 23.0)
Y_TAP0, TAP_PITCH = 24.0, 0.7     # tap k's own track: Y_TAP0 + k * TAP_PITCH
UNIT_PITCH = 9.34                 # res_array: 8 um body + 0.84 pads + 0.5 gap
JOINT0 = 9.09                     # centre of joint 0 (Metal1 8.42 .. 9.76)


def mos(name, flavor, w, l, cols):
    return Part(name, "mos_array",
                {"rows": 1, "cols": cols, "dummy": 1, "flavor": flavor,
                 "w_um": w, "l_um": l, "topology": "array",
                 "gate_contact": True}, HERE)


c = Cell("rail_cmp")

# --- digital part: one Leaf (six inverters and the NAND) -------------------------
dig = Leaf("rail_dig", ["oh", "ol", "NHI", "NLO", "NEAR", "VDD", "VSS"], HERE)
x = 0.0
x = inv(dig, x, "oh", "ohb", "XH1")
x = inv(dig, x, "ohb", "NHI", "XH2")
x = inv(dig, x, "NHI", "nhi_n", "XNH")
x = nand2(dig, x, "nhi_n", "nlo_n", "NEAR", "ne_m", "XNE")
x = inv(dig, x, "NLO", "nlo_n", "XNL")
x = inv(dig, x, "olb", "NLO", "XL2")
x = inv(dig, x, "ol", "olb", "XL1")
DIG_GDS = os.path.join(HERE, "parts", "rail_dig.gds")
dig.write(DIG_GDS)
dx0, dx1, dy_vss, dy_vdd = dig.bounds

# --- blocks, left to right with channel gaps ---------------------------------------
SPEC = [  # name, flavor, w, l, cols  (units listed in the module docstring)
    ("rc_nsh", "nfet", 0.5, 1.0, 3), ("rc_nh", "nfet", 4.0, 1.0, 2),
    ("rc_nfh", "nfet", 2.0, 1.0, 2), ("rc_plh", "pfet", 2.0, 1.0, 2),
    ("rc_nll", "nfet", 1.0, 0.5, 2), ("rc_ppl", "pfet", 4.0, 0.5, 2),
    ("rc_pfl", "pfet", 8.0, 0.13, 2), ("rc_psl", "pfet", 1.5, 1.0, 3)]
# channel columns per gap (after block index): net, or ("snap", net)
GAPS = {2: ["vsh", "rsh", "refh"], 3: ["dh"], 4: ["dl"], 6: ["vsl", "rsl", "refl"],
        7: ["VDD", "VSS"]}
CH_PITCH = 0.8
MIN_GAP = 4.5

blk, col = [], {}
x_left = 0.0
SP_VDD = x_left - 3.5            # left VDD spine (SH gates, ladder VDD end)
cur = x_left
for k, (name, fl, w, l, cols) in enumerate(SPEC):
    p = mos(name, fl, w, l, cols)
    pl = c.place(p, cur - p.bbox["x0"], 0.0)
    blk.append(pl)
    bb = pl.bbox()
    gs = bb[2] + 2.4
    nxt = bb[2] + MIN_GAP
    for j, net in enumerate(GAPS.get(k, [])):
        xc = gs + CH_PITCH * j
        if net in ("refh", "refl"):   # land in a ladder resistor body
            m = round((xc - 4.21) / UNIT_PITCH)
            xc = 4.21 + UNIT_PITCH * max(m, 0)
            while xc < gs + CH_PITCH * j:
                xc += UNIT_PITCH
        col[net] = xc
        nxt = max(nxt, xc + 2.5)
    if k == 3:
        nxt += 3.0            # room for the second substrate tap before b4
    cur = nxt
B = blk
tap_b4 = B[4].bbox()[0] - 2.2
x_leaf = cur + 4.0 - dx0    # leaf translation: bounds x0 -> cur + 4
LEAF_X0 = dx0 + x_leaf
LEAF_DY = -1.0 - dy_vss     # leaf VSS rail on this cell's VSS track
Y_LEAF_VDD = dy_vdd + LEAF_DY


def pc(pl, i, term):
    a, b = pl.pad(i, term)
    return (a + b) / 2


def bottom(net, items):
    """stub_sd_dn every (block, unit, term) to net's bottom track; the track
    spans them (and `ext` columns added by callers via col/extra)."""
    for b, i, t in items:
        c.stub_sd_dn(net, B[b], i, t, Y_B[net])


def top(net, items):
    for b, i in items:
        c.stub_g_up(net, B[b], i, Y_T[net])


def track(net, y, xs):
    c.m2(net, y, min(xs), max(xs))


# bottom stubs --------------------------------------------------------------------
BOT = {
    "VSS": [(0, 0, "s"), (0, 1, "s"), (0, 2, "s"), (4, 0, "s"), (4, 1, "s"),
            (6, 0, "d"), (6, 1, "d")],
    "VDD": [(2, 0, "d"), (2, 1, "d"), (3, 0, "s"), (3, 1, "s"), (7, 0, "s"),
            (7, 1, "s"), (7, 2, "s")],
    "vsh": [(0, 0, "d"), (2, 0, "s")],
    "rsh": [(0, 2, "d"), (2, 1, "s")],
    "tlh": [(0, 1, "d"), (1, 0, "s"), (1, 1, "s")],
    "dh": [(1, 0, "d"), (3, 0, "d")],
    "oh": [(1, 1, "d"), (3, 1, "d")],
    "vsl": [(6, 0, "s"), (7, 0, "d")],
    "rsl": [(6, 1, "s"), (7, 2, "d")],
    "tll": [(7, 1, "d"), (5, 0, "s"), (5, 1, "s")],
    "dl": [(4, 0, "d"), (5, 0, "d")],
    "ol": [(4, 1, "d"), (5, 1, "d")],
}
TOPG = {
    "VDD": [(0, 0), (0, 1), (0, 2)],
    "VSS": [(7, 0), (7, 1), (7, 2)],
    "vsh": [(1, 0)], "rsh": [(1, 1)],
    "dh": [(3, 0), (3, 1)],
    "VCTRL": [(2, 0), (6, 0)],
    "refh": [(2, 1)], "refl": [(6, 1)],
    "vsl": [(5, 1)], "rsl": [(5, 0)],
    "dl": [(4, 0), (4, 1)],
}
# channel columns: links bottom track <-> top track
LINK = {"vsh": col["vsh"], "rsh": col["rsh"], "dh": col["dh"], "dl": col["dl"],
        "vsl": col["vsl"], "rsl": col["rsl"]}
# leaf access columns (oh, ol) and the two spines
ACC_OH, ACC_OL = LEAF_X0 + 0.35, LEAF_X0 + 0.95
SP_VDD_R, SP_VSS_R = col["VDD"], col["VSS"]
# the VDD net's extra columns / VSS: bottom tracks reach the right spines
extra_b = {"VDD": [SP_VDD, SP_VDD_R], "VSS": [LEAF_X0 + 1.0, SP_VSS_R],
           "oh": [ACC_OH], "ol": [ACC_OL]}
extra_t = {"VDD": [SP_VDD], "VSS": [SP_VSS_R]}

for net, items in BOT.items():
    bottom(net, items)
    xs = [pc(B[b], i, t) for b, i, t in items] + extra_b.get(net, [])
    if net in LINK:
        xs.append(LINK[net])
    track(net, Y_B[net], xs)
for net, items in TOPG.items():
    top(net, items)
    xs = [pc(B[b], i, "g") for b, i in items] + extra_t.get(net, [])
    if net in LINK:
        xs.append(LINK[net])
    if net in ("refh", "refl"):
        xs.append(col[net])
    track(net, Y_T[net], xs)
for net, xc in LINK.items():
    c.vlink(net, xc, Y_B[net], Y_T[net])

# body ties ---------------------------------------------------------------------------
for k in (3, 5, 6, 7):
    c.well_tie(B[k], "VDD", Y_B["VDD"])
c.psub_tap(B[0].bbox()[0] - 2.2, -0.5, "VSS", Y_B["VSS"])
c.psub_tap(tap_b4, -0.5, "VSS", Y_B["VSS"])

# --- ladder ----------------------------------------------------------------------------
RES = Part("rc_ladder", "res_array",
           {"num": 24, "dummy": 0, "flavor": "rppd", "length_um": 8.0,
            "width_um": 0.5, "series": True}, HERE)
X_LAD = 0.0
c.place(RES, X_LAD - RES.bbox["x0"], Y_LAD)
JX = [X_LAD + JOINT0 + UNIT_PITCH * k for k in range(23)]
TAPNAME = ["refh"] + ["lad%d" % k for k in range(1, 22)] + ["refl"]
# end pads: R0.A (VDD), R23.B (VSS)
x_a = X_LAD + RES.ports["R0_A"]["x_um"]
x_b = X_LAD + RES.ports["R23_B"]["x_um"]
c._m1("VDD", x_a - W1 / 2, Y_VDD_L - 0.15, x_a + W1 / 2, Y_LAD + 0.30)
c.via("VDD", x_a, Y_VDD_L)
c._m1("VSS", x_b - W1 / 2, Y_VSS_L - 0.15, x_b + W1 / 2, Y_LAD + 0.30)
c.via("VSS", x_b, Y_VSS_L)
c.m2("VDD", Y_VDD_L, SP_VDD, x_a)
c.m2("VSS", Y_VSS_L, SP_VSS_R, x_b)
for k, jx in enumerate(JX):
    yk = Y_TAP0 + TAP_PITCH * k
    net = TAPNAME[k]
    c._m1(net, jx - W1 / 2, Y_LAD + 0.20, jx + W1 / 2, yk + 0.15)
    c.via(net, jx, yk)
    xs = [jx - 1.0, jx + 1.0]
    if net in ("refh", "refl"):
        xs.append(col[net])
    c.m2(net, yk, min(xs), max(xs))
    c.label(net, jx, yk)
for net in ("refh", "refl"):
    c.vlink(net, col[net], Y_T[net], Y_TAP0 + TAP_PITCH * TAPNAME.index(net))
# right spines: VDD (-> leaf rail), VSS (-> top gate track + ladder end)
c.vrun("VDD", SP_VDD, Y_B["VDD"], Y_VDD_L)
for y in (Y_B["VDD"], Y_T["VDD"], Y_VDD_L):
    c.via("VDD", SP_VDD, y)
c.vrun("VDD", SP_VDD_R, Y_B["VDD"], Y_LEAF_VDD)
c.via("VDD", SP_VDD_R, Y_B["VDD"])
c.via("VDD", SP_VDD_R, Y_LEAF_VDD)
c.m2("VDD", Y_LEAF_VDD, SP_VDD_R, LEAF_X0 + 1.0)
c.vrun("VSS", SP_VSS_R, Y_B["VSS"], Y_VSS_L)
for y in (Y_B["VSS"], Y_T["VSS"], Y_VSS_L):
    c.via("VSS", SP_VSS_R, y)
c.label("VDD", SP_VDD, Y_VDD_L)
c.label("VSS", SP_VSS_R, Y_VSS_L)
c.label("VCTRL", pc(B[2], 0, "g"), Y_T["VCTRL"])

# --- place the digital leaf and tie its pins --------------------------------------------
src = kdb.Layout()
src.read(DIG_GDS)
stop = src.top_cell()
stop.flatten(-1, True)
cell = c.ly.create_cell("rail_dig")
for li in src.layer_indexes():
    cell.shapes(c.ly.layer(src.get_info(li))).insert(stop.shapes(li))
c.top.insert(kdb.CellInstArray(cell.cell_index(),
                               kdb.Trans(kdb.Trans.R0, U(x_leaf), U(LEAF_DY))))
for net, acc in (("oh", ACC_OH), ("ol", ACC_OL)):
    ypin = dig.track_y[net] + LEAF_DY
    c._m1(net, acc - W1 / 2, Y_B[net] - 0.15, acc + W1 / 2, ypin + 0.15)
    c.via(net, acc, Y_B[net])
    c.via(net, acc, ypin)
# the leaf's own M2 rails join this cell's: keep them in the collision ledger
c.m2_h.append(("VSS", -1.0 - 0.2, -1.0 + 0.2, LEAF_X0, dx1 + x_leaf))
c.m2_h.append(("VDD", Y_LEAF_VDD - 0.2, Y_LEAF_VDD + 0.2, LEAF_X0, dx1 + x_leaf))

c.write(OUT)
write_flat_reference(HERE, "rail_cmp", "design/netlist/supervisor.spice")
print("wrote", OUT)
