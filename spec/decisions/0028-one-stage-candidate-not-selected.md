# 0028 — One-stage candidate passes the fast and 1 ns checks; slow endpoint unresolved

- **Status**: proposed. **This record relaxes no `spec/` row and changes no `design/` cell.** It selects no candidate, so it amends nothing: 0020 (two stages per tap, 0010 rejected), 0004 and 0022 stand as written.
- **Date**: 2026-12-29
- **Issue**: #357, option **d** (operator ruling, round `20261210-r35`): one stage per tap with buffered T4/T8 fan-out.
- **Consumes**: 0004, 0005, 0008, 0020, 0022, 0026.
- **Evidence**: `sim/delay-closure/results/20261229T074744Z/record.md`; method `sim/delay-closure/README.md`. **Simulated, never measured; reduced corner set (ss 1.08 V 125 °C, tt 1.20 V 27 °C, ff 1.32 V −40 °C), never a graded spec result (0001).** Schematic level, ideal loads.

## Candidate

One 0020 inverter per tap, starving widths and inverter unchanged; eight cells plus the dummy. One `tap_buffer` per internal receiver: `t4_sup` (supervisor TAPH, 96 fF), `t8_pfd` (PFD FB), `t8_sup` (supervisor TAPN) and `t8_lock` (lock detector), 51 fF each. The 96 and 153 fF totals are #434's extraction; splitting 153 fF equally over three branches is an assumption. 20 fF on every public tap.

## Finding

| Criterion | ss | tt | ff | Result |
|---|---|---|---|---|
| #357 fast check (shortest REF→T8 < 0.833 ns) | 0.735 ns | 0.469 ns | 0.321 ns | **pass** |
| #357 one-period check (REF→T8 within 2 % of 1 ns, and adjacent samples on both sides of 1 ns, with VCTRL ≥ 100 mV from each rail) | 0.602 V | 0.550 V | 0.512 V | **pass** |
| 0004 slow endpoint (longest in-margin REF→T8 > 1.25 ns) | 1.2443 ns at 0.550 V | 1.0031 ns at 0.550 V | 1.1240 ns at 0.500 V | **unresolved** at all three corners: no sample exceeds 1.25 ns, window below not sampled |
| Next lower sampled VCTRL, without a third T8 rise | 0.500 V | 0.500 V | 0.450 V | No third T8 rise at these or lower sampled biases |
| Step max−min at the #357 1 ns sample, rise / fall (ps) | 20 / 22 | 72 / 63 | 104 / 105 | **alternation present** at tt and ff |
| ff bounded step K4 ≤ 0.1 (5 mV / 50 mV grid) | — | — | 0.196 / 0.147 | **FAIL** |
| Closed loop, 300 ns: LOCK rises | no (inconclusive) | no | no | tt, ff **FAIL**; ss **not established** |

