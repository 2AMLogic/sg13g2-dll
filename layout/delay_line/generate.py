#!/usr/bin/env python3
"""Generate delay_line.gds -- layout of design/delay_line.sch (issue #365,
T1 item 2, slice 1 of #25).

The matched delay array (decision 0004 item 1): eight delay cells in
series, a tap buffer on every node including the input (T0 is the
reference), and a ninth cell as the dummy load on the last tap, so every
node n1..n8 drives one delay cell and one buffer:

    XB0   IN   T0   VDD VSS  tap_buffer      XC1  IN  VBP VBN n1 VDD VSS  delay_cell
    XB1   n1   T1   ...                   XC2  n1  ...  n2
    ...                                        ... XC8  n7  ...  n8
    XB8   n8   T8                       XDUM  n8  ...  dumout

The line is one period repeated. Each period is [delay cell][gap][tap
buffer][gap], PITCH wide, and XC1..XC8 are the same child cell (the
committed delay_cell.gds) at the same orientation one period apart, with
XBk at the same place in every period and XDUM where XC9 would stand. XB0
sits one period left of XC1, so the array is periodic from the reference
buffer to the dummy and no delay cell is an edge cell:

    | XB0 | XC1 | XB1 | XC2 | XB2 | ... | XC8 | XB8 | XDUM |
    |<---------- period 0 -------->|<--- period 1 --->| ...

Routing (common.Block): the cells hang VDD-aligned from the block's VDD
rail, the VSS rail runs under the deepest cell with one drop per cell, and
the buses are Metal2 tracks above the row, reached from each cell's pin
track by one Metal1 stub in a leaf access column. Every class of per-tap
net shares one track, so a tap's wiring is the same shape as its
neighbour's: the stage-to-stage nets (IN, n1..n8) on one track, the tap
outputs (T0..T8) on one, VBP and VBN one each. A delay cell takes VBP in
its first access column, IN in its second, OUT in its third and VBN in its
last, so two stage-to-stage nets on the shared track end 11.3 um apart.

`c.check_regular_array` asserts the array rather than describing it: the
eight placements are one cell at one orientation one period apart, and
every layer's shapes in each period's window (the cell, its buffer and the
wiring between them, cut where only buses run on to the next period) equal
period 1's once carried back by the offset. layout/tests/test_delay_line.py
exercises both halves' failing cases.

klt lvs extracts flat, so the request flattens the reference.

Run from the repo root (build.sh builds the leaves first):

    layout/build.sh            # or, after the leaves exist:
    uv run --with klayout==0.30.13 python3 layout/delay_line/generate.py
"""

from __future__ import annotations

import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))

from common import CHILD_GAP, LABEL_MARGIN, Block, Cell, leaf_info  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "delay_line.gds")
LEAF = {c: os.path.join(HERE, "..", c, c + ".gds") for c in ("delay_cell", "tap_buffer")}
width = {c: leaf_info(g).x1 - leaf_info(g).x0 for c, g in LEAF.items()}

TAPS = 8                                   # delay cells XC1..XC8
PITCH = width["delay_cell"] + width["tap_buffer"] + 2 * CHILD_GAP
X1 = 0.0                                   # XC1's left bound
X_BUF = X1 + width["delay_cell"] + CHILD_GAP   # the period's buffer offset

pins = ["IN", "VBP", "VBN"] + [f"T{k}" for k in range(TAPS + 1)] + ["VDD", "VSS"]
c = Block("delay_line", pins, HERE)

# One child cell per stream, placed period after period in the same orientation.
cells = [c.child(LEAF["delay_cell"], "delay_cell", f"XC{k}", X1 + (k - 1) * PITCH)
         for k in range(1, TAPS + 1)]
bufs = [c.child(LEAF["tap_buffer"], "tap_buffer", f"XB{k}", X1 + (k - 1) * PITCH + X_BUF)
        for k in range(TAPS + 1)]
dum = c.child(LEAF["delay_cell"], "delay_cell", "XDUM", X1 + TAPS * PITCH)

# The net order fixes each cell's access columns (a stub takes the lowest
# free column of its leaf) and the track slots. VBP before every
# stage-to-stage net and VBN after them puts each delay cell's IN stub in
# its second column and its OUT stub in its third, VBP in the first and VBN
# in the last: IN and OUT are then 11.3 um apart, so the stage-to-stage
# nets IN, n1..n8 fit on one shared track with clear gaps between them.
c.connect("VBP", *[(i, "VBP") for i in cells + [dum]])
c.connect("IN", (bufs[0], "IN"), (cells[0], "IN"))
for k in range(1, TAPS + 1):
    load = cells[k] if k < TAPS else dum
    c.connect(f"n{k}", (cells[k - 1], "OUT"), (bufs[k], "IN"), (load, "IN"))
c.connect("VBN", *[(i, "VBN") for i in cells + [dum]])
for k in range(1, TAPS + 1):
    c.connect(f"T{k}", (bufs[k], "OUT"))
c.connect("T0", (bufs[0], "OUT"))

# The bias buses run the width of the block, rail to rail, so the first
# period's window cuts them where every later period's does.
X_LO = min(i.x0 for i in c.insts) - LABEL_MARGIN + 0.3
X_HI = max(i.x1 for i in c.insts) + LABEL_MARGIN - 0.3
c.track_reach("VBP", X_LO, X_HI)
c.track_reach("VBN", X_LO, X_HI)

# Every class of per-tap net on one track (disjoint x ranges): the wiring of
# one tap is the next tap's moved by one period.
c.share_track("IN", *[f"n{k}" for k in range(1, TAPS + 1)])
c.share_track(*[f"T{k}" for k in range(1, TAPS + 1)], "T0")

c.build()
# The window is one period starting in the gap before the cell, over the
# whole block height: it holds XCk, XBk and the wiring between them, and is
# cut where only the buses and the stage-to-stage track run on to XC(k+1).
c.check_regular_array(cells, PITCH, (-CHILD_GAP / 2, c.y_vss - 1.0, c.bounds[3] + 1.0))
Cell.write(c, OUT)
print("wrote", OUT, "bounds", tuple(round(v, 3) for v in c.bounds), "pitch", round(PITCH, 3))
