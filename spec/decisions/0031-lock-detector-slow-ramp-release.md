# 0031 — `vmov_cmp` takes a resistor-defined threshold and a longer filter; `LOCK` qualifies over 64 cycles

- **Status**: proposed — issue #539. Relaxes no `spec/` row and redefines nothing in row 12: the lock
  predicate, its 128-cycle timing and the 20 fF `LOCK` load are untouched.
- **Date**: 2026-12-31
- **Decided by**: Builder agent, issue #539
- **Consumes**: [0019](0019-vmov-cmp-replica-threshold.md) and the #320 slow-ramp probe
  `sim/lock-detector-smoke/results/20261205T162028Z-rampprobe/`
- **Supersedes**: 0019's choice of threshold mechanism and filter. 0019's balanced pairs and replica
  readers are kept.

## Problem

`vmov_cmp` compared VCTRL with a copy through a low-pass of about 10 ns, so a ramp of ±6 mV per 64
cycles presented only 0.64–0.82 mV and `LOCK` never released (#320).

## Why a slower filter alone is not enough

A linear ramp appears at the comparator as slope × τ, so τ must be of the order of the 64-cycle window
for a 6 mV ramp to exceed a threshold that a 3 mV step and a 4 mV ramp do not. That leaves a narrow
band for the threshold. The 0019 sensor's trip point came from a current ratio divided by the reader's
gain; in exploratory DC sweeps (local, typical devices, not archived as evidence) it moved by about a
factor of two between VCTRL = 0.6 and 1.0 V and between corners. That spread does not fit in the band.

## Decision

1. **Threshold as a resistor drop.** Each follower gets two equal rppd resistors between its source and
   its current sink. The filtered copy (middle tap of follower B) is compared with the taps above and
   below the middle of follower A. The readers are made ratio-1 (2 µm sense against 2 µm replica) so
   they trip at equal OTA inputs; the threshold is I × R referred through the follower gain.
2. **Vgs-referenced sink current.** A resistor from VDD into a plain diode made I follow the supply.
   The bias takes an NMOS Vgs across a resistor instead and mirrors it into the sinks.
3. **Longer filter.** The MIM goes from 20 × 20 µm to 34 × 34 µm; the 5 × rppd resistor chain is
   unchanged.
4. **Qualify over 64 cycles, not 128.** The ripple counter drops from 8 to 7 stages. After a ramp ends
   the filtered copy needs time to catch up, and a 128-cycle count would leave no time for that inside
   row 12's 128-cycle re-assertion bound. 64 cycles is the predicate's own window.

Sizes were chosen by exploratory sensor-only transients (local, not archived), then verified on the full
detector in `sim/lock-detector-smoke/results/` (see the #539 records).

## Costs and limits

- **Bias dependence remains.** The ramp criteria are verified at 0.600 V only. At 0.895 V, ±6 mV
  ramps release at ss and are still missed at tt and ff (the `…-ramp0895` record). The trip threshold
  has not been bracketed at any bias, so the size of the shift is not established. The ±3 mV steps at
  1.000 V show a hold point only. Row 12 applies at whatever voltage the loop locks at, so this is open
  (#346).
- **The margins are narrow.** The band between "holds a 4 mV ramp at ss" and "releases a 6 mV ramp at
  ff" is a few percent of τ or of the threshold. Local mismatch, resistor and capacitor corners and
  extraction are not covered here (#323) and can be expected to exceed it.
- **Fast steps.** A step appears at its full size and decays with τ. The sensor holds ±3 mV. The older
  "drops at ±5 mV" bracket (0019) is no longer established: sensor-only exploration saw ±6 mV dropped at
  all three corners, and 5 mV was not swept.
- **Frequency.** τ and the counter are not scaled. The filter lag of a sustained ramp of A per 64
  cycles approaches A·f_REF·τ/64. At 500 MHz the same A therefore gives half the lag, and the A needed
  to reach a fixed trip threshold approximately doubles (in mV per 64 cycles). This is a first-order
  prediction: 500 MHz was not simulated, and rows at other frequencies are not verified.
- **Current and area** increase (bias branches, larger followers, larger capacitor). Not optimised.
- **Layout is stale.** `layout/vmov_cmp`, `layout/lock_detector` and `layout/dll_top` draw the previous
  circuit. The `dll_top` LVS citation is withdrawn from the manifest until they are redrawn.
