# Independent nominal ss rest-state starts, baseline and detector candidate

**No start acquires one period, with or without the detector candidate, and LOCK
stays low in every usable run.** In the baseline, five starts (s1, s2, s5a, s5b,
s5d, and the s4a alias of s1) end at 1.3137 ns and VCTRL 0.7187 V with the
expected k−1 pairing. The re-enable start (s5c) is approaching the same point
but is still settling: its final 200 ns average 1.3131 ns and 0.7191 V, and its
last complete launch reads 1.31342 ns at 0.71888 V. The midrange start stays at 2.1767 ns and 0.5360 V with k−2 pairing
for 2 µs, and the supervisor never fires. The candidate adds one reset, during
the start-up of its max-rail run.

Schematic simulations, never measured: 1 GHz, MOS ss, typical resistors and
capacitors, 1.080 V, 125 °C, 20 fF tap loads, real taps, 2 µs, 20 ps maximum
step, the 141 row-bench measurements. Reduced-set diagnostics; no row is graded.
This completes the runs owed by the [first 2 µs record](../20261225T192024Z-near-lock-ss/record.md)
and the [rest-state experiment](../20261229T224900Z-rest-ss/record.md).

## Per start

Clipped aliases: s4a (0.5 T preset) is s1, s4b (1.5 T preset) is s3. "Delay"
is the range of uniquely traced REF-to-T8 launch delays. `perr` is the
largest |delay − T| / T over the final 64 cycles (limit 0.02).

| Variant, start | Traced / untraced | Delay (ns) | Final 200 ns: VCTRL (V), delay (ns), UP / DN (ps) | Pairing | `perr` | LOCK max (V/VDD) |
|---|---|---|---|---|---:|---:|
| baseline s1 (s4a) | 1999 / 1 | 1.1755–1.3137 | 0.7187, 1.3137, 424.5 / 187.6 | k−1 | 0.314 | 8e-7 |
| baseline s2 | 1979 / 21 | 1.1596–1.3137 | 0.7187, 1.3137, 424.5 / 187.6 | k−1 | absent | 2e-6 |
| baseline s3 (s4b) | 1998 / 2 | 2.1563–2.2360 | 0.5360, 2.1767, 291.7 / 189.6 | k−2 | 1.177 | 1e-5 |
| baseline s5a | 1999 / 1 | 1.1749–1.3137 | 0.7187, 1.3137, 424.5 / 187.6 | k−1 | 0.314 | 2e-6 |
| baseline s5b | 1999 / 1 | 1.1751–1.3137 | 0.7187, 1.3137, 424.5 / 187.6 | k−1 | 0.314 | 8e-7 |
| baseline s5c | 1999 / 1 | 1.1637–1.3134 | 0.7191, 1.3131, 423.9 / 187.7 (still settling) | k−1, one disable artefact | 0.313 | 2e-6 |
| baseline s5d | 1799 / 1 | 1.1749–1.3137 | 0.7187, 1.3137, 424.5 / 187.6 | k−1 | 0.314 | 2e-6 |
| candidate s1 (s4a) | 1999 / 1 | 1.1750–1.3136 | 0.7186, 1.3136, 424.4 / 187.6 | k−1 | 0.314 | 8e-7 |
| candidate s2 (retry) | 1979 / 21 | 1.1578–1.3136 | 0.7186, 1.3136, 424.4 / 187.6 | k−1 | absent | 2e-6 |
| candidate s3 (s4b) | 1999 / 1 | 1.1616–1.6692 | 0.7186, 1.3136, 424.4 / 187.6 | k−1 | 0.314 | 7e-6 |
| candidate s5a (retry) | 1999 / 1 | 1.1748–1.3136 | 0.7186, 1.3136, 424.4 / 187.6 | k−1 | 0.314 | 2e-6 |
| candidate s5b | 1999 / 1 | 1.1750–1.3136 | 0.7186, 1.3136, 424.4 / 187.6 | k−1 | 0.314 | 2e-6 |
| candidate s5c | 1999 / 1 | 1.1636–1.3133 | 0.7191, 1.3130, 423.8 / 187.7 (still settling) | k−1, one disable artefact | 0.313 | 2e-6 |
| candidate s5d | 1799 / 1 | 1.1748–1.3136 | 0.7186, 1.3136, 424.4 / 187.6 | k−1 | 0.314 | 2e-6 |

