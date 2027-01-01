#!/usr/bin/env python3
"""Generate edgedet.gds -- layout of design/edgedet.sch (issue #366).

Rising-edge pulse generator (design/tools/cells.py): three 0.16 um inverters
delay X, a NAND combines X with the delayed copy, an inverter restores the
pulse. Drawn flat, gate by gate, left to right:

    XMPD1/XMND1  d1  X   VDD/VSS   w 1u/0.5u  l 0.16u   (unit "D1")
    XMPD2/XMND2  d2  d1  VDD/VSS   w 1u/0.5u  l 0.16u   (unit "D2")
    XMPD3/XMND3  d3  d2  VDD/VSS   w 1u/0.5u  l 0.16u   (unit "D3")
    XN1  nand2_lv  X d3 -> ntmp                w 1u      l 0.13u
    XOUT inv_lv    ntmp  -> OUT                w 1u/0.5u l 0.13u

Unit maps of the two-row blocks (mos_array unit index -> netlist device):

    D1/D2/D3  unit 0 = XMPDn, XMNDn
    XN1       nfet unit 0 = XN1.XMN2, unit 1 = XN1.XMN1
              pfet unit 0 = XN1.XMP2, unit 1 = XN1.XMP1
    XOUT      unit 0 = XOUT.XMP, XOUT.XMN

The pfd places two of this cell (XED_UP, XED_DN) as the same child geometry,
one mirrored (layout/pfd/generate.py). Floorplan and routing model:
layout/common.py `Leaf`.

LVS reference: this subckt is not a root of design/netlist/pfd.spice, so the generator
also writes `lvs_reference.spice` (the same subckt with its cells inlined,
layout/flatref.py).

Run from the repo root:

    uv run --with klayout==0.30.13 python3 layout/edgedet/generate.py
"""

from __future__ import annotations

import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))

from common import Leaf, inv, nand2, write_flat_reference  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "edgedet.gds")

c = Leaf("edgedet", ["X", "OUT", "VDD", "VSS"], HERE, mos_endcaps=True)
x = inv(c, 0.0, "X", "d1", "D1", l=0.16)
x = inv(c, x, "d1", "d2", "D2", l=0.16)
x = inv(c, x, "d2", "d3", "D3", l=0.16)
x = nand2(c, x, "X", "d3", "ntmp", "nmid", "N1")
x = inv(c, x, "ntmp", "OUT", "OUT")
c.write(OUT)
write_flat_reference(HERE, "edgedet", "design/netlist/pfd.spice")
print("wrote", OUT)
