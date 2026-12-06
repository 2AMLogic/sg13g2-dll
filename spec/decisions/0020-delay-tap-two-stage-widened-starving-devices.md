# 0020 — Delay tap: two stages per tap kept, starving devices widened 4x; 0010 rejected

- **Status**: proposed (ratified with 0001). The option was chosen by the operator; this record writes the ruling up and applies it.
- **Date**: 2026-12-06 (ruling and write-up)
- **Decided by**: operator (rjwalters), attended `/fleet:decide` round 20261206-r27, slate F, question on #58, option **b**: "Two stages per tap, starving devices widened (B); reject 0010 with a new record".
- **Rejects**: 0010 (one inverting stage per tap). 0010's finding stands; its proposal does not.
- **Amends**: 0004 item 3 (stages per tap, which 0004 left to sizing: now two) and the starving-device widths of `design/delay_cell.sch`.
- **Consumes**: the #67 comparison (`sim/delay-sizing/results/20261107T231500Z-comparison/comparison.md`, PR #68) and the #114 comparison at 3x (`sim/delay-sizing/results/20261114T074618Z-comparison-3x/comparison.md`, PR #124).
- **Related**: 0005 and 0008 (control polarity and bounded step), 0007 (lv devices). All circuit results below are **simulated**. The width fit and K4 re-grade use the archived simulations.

## Decisions

| # | Question | Decision |
|---|---|---|
| 1 | Stages per tap | **Two** inverting current-starved stages per tap. Each tap has the polarity of the input. The target spacing at lock is T/8. |
| 2 | Starving devices | The four starving devices widened **4x**: head PMOS `MPH*` 1.5 -> 6 µm and tail NMOS `MNT*` 0.75 -> 3 µm in each stage, L = 0.13 µm |
| 3 | Everything else in the line | Unchanged: inverter P 1 µm / N 0.5 µm, `tap_buffer`, 8 cells, the `T0` reference buffer, the dummy cell on the last tap |
| 4 | Control bias | The line takes VBN from VCTRL. The sizing and smoke benches supply the PMOS-head bias VBP = VDD − VCTRL with an ideal source. `dll_top` exposes VBP as an input. Its on-chip generator and its tracking across corners remain open in #356. |
| 5 | Tap-polarity handling | **None.** 0010's consequence for 0008 and the PFD interface is withdrawn |
| 6 | Delay range and control margin (0004, row 2) | **Unmet at ss.** Retain the input-to-tap-N span below 0.833 ns to above 1.25 ns and the locked VCTRL margin ≥100 mV from each rail at all 45 corners and all five frequencies. #357 owns the slow-corner range decision. The full row grade remains open under #28. |
| 7 | Bounded step (0008, K4) | **Fails at ff** with the selected 4x cell and the present charge pump. Keep the ≤0.1 criterion. The loop needs a passing re-grade before 0008's bounded-step argument can be used for this cell. |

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

3x passes the same 125 ps criterion with about a third of the in-window speed margin. Only 4x has a fine-grid ff run. The operator selected #67's 4x cell.

At ss with Vc at the 1.08 V rail, the mean step falls from 150.4 ps at 1x to 132.6, 123.8, 115.1 and 110.9 ps at 1.5x, 2x, 3x and 4x. A least-squares fit of those four widened cells gives a mean step of `97.8 + 52.1/s` ps for width scale `s`. The ≈98 ps intercept estimates the delay floor with the 1 µm PMOS / 0.5 µm NMOS inverter core and the buffered 20 fF loads held fixed. Reaching even 104 ps **at the rail** by extrapolation takes about 8.4x, or a 12.6 µm head PMOS. That exceeds 0004's 10 µm model limit for the drawn single device and provides zero control margin. The largest simulated scale was 4x. [Slow-corner width probe](../../sim/delay-sizing/results/20261107T221844Z-probe/record.md)

Starving-device widening alone has therefore not demonstrated closure. The circuit alternatives for #357 include changing inverter drive or tap-buffer loading, evaluated at the specified 20 fF output load. The same-PDK PLL used this disposition when its width sweep also left a timing floor. [sg13g2-pll DR-012](https://github.com/2AMLogic/sg13g2-pll/blob/359908b8156f32e554a962d9668f0ac370a49801/spec/decision-records/DR-012-row3-retiming-sizing-limit.md)