**Grades against the proposed row-8 predicate.** All 14 units completed and
every one misses it. Control ripple is within 5 mV (1.4–1.6 mV) and no run parks within 50 mV
of a rail in the final window. There is no lock time, so row 7 is not met. LOCK
never asserts, which is consistent with row 12 for a run that fails row 8.
Both s2 runs are reported `pass` by klt, which is not a lock. Each envelope holds
49 of the 64 ordinal delay values; the missing cards (50–64) leave the optional
aggregate `perr` absent, so klt grades nothing on it. The 49 values pair the
i-th REF rise with the i-th T8 rise and read 18.3137 ns (baseline) or
18.3136 ns (candidate), 17 periods above the traced physical delays. The
tracer's 21 untraced launches are a different count: they include the last
launch at 1999.05 ns, which cannot arrive before the run ends, so 21 does not
count lost start-up output edges. The traced final delay, about 31% above T,
establishes the failure independently. The other units are `fail`, and klt's
exit 3 makes the fleet job state read `failed`.

Cycle tables name the reason for every ambiguous pairing in `pair`, and the
event files list untraced launches. s2 has the most: 21 untraced launches and
resets during the first 24 ns. The long "no unique masked REF" counts in s5b
(202) and s5c (103) are cycles with the loop disabled. s5c has one cycle whose
UP/DN attribution spans the disable: DN rises at 801.77 ns, during disable
(RST rose at 800.275 ns), and stays high through re-enable at 900.79 ns,
100.98 ns in all. VCTRL is held near the
supply by the reset device meanwhile. The candidate shows the same s5c pattern.

## Internal histories, aligned by clock age

Qfilter here and below is a loop-capacitor integral, not a pump-terminal one.
Four-cycle windows starting the given time after each unit's first REF rise
(baseline). Qfilter is the total signed charge into the loop capacitor over the
window. All windows below pair k−1 except s3 (k−2).

| Age (ns) | s1: VCTRL, Qfilter | s2 | s5a | s5d | s3 |
|---:|---|---|---|---|---|
| 30 | 0.976 V, −9.26 fC | 0.999, −12.45 | 0.982, −9.68 | 0.982, −9.68 | 0.5352, +0.086 |
| 50 | 0.937, −6.80 | 0.952, −7.86 | 0.941, −7.04 | 0.941, −7.04 | 0.5358, −0.020 |
| 100 | 0.874, −4.01 | 0.882, −4.32 | 0.876, −4.07 | 0.876, −4.07 | 0.5359, +0.005 |
| 200 | 0.800, −2.13 | 0.805, −2.26 | 0.802, −2.17 | 0.802, −2.17 | 0.5360, +0.001 |
| 500 | 0.729, −0.267 | 0.729, −0.286 | 0.729, −0.273 | 0.729, −0.273 | 0.5360, +0.000 |
| 1600 | 0.7187, −0.000 | 0.7187, −0.000 | 0.7187, −0.000 | 0.7187, −0.000 | 0.5360, 0.000 |

s2 differs only in its start-up (reset, then timeout reset, from the low rail);
after that it follows the same descent. s5a and s5d agree at every window.
s5b is excluded because its clock runs for 200 ns before enable. The full
windows, with UP/DN widths and FB − REFM, are in each `summary.json`.

## Why the two rest points

