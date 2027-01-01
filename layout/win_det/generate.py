#!/usr/bin/env python3
"""Generate win_det.gds -- layout of design/win_det.sch (issue #366).

Half-period window detector (design/tools/cells.py, spec/decisions/0005 part
3): OVER = b_up & a_up & ~a_dn, where the three flip-flops sample the two
taps on both REF edges. Drawn flat, gate by gate:

    XIREF  inv_lv    REF -> refb
    XAUP   dffr_lv   D=TAPN CK=REF  CLRB=VDD  Q=a_up  QB=a_up_n   (`common.dffr`)
    XADN   dffr_lv   D=TAPN CK=refb CLRB=VDD  Q=a_dn  QB=a_dn_n
    XCK1   inv_lv    REF -> refd_n
    XCK2   inv_lv    refd_n -> refd
    XBUP   dffr_fast D=TAPH CK=refd CLRB=VDD  Q=b_up  QB=b_up_n
    XNO    nand3_lv  b_up a_up a_dn_n -> over_n
    XIO    inv_lv    over_n -> OVER

Each flip-flop's internal nets are prefixed AUP_, ADN_ and BUP_. Every CLRB
sits at VDD, so VDD also runs as a channel track (linked to the rail on the
left) to reach those gates. Floorplan and routing model: layout/common.py
`Leaf`.

LVS reference: this subckt is not a root of design/netlist/supervisor.spice,
so the generator also writes `lvs_reference.spice` (the same subckt with
both flip-flop variants and their gates inlined, layout/flatref.py).

Run from the repo root:

    uv run --with klayout==0.30.13 python3 layout/win_det/generate.py
"""

from __future__ import annotations

import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))

from common import Leaf, dffr, inv, nand3, write_flat_reference  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "win_det.gds")

c = Leaf("win_det", ["REF", "TAPN", "TAPH", "OVER", "VDD", "VSS"], HERE)
x = inv(c, 0.0, "REF", "refb", "IREF")
x = dffr(c, x, "TAPN", "REF", "VDD", "a_up", "a_up_n", "AUP_")
x = dffr(c, x, "TAPN", "refb", "VDD", "a_dn", "a_dn_n", "ADN_")
x = inv(c, x, "REF", "refd_n", "CK1")
x = inv(c, x, "refd_n", "refd", "CK2")
x = dffr(c, x, "TAPH", "refd", "VDD", "b_up", "b_up_n", "BUP_", fast=True)
x = nand3(c, x, "b_up", "a_up", "a_dn_n", "over_n", "no_m1", "no_m2", "NO")
x = inv(c, x, "over_n", "OVER", "IO")
c.write(OUT)
write_flat_reference(HERE, "win_det", "design/netlist/supervisor.spice")
print("wrote", OUT)
