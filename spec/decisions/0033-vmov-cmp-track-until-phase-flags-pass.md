# 0033 — Test a phase-controlled bypass in `vmov_cmp` and bound the copy's discharge time

- **Status**: proposed — issue #554. Relaxes no `spec/` row and redefines nothing in row 12: the lock
  predicate, both 128-cycle bounds and the 20 fF `LOCK` load are untouched. This record changes no
  netlist; the circuit change it proposes is separate work (#557).
- **Date**: 2027-01-01
- **Decided by**: Builder agent, issue #554
- **Consumes**: [0031](0031-lock-detector-slow-ramp-release.md) and the #554 assertion probe
  `sim/lock-assert/results/20270101T071638Z/`
- **Supersedes**: nothing. It revisits the expectation in 0031 item 4 that a 64-cycle count leaves the
  filtered copy enough time to catch up inside row 12's assertion bound.

## Problem

The #554 probe puts the pre-#545 `lock_detector` in a behavioural loop at 1 GHz and sends VCTRL
from the VDD rail to lock (simulated, mixed model, three reduced corners; a diagnostic, not a graded
result). After the re-enable, `LOCK` rises 4.4 ns (tt) and 16.2 ns (ss) after the deadline that row 12
sets, 128 cycles after the first sustained qualifying window. From power-up in the same run it is
63.4 and 97.2 ns late. At ff it never rises, for a different reason (see "Not decided here").
That export (sha256 `ee52940f…`) ties the clear input of phase flop `XS1` to VDD. The #545 export
(`b9f7fd42…`) drives it from `active`. Both contain the same `vmov_cmp`. Use the #545 start-up
circuit in both the baseline and the modified detector in #557.

[Decision 0035](0035-vmov-cmp-bias-flat-threshold.md) subsequently changed the sinks, bias
and readers of `vmov_cmp` (#542, detector `c1ad68d5…`). The lag and discharge estimates below
apply to the 0031 sensor. On the new sensor the discharge path includes cascode `XMCB`.
Compare like revisions with and without the bypass to isolate its effect.

The timing at tt and ss is the sensor's:

- `vmov_cmp` compares VCTRL with a copy behind a single pole of 45 to 51 ns (fitted from the
  sensor-alone run) and returns `STILL` once the copy is within about 2.2 to 3.3 mV.
- Alone, after a 1 ns slew from the VDD rail to the lock bias, it takes 223 to 262 ns to return
  `STILL`.
- Row 12 leaves about 126 ns. The first qualifying window ends 64 cycles after VCTRL goes quiet, the
  deadline is 128 cycles later, and the counter needs 64 to 66 ns once `good` is high.
- In the loop, `STILL` returned 129 ns (tt) and 141 ns (ss) after VCTRL was within 5 mV of its final
  value.

## Why the 0031 filter cannot be retimed to fix it

Recovery from an excursion ΔV takes about τ · ln(ΔV / trip). To fit 126 ns from a 450 to 500 mV
excursion the pole would have to be about 25 ns, half its present value. 0031 sized τ to the order
of the 64-cycle window so that a ramp of 6 mV per 64 cycles presents more than the threshold, and by
0031's own first-order expression (lag = A · f_REF · τ / 64) halving τ halves what that ramp
presents. The two requirements pull τ in opposite directions. Neither τ nor the threshold was swept
here; this is the first-order argument, not a demonstrated impossibility.

## Decision (proposed)

Test whether bypassing the filter resistors during acquisition reduces the lag of the copy.
**The bypass alone is expected to miss at ss.** Use it as a comparison in #557, with an
unmodified control. A change that helps tt but makes ss later cannot close the assertion issue.

1. **A bypass across the filter resistors.** In `vmov_cmp`, add a switch between `vsb0` and `vsb`,
   across `XRL1` to `XRL5`. Closing it bypasses the resistors. Zero lag is an idealization. Even
   with an ideal switch, `XMFB` and `XMSB` need time to charge or discharge `XCL`.
2. **Closed while a phase flag fails.** `lock_detector` closes the switch whenever `s1` or `s2_n`
   is low and opens it when both are high.
3. **Preserve the steady state.** With the switch open, keep the 0031 sensor's
   tap drops, filter and 64-cycle count. Just after it opens, `XCL` starts from a different
   charge than 0031's probes gave it, so the response to a ramp that begins at the opening is not shown.

While a phase flag is low, `bad` is already high (`bad = nand3(s1, s2_n, still)`), so the counter
cannot advance. After opening, the charge on `XCL` affects both assertion and release.

### Discharge limit and expected timing

In the [#554 archive](../../sim/lock-assert/results/20270101T071638Z/record.md), VCTRL still has
6.5 mV to travel at tt and 22.1 mV at ss when both flags settle. The recovery budget applies to
the **tap lag** `|vsa − vsb|` when VCTRL goes quiet. With a single pole, 126 ns allows about
`trip × exp(126 ns / τ)`, or 41 mV at tt and 26 mV at ss. VCTRL travel alone cannot establish
this lag, even with a perfect switch.

Shorting `XRL1` through `XRL5` leaves the 34 × 34 µm MIM capacitor `XCL` discharging through
`XRBB` and the `XMSB` sink. Even with `XMFB` off, the falling slew is limited to about
`I(XMSB) / C(XCL)`. The [EE review of #558](https://github.com/2AMLogic/sg13g2-dll/pull/558#issuecomment-8278946265)
estimates 3 mV/ns at ss. In the archived ss loop, VCTRL's cycle maximum falls 341 mV in 20 ns
(`vhi_0901` to `vhi_0921`). Even the reference tap `vsa` falls from 0.476059 V to 0.387941 V
between samples 912 and 928. Over those 16 ns the copy could fall only about 48 mV at that
rate, roughly 40 mV short of the tap's change. The initial charge matters. Closing the switch
can charge the copy towards the brief peak that the original filter largely rejects.

The reviewer simulated the sensor with the archived VCTRL history and a 1–10 Ω switch without
charge injection. It closed before re-enable or 3 ns after, and opened at the recorded flag
settling time. These are **unarchived sensor simulations**. They approximate a single opening.
The unchanged sensor returned `STILL` at 1096.0 ns at ss, close to 1095.5 ns in the archive.

| Corner | Lag at opening (mV) | Lag near quiet (mV) | `STILL` with bypass (ns) | Latest estimated `STILL` (ns) |
|---|---|---|---|---|
| tt | 11–12 | 15–17 | 1053.8–1057.3 | 1087.9 |
| ss | 33–43 | 36–43 | 1103.7–1111.5 | 1079.4 |

Subtracting the archived `STILL`-to-`LOCK` interval from each exact deadline gives the last
column. If those intervals hold, the bypass helps tt but leaves ss about **24 to 32 ns late**,
worse than the archived 16.2 ns miss. The table's source gives no sample time for the lag near
quiet. A [second EE run](https://github.com/2AMLogic/sg13g2-dll/pull/558#issuecomment-8279382787),
also unarchived, read 11.4 to 12.4 mV at 963 ns at tt and agrees on `STILL`. Either value is inside
the 41 mV allowance. These estimates leave the full modified detector,
repeated openings and power-up unverified.

### What the implementing change has to show

- For #557, compare the bypass with the #545 baseline in `sim/lock-assert` at all three reduced
  corners. Use the loop's actual VCTRL trajectory for the sensor comparison. At ss the
  sensor-alone slew ends at the nominal bias of 0.6734 V and the loop settles at 0.6643 V.
  Report either outcome. A remedy must raise `LOCK` by the exact deadline after both
  re-enable and power-up wherever the phase flags settle, with no other row 12 violation. Archive
  both sensor decks, envelopes and time-stamped lag traces to replace the provisional
  estimates above. Use the same sampling times relative to switch opening and VCTRL settling.
- The 0031 criteria re-run unchanged (`sim/lock-detector-smoke` ramp, step and hold probes), plus a
  ramp that begins as the switch opens.
- Record residual `vsa − vsb` at each opening and the step on `vsb` relative to the tap drop of
  3.5 to 4.2 mV. Compare the lag when VCTRL goes quiet with the estimated allowance, especially
  the 26 mV at ss. Near the edge of the phase window `s2_n` made 33 (tt) and 20 (ss) excursions
  across VDD/2 before it settled. Gate delay and switch capacitance may suppress short pulses.
  Record switch conduction to determine which excursions actually interrupt tracking.
- If discharge still limits ss, evaluate a separate driver for `XCL` that tracks the reference
  tap only during bypass. It must sink the required current without changing the steady-state
  tap drops or loading the reference enough to shift the trip point. Sizing and verification
  remain open. Compare with the sampled-reference alternative below.

### First live run (#557): incomplete, no decision

The [first live run](../../sim/lock-assert/results/20270101T183116Z-bypass/record.md) of the paired
experiment on the 0035 sensor did not finish. Four of six mixed-loop units were collected.
After capacity refusals and interrupted retries, launch remains unconfirmed for the tt control
and ff bypass. The isolated sensor replays require all six captures and were never submitted.
`assert_probe.py evaluate` and `bypass_probe.py report` have not graded the run.
**This record's status and decision are unchanged.**
The run's per-unit preview (simulated, mixed model, the probe's per-unit functions without its
envelope checks) replaces none of the estimates above, but it bears on them:

- **ss, the one matched pair.** Both detectors are late in both acquisitions. After the
  re-enable the control is 35.2 ns late and the bypass 50.2 ns; from power-up 119.2 and
  107.2 ns. At the last opening the bypass copy is 40.9 mV from the reference tap, against
  24.9 mV on the control at the same instant, and 43.6 against 30.8 mV at quiet. The estimate
  above for the 0031 sensor was 33 to 43 mV at opening.
- **The discharge limit on the 0035 sensor.** From power-up, with the switch conducting (220 to
  772 µS), the copy falls at 4.5 to 5.1 mV/ns at ss and 5.4 to 5.6 mV/ns at tt with 7.5 to 9.7 µA
  in the switch, at lags from 101 to 201 mV, while the reference tap falls at 22.5 to
  22.8 mV/ns 5 ns into the run. A rate that does not follow the lag is a current limit. That
  it is the `XMSB` sink is inferred; the sink's current was not saved. The copy is 169 mV (ss)
  and 75 mV (tt) behind when the flags pass.
- **The peak.** At ss the closed switch lets the copy rise at 9.2 mV/ns towards the rail
  excursion of the re-enable, which the control's filter mostly rejects, and the copy then has
  further to fall. At 920 ns it falls at 1.5 mV/ns while the reference tap falls at 5.1 mV/ns.
- **tt, bypass only.** Late by 55.4 ns from power-up and on time by 5.6 ns after the re-enable.
  Without the control capture the effect of the switch at tt remains unknown.
- **Pulses.** Every `s2_n` low pulse overlapped conduction. At tt, 23 of 34 pulses at
  power-up and 29 of 33 after re-enable had a new closure. At ss the counts were 11 of 19
  and 17 of 19. The opening step on `vsb` stayed under 0.75 mV.
- **ff, control only.** `s2_n` never settles and `LOCK` never rises, as in the #554 archive.
  `STILL` returns 57.4 ns before the re-enable deadline.

A remedy has to be on time in both acquisitions at tt and ss. Three of the four bypass
acquisitions captured are late. If the complete capture confirms them, the bypass alone is a
miss and the comparison of a separate `XCL` driver with a sampled reference is owed here, with
the current limit above as its starting point. That comparison is not made on a preview.

## Alternatives considered

- **Shorter filter.** Conflicts with 0031's ramp criterion, as above.
- **Shorter count.** The 64 cycles are the predicate's own window (0031 item 4). A shorter count lets
  `LOCK` rise on fewer quiet cycles than the predicate asks for.
- **A clamp across the filter.** A device clamp limits the lag to a threshold voltage, hundreds of
  millivolts, where tens are needed.
- **Reset from the enable edge only.** Covers the re-enable and power-up, and no other excursion
  (for example a recovery by the over-delay supervisor of 0005 part 3). The phase flags cover every
  case in which the loop is outside the detector's phase window.
- **A sampled reference.** Replace the RC copy with a value sampled when the flags pass. This changes
  how a slow ramp is seen, so 0031's criteria would have to be established again. Kept as the fallback
  if the bypass is not enough at ss.

## Costs and limits

- One switch, one gate and one new pin on `vmov_cmp`, and a redraw of `vmov_cmp` and `lock_detector`.
  The #553 redraw predates decision 0035; #562 redrew the sensor for 0035, without this bypass.
- **The evidence is a mixed model.** The loop's slew, settling and T8 edge are behavioural. How much
  VCTRL has left to travel when the flags pass in `dll_top` is not known, and `dll_top` does not lock at
  a reduced corner yet. The #554 archive lacks VCTRL extrema for the final 950 ps.
  The historical deadlines assume lock persisted through that gap. New runs check the last
  64 periods through the stop as well as the completed input cycles.
- **Three corners, typical passives, no mismatch, no extraction, one bias per corner, 1 GHz.**
- **The switch's injection is not sized.**

## Not decided here

- **The ff result.** At ff `STILL` was back 49.6 ns after the window ended, which by estimate would
  have met the deadline. `LOCK` stayed low because `s2_n` kept crossing VDD/2 every cycle with the loop
  at a delay of 1004.25 ps, inside the predicate's ±20 ps. The separate #556 sweep
  ([0034](0034-lock-detector-phase-window-centre.md)) found the ff early boundary between
  +3 and +4 ps with a 100 ps REF edge and a linear 30 ps TAPN edge on the #545 detector.
  Its stimulus and detector differ from this mixed loop, so that bracket cannot establish
  the boundary here. The bypass depends on `s2_n` and cannot correct the phase window.
- The start-up state of `LOCK` (#545), the trip spread (#323) and the bias dependence of the ramp
  release (#542).
