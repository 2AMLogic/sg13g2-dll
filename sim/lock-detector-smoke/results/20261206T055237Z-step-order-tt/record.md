# 4 mV step order at 0.600 V, before and after #340

**Simulated diagnostic, tt / 1.200 V / 27 °C.** The revised sensor pulled `STILL` below 1 % of
the rail and cleared unloaded `good` on all eight 4 mV edges. The earlier sensor swung partway on
all eight and cleared `good` on the first outward +4 mV edge in each quartet.

## Paired observations

Both circuits share one VCTRL source. The first four 4 mV edges start at 500–800 ns and the repeat
at 1700–2000 ns. Eight intervening edges at 5 and 8 mV drop both sensors. Each table cell gives
the early and late readings for the same starting and ending voltages. Minima include the interval
1–60 ns after edge onset. Negative minima are the simulated undershoot.

| VCTRL edge (V) | Early / late edge | Pre-#340 `STILL` min (V) | Pre-#340 `good` min (V) | #340 `STILL` min (mV) | #340 `good` min (mV) |
|---|---|---:|---:|---:|---:|
| 0.600 → 0.604 | s05 / s17 | 0.3590 / 0.1800 | -0.0098 / -0.0112 | 1.0503 / 0.7163 | -10.8595 / -11.9136 |
| 0.604 → 0.600 | s06 / s18 | 1.0182 / 1.0183 | 1.2000 / 1.2000 | 1.1512 / 1.1524 | -13.6904 / -13.6176 |
| 0.600 → 0.596 | s07 / s19 | 1.0581 / 1.0581 | 1.2000 / 1.2000 | 1.8136 / 1.8136 | -13.7049 / -13.7050 |
| 0.596 → 0.600 | s08 / s20 | 0.9757 / 0.9757 | 1.2000 / 1.2000 | 4.8719 / 4.8719 | -11.1629 / -11.1629 |

For the old sensor, moving the outward +4 mV edge later reduced its minimum from 29.9 % to
15.0 % of the rail at the **same 0.600 V start**. Its +4 mV return from 0.596 V reached 81.3 %
in both positions. One nanosecond before the outward edges the filtered follower `vsb` was
120.130 and 120.123 mV respectively. The rounded digital output had recovered to 1.200 V in
both cases. Step history changes the observed depth even at a fixed start. These samples leave
the device-level cause unresolved.

At 3 mV all four edges held both sensors above 99 % of the rail. At 5 and 8 mV every edge
dropped both below 1 %. Both 20 fF outputs recovered to 1.200 V at all twenty 95 ns samples.
The original five-bias sequence sampled the earlier sensor only. The #340 fleet run sampled
3, 5 and 8 mV at all three corners and omitted 4 mV. This paired run covers the missing rung
at tt. The corresponding #340 response at ss and ff, the higher biases and the loaded counter
remain open. [Original five-bias run](../20261205T145942Z-biasstep/record.md)
and [#340 control, job `klt-sim-a1bde95a1698`](../20261205T155120Z-stepprobe/record.md).

## Stimulus and provenance

- The deck starts with the #340 netlist (`1ee0e3e6…`). It includes the `vmov_cmp` subcircuit from
  the pre-#340 netlist (`5bb219ec…` at `b0f5060`), renamed `vmov_cmp_pre340`. Both use the same gate
  definitions. Each revision has one sensor driving 20 fF and a second driving an enabled `XGN`,
  with `XGI` and the latch-reset inverter loading its output as in the five-bias probe.
- Rungs in time order are **3, 4, 5, 8, 4 mV**. Each goes up from centre, back to centre, down
  from centre and back again. The edges last 200 ps, spaced 100 ns apart. The transient runs for
  2100 ns at a 20 ps output step. A clear requires `good` to reach 10 % of the rail or lower.
- Both revisions ran in one local simulation with klt `0.9.2.dev111+g978f7464fae1` and ngspice 47
  (executable SHA-256 `ac0358a1…`). The five-bias and #340 fleet envelopes record `39ca1adb…`,
  and the November reference records `e12148ba…`. The local unit ran in 147.3 s with typical devices,
  `mos_tt`, `res_typ`, `cap_typ` and mismatch disabled. All 138 readings completed with zero diagnostics.
- The four OSDI hashes and the source MOS library hash (`03d50584…`) match the #340 fleet envelope.
  The fleet runner reports `07f15f24…` for the staged library and marks the source-to-runner comparison
  `not_comparable` (`models_staged`). On the recording host a full system temporary directory required
  redirecting ngspice's anonymous temporary files to workspace storage.
- Deck SHA-256 is `ff2d05c12f850862a2a9ef654d18e3f53d8ad6975d69f1345189d2cee6274db6`.
  The envelope records every value in volts, the simulator build, PDK revision and model hashes.
  The request uses the bench's portable OSDI path placeholder.
  [Deck](decks/step_order.spice) · [Request](requests/step_order.request.json) ·
  [Envelope](step_order.envelope.json) · [Generated corner deck](artifacts/step_order/mos_tt_1p200V_27C/corner.cir).

To replay from the repository root with the pinned PDK and compiled OSDI models, stage a fresh
directory and submit the single nominal unit.

```bash
(
  set -e
  source sim/harness/preflight.sh
  sim_preflight
  probe=sim/lock-detector-smoke/results/20261206T055237Z-step-order-tt
  run=$(mktemp -d)/step-order
  sim_stage_inputs "$probe" "$run" requests
  sim_submit "$run" step_order "$run/requests/step_order.request.json" --backend local
)
```
