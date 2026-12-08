#!/usr/bin/env python3
"""Generate supervisor.gds -- layout of design/supervisor.sch (issue #379,
T1 item 2, follow-up of #366).

The false-lock supervisor (design/netlist/supervisor.spice): the window
detector, the rail comparator, the timeout counter with its clear logic, the
set/reset logic, the output latch, the start-up REF mask and the VCTRL reset
pull-up:

    XWIN  REF TAPN TAPH over VDD VSS win_det
    XRAIL VCTRL nhi nlo near VDD VSS rail_cmp
    XCN   near RSTB cnt_clr_n VDD VSS nand2_lv
    XCI   cnt_clr_n cnt_en VDD VSS inv_lv
    XCNT  REF cnt_en to VDD VSS timeout_cnt
    XET   to pt VDD VSS edgedet
    XIPO  over over_n VDD VSS inv_lv
    XIPT  pt pt_n VDD VSS inv_lv
    XSET  over_n pt_n EN set VDD VSS nand3_lv
    XISB  set set_n VDD VSS inv_lv
    XRN   nhi set_n clr_n VDD VSS nand2_lv
    XRI   clr_n clr VDD VSS inv_lv
    XLAT  set clr RST RSTB VDD VSS srlatch
    XMRST VCTRL RSTB VDD VDD sg13_lv_pmos w=20u l=0.13u
    XMSK  REF RSTB REFM VDD VSS refmask

Every logic cell is the leaf's own committed stream, placed by common.Block
in one VDD-aligned row exactly as the PFD is (layout/pfd/generate.py): the
leaves hang from the VDD line to their own depths (the counter is the deepest,
86 um), and the 21 signal nets are Metal2 tracks above them. Two instances
are not standard-cell leaves:

- `rail_cmp` (issue #376) is a flat cell whose rails are not the leaf rails:
  its ladder occupies its top 17 um. It sits at the left end of the row,
  under the VDD line, with its top track 0.30 um below the block's VDD rail
  (the block's VSS rail stays under the deepest leaf). Its three connected
  pins rise from their own tracks through Metal1-free columns of the cell
  (`risers`; Block.child checks each column against the cell's Metal1 and
  the via onto the pin's track): VCTRL from its gate track between the input
  pair's gate stubs, NHI and NEAR from the digital leaf's right margin. Its
  own VDD spine and bottom VSS track are extended to the block's rails the
  same way. NLO is a single-pin net in the schematic and is left
  unconnected (as the PFD's up_qb / dn_qb are).
- `XMRST` is one `klt gen mos_array` block (pfet, 20 x 0.13 um) drawn in the
  block, mirrored like a Leaf's pfet row so its gate tab points down: the
  source rises to the VDD rail, the drain to the VCTRL track; the gate leaves
  downward to a jog track and rises to the RSTB track in a column left of the
  block; the n+ well tie (common.Cell.well_tie) sits in a well extension at
  the block's lower right corner and rises to the VDD rail, so the body is
  tied to VDD like every pfet here (klt lvs: `body_verification: verified`).

There are no matched pairs in this block (the PFD's rules do not apply). klt
lvs extracts flat, so the request flattens the reference.

Run from the repo root (build.sh builds the leaves first):

    layout/build.sh            # or, after the leaves exist:
    uv run --with klayout==0.30.13 python3 layout/supervisor/generate.py
"""

from __future__ import annotations

import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))

from common import CHILD_GAP, DBU, STUB_W, W1, Block, Cell, Part, leaf_info  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "supervisor.gds")
LEAF = {c: os.path.join(HERE, "..", c, c + ".gds")
        for c in ("rail_cmp", "win_det", "nand2_lv", "inv_lv", "timeout_cnt",
                  "edgedet", "nand3_lv", "srlatch", "refmask")}
width = {c: leaf_info(g).x1 - leaf_info(g).x0 for c, g in LEAF.items()}

# rail_cmp under the row: its top track (child y 39.6) 0.30 um under the VDD
# rail's lower edge. Riser and drop columns are child-frame x (see the
# module docstring).
RC_DY = -40.1
RC_RISERS = {"VCTRL": 35.0, "NHI": 142.1, "NEAR": 142.7}

c = Block("supervisor",
          ["REF", "TAPN", "TAPH", "EN", "VCTRL", "REFM", "RST", "VDD", "VSS"],
          HERE)

rc = c.child(LEAF["rail_cmp"], "rail_cmp", "XRAIL", 0.0, dy=RC_DY, risers=RC_RISERS)


def rail_drop(net, x, y_cell, y_rail, clear):
    """Extend rail_cmp's own `net` track at child (x, y_cell) to the block
    rail at y_rail: a Metal1 run in the column x with a via on each track.
    `clear` is the child-frame y range the column must be free of the
    cell's Metal1 over (between the two tracks, past the cell's own stub)."""
    xb = rc.block_x(x)
    yc = rc.dy * DBU + y_cell
    c.check_column(rc, x, *clear)
    c._m1(net, xb - W1 / 2, min(yc, y_rail) - 0.15, xb + W1 / 2, max(yc, y_rail) + 0.15)
    c.via(net, xb, yc)
    c.via(net, xb, y_rail)


# --- the row, left to right in signal order ---------------------------------------
x = rc.x1 + CHILD_GAP
win = c.child(LEAF["win_det"], "win_det", "XWIN", x)
x += width["win_det"]

# XMRST's slot: the gate riser in the gap, the block, its well extension
XMRST = Part("sup_xmrst", "mos_array",
             {"rows": 1, "cols": 1, "dummy": 0, "flavor": "pfet", "w_um": 20,
              "l_um": 0.13, "topology": "array", "gate_contact": True}, HERE)
