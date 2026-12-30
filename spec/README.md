# spec

| File | Content |
|---|---|
| [`target-spec.md`](target-spec.md) | One row per parameter: min/typ/max, grading condition, corner set |
| [`decisions/0001-spec-ratification.md`](decisions/0001-spec-ratification.md) | Ratifies the spec; device flavor and rail; the lock predicate; jitter method |
| [`decisions/0002-consumer-requirements-aib.md`](decisions/0002-consumer-requirements-aib.md) | Dispositions of the `sg13g2-aib` consumer requirements G1–G5 (input to ratification; proposed) |
| [`decisions/0003-sim-harness-reuse.md`](decisions/0003-sim-harness-reuse.md) | Sim grid harness kept thin; no stamped copies (recorded, decides no spec number) |
| [`decisions/0004-delay-cell-topology.md`](decisions/0004-delay-cell-topology.md) | Delay-cell topology, proven at the 500 MHz fallback before 1 GHz |
| [`decisions/0005-false-lock-exclusion.md`](decisions/0005-false-lock-exclusion.md) | Harmonic-lock exclusion mechanism and the false-lock criterion |
| [`decisions/0006-pfd-cp-reuse.md`](decisions/0006-pfd-cp-reuse.md) | Adopt-or-keep for `sg13g2-pll`'s PFD and charge pump; `klt` array capability |
| [`decisions/0007-rail-1p2v-thin-oxide.md`](decisions/0007-rail-1p2v-thin-oxide.md) | Operator ruling 2026-10-20: rail to 1.2 V thin-oxide; 0002 reconciliation (G1, G2, G4, G5); 20 fF tap load; review calls D/E/G folded in |
| [`decisions/0008-false-lock-argument.md`](decisions/0008-false-lock-argument.md) | False-lock argument for the PFD/charge-pump polarity and edge pairing, and the PFD redraw; reasoned, not simulated (proposed) |
| [`decisions/0009-ratification-of-target-spec.md`](decisions/0009-ratification-of-target-spec.md) | Two-key ratification path for `target-spec.md`; ratified only by the operator merging its PR (proposed) |
| [`decisions/0010-delay-tap-one-stage-fallback.md`](decisions/0010-delay-tap-one-stage-fallback.md) | Two stages per tap does not reach 1 GHz at ss (1x cell); proposed one stage per tap; simulated. **Rejected** by 0020 (operator ruling 2026-12-06) |
| [`decisions/0011-pfd-reset-path-too-slow-at-1ghz.md`](decisions/0011-pfd-reset-path-too-slow-at-1ghz.md) | PFD fit gate fails at 1 GHz (reset pulse too wide); `pfd` stays `adopting`; simulated (proposed) |
| [`decisions/0012-cp-bias-currents-below-bounded-step-assumption.md`](decisions/0012-cp-bias-currents-below-bounded-step-assumption.md) | Charge pump delivers 2-6 uA, not the assumed 20 uA; `cp` stays `adopting`; simulated (proposed) |
| [`decisions/0013-consumer-requirements-aib-recompare.md`](decisions/0013-consumer-requirements-aib-recompare.md) | `sg13g2-aib` requirements re-compared with the columns corrected (consumer target = this spec's fallback); dispositions of the 250 MHz point, row 3's fallback phase count and row 6's fallback jitter limit, plus a dated correction to 0002's jitter fit; changes no row (proposed) |
| [`decisions/0014-row-6-noise-method.md`](decisions/0014-row-6-noise-method.md) | Row 6 noise method: one thermal `trnoise` equivalent per delay stage, calibrated per deck, validated on a known case (proposed) |
| [`decisions/0015-pfd-buffered-lane-output.md`](decisions/0015-pfd-buffered-lane-output.md) | PFD latch output moves behind a driver (`srlatch_buf`); the latch family and the gate are unchanged (proposed) |
| [`decisions/0016-ctl-1g-rest-states.md`](decisions/0016-ctl-1g-rest-states.md) | The sibling-polarity `ctl_1g` control has two dead rest states; 0008/0011 named one (proposed) |
| [`decisions/0017-row-4-monte-carlo-limit-commit-later.md`](decisions/0017-row-4-monte-carlo-limit-commit-later.md) | Commit to a Monte Carlo phase-spacing limit on row 4, value set later by a record once a post-layout locked-loop result exists; sets no number, edits no row; auto-selected, not an operator ruling (proposed) |
| [`decisions/0018-win-det-taph-sampler-dffr-fast.md`](decisions/0018-win-det-taph-sampler-dffr-fast.md) | Local `dffr_fast` for the `win_det` TAPH sampler. In simulation the ss falling-TAPH setup bracket moves from (100, 110] to (70, 80] ps. The supervisor releases RST at 0.8 T and asserts it at 1.8 T at ss and tt. A separate ss probe shows a false reset at 0.9 T (proposed). |
| [`decisions/0019-vmov-cmp-replica-threshold.md`](decisions/0019-vmov-cmp-replica-threshold.md) | `vmov_cmp` threshold comes from a replica-referenced stage, not a width trim and an inverter trip; quiet window now encloses the smoke band at tt/ss/ff; at the sampled biases above 0.600 V the 4 mV steps drop at tt and ff, with the same ss response (#276, pre-#340 circuit); #346 tracks the five-bias repeat (proposed) |
| [`decisions/0020-delay-tap-two-stage-widened-starving-devices.md`](decisions/0020-delay-tap-two-stage-widened-starving-devices.md) | The operator selected two stages per tap with the four starving devices widened 4x (candidate B) and rejected 0010 on 2026-12-06. The assembled line misses the delay range at ss and the 4x cell fails the bounded-step check at ff (proposed). |
| [`decisions/0021-delay-line-pmos-head-bias.md`](decisions/0021-delay-line-pmos-head-bias.md) | `vbp_gen` generates the delay line’s PMOS-head bias on chip as `VDD − VCTRL` (proposed). |
| [`decisions/0022-no-delay-cell-candidate-closes-the-ss-range.md`](decisions/0022-no-delay-cell-candidate-closes-the-ss-range.md) | Every tested sizing of the 0020 delay cell misses the 0.833 ns minimum-delay target at ss. The choice returns to the operator (proposed). |
| [`decisions/0023-supervisor-near-lock-bound.md`](decisions/0023-supervisor-near-lock-bound.md) | Proposed ideal-tap bound for the slow-corner near-lock false reset, and its observed effect on real-line acquisition from the row-8 starts at ss, tt and ff: OVER asserts below one period at tt and ff, and none of the 14 completed starts acquired lock (proposed). |
| [`decisions/0025-charge-pump-pulse-charge.md`](decisions/0025-charge-pump-pulse-charge.md) | Criteria for pulse-width gain, extrapolated charge intercept, periodic charge balance, late charge and late current at the charge pump (proposed). |
| [`decisions/0026-real-tap-reset-region-ttff.md`](decisions/0026-real-tap-reset-region-ttff.md) | With the real line, OVER resets delays below one period at tt and ff because T4 carries half the line's input offset (69 ps at tt) and the `b_up` sampler needs more lead than that leaves at the tt minimum delay. Accepted limit of the current supervisor; rows 2 and 8 cannot pass at tt or ff at 1 GHz until the predicate or its sampling point changes (proposed). |
| [`decisions/0027-ss-rest-states-front-detector-disposition.md`](decisions/0027-ss-rest-states-front-detector-disposition.md) | At ss the filter charge is near zero at both rest states. Pump cancellation remains an inference. The baseline midrange delay holds at 2.1767 T from launch with k−2 pairing and no supervisor reset. The T2/T5/T7 detector candidate needs further work, and no coverage limit is accepted (proposed). |
| [`decisions/0028-one-stage-candidate-not-selected.md`](decisions/0028-one-stage-candidate-not-selected.md) | The one-stage candidate passes the #357 fast and in-margin 1 ns checks at ss, tt and ff. No sample exceeds the 1.25 ns slow endpoint, which the grid leaves unresolved at all three corners, and tap steps alternate at tt and ff. The choice returns to the operator (proposed). |

Machine-readable corner set: [`../sim/corners.json`](../sim/corners.json)
(schema 1, consumed by `../sim/harness/gridspec.py`).

Ratification is a human-reviewed merge of 0001. Until that merge every
record is `proposed`. A ratified row is relaxed only by a new decision record.
