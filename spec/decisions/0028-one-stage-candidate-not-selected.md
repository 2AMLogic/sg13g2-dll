# 0028 — The one-stage, branch-buffered candidate reaches the delay range but does not lock; the choice returns to the operator

- **Status**: proposed. **This record relaxes no `spec/` row and changes no `design/` cell.** It selects no candidate, so it amends nothing: 0020 (two stages per tap, 0010 rejected), 0004 and 0022 stand as written.
- **Date**: 2026-12-29
- **Issue**: #357, option **d** (operator ruling, round `20261210-r35`): one stage per tap with buffered T4/T8 fan-out.
- **Consumes**: 0005, 0008, 0020, 0022, 0026.
- **Evidence**: `sim/delay-closure/results/20261229T074744Z/record.md`; method `sim/delay-closure/README.md`. **Simulated, never measured; reduced corner set (ss 1.08 V 125 °C, tt 1.20 V 27 °C, ff 1.32 V −40 °C), never a graded spec result (0001).** Schematic level, ideal loads.

## Candidate

One 0020 inverter per tap, starving widths and inverter unchanged; eight cells plus the dummy. One `tap_buffer` per internal receiver: `t4_sup` (supervisor TAPH, 96 fF), `t8_pfd` (PFD FB), `t8_sup` (supervisor TAPN) and `t8_lock` (lock detector), 51 fF each. The 96 and 153 fF totals are #434's extraction; splitting 153 fF equally over three branches is an assumption. 20 fF on every public tap.

## Finding

| Criterion (#357) | ss | tt | ff | Result |
|---|---|---|---|---|
| Shortest REF→T8 < 0.833 ns | 0.735 ns | 0.469 ns | 0.321 ns | **pass** |
| REF→T8 = 1 ns with VCTRL ≥ 100 mV from each rail (V) | 0.602 | 0.550 | 0.512 | **pass** |
| Step max−min at that bias, rise / fall (ps) | 20 / 22 | 72 / 63 | 104 / 105 | **alternation present** at tt and ff |
| ff bounded step K4 ≤ 0.1 (5 mV / 50 mV grid) | — | — | 0.196 / 0.147 | **FAIL** |
| Closed loop: LOCK rises | no | no | no | **FAIL** |

- **Spacing.** The comparison figure is 0020's two-stage cell at ss, 120.2–130.4 ps (about 10 ps spread, from the sizing deck at VCTRL 0.8 V with 30 ps edges, so not the same bench). At ss the candidate spreads 20 ps. At tt and ff it alternates strongly between odd and even steps. T0→T8 at the public 1 ns bias is 0.78 ns at ss, not 1 ns, because the REF→T8 figure includes the T0 buffer.
- **Lock point.** The PFD sees `t8_pfd`, not public T8. At ss `t8_pfd` never reaches 1 ns with REF as its reference (1.039 ns at the rail). At tt and ff it does at VCTRL 0.585 and 0.525 V, where public T8 is 0.807 and 0.890 ns. In the closed loop the PFD's reference is `refm`, REF behind `refmask`, so these are not the exact closed-loop equilibria.
- **Closed loop, ss.** RST releases and stays low. Public T8 moves from 0.735 to 0.833 ns by cycle 297 and VCTRL is still moving. The run does not show where it settles.
- **Closed loop, tt.** The window detector reads OVER at power-up, at the minimum delay, so RST never releases.
- **Closed loop, ff.** RST releases, then the window detector re-asserts it between 60 and 120 ns and the loop does not recover.
- **Area.** MOS W×L of the line and its tap and branch buffers is 21.16 µm², against 30.71 µm² for 0020. Not layout area.

## Polarity and false lock

- T4 and T8 are each an even number of inversions from the input, and `tap_buffer` does not invert. PFD FB, supervisor TAPH and TAPN and the lock detector therefore receive REF's polarity. No inversion was added.
- **Public taps T1, T3, T5 and T7 are inverted.** Nothing inside `dll_top` uses them, but row 3's eight phases at k·T/8 would need an inversion added before this topology could be adopted. None is drawn or simulated here.
- 0020 item 5 declared no false-lock impact. That does not carry over to this candidate. The branch buffers put the PFD's lock point away from public T8, and the supervisor failed at tt and ff from the minimum-delay start. The 0005/0008 argument is **not established** for it. No other start state was simulated.

## Decision

1. **The candidate is not selected for layout.** `design/` stays as 0020 drew it.
2. **The choice returns to the operator.** The ratified spec remains in force.
3. Only this one candidate was run. No width was varied, so this record does not show that every one-stage design fails.

## Cells a future selection would change

No cell changes now, so #365/#366/#367 need no re-pointing. For reference, the candidate differs from `design/` in:

| Cell | Change (all L = 0.13 µm) |
|---|---|
| `delay_cell` | one stage: MPH1 6 µm, MP1 1 µm, MN1 0.5 µm, MNT1 3 µm (the second stage removed) |
| `tap_buffer` | unchanged: P/N 0.5/0.25 µm then 3/1.5 µm |
| `dll_top` | four added `tap_buffer` instances: `t4_sup`, `t8_pfd`, `t8_sup`, `t8_lock` |

## Options for the operator

Ranked by the recommendation of this record. None has been simulated.

- **a. A second one-stage candidate that addresses the lock path (recommended).** Match the reference path to the FB branch (the same buffer and load on REF, and account for `refmask`), re-derive the supervisor's sampling for the shorter line, add the odd-tap inversion, and bring K4 under 0.1 at ff through the pump current or loop capacitor. This widens the scope from the delay line to the PFD, supervisor and loop constants.
- **b. Change what the range requirement or consumer convention asks for** (options b/c of the original decision). This needs a spec decision record, and #434's extracted results already showed the schematic versions of these do not hold on the committed layout.
- **c. Lower the target to the 500 MHz fallback.** 1 GHz stays unmet.

Consequences: #419 keeps the tap-bus routing decision; the branch buffering evaluated here is the schematic part of its option 1 and is not adopted. #434 still has no selected one-stage design to redraw and extract.
