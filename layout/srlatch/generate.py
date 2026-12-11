#!/usr/bin/env python3
"""Generate srlatch.gds -- layout of design/srlatch.sch (issue #366).

Set/reset latch from two NAND2 with inverted inputs, S and R active high
(design/tools/cells.py). Drawn flat, gate by gate, left to right:

    XIS   inv_lv    S  -> SB                 w 1u/0.5u
    XIR   inv_lv    R  -> RB                 w 1u/0.5u
    XNQ   nand2_lv  SB QB -> Q               w 1u
    XNQB  nand2_lv  RB Q  -> QB              w 1u

Unit maps (mos_array unit index -> netlist device):

    XIS / XIR      unit 0 = XMP, XMN of that inverter
    XNQ            nfet unit 0 = XNQ.XMN2 (gate QB), unit 1 = XNQ.XMN1 (gate SB)
                   pfet unit 0 = XNQ.XMP2, unit 1 = XNQ.XMP1
    XNQB           nfet unit 0 = XNQB.XMN2 (gate Q), unit 1 = XNQB.XMN1 (gate RB)
                   pfet unit 0 = XNQB.XMP2, unit 1 = XNQB.XMP1

Stack nodes `nq_mid` (XNQ) and `nqb_mid` (XNQB) join below the nfet row.
Floorplan and routing model: layout/common.py `Leaf`.

LVS reference: this subckt is not a root of design/netlist/supervisor.spice, so the generator
also writes `lvs_reference.spice` (the same subckt with its cells inlined,
layout/flatref.py).

Run from the repo root:

    uv run --with klayout==0.30.13 python3 layout/srlatch/generate.py
"""

from __future__ import annotations

import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))

from common import Leaf, inv, nand2, write_flat_reference  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "srlatch.gds")

c = Leaf("srlatch", ["S", "R", "Q", "QB", "VDD", "VSS"], HERE)
x = inv(c, 0.0, "S", "SB", "IS")
x = inv(c, x, "R", "RB", "IR")
x = nand2(c, x, "SB", "QB", "Q", "nq_mid", "NQ")
x = nand2(c, x, "RB", "Q", "QB", "nqb_mid", "NQB")
c.write(OUT)
write_flat_reference(HERE, "srlatch", "design/netlist/supervisor.spice")
print("wrote", OUT)
