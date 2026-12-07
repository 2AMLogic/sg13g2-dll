#!/usr/bin/env python3
"""Generate dffr_lv.gds -- layout of design/dffr_lv.sch (issue #366).

Rising-edge D flip-flop, NAND master-slave with active-low asynchronous clear
(design/tools/cells.py). Drawn flat as its ten gates, left to right
(`common.dffr`):

    XIC  inv_lv    CK -> ckb          XID  inv_lv    D -> dn
    XSM  nand3_lv  D ckb CLRB -> sm  XRM  nand2_lv  dn ckb -> rm
    XQM  nand2_lv  sm qmb -> qm      XQMB nand3_lv  rm qm CLRB -> qmb
    XSS  nand3_lv  qm CK CLRB -> ss  XRS  nand2_lv  qmb CK -> rs
    XQ   nand2_lv  ss QB -> Q        XQB  nand3_lv  rs Q CLRB -> QB

Unit maps: within every gate, unit k of the nfet block and unit k of the pfet
block are the same input (unit 0 = A3 or A2, the last input), see
`common.nand2` / `common.nand3`. Stack nodes `msm`/`mst` (XSM), `mqb`/`mq2`
(XQMB), `mss`/`ms2` (XSS) and `mqb2`/`mq3` (XQB), `mrm`, `mqm`, `mrs`, `mq`
join below the nfet row.

The supervisor and lock detector build their ripple counters from this cell
(design/tools/cells.py); layout/timeout_cnt, refmask and win_det draw those
gate lists flat. Floorplan and routing model: layout/common.py `Leaf`.

LVS reference: this subckt is not a root of design/netlist/supervisor.spice, so the generator
also writes `lvs_reference.spice` (the same subckt with its cells inlined,
layout/flatref.py).

Run from the repo root:

    uv run --with klayout==0.30.13 python3 layout/dffr_lv/generate.py
"""

from __future__ import annotations

import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))

from common import Leaf, dffr, write_flat_reference  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "dffr_lv.gds")

c = Leaf("dffr_lv", ["D", "CK", "CLRB", "Q", "QB", "VDD", "VSS"], HERE)
dffr(c, 0.0, "D", "CK", "CLRB", "Q", "QB", "")
c.write(OUT)
write_flat_reference(HERE, "dffr_lv", "design/netlist/supervisor.spice")
print("wrote", OUT)
