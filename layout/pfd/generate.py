#!/usr/bin/env python3
"""Generate pfd.gds -- layout of design/pfd.sch (issue #366, T1 item 2).

Tri-state PFD adopted from sg13g2-pll and redrawn (spec/decisions/0006,
reuse.lock.json): two edge detectors, two buffered SR latches, and the reset
NAND + inverter on the PFD-local 2x/4x cells (design/netlist/pfd.spice):

    XED_UP  REF    set_up  VDD VSS  edgedet
    XED_DN  FB     set_dn  VDD VSS  edgedet
    XLU     set_up reset   UP  up_qb up_qn  VDD VSS  srlatch_buf
    XLD     set_dn reset   DN  dn_qb dn_qn  VDD VSS  srlatch_buf
    XNR     up_qn  dn_qn   reset_n0     VDD VSS  nand2x_lv
    XR1     reset_n0 reset VDD VSS  inv4x_lv

Each instance is the leaf's own committed stream (layout/<leaf>/<leaf>.gds,
copied without its labels, see layout/common.py `Block`), so XED_UP/XED_DN
and XLU/XLD are literally the same cell geometry. The floorplan is mirror
symmetric about the reset logic, and the DN path is the UP path mirrored:

    | XED_UP | XLU |  (gap)  | XNR | XR1 | XLD | XED_DN |
                                 ^ axis (centre of XNR)

`check_mirror_pair` asserts both pairs: same child cell, transforms mirrored
about the axis, and every layer's shapes in the UP active area equal the DN
active area's after mirroring. up_qb and dn_qb are single-pin nets in the
schematic (the lightly loaded latch complements) and are left unconnected.

Routing (common.Block): leaves VDD-aligned in one row, signal nets on Metal2
tracks above them, each leaf pin one Metal1 stub in a leaf margin access
column (a mirrored leaf takes its columns from the right). The UP/DN pairs
share one track each, and the reset net is a trunk-and-branch tree about the
axis, so every pair of matched connections has equal wiring. klt lvs extracts flat, so the request flattens the reference.

Run from the repo root (build.sh builds the leaves first):

    layout/build.sh            # or, after the leaves exist:
    uv run --with klayout==0.30.13 python3 layout/pfd/generate.py
"""

from __future__ import annotations

import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))

from common import CHILD_GAP, Block, leaf_info  # noqa: E402
from matched import check_matched_routes, check_tree_paths  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "pfd.gds")
LEAF = {c: os.path.join(HERE, "..", c, c + ".gds")
        for c in ("edgedet", "srlatch_buf", "nand2x_lv", "inv4x_lv")}
width = {c: leaf_info(g).x1 - leaf_info(g).x0 for c, g in LEAF.items()}

# Mirror-symmetric floorplan: the NAND is centred on the axis, so its two
# inputs (and the latch QN paths into them) are mirror images; the reset
# inverter sits right of the NAND with an equal empty slot left of it, which
# keeps the latches and edge detectors mirror images about the axis.
X_ED_UP = 0.0
X_LU = X_ED_UP + width["edgedet"] + CHILD_GAP
X_NR = X_LU + width["srlatch_buf"] + 2 * CHILD_GAP + width["inv4x_lv"]
AXIS = X_NR + width["nand2x_lv"] / 2

c = Block("pfd", ["REF", "FB", "UP", "DN", "VDD", "VSS"], HERE)
ed_up = c.child(LEAF["edgedet"], "edgedet", "XED_UP", X_ED_UP)
lu = c.child(LEAF["srlatch_buf"], "srlatch_buf", "XLU", X_LU)
nr = c.child(LEAF["nand2x_lv"], "nand2x_lv", "XNR", X_NR)
r1 = c.child(LEAF["inv4x_lv"], "inv4x_lv", "XR1",
             X_NR + width["nand2x_lv"] + CHILD_GAP)
# The right group is the left group mirrored about AXIS (the same child
# cells under mirrored transforms), so the latch sits next to the centre
# group and the edge detector last.
ld = c.mirror_child(lu, AXIS, "XLD")
ed_dn = c.mirror_child(ed_up, AXIS, "XED_DN")

c.connect("REF", (ed_up, "X"))
c.connect("FB", (ed_dn, "X"))
c.connect("set_up", (ed_up, "OUT"), (lu, "S"))
c.connect("set_dn", (ed_dn, "OUT"), (ld, "S"))
c.connect("reset_n0", (nr, "Y"), (r1, "A"))
c.connect("reset", (r1, "Y"), (lu, "R"), (ld, "R"))
c.connect("UP", (lu, "Q"))
c.connect("DN", (ld, "Q"))
c.connect("up_qn", (lu, "QN"), (nr, "A1"))
c.connect("dn_qn", (ld, "QN"), (nr, "A2"))

# Matched wiring (#366): each UP/DN pair shares one track (equal stub height,
# mirrored stub columns, equal span); the reset net is a tree whose trunk
# runs from XR1.Y to the axis and whose two branches run to the latches.
for a, b in (("REF", "FB"), ("set_up", "set_dn"), ("UP", "DN"), ("up_qn", "dn_qn")):
    c.share_track(a, b)
c.tree("reset", AXIS, r1)

c.check_mirror_pair(ed_up, ed_dn, AXIS)
c.check_mirror_pair(lu, ld, AXIS)
c.write(OUT)
# The routed geometry, not just the placement: each pair's drawn Metal2 spans
# match, and the reset branches are equal path lengths from XR1.Y.
for a, b in (("REF", "FB"), ("set_up", "set_dn"), ("UP", "DN"), ("up_qn", "dn_qn")):
    check_matched_routes(c.routes[a], c.routes[b], a, b)
check_tree_paths(c.routes["reset"], AXIS, "XR1.Y")
print("wrote", OUT, "axis", round(AXIS, 3))
