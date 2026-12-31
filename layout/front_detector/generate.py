#!/usr/bin/env python3
"""Draw the two-sample front detector and flatten its exported LVS reference."""

import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
from common import Leaf, dffr, inv, nand2, nand3, write_flat_reference

HERE = os.path.dirname(os.path.abspath(__file__))
c = Leaf("front_detector", ["T2", "T5", "T7", "RST", "FAULT_N", "VDD", "VSS"], HERE)
x = inv(c, 0.0, "RST", "clrb", "CLR")
x = dffr(c, x, "T5", "T2", "clrb", "q5", "q5b", "S5_")
x = dffr(c, x, "T7", "T2", "clrb", "q7", "q7b", "S7_")
x = nand2(c, x, "q5", "q7b", "pattern_n", "pat_mid", "PAT")
x = inv(c, x, "pattern_n", "pattern", "INV")
x = dffr(c, x, "pattern", "T2", "clrb", "prev", "prev_n", "PREV_")
x = nand3(c, x, "prev", "q5", "q7b", "FAULT_N", "fault_m1", "fault_m2", "FAULT")
c.write(os.path.join(HERE, "front_detector.gds"))
write_flat_reference(HERE, "front_detector", "design/netlist/dll_top.spice")
