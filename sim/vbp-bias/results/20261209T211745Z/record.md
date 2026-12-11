# vbp-bias record

`vbp_gen` (`design/vbp_gen.sch`) with an ideal VCTRL swept 0.50 .. 0.98 V in 10 mV steps, mos_tt/1.2 V/27 C, mos_ss/1.08 V/125 C, mos_ff/1.32 V/-40 C, one `klt sim` request (DC sweep, ngspice). Simulated, never measured.
Criteria B1-B3 are in `sim/vbp-bias/summarize.py` and `spec/decisions/0021-delay-line-pmos-head-bias.md`.

| corner | VDD | max e mV | min e mV | worst |e| mV | limit mV | i(VCTRL) max nA | I(VDD) at 0.70 V uA |
|---|---|---|---|---|---|---|---|
| mos_tt/1.2V/27C | 1.2 | 2.71 | -1.42 | 2.71 | 12.7 | 0.002 | 146.8 |
| mos_ss/1.08V/125C | 1.08 | 29.35 | -1.30 | 29.35 | 39.8 | 0.002 | 122.0 |
| mos_ff/1.32V/-40C | 1.32 | 1.28 | -1.27 | 1.28 | 6.9 | 0.003 | 175.2 |

VBP and tracking error e = VBP - (VDD - VCTRL) at the sample points (e in mV; the max/min above are over the whole 10 mV grid, "worst" also takes these samples):

| corner | 0.50 | 0.54 | 0.58 | 0.62 | 0.66 | 0.70 | 0.74 | 0.78 | 0.82 | 0.86 | 0.90 | 0.94 (info) | 0.98 (info) |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| mos_tt/1.2V/27C | 0.699 (-1.4) | 0.659 (-1.1) | 0.619 (-0.7) | 0.580 (-0.4) | 0.540 (+0.0) | 0.500 (+0.4) | 0.461 (+0.8) | 0.421 (+1.2) | 0.382 (+1.7) | 0.342 (+2.1) | 0.303 (+2.7) | 0.264 (+3.8) | 0.228 (+7.5) |
| mos_ss/1.08V/125C | 0.579 (-1.3) | 0.539 (-0.7) | 0.500 (-0.2) | 0.460 (+0.4) | 0.421 (+1.1) | 0.382 (+1.8) | 0.343 (+2.6) | 0.304 (+4.0) | 0.267 (+7.1) | 0.234 (+14.5) | 0.209 (+29.4) | 0.193 (+53.0) | 0.183 (+83.3) |
| mos_ff/1.32V/-40C | 0.819 (-1.3) | 0.779 (-1.0) | 0.739 (-0.8) | 0.699 (-0.6) | 0.660 (-0.4) | 0.620 (-0.1) | 0.580 (+0.1) | 0.540 (+0.4) | 0.501 (+0.7) | 0.461 (+1.0) | 0.421 (+1.3) | 0.382 (+1.6) | 0.342 (+1.9) |

Cells are `VBP V (e mV)`. The two right-hand columns lie above the graded interval; the cell leaves the relation there (the buffer and the amplifier run out of headroom).

RESULT: PASS
