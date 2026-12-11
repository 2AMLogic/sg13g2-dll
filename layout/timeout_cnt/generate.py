#!/usr/bin/env python3
"""Generate timeout_cnt.gds -- layout of design/timeout_cnt.sch (issue #366).

5-stage ripple counter of REF rising edges, cleared while NEAR is low
(design/tools/cells.py). TO rises at the 16th edge. Drawn flat as five
`common.dffr` gate lists left to right:

    XC1  dffr_lv  D=qb1 CK=REF  CLRB=NEAR  Q=q1  QB=qb1
    XC2  dffr_lv  D=qb2 CK=qb1  CLRB=NEAR  Q=q2  QB=qb2
    XC3  dffr_lv  D=qb3 CK=qb2  CLRB=NEAR  Q=q3  QB=qb3
    XC4  dffr_lv  D=qb4 CK=qb3  CLRB=NEAR  Q=q4  QB=qb4
    XC5  dffr_lv  D=qb5 CK=qb4  CLRB=NEAR  Q=TO QB=qb5

Each stage's internal nets are prefixed `C<k>_`; its gate and unit maps are
those of `common.dffr`. q1..q4 are single-pin nets in the schematic and are
left unconnected here too. Floorplan and routing model: layout/common.py
`Leaf`.

LVS reference: this subckt is not a root of design/netlist/supervisor.spice,
so the generator also writes `lvs_reference.spice` (the same subckt with
dffr_lv and its cells inlined, layout/flatref.py).

Run from the repo root:

    uv run --with klayout==0.30.13 python3 layout/timeout_cnt/generate.py
"""

from __future__ import annotations

import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))

from common import Leaf, dffr, write_flat_reference  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "timeout_cnt.gds")

c = Leaf("timeout_cnt", ["REF", "NEAR", "TO", "VDD", "VSS"], HERE)
x = 0.0
for k in range(1, 6):
    x = dffr(c, x, f"qb{k}", "REF" if k == 1 else f"qb{k - 1}", "NEAR",
             "TO" if k == 5 else f"q{k}", f"qb{k}", f"C{k}_")
c.write(OUT)
write_flat_reference(HERE, "timeout_cnt", "design/netlist/supervisor.spice")
print("wrote", OUT)
