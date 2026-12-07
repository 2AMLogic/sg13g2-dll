#!/usr/bin/env python3
"""Generate nand2x_lv.gds -- layout of design/nand2x_lv.sch (issue #366).

2x 2-input NAND, the PFD reset-path cell (design/tools/cells.py), 2 um devices:

    XMP1  Y    A1 VDD VDD sg13_lv_pmos
    XMP2  Y    A2 VDD VDD sg13_lv_pmos
    XMN1  Y    A1 mid VSS sg13_lv_nmos
    XMN2  mid  A2 VSS VSS sg13_lv_nmos

Unit maps (mos_array unit index -> netlist device), both rows ordered so the
same input shares a column:

    nfet unit 0 = XMN2   nfet unit 1 = XMN1
    pfet unit 0 = XMP2   pfet unit 1 = XMP1

The stack node `mid` joins XMN2.D and XMN1.S on a track below the nfet row.
Floorplan and routing model: layout/common.py `Leaf`.

Run from the repo root:

    uv run --with klayout==0.30.13 python3 layout/nand2x_lv/generate.py
"""

from __future__ import annotations

import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))

from common import Leaf, nand2  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "nand2x_lv.gds")

c = Leaf("nand2x_lv", ["A1", "A2", "Y", "VDD", "VSS"], HERE)
nand2(c, 0.0, "A1", "A2", "Y", "mid", "X", wp=2.0, wn=2.0)
c.write(OUT)
print("wrote", OUT)
