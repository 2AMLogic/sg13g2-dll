#!/usr/bin/env python3
"""Generate inv4x_lv.gds -- layout of design/inv4x_lv.sch (issue #366).

4x inverter, the PFD reset-path driver (design/tools/cells.py):

    XMP  Y A VDD VDD sg13_lv_pmos  w=4u l=0.13u
    XMN  Y A VSS VSS sg13_lv_nmos  w=2u l=0.13u

One nfet and one pfet in the same column, so the input track collects both
gates and the output track both drains. Floorplan and routing model:
layout/common.py `Leaf`.

Run from the repo root:

    uv run --with klayout==0.30.13 python3 layout/inv4x_lv/generate.py
"""

from __future__ import annotations

import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))

from common import Leaf, inv  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "inv4x_lv.gds")

c = Leaf("inv4x_lv", ["A", "Y", "VDD", "VSS"], HERE)
inv(c, 0.0, "A", "Y", "X", wp=4.0, wn=2.0)
c.write(OUT)
print("wrote", OUT)
