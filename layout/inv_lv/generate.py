#!/usr/bin/env python3
"""Generate inv_lv.gds -- layout of design/inv_lv.sch (issue #366).

Unit static CMOS inverter, the shared logic leaf (design/tools/cells.py):

    XMP  Y A VDD VDD sg13_lv_pmos  w=1u   l=0.13u
    XMN  Y A VSS VSS sg13_lv_nmos  w=0.5u l=0.13u

One nfet and one pfet in the same column, so the input track collects both
gates and the output track both drains. Floorplan and routing model:
layout/common.py `Leaf`.

Run from the repo root:

    uv run --with klayout==0.30.13 python3 layout/inv_lv/generate.py
"""

from __future__ import annotations

import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))

from common import Leaf, inv  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "inv_lv.gds")

c = Leaf("inv_lv", ["A", "Y", "VDD", "VSS"], HERE, mos_endcaps=True)
inv(c, 0.0, "A", "Y", "X")
c.write(OUT)
print("wrote", OUT)
