# sim/cp-currents

This bench exercises the charge pump and its bias at the three reduced PVT
corners in `sim/corners.json`. On a batch-submit worker, run the DUT and the
disconnected-UP control separately. Each command checks the schematic exports,
stages an independent copy of the deck, and submits one three-unit request.

```sh
sim/cp-currents/run.sh
sim/cp-currents/run.sh --up-open
```

The DUT run exits 0 on a pass or 6 on a failed criterion. The control removes
`XLEGP` from the staged deck. It exits 0 only if a complete run reports a
K7 UP failure at every corner. Both commands keep the actual circuit verdict
in `record.md`. A missing prerequisite exits 3. Append `--dry-run` to
validate the request without submitting it. The runner prints the temporary
directory containing the staged dry run. Set `CPI_RESULTS_DIR` to a fresh
path to choose the output location for either a dry run or a live run.

K1–K6 cover source and sink currents, mismatch, idle leakage, bounded step,
dump-buffer tracking and completeness. K4 uses the 1 GHz envelopes of one
1x delay-sanity run pinned in `run.sh` (override with `CPI_DELAY_RUN`) and
the nominal 1 pF loop capacitor of decision 0008. Each run copies the
envelopes into `delay-sanity/`.

For K7, the record gives isolated-pulse charge versus half-supply width,
the steady-current reference, the fitted gain and its extrapolated charge
intercept. The bench integrates the tail from +4 to +17 ns after each
isolated event starts and subtracts the idle charge for those 13 ns. It
uses the midpoint of the output-current range from 25–35 ns, with both
pins low and before the first drive. K3 uses its historical post-DN
leakage window. The record gives the idle range, its contribution to
tail-charge uncertainty, and the late current extrema. Tail magnitude
must fit within 20 ps of steady leg current (the weaker leg for
simultaneous pulses) over the full observed idle range. K7 fits UP and DN
charge through +4 ns and again through +17 ns. Both fits must pass.

For K8, both pins switch at 1 GHz with VOUT clamped to 0.6 V. For each
representative overlap (88, 131, 200 and 208 ps), the bench extends DN by
20 ps, drives equal widths, then extends UP by 20 ps. The falling edges
coincide. Each offset runs for 64 periods. The record reports the range of
signed charge integrated over cycles 32 and 61–64. K8 checks settling, the
equal-width charge allowance and whether the two offsets bracket zero in the
correcting direction. [Decision 0025](../../spec/decisions/0025-charge-pump-pulse-charge.md)

## Decision 0025 grade (simulated)

- [`20261228T204818Z`](results/20261228T204818Z/record.md), DUT: **FAIL**, complete
  at tt, ss and ff; **the record to cite**. K1–K6 pass with the pinned 1x delay
  line. K7 UP fails at every corner; K7 DN fails at ss, and at tt through +17 ns
  only. K8 fails at every overlap at tt and ss (the +20 ps UP extension still
  gives negative net charge) and at 88 ps at ff (unsettled cycle charge).
  Tail charge and late current are within limits.
- [`20261228T204828Z-up-open`](results/20261228T204828Z-up-open/record.md),
  disconnected-UP control: `UP-open negative control: DETECTED`.

## Earlier simulated runs

- `20261105T125658Z` first run (killed client re-attached to its remote job; the 16 ns charge
  windows hit an unexplained current sample near the window end).
- `20261105T125926Z` adds min/max current measurements over the charge windows.
- `20261105T130112Z` the charge windows shortened to 5 ns. The charge
  columns are still not a usable result (see its note); K1-K5 are identical in all three runs.

- `20261106T182524Z` after the issue #62 redraw (`cp_bias` MR 2.2u/4u, unity-gain `cp_dumpbuf`) and a
  stimulus fix (`Bup`/`Bdn` `pwl()` lists now end with an explicit `400n,0` point: ngspice extrapolates
  the last slope, which drove UP/DN to about -175 V after the charge pulses); predates decision 0025.
  K1–K6 passed at all three corners with the pinned 1x delay line. The 4x cell
  selected for `dll_top` gives K4 = 0.1073 at ff on the finer 1 GHz sweep,
  above the 0.1 limit. [4x bounded-step re-grade](../../spec/decisions/0020-delay-tap-two-stage-widened-starving-devices.md#bounded-step-re-grade-for-the-4x-cell)

Outcome of the first three runs: K1 and K5 failed; the cause and the redraw are in `spec/decisions/0012-cp-bias-currents-below-bounded-step-assumption.md`.
