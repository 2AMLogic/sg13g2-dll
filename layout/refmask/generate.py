#!/usr/bin/env python3
"""Generate refmask.gds -- layout of design/refmask.sch (issue #366).

Three resettable latches arm on low REF, remember high REF, then open
the pass gate on low REF. The output clamp holds REFM low during reset.
The MOS sizes and connections follow design/tools/cells.py.
The generator also emits the flattened LVS reference from supervisor.spice.

Run from the repo root:

    uv run --with klayout==0.30.13 python3 layout/refmask/generate.py
"""

from __future__ import annotations

import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))

from common import BLOCK_GAP, Leaf, inv, nand2, nand3, write_flat_reference  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "refmask.gds")

c = Leaf("refmask", ["REF", "RSTB", "REFM", "VDD", "VSS"], HERE)
x = inv(c, 0.0, "REF", "refb", "IR")
x = nand2(c, x, "RSTB", "refb", "arm_set_n", "arm_set_mid", "ARMSET")
x = nand2(c, x, "arm_set_n", "arm_n", "arm", "arm_mid", "ARM")
x = nand2(c, x, "arm", "RSTB", "arm_n", "arm_b_mid", "ARMB")
for name, prior, phase in (("seen", "arm", "REF"), ("en", "seen", "refb")):
    x = nand3(c, x, prior, phase, "RSTB", name + "_set_n",
              name + "_m1", name + "_m2", name + "SET")
    x = nand2(c, x, name + "_set_n", name + "_n", name, name + "_mid", name)
    x = nand2(c, x, name, "RSTB", name + "_n", name + "_b_mid", name + "B")

nmos = c.mos("nfet", 1.0, 0.13)
pmos = c.mos("pfet", 2.0, 0.13)
c.add(nmos, x, [("MPASSN", "REF", "REFM", "en")])
c.add(pmos, x, [("MPASSP", "REF", "REFM", "en_n")])
x = max(c.activ_x1(nmos, x), c.activ_x1(pmos, x)) + BLOCK_GAP
c.add(nmos, x, [("MHOLD", "VSS", "REFM", "en_n")])
c.write(OUT)
write_flat_reference(HERE, "refmask", "design/netlist/supervisor.spice")
print("wrote", OUT)
