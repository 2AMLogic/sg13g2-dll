# 0033 — `vmov_cmp`'s filtered copy should track VCTRL until the phase flags pass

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

The #554 probe puts the committed `lock_detector` in a behavioural loop at 1 GHz and sends VCTRL
from the VDD rail to lock (simulated, mixed model, three reduced corners; a diagnostic, not a graded
result). After the re-enable, `LOCK` rises 4.4 ns (tt) and 16.2 ns (ss) after the deadline that row 12
sets, 128 cycles after the first sustained qualifying window. From power-up in the same run it is
63.4 and 97.2 ns late. At ff it never rises, for a different reason (see "Not decided here").
The detector in that run is the export from before #545 (sha256 `ee52940f…`), in which the clear
input of the phase flop `XS1` is tied to VDD. The current one drives it from `active`, and #557's
re-run has to use that start-up circuit.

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

Stop the filtered copy from recording the excursion, instead of waiting for it to forget.

1. **A bypass across the filter resistors.** In `vmov_cmp`, add a switch between `vsb0` and `vsb`,
   across `XRL1` to `XRL5`. Closing it bypasses the resistors. Zero lag is an idealization. Even
   with an ideal switch, `XMFB` and `XMSB` need time to charge or discharge `XCL`.
2. **Closed while a phase flag fails.** `lock_detector` closes the switch whenever `s1` or `s2_n`
   is low and opens it when both are high.
3. **Nothing else changes.** With the switch open the sensor is the 0031 sensor in steady state: same
   tap drops, same filter, same 64-cycle count. Just after it opens, `XCL` starts from a different
   charge than 0031's probes gave it, so the response to a ramp that begins at the opening is not shown.

While a phase flag is low, `bad` is already high (`bad = nand3(s1, s2_n, still)`), so `STILL` is not
consulted then and the bypass removes no release path. Release on VCTRL movement while both flags
pass is the 0031 behaviour, unchanged.

### What it should do to the timing (first-order estimates, not simulated)

In #554 the midpoint of the VCTRL extrema in the cycle when both flags settled was 6.5 mV above
final at tt and 22.1 mV above final at ss. This remaining travel estimates the lag carried into
qualification assuming perfect tracking until the switch opens. The actual lag is `vsa − vsb`.
With the fitted poles, 126 ns absorbs about 41 mV at tt and 26 mV at ss from the moment VCTRL
goes quiet. The ss estimate leaves little room for residual lag, switch injection or differences
between this loop model and `dll_top`. Acceptance requires a re-run.

### What the implementing change has to show

- `sim/lock-assert` re-run on the changed netlist: `LOCK` rises before the exact deadline after the
  re-enable and after power-up, at every corner where the phase flags settle.
- The 0031 criteria re-run unchanged (`sim/lock-detector-smoke` ramp, step and hold probes), plus a
  ramp that begins as the switch opens.
- Record residual `vsa − vsb` at each opening and the step on `vsb` relative to the tap drop of
  3.5 to 4.2 mV. Compare the lag when VCTRL goes quiet with the estimated allowance, especially
  the 26 mV at ss. Near the edge of the phase window `s2_n` made 33 (tt) and 20 (ss) excursions
  across VDD/2 before it settled, so the switch will open more than once per acquisition.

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

- One switch, one gate and one new pin on `vmov_cmp`, and a redraw of `vmov_cmp` and `lock_detector`
  (which #553 already has open).
- **The evidence is a mixed model.** The loop's slew, settling and T8 edge are behavioural. How much
  VCTRL has left to travel when the flags pass in `dll_top` is not known, and `dll_top` does not lock at
  a reduced corner yet.
- **Three corners, typical passives, no mismatch, no extraction, one bias per corner, 1 GHz.**
- **The switch's injection is not sized.**

## Not decided here

- **The ff result.** At ff `STILL` was back 49.6 ns after the window ended, which by estimate would
  have met the deadline. `LOCK` stayed low because `s2_n` kept crossing VDD/2 every cycle with the loop
  at a delay of 1004.25 ps, inside the predicate's ±20 ps. That is a question about the detector's
  phase window with a 100 ps input edge, it needs its own probe (#556), and the bypass does not
  address it.
  The bypass control also depends on `s2_n`, so that question comes first at ff.
- The start-up state of `LOCK` (#545), the trip spread (#323) and the bias dependence of the ramp
  release (#542).
