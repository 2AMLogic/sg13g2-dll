# 0027 — Slow-corner rest states at 1 GHz: cause, and the front-detector candidate needs further work

- **Status**: proposed — issue #481. Relaxes no `spec/` row, changes no `design/` cell and accepts no coverage limit.
- **Date**: 2026-12-30
- **Decided by**: Builder agent, issue #481
- **Consumes**: [0005](0005-false-lock-exclusion.md) part 3; [0008](0008-false-lock-argument.md); [0018](0018-win-det-taph-sampler-dffr-fast.md); [0022](0022-no-delay-cell-candidate-closes-the-ss-range.md)
- **Evidence**: the [rest-state experiment](../../sim/dll-top-smoke/results/20261229T224900Z-rest-ss/record.md) and the [independent 2 µs starts with pump step refinement](../../sim/dll-top-smoke/results/20261230T062000Z-rest-ss-starts/record.md). Schematic simulations, MOS ss / 1.080 V / 125 °C, 1 GHz, nominal devices. Simulated, never measured; no row is graded.

## Findings

1. From the rail, power-up, enable and late-clock starts the loaded loop
   settles at a delay of 1.3137 ns and VCTRL of 0.7187 V with k−1 pairing.
   The re-enable start approaches the same point and is still settling at 2 µs (final 200 ns:
   1.3131 ns, 0.7191 V). From midrange it holds 2.1767 ns, 0.5360 V, pairing k−2, and the supervisor never fires.
2. Observed: at both rest points the loop-capacitor charge is near zero
   (below 0.001 fC per four cycles) with UP wider than DN. Inferred: the pump's
   net charge cancels there. Other branches share VCTRL (including the
   supervisor reset transistor) and no pump-branch integral is resolved at
   either rest. At high
   VCTRL the dump-dependent steering charge reverses the sign that 0008 takes
   from the pulse widths. The sign of replayed charge just above the upper rest
   stays below integration sensitivity.
3. The first REF edge after release is admitted at several releases
   (power-up, rail start, timeout, late clock), against 0008's mask
   requirement. The candidate does not change this.

## Disposition

**The front detector (T2 sampling T5 and T7) needs further work. It does not
advance to `design/`.** What it has shown at this corner is two detector-triggered
resets above 2 T, in the controls of the earlier experiment. In the 224 ns
control RST rises at 201.437 ns after a 2.127 ns launch; a legacy OVER reset
follows at 208.724 ns, and the last traced delay is 1.163 ns. In the 435 ns
control RST rises at 148.427 ns after a 2.128 ns launch; that run later applies
forced presets. Neither shows an uninterrupted return from the detector's reset
to the 1.31 ns rest, and LOCK stays low in both.
In the 2 µs runs it caused one reset, at 18.4 ns of the max-rail start while the
line was still flushing, at a delay that cannot be traced. That reset preempts
the baseline's timeout reset. None of those runs tests recovery: the midrange
start happened to begin with the legacy OVER latch set.

Before it can advance it needs:

- the range of delays over which the T5/T7 pattern asserts, and its behaviour
  at the other corners, including no assertion below 1.5 T;
- a midrange start that begins with RST low, so that recovery is the detector's;
- a determination of whether the start-up reset in the max-rail run is
  wanted, and a measurement of the timeout pulse at ss with the candidate;
- the first-edge mask resolved, since every added reset path releases through it.

## Consequence for row 8

Row 8 stays open at this corner. No start reaches one period. The line cannot
reach it here (0022, #357). Independently, the production midrange start holds
a launch-to-T8 delay of 2.1767 T with k−2 pairing and no supervisor reset. The above-2 T gap is
**not** accepted as a limit; that would need an operator decision. Uncertainty
remains on detector coverage, the mask, the ss timeout pulse with the candidate,
and its start-up reset. The pump's VCTRL-dependent net charge requires a separate
check of 0008's corrective sign using converged pump-terminal integrals at the
observed rest voltages, 0.5360 V and 0.7187 V. [Decision 0025](0025-charge-pump-pulse-charge.md)
holds VOUT at 0.6 V for its pulse-width tests.