- **Open-loop checks.** This is the first candidate in these records to meet 0004's 0.833 ns endpoint at ss (0022's best sizing candidate reached 0.981 ns) and to show a qualifying in-margin 1 ns sample on public T8 at all three corners. At the slow end, the grid brackets the onset of missing T8 rises within 50 mV at each corner and contains no valid in-margin delay above 1.25 ns. It does not show that the endpoint is missed: delay rises as VCTRL falls, and nothing inside that 50 mV window was sampled. Linear extrapolation of the next 50 mV chord above puts the 1.25 ns crossing about 1 mV below the last valid sample at ss, so a finer sweep could turn this into a pass. The refinement stages target 1 ns (and K4) and do not search this window.
- **Spacing.** The comparison figure is 0020's two-stage cell at ss, 120.2–130.4 ps (about 10 ps spread, from the sizing deck at VCTRL 0.8 V with 30 ps edges, so not the same bench). At ss the candidate spreads 20 ps. At tt and ff it alternates strongly between odd and even steps. T0→T8 at the public 1 ns bias is 0.78 ns at ss, not 1 ns, because the REF→T8 figure includes the T0 buffer.
- **K4 is not specific to this candidate.** 0020's own re-grade has the two-stage cell at 0.1854 (coarse) and 0.1073 (fine) at ff, also FAIL. The grids and bench differ.
- **PFD branch.** The PFD compares `t8_pfd` with `refm` (REF through `refmask`). No run here records the REF→`refm` delay, so this record gives no lock-point VCTRL. Timed against input REF, the branch has qualifying in-margin 1 ns samples at tt and ff, where REF→T8 is 0.807 and 0.890 ns. At ss, no in-margin crossing was observed. The minimum valid branch delay was 1.0444 ns, and the nine sampled biases from 0.100 to 0.500 V returned no branch rise.
- **Closed loop, what separates the candidate from `design/`.** A LOCK failure alone does not: the committed two-stage line also fails its 1 GHz smoke (0020), and 0026 records `OVER` asserting below one period on the committed supervisor at tt and ff.
- **Closed loop, tt.** The smoke shows OVER asserted at power-up at the minimum delay and RST held throughout. The open-loop bench suggests that loading `t4_sup` may contribute. Its falling edge trails the next REF rise by 42.5 ps, while public T4 leads that rise by 190.4 ps. The trend is not monotonic across corners: at ss `t4_sup` trails by 295.2 ps, yet RST does release there, so a late `t4_sup` alone does not explain the tt hold. In 0026, T4 leads REF by about 54 ps and the sampler captures a stale value. The smoke lacks `t4_sup` timing at the asserting edge, so it leaves the candidate's cause unresolved.
- **Closed loop, ff.** RST releases, then the window detector re-asserts it between 60 and 120 ns and the loop does not recover. `design/` fails the same gates (0020's smoke, `sim/dll-top-smoke/results/20261209T234213Z/`). Tap N had reached 0.49 ns at cycle 80, against 0.73 ns at cycle 90 for `design/`. Open loop, the `t4_sup` lead shrinks from 132 ps at the minimum delay to 18 ps at REF→T8 0.54 ns, suggesting that branch delay may contribute to the earlier reset.
- **Closed loop, ss: inconclusive.** RST releases and stays low. Public T8 moves from 0.735 to 0.833 ns by cycle 297 and VCTRL is still falling (0.728 to 0.691 V in the last 64 cycles). The run is 300 ns, while rows 7 and 8 allow 1 µs to lock over a 2 µs run. It does not show whether or where the loop locks.
- **Area.** MOS W×L of the line and its tap and branch buffers is 21.16 µm², against 30.71 µm² for 0020. Not layout area.

## Polarity and false lock

- T4 and T8 are each an even number of inversions from the input, and `tap_buffer` does not invert. PFD FB, supervisor TAPH and TAPN and the lock detector therefore receive REF's polarity. No inversion was added.
- **Public taps T1, T3, T5 and T7 are inverted.** Nothing inside `dll_top` uses them, but row 3's eight phases at k·T/8 would need an inversion added before this topology could be adopted. None is drawn or simulated here.
- **Public span at the open-loop 1 ns bias.** T8−T0 is 0.78–0.92 ns, a mean step of 97–115 ps against row 4's 125 ± 20 ps (ss is outside it on the mean alone). The REF→T8 measurement includes the T0 buffer delay, which `design/` shares. The closed-loop span also depends on the relative delays of `refm` and `t8_pfd`, which were not timed together here. Rows 3 and 4 both depend on a matched reference path.
- 0020 item 5 declared no false-lock impact. That does not carry over to this candidate. The loop closes on `t8_pfd`, not public T8, and the supervisor failed at tt and ff from the minimum-delay start. The 0005/0008 argument is **not established** for it. No other start state was simulated.

## Decision

1. **The candidate is not selected for layout.** Tap-step alternation at tt and ff is enough to withhold it. Held reset at tt adds to the evidence. The slow endpoint is unresolved and is not a ground for this decision. `design/` stays as 0020 drew it.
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

- **a. A second one-stage candidate that addresses tuning range and acquisition (recommended).** First sample the unresolved slow-end windows of this candidate at a finer step. Demonstrate REF→T8 delay above 1.25 ns with valid T8 edges and VCTRL in margin while retaining the fast endpoint. For T8−T0 to equal T at one-period PFD alignment, the REF→`refm` delay must equal REF→T0 plus T8→`t8_pfd`. Verify that public span and the REF→T8 lock predicate separately. Re-derive the supervisor's sampling, add odd-tap inversion, and bring K4 under 0.1 at ff through the pump current or loop capacitor. Run the closed loop for 2 µs.
- **b. Change what the range requirement or consumer convention asks for** (options b/c of the original decision). This needs a spec decision record, and #434's extracted results already showed the schematic versions of these do not hold on the committed layout.
- **c. Lower the target to the 500 MHz fallback.** 1 GHz stays unmet.

Consequences: #419 keeps the tap-bus routing decision; the branch buffering evaluated here is the schematic part of its option 1 and is not adopted. #434 still has no selected one-stage design to redraw and extract.
