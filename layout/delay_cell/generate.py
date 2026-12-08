#!/usr/bin/env python3
"""Generate delay_cell.gds -- layout of design/delay_cell.sch (issue #365,
T1 item 2, slice 1 of #25).

One delay stage pair of the current-starved inverter chain (decision 0004
item 1, widths per decision 0020): two inverting stages, each a 1 um / 0.5 um
inverter whose pfet source hangs from a VBP-gated 6 um head and whose nfet
source sits on a VBN-gated 3 um tail:

    XMPH1  nh1  VBP VDD VDD sg13_lv_pmos  w=6u   l=0.13u
    XMP1   mid  IN  nh1 VDD sg13_lv_pmos  w=1u   l=0.13u
    XMN1   mid  IN  nt1 VSS sg13_lv_nmos  w=0.5u l=0.13u
    XMNT1  nt1  VBN VSS VSS sg13_lv_nmos  w=3u   l=0.13u
    XMPH2  nh2  VBP VDD VDD sg13_lv_pmos  w=6u   l=0.13u
    XMP2   OUT  mid nh2 VDD sg13_lv_pmos  w=1u   l=0.13u
    XMN2   OUT  mid nt2 VSS sg13_lv_nmos  w=0.5u l=0.13u
    XMNT2  nt2  VBN VSS VSS sg13_lv_nmos  w=3u   l=0.13u

Unit maps (mos_array unit index -> netlist device) and the floorplan, a
standard-cell leaf (common.Leaf) with the nfet row at y = 0, the pfet row
mirrored above the channel:

    nfet row   [XMN1 XMN2]  [XMNT1 XMNT2]           2-unit blocks
    pfet row   [XMP1]       [XMPH1 XMPH2]   [XMP2]   XMP1/XMP2: one unit each

The two starved inverters' pfets leave both S/D toward the channel (nh1 /
nh2 are no rail): a source on the gate-tab side runs beside the tab on the
left, as a drain does on the right (common.Leaf._narrow_x). One 2-unit
block would put XMP1's drain run 0.10 um from XMP2's source run, so XMP1
and XMP2 are two instances of one 1-unit block, a BLOCK_GAP apart. The
tails' nodes nt1 / nt2 join below the nfet row; the heads' nodes nh1 / nh2
cross the channel to the starved pfets' sources; VBP and VBN are gate
tracks through the channel, VDD rises from the heads' sources and VSS from
the tails'.

The delay line places this cell nine times unchanged (layout/delay_line:
XC1..XC8 and the dummy XDUM), so the cell is the array's one unit.

LVS reference: the subckt is a non-root subcircuit of
design/netlist/delay_line.spice and instantiates no other subckt, so the
committed netlist is read directly with `reference.top` selecting it.

Run from the repo root:

    uv run --with klayout==0.30.13 python3 layout/delay_cell/generate.py
"""

from __future__ import annotations

import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))

from common import BLOCK_GAP, Leaf  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "delay_cell.gds")

c = Leaf("delay_cell", ["IN", "VBP", "VBN", "OUT", "VDD", "VSS"], HERE)

n_inv = c.mos("nfet", 0.5, 0.13, 2)
n_tail = c.mos("nfet", 3.0, 0.13, 2)
p_inv = c.mos("pfet", 1.0, 0.13)
p_head = c.mos("pfet", 6.0, 0.13, 2)

# nfet row, left to right: the two inverters, then the two tails
X_NINV = 0.0
X_NTAIL = Leaf.activ_x1(n_inv, X_NINV) + BLOCK_GAP
c.add(n_inv, X_NINV, [("XMN1", "nt1", "mid", "IN"), ("XMN2", "nt2", "OUT", "mid")])
c.add(n_tail, X_NTAIL, [("XMNT1", "VSS", "nt1", "VBN"), ("XMNT2", "VSS", "nt2", "VBN")])

# pfet row: stage 1's inverter over XMN1 (IN and mid in one column), the
# two heads between, stage 2's inverter at the right end
X_PHEAD = Leaf.activ_x1(p_inv, X_NINV) + BLOCK_GAP
X_PINV2 = Leaf.activ_x1(p_head, X_PHEAD) + BLOCK_GAP
c.add(p_inv, X_NINV, [("XMP1", "nh1", "mid", "IN")])
c.add(p_head, X_PHEAD, [("XMPH1", "VDD", "nh1", "VBP"), ("XMPH2", "VDD", "nh2", "VBP")])
c.add(p_inv, X_PINV2, [("XMP2", "nh2", "OUT", "mid")])

c.write(OUT)
print("wrote", OUT, "bounds", tuple(round(v, 3) for v in c.bounds))
