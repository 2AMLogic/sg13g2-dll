#!/usr/bin/env python3
"""Generate lock_detector.gds -- layout of design/lock_detector.sch (issue #378,
T1 item 2, follow-up of #366).

The lock detector (design/netlist/lock_detector.spice): a reference/tap
delay pair, two sampling flops whose agreement (with the VCTRL-ripple sensor
`vmov_cmp`) makes `bad`, an seven-stage ripple counter that runs while the
loop looks good, an edge detector and SR latch on the counter's carry, and
the output buffer:

    XD1 XD2 (REF -> refd)   XT1..XT4 (TAPN -> tapd)      inv_lv
    XS1 XS2   sampling dffr_lv (CLRB tied to VDD)
    XMOV      vmov_cmp, STILL from VCTRL ripple
    XGN XGI   nand3_lv + inv_lv: bad -> good
    XC1..XC7  ripple counter, dffr_lv (QB feeds D and the next CK)
    XET       edgedet on the carry `to`
    XLAT      srlatch; XO1 inv_lv; XO2 inv2x_lv -> LOCK

Every logic cell is the leaf's own committed stream, placed by common.Block
in one VDD-aligned row exactly as the PFD and supervisor are. Notes:

- vmov_cmp (issue #377) is a flat cell placed as a riser cell at the right
  end of the row (`risers`): its VDD track coincides with the block's VDD
  rail, VCTRL / STILL rise from their own tracks through Metal1-free columns
  of its left margin, and its VSS track is dropped to the block's VSS rail
  by a Metal1 run in its VSS riser column.
- XS1/XS2 `CLRB` are supply ties (Block.connect to "VDD"): one stub to the
  block's VDD rail.
- XC7 has five connected terminals (D and QB share qb7, Q drives XET): its
  fifth stub takes the leaf's spare access column (common.SPARE_X).
- q1..q6, s1_n and s2 are single-pin nets in the schematic and are left
  unconnected (as the PFD's up_qb / dn_qb are). klt lvs extracts flat, so
  the request flattens the reference.

Run from the repo root (build.sh builds the leaves first):

    layout/build.sh            # or, after the leaves exist:
    uv run --with klayout==0.30.13 python3 layout/lock_detector/generate.py
"""

from __future__ import annotations

import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))

from common import CHILD_GAP, CLEAR_M2, DBU, W1, W2, Block, Cell, leaf_info  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "lock_detector.gds")
LEAVES = ("inv_lv", "dffr_lv", "nand3_lv", "edgedet", "srlatch", "inv2x_lv", "vmov_cmp")
LEAF = {c: os.path.join(HERE, "..", c, c + ".gds") for c in LEAVES}
width = {c: leaf_info(g).x1 - leaf_info(g).x0 for c, g in LEAF.items()}

c = Block("lock_detector", ["REF", "TAPN", "VCTRL", "LOCK", "VDD", "VSS"], HERE)

x = 0.0
inst = {}


def place(cell, name):
    global x
    inst[name] = c.child(LEAF[cell], cell, name, x)
    x += width[cell] + CHILD_GAP


for n in ("XD1", "XD2", "XT1", "XT2", "XT3", "XT4"):
    place("inv_lv", n)
place("dffr_lv", "XS1")
place("dffr_lv", "XS2")
place("nand3_lv", "XGN")
place("inv_lv", "XGI")
COUNTER_STAGES = range(1, 8)
for k in COUNTER_STAGES:
    place("dffr_lv", f"XC{k}")
place("edgedet", "XET")
place("srlatch", "XLAT")
place("inv_lv", "XO1")
place("inv2x_lv", "XO2")

# vmov_cmp: pins are Metal2 on full-width tracks, reached through the
# Metal1-free riser columns of its left margin.
mv = leaf_info(LEAF["vmov_cmp"])
RISERS = {"VCTRL": mv.x0 + 0.35, "STILL": mv.x0 + 0.95}
xmov = c.child(LEAF["vmov_cmp"], "vmov_cmp", "XMOV", x, risers=RISERS)
I = inst

c.connect("REF", (I["XD1"], "A"), (I["XC1"], "CK"))
c.connect("rd1", (I["XD1"], "Y"), (I["XD2"], "A"))
c.connect("refd", (I["XD2"], "Y"), (I["XS1"], "CK"), (I["XS2"], "CK"))
c.connect("TAPN", (I["XT1"], "A"), (I["XS1"], "D"))
c.connect("td1", (I["XT1"], "Y"), (I["XT2"], "A"))
c.connect("td2", (I["XT2"], "Y"), (I["XT3"], "A"))
c.connect("td3", (I["XT3"], "Y"), (I["XT4"], "A"))
c.connect("tapd", (I["XT4"], "Y"), (I["XS2"], "D"))
c.connect("VDD", (I["XS1"], "CLRB"), (I["XS2"], "CLRB"))
c.connect("s1", (I["XS1"], "Q"), (I["XGN"], "A1"))
c.connect("s2_n", (I["XS2"], "QB"), (I["XGN"], "A2"))
c.connect("bad", (I["XGN"], "Y"), (I["XGI"], "A"), (I["XLAT"], "R"))
c.connect("good", (I["XGI"], "Y"), *[(I[f"XC{k}"], "CLRB") for k in COUNTER_STAGES])
for k in COUNTER_STAGES:
    c.connect(f"qb{k}", (I[f"XC{k}"], "D"), (I[f"XC{k}"], "QB"),
              *([(I[f"XC{k + 1}"], "CK")] if k < COUNTER_STAGES[-1] else []))
c.connect("to", (I[f"XC{COUNTER_STAGES[-1]}"], "Q"), (I["XET"], "X"))
c.connect("pt", (I["XET"], "OUT"), (I["XLAT"], "S"))
c.connect("lockq", (I["XLAT"], "Q"), (I["XO1"], "A"))
c.connect("lockn", (I["XO1"], "Y"), (I["XO2"], "A"))
c.connect("LOCK", (I["XO2"], "Y"))
c.connect("still", (xmov, "STILL"), (I["XGN"], "A3"))
c.connect("VCTRL", (xmov, "VCTRL"))

c.build()
assert c.y_vss + W2 / 2 + CLEAR_M2 <= xmov.dy * DBU + mv.y0, "block VSS overlaps vmov_cmp"

# vmov_cmp's VSS track (above its VDD track) down to the
# block's VSS rail through its Metal1-free VSS riser column.
xr = xmov.block_x(mv.x0 + 2.15)
y_top = xmov.pin_y("VSS")
c.check_column(xmov, mv.x0 + 2.15, (c.y_vss - xmov.dy * DBU) - 0.2, mv.pins["VSS"] + 0.2)
c._m1("VSS", xr - W1 / 2, c.y_vss - 0.15, xr + W1 / 2, y_top + 0.15)
c.via("VSS", xr, y_top)
c.via("VSS", xr, c.y_vss)

Cell.write(c, OUT)
print("wrote", OUT, "bounds", tuple(round(v, 3) for v in c.bounds))
