# 0020 — Delay tap: two stages per tap kept, starving devices widened 4x; 0010 rejected

- **Status**: proposed (ratified with 0001). The option was chosen by the operator; this record writes the ruling up and applies it.
- **Date**: 2026-12-06 (ruling and write-up)
- **Decided by**: operator (rjwalters), attended `/fleet:decide` round 20261206-r27, slate F, question on #58, option **b**: "Two stages per tap, starving devices widened (B); reject 0010 with a new record".
- **Rejects**: 0010 (one inverting stage per tap). 0010's finding stands; its proposal does not.
- **Amends**: 0004 item 3 (stages per tap, which 0004 left to sizing: now two) and the starving-device widths of `design/delay_cell.sch`.
- **Consumes**: the #67 comparison (`sim/delay-sizing/results/20261107T231500Z-comparison/comparison.md`, PR #68) and the #114 comparison at 3x (`sim/delay-sizing/results/20261114T074618Z-comparison-3x/comparison.md`, PR #124).
- **Related**: 0005 and 0008 (control polarity: unchanged), 0007 (lv devices). Every number below is quoted from a committed record; none is new. All are **simulated, never measured**.

## Decisions

| # | Question | Decision |
|---|---|---|
| 1 | Stages per tap | **Two** inverting current-starved stages per tap, as drawn: every tap has the polarity of the input and tap k is the input delayed by k x T/8 |
| 2 | Starving devices | The four starving devices widened **4x**: head PMOS `MPH*` 1.5 -> 6 µm and tail NMOS `MNT*` 0.75 -> 3 µm in each stage, L = 0.13 µm |
| 3 | Everything else in the line | Unchanged: inverter P 1 µm / N 0.5 µm, `tap_buffer`, 8 cells, the `T0` reference buffer, the dummy cell on the last tap |
| 4 | Control relation | Unchanged: VBN = VCTRL, VBP = VDD - VCTRL, the relation every sizing record used |
| 5 | Tap-polarity handling | **None.** 0010's consequence for 0008 and the PFD interface is withdrawn |

Decision 2 is candidate **B** as #67 defined and simulated it; that is the candidate the ruling names. #114's 3x run was evidence for the ruling, not a second option on #58, and it does not displace 4x (below).

## Why B

From `20261107T231500Z-comparison/comparison.md` (reduced corner set, 1 GHz and 500 MHz, ideal bias and 20 fF loads):

- Both candidates reach T/8 = 125 ps at ss / 1.08 V / 125 °C / 1 GHz with Vc at least 100 mV from both rails. The 1x drawing does not (fastest mean step 150.4 ps).
- **Step equality.** B's steps are uniform: at ss, Vc = 0.8 they span 120.2..130.4 ps. A alternates by construction between 111.3 and 144.2 ps at the same point, and its rise and fall delays through the line differ (82 ps at ss, Vc = 0.7). Phase spacing is this block's accuracy product, and a matched layout cannot remove an alternation the topology builds in.
- **Area.** B costs 30.71 µm² of device area against 14.92 µm² drawn (+106 %) and 10.53 µm² for A (-29 %). Schematic estimate, not layout area.
- **Random mismatch** (n = 32, ss, 1 GHz, Vc = 1.0 V, mismatch-only): per-tap step sigma A 8.2..15.1 ps, B 12.5..16.9 ps. At n = 32 a sigma carries about 13 % relative uncertainty, so the two are not distinguishable.

## Why 4x and not 3x

`20261114T074618Z-comparison-3x/comparison.md` ran B at 3x over the same grid:

| At ss / 1 GHz, mean tap step | B 3x | B 4x |
|---|---|---|
| Fastest inside the usable window (Vc <= 0.98 V) | 122.0 ps at Vc = 0.90 V (2.4 % under 125 ps) | 115.8 ps at Vc = 0.90 V (7.4 %) |
| Vc that reaches 125 ps | about 0.86 V | about 0.77 V |
| Control range between the 125 ps point and the window edge | 0.117 V | 0.208 V |
| Device area | 25.45 µm² (+71 %) | 30.71 µm² (+106 %) |

3x passes the same criterion with about a third of the in-window speed margin. Its ff / 1 GHz line is unresolved (no `fine` run; the coarse line is a grid artifact the note says not to read), where 4x has a `fine` record. The ruling's option is #67's B, which is 4x, so 4x is applied. The scale is still not optimised.

## What is applied

`design/delay_cell.sch` carries decision 2; `design/netlist.sh` re-exported `design/netlist/delay_cell.spice` and `delay_line.spice`. The exported cell's eight device lines are identical to the `delay_cell` block of `decks/dl_b_1GHz.spice` in the committed 4x records, so the sizing evidence was measured on this cell, not on a model of it. `sim/delay-sizing/make_bench.py` now pins the candidates' starving widths to the 1x drawing they were defined against, because the committed cell is no longer that drawing.

## What this does not establish

- **The 104 ps tap that 0004 asks for at mos_ss / 1.08 V / 125 °C is not reached.** B's fastest mean step at ss is 110.9 ps at Vc = 1.08 V, the rail, and 115.8 ps inside the 100 mV window, so its total delay does not go below 0.887 ns against the 0.833 ns of 0004's range. A reaches it (99.5 ps at Vc = 0.9 V). Neither the #67 result nor the comparison note reports this point: both compare the candidates at f0 only. On the committed evidence the line stops at about 1.08 GHz inside the window at ss (about 1.13 GHz at the rail), which puts the 1.1 f0 and 1.2 f0 points of row 2 outside its range at that corner. This record **relaxes nothing**: the row-2 grade at the ss corners is an open risk for the row benches (#28) and, if it fails, for a ruling.
- Reduced corner set only (ss, tt, ff): not the 45-corner grade, and no sf or fs corner.
- Ideal bias sources, ideal 20 fF loads, 30 ps input edges, no layout parasitics, mismatch at n = 32 and one bias point. The closed loop has not been simulated on any candidate; the top-level smoke of #58 is the first run that contains this cell in the loop.
