#!/usr/bin/env python3
"""Generate nand3_lv.gds -- layout of design/nand3_lv.sch (issue #366).

3-input NAND, the supervisor / lock-detector logic leaf (design/tools/cells.py):

    XMP1  Y   A1 VDD VDD sg13_lv_pmos w=1u
    XMP2  Y   A2 VDD VDD sg13_lv_pmos w=1u
    XMP3  Y   A3 VDD VDD sg13_lv_pmos w=1u
    XMN1  Y   A1 m1 VSS sg13_lv_nmos w=1.5u
    XMN2  m1  A2 m2 VSS sg13_lv_nmos w=1.5u
    XMN3  m2  A3 VSS VSS sg13_lv_nmos w=1.5u

Unit maps (mos_array unit index -> netlist device), both rows ordered so the
same input shares a column:

    nfet unit 0 = XMN3   unit 1 = XMN2   unit 2 = XMN1
    pfet unit 0 = XMP3   unit 1 = XMP2   unit 2 = XMP1

The stack nodes join below the nfet row: `m2` = XMN3.D + XMN2.S, `m1` =
XMN2.D + XMN1.S. Floorplan and routing model: layout/common.py `Leaf`.

Run from the repo root:

    uv run --with klayout==0.30.13 python3 layout/nand3_lv/generate.py
"""

from __future__ import annotations

import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))

from common import Leaf, nand3  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "nand3_lv.gds")

c = Leaf("nand3_lv", ["A1", "A2", "A3", "Y", "VDD", "VSS"], HERE)
nand3(c, 0.0, "A1", "A2", "A3", "Y", "m1", "m2", "X")
c.write(OUT)
print("wrote", OUT)