G_RISER = x + CHILD_GAP + W1 / 2
X_XMRST = G_RISER + 0.75
xm = c.place(XMRST, X_XMRST, c.y_vdd - 0.60 - XMRST.w, flip=True)
s0, s1 = xm.pad(0, "s")
d0, d1 = xm.pad(0, "d")
g0, g1 = xm.pad(0, "g")
sc, dc, gc = (s0 + s1) / 2, (d0 + d1) / 2, (g0 + g1) / 2
x = xm.bbox()[2] + 1.75 + CHILD_GAP   # past the well tie's extension

cn = c.child(LEAF["nand2_lv"], "nand2_lv", "XCN", x)
x += width["nand2_lv"] + CHILD_GAP
ci = c.child(LEAF["inv_lv"], "inv_lv", "XCI", x)
x += width["inv_lv"] + CHILD_GAP
cnt = c.child(LEAF["timeout_cnt"], "timeout_cnt", "XCNT", x)
x += width["timeout_cnt"] + CHILD_GAP
et = c.child(LEAF["edgedet"], "edgedet", "XET", x)
x += width["edgedet"] + CHILD_GAP
ipo = c.child(LEAF["inv_lv"], "inv_lv", "XIPO", x)
x += width["inv_lv"] + CHILD_GAP
ipt = c.child(LEAF["inv_lv"], "inv_lv", "XIPT", x)
x += width["inv_lv"] + CHILD_GAP
set3 = c.child(LEAF["nand3_lv"], "nand3_lv", "XSET", x)
x += width["nand3_lv"] + CHILD_GAP
isb = c.child(LEAF["inv_lv"], "inv_lv", "XISB", x)
x += width["inv_lv"] + CHILD_GAP
rn = c.child(LEAF["nand2_lv"], "nand2_lv", "XRN", x)
x += width["nand2_lv"] + CHILD_GAP
ri = c.child(LEAF["inv_lv"], "inv_lv", "XRI", x)
x += width["inv_lv"] + CHILD_GAP
lat = c.child(LEAF["srlatch"], "srlatch", "XLAT", x)
x += width["srlatch"] + CHILD_GAP
msk = c.child(LEAF["refmask"], "refmask", "XMSK", x)

c.connect("REF", (win, "REF"), (cnt, "REF"), (msk, "REF"))
c.connect("TAPN", (win, "TAPN"))
c.connect("TAPH", (win, "TAPH"))
c.connect("over", (win, "OVER"), (ipo, "A"))
c.connect("nhi", (rc, "NHI"), (rn, "A1"))
c.connect("near", (rc, "NEAR"), (cn, "A1"))
c.connect("RSTB", (cn, "A2"), (lat, "QB"), (msk, "RSTB"))
c.connect("cnt_clr_n", (cn, "Y"), (ci, "A"))
c.connect("cnt_en", (ci, "Y"), (cnt, "NEAR"))
c.connect("to", (cnt, "TO"), (et, "X"))
c.connect("pt", (et, "OUT"), (ipt, "A"))
c.connect("over_n", (ipo, "Y"), (set3, "A1"))
c.connect("pt_n", (ipt, "Y"), (set3, "A2"))
c.connect("set", (set3, "Y"), (isb, "A"), (lat, "S"))
c.connect("set_n", (isb, "Y"), (rn, "A2"))
c.connect("clr_n", (rn, "Y"), (ri, "A"))
c.connect("clr", (ri, "Y"), (lat, "R"))
c.connect("VCTRL", (rc, "VCTRL"))
c.connect("EN", (set3, "A3"))
c.connect("REFM", (msk, "REFM"))
c.connect("RST", (lat, "Q"))

# XMRST's two signal stubs rise to the block's VCTRL and RSTB tracks: those
# tracks must reach its columns.
c.track_reach("VCTRL", dc)
c.track_reach("RSTB", G_RISER)

c.build()   # the leaves' stubs, the rails and every net track

# rail_cmp's rails: the left VDD spine and the bottom VSS track, extended to
# the block's rails (both columns are free of the cell's Metal1 above the
# spine and below the track).
rail_drop("VDD", -3.5, 20.4, c.y_vdd, (20.4 + 0.20, rc.info.y1 + 0.2))
rail_drop("VSS", 3.1, -1.0, c.y_vss, (rc.info.y0 - 0.2, -1.0 - 0.15))

# XMRST, mirrored like a Leaf's pfet row (gate tab down): source and drain
# leave upward, the gate downward to a jog track, then up the riser column.
top = xm.activ_top()
c._m1("VDD", sc - W1 / 2, top - 0.20, sc + W1 / 2, c.y_vdd + 0.15)
c.via("VDD", sc, c.y_vdd)
c._m1("VCTRL", dc - STUB_W / 2, top - 0.20, dc + STUB_W / 2, c.track_y["VCTRL"] + 0.15)
c.via("VCTRL", dc, c.track_y["VCTRL"])
y_jog = xm.gpad_bottom() - 0.70
c._m1("RSTB", gc - STUB_W / 2, y_jog - 0.15, gc + STUB_W / 2, xm.gpad_bottom() + 0.10)
c.via("RSTB", gc, y_jog)
c.m2("RSTB", y_jog, G_RISER, gc)
c._m1("RSTB", G_RISER - W1 / 2, y_jog - 0.15, G_RISER + W1 / 2, c.track_y["RSTB"] + 0.15)
c.via("RSTB", G_RISER, y_jog)
c.via("RSTB", G_RISER, c.track_y["RSTB"])
c.well_tie(xm, "VDD", c.y_vdd, side="right")

Cell.write(c, OUT)
print("wrote", OUT, "bounds", tuple(round(v, 3) for v in c.bounds))
