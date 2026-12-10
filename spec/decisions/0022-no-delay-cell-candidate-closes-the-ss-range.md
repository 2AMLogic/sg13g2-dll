# 0022 — No sizing change to the 0020 cell brings the ss minimum delay under 0.833 ns; the choice returns to the operator

- **Status**: proposed. **This record relaxes no `spec/` row and changes no `design/` cell.** It amends nothing in 0020: no candidate met the criteria, so items 2, 3 and 6 stand as written.
- **Date**: 2026-12-09
- **Issue**: #357, option **a** (keep `< 0.833 ns` at 1 GHz, test a circuit change). Option a was auto-selected under `--yolo` and is reversible by the operator.
- **Consumes**: 0020 (the cell and its slow-corner shortfall), 0021 and `vbp_gen` (#356, real VBP), the closed-loop baseline `sim/dll-top-smoke/results/20261209T234213Z/` (this run, identical to `20261209T211914Z`).
- **Evidence**: `sim/delay-closure/results/20261209T233611Z/record.md` (round 1, six candidates) and `.../20261209T233924Z/record.md` (round 2, six candidates). Method: `sim/delay-closure/README.md`. **All numbers are simulated, never measured, at the reduced corner set (tt 1.20 V 27 °C, ss 1.08 V 125 °C, ff 1.32 V −40 °C), which is never a recorded spec result (0001).**

## Finding

| # | Question | Answer |
|---|---|---|
| 1 | Does any candidate bring the ss minimum REF→T8 delay under 0.833 ns? | **No.** Best within 0004's 10 µm device limit: **0.981 ns** (`core0p3x_st10_tapXL`), 148 ps short. |
| 2 | Does the 0020 cell itself reach one period at ss? | **No.** Minimum **1.132 ns** open loop (1.174 ns at cycle 5 closed loop, reproduced). |
| 3 | Does any candidate show one period reachable at all three corners with VCTRL ≥ 100 mV from each rail? | **None shows it at all of ss, tt and ff on the 0.1·VDD grid** (see ff below); the ff point is unresolved, not disproved. |
| 4 | Do the rows 0020 passes survive? | Per-tap step and K4 improve with every candidate (below); area rises 24–36 % within the device limit. |

## Numbers

Open loop, VBP from the committed `vbp_gen`, VBN = VCTRL, 100 ps edges, 20 fF taps, REF→T8 at VDD/2, minimum-delay start (VCTRL = VDD). Cell edits are widths in µm of the committed devices; unlisted devices are as in 0020 (starving 6/3, inverter P1/N0.5, tap buffer 0.5/0.25 then 3/1.5).

| candidate | edits | ss min d8 (ns) | tt min d8 | ff min d8 | ss step at VDD (ps) | area (µm², schematic) |
|---|---|---:|---:|---:|---:|---:|
| `base_0020` | none | 1.132 | 0.718 | 0.490 | 114.1 | 30.71 |
| `tapL` | tap buffer 0.3/0.15 then 1.5/0.75 | 1.068 | 0.682 | 0.467 | 109.2 | — |
| `st10` | starving 10/5 | 1.081 | 0.689 | 0.472 | 107.8 | — |
| `st10_tapL` | both of the above | 1.021 | 0.654 | 0.449 | 103.3 | 41.77 |
| `core2x_st10` | inverter 2/1, starving 10/5 | 1.078 | 0.688 | 0.473 | 107.4 | — |
| `core0p5x_tapL` | inverter 0.5/0.25, tap light | 1.064 | 0.670 | 0.453 | 108.7 | — |
| `core0p5x_st10_tapL` | inverter 0.5/0.25, starving 10/5, tap light | 1.038 | 0.656 | 0.447 | 105.5 | 40.01 |
| `core0p3x_st10_tapXL` | inverter 0.3/0.15, starving 10/5, tap 0.3/0.15 then 0.8/0.4 | **0.981** | 0.614 | 0.416 | 96.2 | 38.08 |
| `INFO_st20_tapL` | starving 20/10 (beyond 0004's 10 µm limit), tap light | 0.991 | 0.635 | 0.436 | 99.6 | 76.87 |
| `INFO_core0p5x_st20_tapL` | as above, inverter 0.5/0.25 | 1.022 | 0.647 | 0.438 | 103.4 | 75.11 |

(`—`: area is listed in the round-1 and round-2 records for the candidates they ran; `tapL`, `st10`, `core2x_st10` and `core0p5x_tapL` were round 1, which predates the area column.) The `INFO_` rows are not candidates: they show that doubling the starving devices past the model limit still leaves 0.99 ns at ss.

- **The floor is the cell, not the starving devices.** The ss mean step falls from 114.1 ps to 96.2 ps over the whole sizing space and then stops moving: starving 10/5 → 20/10 buys 3.7 ps, inverter 1/0.5 → 0.3/0.15 with the tap buffer cut again buys 7.1 ps (103.3 → 96.2). 0.833 ns needs about 76 ps per step (d8 minus eight steps is a fixed 0.22 ns REF→T0 offset at ss). This extends 0020's fit (`97.8 + 52.1/s` ps) to inverter and buffer sizing: the ≈96–98 ps intercept is the stage's own parasitic delay at ss / 125 °C, which a width change does not remove.
- **What closure would take** is a different cell: fewer or lighter stages per tap (0010's one stage, which 0020 rejected for step equality), or a different edge or load convention (option b), or a narrower specified range (option c). Those are not sizing changes and are not in this issue's scope.
- **ff and the one-period point.** Widening and shrinking that speed up ss also speed up ff, and the 0.1·VDD VCTRL grid then does not reach one period at ff for the 10/5 cells (`st10`, `st10_tapL`, `core0p5x_st10_tapL`, `core0p3x_st10_tapXL`: last grid point 0.87, 0.82, 0.59, 0.49 ns at Vc = 0.53 V, 0.4·VDD). That is a grid limit, not a proof that one period is unreachable above the 100 mV rail margin, and the run did not search below 0.4·VDD. The candidates therefore have **not** shown a locked ff point. The one-period point at ss in margin exists only for `core0p3x_st10_tapXL` (Vc = 0.743 V) and `INFO_st20_tapL` (0.888 V).
- **K4** (0008 bounded step, limit 0.1) is a coarse proxy here: adjacent-grid secant on REF→T8, not 0020's fine T0→T8 grader. Base 0.0968 at ff (0020's own fine-grid figure for this cell is 0.1073 FAIL, so the proxy reads low), and every candidate is lower: 0.041 `st10_tapL`, 0.016 `core0p5x_st10_tapL`, 0.008 `core0p3x_st10_tapXL`. A flatter delay curve at ff is what the smaller step needs, but it is the same change that stops one period being reachable at ff. K4 passing is not evidence of closure.

## Affected cells

None changed. If the operator picks the option that keeps the 0020 cell, #365, #366 and #367 draw it as it is (`design/netlist/delay_cell.spice`: starving 6/3 µm, inverter 1/0.5 µm; `tap_buffer.spice`: 0.5/0.25 then 3/1.5 µm). If a cell change is ever taken, the sizes in the table above are the ones to re-point them to; none of them is recommended.

## Decision requested (operator)

Option a, as scoped, is exhausted inside the sizing space: **no width or buffer change recovers the 0.833 ns requirement at ss.** The remaining choices change a requirement or the topology, so they are the operator's:

1. **(b)** Change what the consumer supplies or can rely on: the 100 ps input-edge convention, the 20 fF load, or the load on the first tap. This run does not measure how much of the 0.22 ns REF→T0 offset is edge slew; that is the number option b needs.
2. **(c)** Accept a narrower slow-corner range and say what the DLL does at ss/125 °C/1.08 V: the 0020 cell cannot lock a 1 GHz reference there (its minimum delay exceeds one period), so 1 GHz would be guaranteed at tt/ff only, or the ss target frequency is lowered (the reciprocal of the current baseline ss minimum, 1/1.174 ns = 0.852 GHz from `20261209T234213Z`, is the cell as drawn; the 0020 smoke figure of 0.868 GHz is superseded by it).
3. **(d)** Reopen the topology: one stage per tap (0010) removes a stage of parasitic delay per tap, which this run did not simulate, but gives the step alternation 0020 rejected.

I recommend a **decision between (b) and (c)** after the REF→T0 offset is split into slew and buffer delay; I do not recommend (d) without a step-equality answer. This record does not relax a spec row.

## Limits of this evidence

Open loop with an ideal VBN source; one start state; reduced corners only (no sf/fs, no 45-corner grade, owned by #28); no extracted parasitics; the K4 proxy is coarse; the 7-point VCTRL grid does not resolve the one-period point at ff for the faster cells. The closed-loop smoke of the committed cell (`sim/dll-top-smoke/results/20261209T234213Z/`) fails at all three corners exactly as 0020 and the 20261209T211914Z record state; no candidate was run closed loop, because none clears the ss minimum-delay gate that closed-loop lock needs first.
