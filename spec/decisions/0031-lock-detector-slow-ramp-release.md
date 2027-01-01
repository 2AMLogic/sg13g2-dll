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

## Why the threshold and filter were changed together

A linear ramp appears at the comparator as slope × τ, so τ must be of the order of the 64-cycle window
for a 6 mV ramp to exceed a threshold that a 3 mV step and a 4 mV ramp do not. That leaves a narrow
band for the threshold. The 0019 sensor's trip point came from a current ratio divided by the reader's
gain, which leaves it exposed to bias and corner. Exploratory DC sweeps suggested a large spread, but
they are not archived, and no filter-only variant was compared on the full detector. So this record does
not establish that a longer filter alone cannot work. The #320 probe establishes only that the previous
filter missed the ramp. The combined change below was selected, and what it demonstrates is what the
#539 records show.

## Decision

1. **Threshold as a resistor drop.** Each follower gets two equal rppd resistors between its source and
   its current sink. The filtered copy (middle tap of follower B) is compared with the taps above and
   below the middle of follower A. The readers are made ratio-1 (2 µm sense against 2 µm replica),
   so equal OTA inputs are the nominal trip point (drain voltages and the load inverter's trip are not
   matched). To first order the input-referred threshold is I × R divided by the follower gain.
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
  ramps release at ss and are still missed at tt and ff (the `…-ramp0895` record). A threshold that
  rises with VCTRL is the inferred cause; the probes do not separate it from OTA offset or reader trip
  point, and the trip threshold has not been bracketed at any bias. The ±3 mV steps at 1.000 V show a
  hold point only. Row 12 applies at whatever voltage the loop locks at, so this was left open
  (#542). [Decision 0035](0035-vmov-cmp-bias-flat-threshold.md) measures the cause and changes the
  sink and the readers; its records supersede this bullet.
- **The margin is unmeasured.** At 0.600 V the detector holds ±4 mV ramps and releases ±6 mV ramps.
  Neither τ nor the trip threshold was swept to failure, so the tolerance to passive variation, local
  mismatch and extraction is unknown (#323).
- **`LOCK` can start high.** At ff and 0.895 V, `LOCK` starts high and falls at 0.915 ns, before any
  qualifying window exists (`…-rampfix` and `…-ramp0895` records). Row 12's start-state grading in the
  row 8 runs has to cover it.
- **Fast steps.** A step appears at its full size and decays with τ. The sensor holds ±3 mV. The older
  "drops at ±5 mV" bracket (0019) is no longer established: sensor-only exploration saw ±6 mV dropped at
  all three corners, and 5 mV was not swept.
- **Frequency.** τ and the counter are not scaled. The filter lag of a sustained ramp of A per 64
  cycles approaches A·f_REF·τ/64. At 500 MHz the same A therefore gives half the lag, and the A needed
  to reach a fixed trip threshold approximately doubles (in mV per 64 cycles). This is a first-order
  prediction: 500 MHz was not simulated, and rows at other frequencies are not verified.
- **Supply current is open; some devices grew.** The new bias branches draw current, but the follower
  sinks also changed and a counter stage was removed, and the #539 records do not measure supply
  current. The direction and size of the net change are not established. The followers and the MIM
  capacitor are larger. The redrawn `lock_detector` GDS bounding box is
  873.13 × 44.52 µm (previously 884.80 × 45.14 µm).
- **Layout verification (#543).** The [sensor and seven-stage lock detector](../../layout/README.md#lock-detector-coverage)
  pass curated DRC and match their schematic exports. The curated deck leaves the resistors' SalBlock
  and PolyRes masks unchecked. The [top-level assembly](../../layout/README.md#dll_top-assembly-issue-367)
  also passes curated DRC. Its LVS match and supply ERC report restored signoff items 4 and 11.
  The #545 start-up clear temporarily invalidated both grades. The
  [#553 redraw](../../layout/runs/20270101T091243Z/record.md) restored them with the clear
  included and brought the detector to 920.45 × 44.52 µm.