## What is applied

`design/delay_cell.sch` carries decision 2. `design/netlist.sh` re-exported `design/netlist/delay_cell.spice` and `delay_line.spice`. The exported cell's eight device lines are identical to the `delay_cell` block of `decks/dl_b_1GHz.spice` in the committed 4x simulations. `sim/delay-sizing/make_bench.py` pins the candidates' starving widths to their 1x reference drawing.

## Slow-corner range on the two timing references

The sizing decks time **T0 → T8** with 30 ps input edges. Both endpoints are buffered, so their common buffer delay largely cancels. At ss the 4x line spans eight mean steps of 110.9 ps at the rail (0.887 ns), or 115.8 ps at the fastest sampled in-window bias (0.926 ns at 0.90 V). The latter corresponds to about 1.08 GHz for tap spacing alone, short of the 1.1 and 1.2 GHz row-2 points. Even the rail value misses the 104 ps step at 1.2 GHz. Candidate A reaches 99.5 ps at 0.90 V on this same spacing test. [Sizing comparison](../../sim/delay-sizing/results/20261107T231500Z-comparison/comparison.md)

The Locked predicate times **REF → T8**, including the output buffer, with 100 ps input edges. At the minimum-delay start in the assembled 1 GHz smoke, the ss cycle-5 rising edge arrives **1.152 ns** after REF. Its reciprocal is 0.868 GHz, a timing bound at that bias. Even at the rail the line misses 1.000 ns by 152 ps and 0004's 0.833 ns endpoint by 319 ps. By cycle 297 the delay reaches 1.267 ns and LOCK stays low. The 1 GHz smoke failed at tt, ss and ff. It establishes neither an acquired frequency nor the five-point lock range. [Closed-loop smoke record](../../sim/dll-top-smoke/results/20261206T214650Z/record.md)

## Bounded-step re-grade for the 4x cell

The November charge-pump record used the **1x** line. Its ff K4 of 0.091 belongs to that pairing. For the 4x line, apply the same 1 GHz secant rule to `dr8` (rising T0 → T8). Among adjacent Vc points with a delay value, choose the pair whose mean delay is closest to 1 ns. Take `K_dl = |Δdr8/ΔVc|` and use the larger absolute UP/DN current at VOUT = 0.6 V, with nominal C_loop = 1 pF. [K4 grader](../../sim/cp-currents/summarize.py) · [Charge-pump currents](../../sim/cp-currents/results/20261106T182524Z/record.md)

| 4x cell, 1 GHz | Vc pair (V) | K_dl (ns/V) | Larger current (µA) | K_dl × I / C (limit 0.1) |
|---|---:|---:|---:|---:|
| ss / 1.08 V / 125 °C | 0.70–0.80 | 1.005 | 6.44 | 0.0065 PASS |
| tt / 1.20 V / 27 °C | 0.60–0.70 | 3.158 | 11.07 | 0.0350 PASS |
| ff / 1.32 V / −40 °C, coarse | 0.50–0.60 | 9.997 | 18.55 | 0.1854 FAIL |
| ff / 1.32 V / −40 °C, fine | 0.56–0.60 | 5.782 | 18.55 | **0.1073 FAIL** |

At ff the finer grid places the 125 ps mean step near Vc = 0.56 V. Its rising delay drops from 0.981622 to 0.750330 ns over the next 40 mV. This slope exceeds the 1x value of 4.91 ns/V and takes K4 above the limit on both grids. The ff smoke attributes its reset to the supervisor window detector. The secant calculation alone cannot attribute that reset to K4. [Coarse sizing sweep](../../sim/delay-sizing/results/20261107T222553Z-full/record.md) · [Fine ff sweep](../../sim/delay-sizing/results/20261107T223944Z-fine/record.md)

The sizing and smoke runs cover ss, tt and ff with ideal complementary bias. The sf/fs head-to-tail skew, physical bias generator, extracted parasitics and locked behavior over all 45 corners remain unverified. The sizing mismatch evidence covers 32 samples at one ss bias.
