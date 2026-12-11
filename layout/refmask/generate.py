#!/usr/bin/env python3
"""Generate refmask.gds -- layout of design/refmask.sch (issue #366).

Masks REF until the first falling REF edge after RSTB goes high
(design/tools/cells.py, spec/decisions/0008). Drawn flat, gate by gate:

    XIR  inv_lv    REF -> refb
    XEN  dffr_lv   D=VDD CK=refb CLRB=RSTB  Q=en  QB=en_n   (`common.dffr`,
          internal nets prefixed EN_; its input inverter EN_ID sits at VDD,
          so VDD also runs as a channel track, linked to the rail on the left)
    XAN  nand2_lv  REF en -> refm_n          stack node `an_mid`
    XAI  inv_lv    refm_n -> REFM

en_n is a single-pin net in the schematic and is left unconnected here too.
Floorplan and routing model: layout/common.py `Leaf`.

LVS reference: this subckt is not a root of design/netlist/supervisor.spice,
so the generator also writes `lvs_reference.spice` (the same subckt with
dffr_lv and its cells inlined, layout/flatref.py).

Run from the repo root:

    uv run --with klayout==0.30.13 python3 layout/refmask/generate.py
"""

from __future__ import annotations

import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))

from common import Leaf, dffr, inv, nand2, write_flat_reference  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "refmask.gds")

c = Leaf("refmask", ["REF", "RSTB", "REFM", "VDD", "VSS"], HERE)
x = inv(c, 0.0, "REF", "refb", "IR")
x = dffr(c, x, "VDD", "refb", "RSTB", "en", "en_n", "EN_")
x = nand2(c, x, "REF", "en", "refm_n", "an_mid", "AN")
x = inv(c, x, "refm_n", "REFM", "AI")
c.write(OUT)
write_flat_reference(HERE, "refmask", "design/netlist/supervisor.spice")
print("wrote", OUT)
