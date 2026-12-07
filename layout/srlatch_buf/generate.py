#!/usr/bin/env python3
"""Generate srlatch_buf.gds -- layout of design/srlatch_buf.sch (issue #366).

The PFD's set/reset latch (design/tools/cells.py, spec/decisions/0015): a
device-level 4 um NAND2 latch core with inverted inputs, the S-inverter 2x and
the R-inverter 4x, and the lane output Q behind a 4x driver. QB is the
lightly loaded internal complement, QN the storage node the reset NAND taps.
Drawn flat, gate by gate, left to right:

    XIS   inv2x_lv  S  -> SB                 P 2u / N 1u
    XIR   inv4x_lv  R  -> RB                 P 4u / N 2u
    Q lane           SB QB -> QN             4 um devices
        XMPQ1 QN SB VDD   XMPQ2 QN QB VDD
        XMNQ1 QN SB midq  XMNQ2 midq QB VSS
    B lane           RB QN -> QB             4 um devices
        XMPB1 QB RB VDD   XMPB2 QB QN VDD
        XMNB1 QB RB midb  XMNB2 midb QN VSS
    XOQ   inv4x_lv  QB -> Q                  P 4u / N 2u

Unit maps (mos_array unit index -> netlist device):

    XIS / XIR / XOQ   unit 0 = XMP, XMN of that inverter
    Q lane            nfet unit 0 = XMNQ2 (gate QB), unit 1 = XMNQ1 (gate SB)
                      pfet unit 0 = XMPQ2, unit 1 = XMPQ1
    B lane            nfet unit 0 = XMNB2 (gate QN), unit 1 = XMNB1 (gate RB)
                      pfet unit 0 = XMPB2, unit 1 = XMPB1

Stack nodes `midq` and `midb` join below the nfet row. The pfd places two of
this cell (XLU, XLD) as the same child geometry, one mirrored
(layout/pfd/generate.py). Floorplan and routing model: layout/common.py `Leaf`.

LVS reference: this subckt is not a root of design/netlist/pfd.spice, so the generator
also writes `lvs_reference.spice` (the same subckt with its cells inlined,
layout/flatref.py).

Run from the repo root:

    uv run --with klayout==0.30.13 python3 layout/srlatch_buf/generate.py
"""

from __future__ import annotations

import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))

from common import Leaf, inv, nand2, write_flat_reference  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "srlatch_buf.gds")

c = Leaf("srlatch_buf", ["S", "R", "Q", "QB", "QN", "VDD", "VSS"], HERE)
x = inv(c, 0.0, "S", "SB", "IS", wp=2.0, wn=1.0)
x = inv(c, x, "R", "RB", "IR", wp=4.0, wn=2.0)
x = nand2(c, x, "SB", "QB", "QN", "midq", "Q", wp=4.0, wn=4.0)
x = nand2(c, x, "RB", "QN", "QB", "midb", "B", wp=4.0, wn=4.0)
x = inv(c, x, "QB", "Q", "OQ", wp=4.0, wn=2.0)
c.write(OUT)
write_flat_reference(HERE, "srlatch_buf", "design/netlist/pfd.spice")
print("wrote", OUT)
