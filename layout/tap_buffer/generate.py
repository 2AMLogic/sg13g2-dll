#!/usr/bin/env python3
"""Generate tap_buffer.gds -- layout of design/tap_buffer.sch (issue #365,
T1 item 2, slice 1 of #25).

The tap buffer: a minimum-geometry inverter driving an output inverter, so
every tap (T0..T8) sees the outside world through the same two stages
(decision 0020 keeps `tap_buffer` unchanged):

    XMP1  b   IN  VDD VDD sg13_lv_pmos  w=0.5u  l=0.13u
    XMN1  b   IN  VSS VSS sg13_lv_nmos  w=0.25u l=0.13u
    XMP2  OUT b   VDD VDD sg13_lv_pmos  w=3u    l=0.13u
    XMN2  OUT b   VSS VSS sg13_lv_nmos  w=1.5u  l=0.13u

Unit maps (mos_array unit index -> netlist device), one column per stage:

    unit "B1" = XMP1 / XMN1      unit "B2" = XMP2 / XMN2

Drawn as a standard-cell logic leaf (`common.Leaf`): nfet row at y = 0 with
the gate tabs up, the pfet row mirrored above a channel that holds the one
internal net `b`, the VSS rail under the row and the VDD rail over the well
ties. Every leaf track and rail spans the full cell width, and the MARGIN
bands hold no Metal1, so the delay line (layout/delay_line) reaches IN, OUT,
VDD and VSS through the access columns like any leaf.

LVS reference: the subckt is a non-root subcircuit of
design/netlist/delay_line.spice and instantiates no other subckt, so the
committed netlist is read directly with `reference.top` selecting it
(`lvs_request.json`, as `nand3_lv` reads `supervisor.spice`).

Run from the repo root:

    uv run --with klayout==0.30.13 python3 layout/tap_buffer/generate.py
"""

from __future__ import annotations

import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))

from common import Leaf, inv  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "tap_buffer.gds")

c = Leaf("tap_buffer", ["IN", "OUT", "VDD", "VSS"], HERE)
x = inv(c, 0.0, "IN", "b", "B1", wp=0.5, wn=0.25)
x = inv(c, x, "b", "OUT", "B2", wp=3.0, wn=1.5)
c.write(OUT)
print("wrote", OUT, "bounds", tuple(round(v, 3) for v in c.bounds))