**Observed.** On the descent, pairing is k−1 and UP is wider than DN, which is
the case [decision 0008](../../../../spec/decisions/0008-false-lock-argument.md)
expects to raise VCTRL. VCTRL falls and the filter loses charge. At the end the
filter charge per four cycles is below 0.001 fC while UP still exceeds DN by
237 ps (1.31 ns) or 102 ps (2.18 ns). This is charge balance on VCTRL, which the
supervisor reset transistor, the delay line and the bias generator share with
the pump and the filter. No integral of the pump's own branch at either rest is
resolved: in the [instrumented loaded run](../20261229T224900Z-rest-ss/record.md#switching-dump-tracking-on-and-off-in-the-loaded-loop)
two integrations of the same four-cycle pump current gave +0.019 and +16.003 fC.

**Pump replay.** The [captured-pin pump replay](../20261229T224900Z-rest-ss/record.md#charge-at-the-pump-pins)
was rerun over the same continuous capture at three maximum steps. Total charge
in fC, positive into VCTRL:

| Window (ns), VOUT | observed, 1 / 0.5 / 0.25 ps | tracking dump, 0.25 ps | VOUT −120 mV, 0.25 ps |
|---|---|---:|---:|
| 68–72, 0.536 V | +0.020 / +0.020 / +0.026 | +0.463 | +0.501 |
| 211–215, 0.536 V | +0.255 / +0.255 / +0.261 | +0.736 | +0.741 |
| 284–288, 0.935 V | −8.204 / −8.204 / −8.204 | +0.666 | −1.844 |
| 377–381, 0.721 V | −0.002 / −0.001 / +0.000 | +3.213 | +2.266 |
| 419–423, 0.705 V | +0.646 / +0.648 / +0.648 | +3.785 | +2.888 |

Over all 45 charge integrals the 1 ps and 0.25 ps values differ by at most
0.0071 fC. The signs of all windows but 377–381 ns are resolved against that.
The 68–72 ns value is only about three times the spread. **The sign at 377–381 ns
is not resolved**: its magnitude is below the integration sensitivity.

**Inference.** The downward motion at high VCTRL comes from the dump-dependent
steering charge: with the same pins, forcing the dump node to track VOUT turns
−8.204 fC into +0.666 fC. That sign reversal is resolved on the replayed
trajectory. It is a further inference, not an observation, that the pump's net
charge cancels at both rests despite unequal pulses, so that the other VCTRL
branches carry no net charge there. The k−1 pairing is the one 0008 assumes, so
pairing does not explain the motion on the upper branch; the assumption that
fails is that a wider UP means positive net charge. At 2.18 ns the k−2 pairing
is why the PFD sees only a small error (FB − REFM = 62 ps), and the inferred
near-cancellation in the pump then holds it. The replayed pins come from the earlier
disturbance capture, not from these independent runs, and the charge exactly at
either rest is not resolved by it.

The sibling PLL's [RECORD-006](https://github.com/2AMLogic/sg13g2-pll/blob/f61c67c6f7814e79c0985609d28b9740d2c42253/sim/sg13cmos5l-closed-loop-lock/records/RECORD-006-cp-dynamic-charge-term-diagnostic.md#open-loop-charge-per-pulse-bench-up-only-dn-only-overlap-and-off-state-checks)
isolated the same shared-`sw` steering mechanism with a width sweep of ideal
pulse pairs. At 3.3 V supply and fixed VOUT of 2.387 V, its fitted charge
intercept moved from −41.30 fC to −8.10 fC when VDUMP tracked VOUT. The DLL
retains the steering topology with a redrawn thin-oxide pump and unity-gain
dump buffer. The tracking control here measures total charge over four cycles
of captured pin signals at the replayed VOUT. The PLL intercept and DLL totals
describe different stimuli and bias points.

## Supervisor, mask and recovery

Reset assertions, with the state in the preceding 1 ns. "Legacy" is the OVER
or timeout path; "new" is the candidate's `fault_n`.

"Immediate pair" is what the PFD does with the first REFM after that release:
k−n from the cycle tables, or why it has no launch number. "Unresolved" means
the tracer found a lane it could not attribute at the PFD reset. "Delay at
assertion" is the last REF-to-T8 path that had completed when RST rose; a launch
still in flight then is labelled "later arrival".

| Run | RST at (ns) | Cause | Delay at assertion | Release (ns) | First raw REF after release / admitted | Skipped | Immediate pair |
|---|---|---|---|---:|---|---:|---|
| baseline s2 | 0 | legacy OVER (initial state) | no launch yet | 6.396 | 7.05 / 7.05 | **0** | unresolved |
| baseline s2 | 23.693 | legacy timeout | 1.194 ns (22.050 ns launch); later arrival 1.180 ns (23.050 ns launch, at 24.230 ns) | 23.814 | 24.05 / 24.05 | **0** | k−1 |
| baseline s5a | 0 | legacy OVER (initial state) | no launch yet | 1.247 | 2.05 / 2.05 | **0** | unresolved |
| candidate s2 | 0 | legacy OVER (initial state) | no launch yet | 6.417 | 7.05 / 7.05 | **0** | unresolved |
| candidate s2 | 18.423 | **new** (`fault_n` falls at 18.032; OVER and timeout low) | no completed traced path | 19.908 | 20.05 / 21.05 | 1 | FB launch untraced; FB (20.373) precedes REFM (21.165) |
| candidate s5a | 0 | legacy OVER (initial state) | no launch yet | 1.267 | 2.05 / 2.05 | **0** | unresolved |
| baseline, candidate s5b | 0 | enable low (the candidate also starts with OVER set) | no launch yet | 200.8–200.9 | 201.05 / 202.05 | 1 | unresolved |
| baseline, candidate s5c | 0 | legacy OVER (initial state) | no launch yet | 1.25–1.27 | 2.05 / 2.05 | **0** | unresolved |
| baseline, candidate s5c | 800.3–800.4 | disable | 1.312 ns (798.050 ns launch baseline, 799.050 candidate); later arrival 1.299 / 1.306 ns (800.050 ns launch) | 900.8–900.9 | 901.05 / 902.05 | 1 | **k−102** (FB from the 800.050 ns launch, across disable) |
| baseline, candidate s5d | 0 | legacy OVER (initial state) | no launch yet | 201.25–201.27 | 202.05 / 202.05 | **0** | unresolved |
| candidate s3 | 0 | legacy OVER (initial state) | no launch yet | 8.003 | 8.05 / 9.05 | 1 | unresolved |

s1 (both variants) and baseline s3 have no reset: RST is low from the start, so
they have no release row. Their first launch after power-up reads as follows
(`power_up` in `summary.json`; the first raw REF is at 0.050 ns).

| Run | First REFM paired with that REF | Raw edges skipped | Immediate pair |
|---|---|---|---|
| baseline s1 | 0.165 ns | **0** | unresolved |
| candidate s1 | none unique | indeterminate (0 or 1) | no unique masked REF |
| baseline s3 | none unique | indeterminate (0 or 1) | no unique masked REF |

In both indeterminate runs the second REF (1.050 ns) reaches REFM at 1.165 ns,
so at most one edge was masked. REFM follows the admitted raw
edge by about 115 ps. The pairing tabulated per start is the settled one and
does not describe these first comparisons: at s5c re-enable DN is still high
from its rise during the disable, and candidate s2 sees FB before its first REFM.

- **First-edge mask.** Decision 0008 requires the first REF edge after release
  to be masked. Releases marked 0 violate that literally, in both variants. So
  does the power-up of baseline s1, which starts with RST low and masks nothing.
  The candidate does not change it.
- **Candidate s3 does not test the detector.** It starts with RST high because
  the DC solution set the legacy OVER latch; `fault_n` never falls. Its escape
  from the 2 T state is that initial reset. The
  [earlier controls](../20261229T224900Z-rest-ss/record.md#resetting-a-running-line-above-two-periods)
  show two detector-triggered resets above 2 T. In the 224 ns control RST rises
  at 201.437 ns after a 2.127 ns launch with legacy OVER and timeout low.
  A legacy OVER reset follows at 208.724 ns.
  In the 435 ns control RST rises at 148.427 ns after a 2.128 ns launch, and
  the bench later forces presets. Uninterrupted recovery remains unverified.
- **The added reset (candidate s2).** `fault_n` falls at 18.03 ns while the
  line is still flushing its max-rail preset: the first fronts reach T2 at
  16.84, T5 at 17.55 and T8 at 18.80 ns, and no launch before 20.05 ns can be
  traced. The delay at assertion is therefore **indeterminate**, and the reset is
  classed neither as correct nor as spurious. The first traced launch, 20.05 ns,
  is 1.251 ns, below 1.5 T. The baseline has no reset here. Instead its rail
  timeout resets it at 23.69 ns, which does not happen in the candidate run.
- **Other resets.** `fault_n` never falls in the other six candidate units.
- **Recovery is not acquisition.** Every 2 µs run here that was reset ends at,
  or (s5c) is approaching, the 1.31 ns rest. The one-period limit at this corner is
  [decision 0022](../../../../spec/decisions/0022-no-delay-cell-candidate-closes-the-ss-range.md), #357.
- **Timeout pulse.** The one timeout in these runs is baseline s2 at ss. Its RST
  pulse crosses half-rail at 23.693369 and 23.814216 ns, a width of 120.85 ps.
  Its RST peak is unavailable: the waveform is not committed and the reduction
  did not record it. The internal timeout request `xsup.pt`, which is not the
  reset, peaks at 1.143 V with 189.6 ps half-rail width. The candidate RST pulse
  at this corner is unmeasured: the added reset preempts the timeout in candidate s2. The typical-corner smoke values remain 1.112 V /
  72.7 ps baseline and 0.930 V / 61.6 ps candidate, and the six release
  controls there are unchanged from the earlier record (not rerun).

## Provenance

Staged from `main` at `e2545aa` with `rest_probe.py replay`, IHP-Open-PDK
v0.3.0. Submitted 2026-12-30 with `klt sim --backend batch --submit-only
--max-units-per-job 1 --wait-for-capacity 600`, klt
`0.10.17.dev266+gc979811b4f12` (runner 0.10.9, ngspice 47), profile
`batch-runner-submit`, one Spot job per unit. Candidate s2 and s5a first hit
the 3000 s engine limit; those attempts are the `error` units in
`candidate/f100.envelope.json`. They were resubmitted as single units with only
`options.timeout_s` raised to 3480 (the fleet ceiling) and completed in 2488 and
2071 s (`candidate/retry-*.envelope.json`). Job IDs are in each variant's
`artifacts/` receipts and shard maps; envelopes, requests, manifests and decks
sit beside them. The receipts are the submission-time copies. The envelopes
were collected with `--attach` (envelope paths are the collection host's).
Waveforms (84–91 MB each) are not committed; see [waveform.sha256](waveform.sha256).
`summary.json` and `traces/` come from `rest_summary.py`. After review, the
`immediate_pair`, `timeout_request_pulses` (renamed) and `timeout_rst_pulses`
fields in `summary.json` were derived with the same functions from the committed
`traces/`, without the waveforms, so the RST `peak_v` is null. `power_up` was
derived the same way.

The pump replay used `rest_charge.py build` on the earlier record's
`disturbance-history.csv.gz` with `--score-ns 72 215 288 381 423 --step-ps
{1,0.5,0.25}`, on the fleet. Requests, envelopes and receipts are under
[pump/](pump/), with deck hashes in [pump-deck.sha256](pump/pump-deck.sha256).
