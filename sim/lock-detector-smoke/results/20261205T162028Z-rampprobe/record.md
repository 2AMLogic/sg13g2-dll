# lock-detector-smoke record (slow VCTRL ramp probe, issue #320)

**PROBE, not a graded spec result.** `sim/corners.json` states the reduced set "is never a recorded
result"; this is a fifteen-unit diagnostic and must not be read as the lock detector's corner grade
(#41, #323). Simulated, never measured.

## Question

Row 12's predicate requires less than 5 mV peak to peak on VCTRL over 64 consecutive input cycles.
The replica-referenced `vmov_cmp` of decision [0019](../../../../spec/decisions/0019-vmov-cmp-replica-threshold.md)
compares VCTRL with its own copy through a low-pass of about 10 ns, so on a linear ramp it sees only the
lag, slope × τ: about 0.8–0.9 mV at 5–6 mV per 64 cycles, against a 3–5 mV fast-step bracket
([EE review, row 8](https://github.com/2AMLogic/sg13g2-dll/pull/229#issuecomment-7320936129)).
With the tap delay held at one period and `LOCK` acquired, does the detector release `LOCK` when a slow
ramp takes the 64-cycle span past 5 mV, and does it stay quiet below the limit?

## Method

- Deck `decks/<case>.spice` = `design/netlist/lock_detector.spice` (the committed export as of `f665e1d`,
  main after #340: #229's low-pass, followers and OTA inputs behind #340's per-flag buffers and NOR;
  sha256 `1ee0e3e6…`; `design/netlist.sh --check` is clean) followed by a body: REF and TAPN swing
  0 .. Vdd with 30 ps edges, TAPN is REF delayed by exactly one period (the e = 0 state of the tt smoke,
  no error term), `LOCK` drives 20 fF, and VCTRL comes from an ideal PWL source: 0.600 V for 0–300 ns, a
  linear ramp to 600 ns, then the end value held flat to 800 ns. The ramp is continuous at both ends, so
  there is no voltage step, reversal or stimulus reset in the observation window. `.tran 20p 800n`.
- Five cases, one deck and one request each: `flat` (0.600 V throughout), `up4` / `dn4` (±4 mV per
  64 cycles, ending at 0.618750 / 0.581250 V) and `up6` / `dn6` (±6 mV per 64 cycles, ending at
  0.628125 / 0.571875 V). Each request is the reduced set as `corners.units` (tt / 1.2 V / 27 °C,
  ss / 1.08 V / 125 °C, ff / 1.32 V / −40 °C) with the bench's typical passive sections
  (`res_typ`, `cap_typ`).
- Capture, per unit: the 50 %-of-the-corner-supply crossing times of REF, TAPN, `v(xdut.still)`,
  `v(xdut.good)`, `v(xdut.to)` and `v(lock)`; the window maximum and minimum of `v(vctrl)` at the REF
  edges that bracket each 5 mV crossing; the maximum and minimum of the OTA pair's input differential,
  `v(xdut.xmov.vsa) - v(xdut.xmov.vsb)`, over 364–599 ns, where every 64-cycle window lies inside the
  ramp; and level cards (`find`, `min`, `max`) for STILL, `good` and `LOCK` at the end of the baseline,
  inside the ramp and after it.
- Gates written into the requests, derived from row 12 and not spec numbers: the baseline is acquired
  (a `LOCK` rise and no fall before 300 ns); on the ±6 mV ramps `LOCK` falls at least once between the
  first violating edge and 128 cycles later; on flat and ±4 mV there is no `LOCK` fall after 300 ns.
  `up6` and `dn6` report `fail` because the release gate reads 0 crossings at all three corners; no
  unit errored.
- Submission: the five requests as one `klt sim --batch-set` (four in flight, `--wait-for-capacity 600`)
  from a klt 0.9.2 client pinned to the fleet image's minor, `uvx --from "klayout-tools==0.9.*" klt sim
  …` (runner klt 0.9.0, `runner_compatibility: match`; a client of another minor is refused on the
  instance with `batch_runner_version_mismatch`, job exit 87, before any simulation). Jobs: `up6`
  `klt-sim-1902fb902184` (436 s), `dn6` `klt-sim-ea0e22c7bb0c` (454 s), `flat` `klt-sim-436aadb8deac`
  (443 s), `up4` `klt-sim-f6d11e6a8164` (654 s), `dn4` `klt-sim-51cfe8c61872` (431 s), on m6i.4xlarge
  spot instances, 400–642 s per unit. ngspice 47 (binary sha256 `39ca1adb…`), no warning or error in
  any of the fifteen logs (each solved its operating point through dynamic gmin stepping, an ngspice
  note that the envelope does not carry as a diagnostic). Models as the envelopes staged them: PDK
  `ihp-sg13g2` `fetched:0.3.0`; `cornerMOSlv.lib` sha256 `03d50584…`; OSDI `psp103` `2e4299c4…`,
  `psp103_nqs` `839b1644…`, `r3_cmc` `4fead17b…`, `mosvar` `25e64a37…`. Each deck's sha256 equals its
  envelope's `netlist_sha256`.
- Evaluation: `python3 -I sim/lock-detector-smoke/ramp_probe.py evaluate` reads the decks and the
  envelopes and writes [timings.json](timings.json). At each measured REF rising crossing it takes max
  minus min of the deck's VCTRL over the 64 periods ending there, finds the first and last edge where
  that span is at least 5 mV, counts 128 cycles from the first, and classifies the `LOCK` crossings.
  The per-edge span series of every unit is stored in `timings.json`.

## Result

**The sensor does not see a slow ramp.** On both ±6 mV per 64-cycle ramps, at tt, ss and ff, the
64-cycle VCTRL span stays at or above 5 mV for 258 consecutive REF edges and neither `STILL` nor `LOCK`
crosses half the rail: there is no release, late or otherwise. The ramp presents the OTA pair with
0.64–0.82 mV of differential, against the 1.6–2.7 mV decision 0019 estimates at the same nodes for the
3–5 mV steps that bracket its trip point. In one unit, ss on the rising ramp, `STILL`'s level sags up to
12 mV below the rail without approaching half of it (below). On flat VCTRL and on the ±4 mV per 64-cycle
ramps nothing releases at any corner.

### Baseline (the same in all five cases)

| corner | `good` | `LOCK` rises | bit 8 (`to`) rises | STILL / `LOCK` at 299.9 ns |
|---|---|---|---|---|
| tt / 1.200 V / 27 °C | rises 2.214 ns | **131.079 ns** | 130.813 ns | 1.2000 / 1.2000 V |
| ss / 1.080 V / 125 °C | rises 2.559 ns | **132.961 ns** | 132.539 ns | 1.0799 / 1.0800 V |
| ff / 1.320 V / −40 °C | falls 1.086 ns, rises 1.970 ns | **130.552 ns** | 130.375 ns | 1.3200 / 1.3200 V |

REF's 800 rising crossings fall on 0.515 ns + k·1 ns and TAPN's 799 on 1.515 ns + k·1 ns at every
corner, so the tap delay is one period on every cycle to below 1 fs (the largest deviation of the
reported times is 1e-22 s, the round-off of the stored doubles). The ff `good` excursion lies in the
first 2 ns and matches the start-up samples #336 saw on `s1` and `s2_n` at ff; those nodes are not
probed here. The baseline gate passes in all fifteen units.

At ss this is the first transient of the replica sensor with the clocks at its own 1.08 V rail: `LOCK`
acquires 130.4 ns after `good`. Release and re-acquisition at ss with rail-level clocks remain
unverified (#229's probe overdrove them; #336's rerun used the old inverter reader).

### Per unit

The span is evaluated at each REF rising edge from the deck's PWL and the measured crossing times.
Levels are minima inside the ramp (300–600 ns) relative to the corner's rail; "STILL / `good`
crossings" counts 50 %-of-rail crossings over the whole run.

| case | corner | largest span | first edge ≥ 5 mV | last edge ≥ 5 mV | release deadline (+128 cycles) | STILL / `good` crossings | STILL min in ramp | `LOCK` falls | release | `LOCK` min in ramp | `LOCK` at 799.9 ns |
|---|---|---|---|---|---|---|---|---|---|---|---|
| `flat` | tt | 0 mV | none | none | none | 0 / 1 | −0.26 mV | 0 | held | −0.20 mV | 1.20 V |
| `flat` | ss | 0 mV | none | none | none | 0 / 1 | −0.20 mV | 0 | held | −0.18 mV | 1.08 V |
| `flat` | ff | 0 mV | none | none | none | 0 / 2 | −0.34 mV | 0 | held | −0.28 mV | 1.32 V |
| `up4` | tt | 4 mV | none | none | none | 0 / 1 | −0.26 mV | 0 | held | −0.20 mV | 1.20 V |
| `up4` | ss | 4 mV | none | none | none | 0 / 1 | −0.21 mV | 0 | held | −0.18 mV | 1.08 V |
| `up4` | ff | 4 mV | none | none | none | 0 / 2 | −0.35 mV | 0 | held | −0.28 mV | 1.32 V |
| `dn4` | tt | 4 mV | none | none | none | 0 / 1 | −0.26 mV | 0 | held | −0.20 mV | 1.20 V |
| `dn4` | ss | 4 mV | none | none | none | 0 / 1 | −0.20 mV | 0 | held | −0.18 mV | 1.08 V |
| `dn4` | ff | 4 mV | none | none | none | 0 / 2 | −0.35 mV | 0 | held | −0.28 mV | 1.32 V |
| `up6` | tt | 6 mV | edge 353, 353.515 ns | edge 610, 610.515 ns | edge 481, 481.515 ns | 0 / 1 | −0.27 mV | 0 | **absent** | −0.20 mV | 1.20 V |
| `up6` | ss | 6 mV | edge 353, 353.515 ns | edge 610, 610.515 ns | edge 481, 481.515 ns | 0 / 1 | **−11.84 mV** | 0 | **absent** | −0.18 mV | 1.08 V |
| `up6` | ff | 6 mV | edge 353, 353.515 ns | edge 610, 610.515 ns | edge 481, 481.515 ns | 0 / 2 | −0.35 mV | 0 | **absent** | −0.28 mV | 1.32 V |
| `dn6` | tt | 6 mV | edge 353, 353.515 ns | edge 610, 610.515 ns | edge 481, 481.515 ns | 0 / 1 | −0.26 mV | 0 | **absent** | −0.20 mV | 1.20 V |
| `dn6` | ss | 6 mV | edge 353, 353.515 ns | edge 610, 610.515 ns | edge 481, 481.515 ns | 0 / 1 | −0.33 mV | 0 | **absent** | −0.18 mV | 1.08 V |
| `dn6` | ff | 6 mV | edge 353, 353.515 ns | edge 610, 610.515 ns | edge 481, 481.515 ns | 0 / 2 | −0.35 mV | 0 | **absent** | −0.28 mV | 1.32 V |

Apart from the ss `up6` unit (below), `STILL` never leaves the rail by more than 0.35 mV and never
crosses half the rail in any unit; `good` crosses only at start-up.

### The ±6 mV per 64-cycle ramps (tt, ss and ff; both polarities)

- **Predicate.** While the window still reaches the quiet baseline the span is 6 mV × (t − 300 ns) /
  64 ns: 4.923 mV at edge 352 and 5.017 mV at edge 353 (353.515 ns), the first false window. It is the
  full 6.000 mV from edge 364 to edge 599, then falls linearly to 5.014 mV at edge 610 (610.515 ns),
  the last false window, and 4.920 mV at edge 611. That is 258 consecutive false windows, 353.515 to
  610.515 ns.
- **Release.** Due by edge 481 (481.515 ns). `STILL` has no crossing at all: at tt and ff its minimum in
  the ramp is within 0.01 mV of the flat control's (tt 1.19974 → 1.19973 V on `up6`, ff 1.31966 →
  1.31965 V), at ss it is 1.07967 V on `dn6`, 0.33 mV below the rail, and 1.06816 V on `up6`, the
  partial swing described below. `good` never crosses. `LOCK` has no falling crossing: its minimum in
  the ramp is the rail less 0.20 / 0.18 / 0.28 mV, the same floor as the flat control, and it stands at
  the rail at 600 ns and at 799.9 ns. **No release: `LOCK` was still high at 610.515 ns, when the
  predicate became true again, 129 ns past its deadline.** From the deadline edge to the last false
  edge (edges 481 to 610) `LOCK` stayed high with no true window in its preceding 128 cycles.
- **Reassertion and recovery** do not arise: `LOCK` was never released, so there is nothing to
  reassert, and the predicate is true again from edge 611, before the recovery deadline at edge 739.

### A partial swing at ss on the +6 mV ramp

On `up6` at ss the sensor's output moves part of the way. `STILL` stands at the rail less 0.1 mV at
299.9 ns; inside the ramp its minimum is 1.06816 V at 599.734 ns (`still_min_ramp`) and after the ramp
1.06801 V at 601.374 ns (`still_min_hold`): 11.8–12.0 mV below the 1.08 V rail, 1.1 % of it. It is back
at the rail less 0.1 mV at 799.9 ns. It never approaches half the rail (0.54 V) and has no 50 %
crossing; `good` keeps its usual clock dips (minimum 1.06933 V, the same as in every other unit), and
`LOCK` does not move.

Read from the returned waveform (scratch, not committed; the cards above fix its endpoints), the sag
follows VCTRL's level rather than the lag, which is flat from 364 ns. The highest `STILL` sample per
20 ns is 1.0799 V at 400 ns, 1.0791 V at 440 ns, 1.0780 V at 480 ns, 1.0762 V at 520 ns, 1.0734 V at
560 ns and 1.0714 V at 580 ns, and it returns to the rail between 601.4 and 610 ns, as the lag dies
away. #340's DC sweep, with both followers equal and no clock, holds `STILL` at the rail over 0–1.32 V
at ss; this transient, with the lag and the clock present, shows the sag.

### Controls

On flat VCTRL and on the ±4 mV per 64-cycle ramps the span never reaches 5 mV and the predicate is
true at every edge: zero `LOCK` falls after 300 ns, zero `STILL` crossings, and minima within 0.02 mV
of the flat control's at each corner. **No unexpected release at any corner.**

### What the ramp presents to the comparator

`v(xdut.xmov.vsa) - v(xdut.xmov.vsb)`, the direct follower minus the low-passed one, over 364–599 ns
(`lag_max_ramp`, `lag_min_ramp`; the two OTAs take these gates as their inputs):

| case | tt / 1.200 V / 27 °C | ss / 1.080 V / 125 °C | ff / 1.320 V / −40 °C |
|---|---|---|---|
| `flat` | −0.9 µV | −0.3 to −0.2 µV | −2.2 to −2.1 µV |
| `up4` | +0.448 to +0.466 mV | +0.517 to +0.543 mV | +0.427 to +0.441 mV |
| `dn4` | −0.456 to −0.447 mV | −0.530 to −0.514 mV | −0.434 to −0.428 mV |
| `up6` | +0.674 to +0.706 mV | +0.776 to +0.822 mV | +0.642 to +0.669 mV |
| `dn6` | −0.681 to −0.667 mV | −0.792 to −0.770 mV | −0.648 to −0.636 mV |

- At rest the two followers agree to within 3 µV. On a ramp the differential is the lag: its sign
  follows the ramp, it is flat to within 0.05 mV across the window, and it scales with the slope
  (0.43–0.54 mV at ±4 mV per 64 cycles, 0.64–0.82 mV at ±6). At the OTA inputs it equals the slope
  times 6.9–8.8 ns.
- On the ±6 mV ramps that is 1.9–2.5 times less than the 1.6 mV that decision 0019 ("Local mismatch")
  estimates at these nodes for a ±3 mV step, the largest step the step probe does **not** trip on. The
  comparator never sees a trip-sized input while the ramp runs: the mechanism of the missed release,
  measured here rather than inferred.

### The simulator's own window readings

`vmax_e*` − `vmin_e*` of `v(vctrl)`, printed to six digits, identical at tt, ss and ff and in all cases
that carry the card:

| REF edge | window (ns) | ±6 mV ramps | flat | ±4 mV ramps |
|---|---|---|---|---|
| 352 | 288.515 – 352.515 | 4.923 mV | — | — |
| 353 | 289.515 – 353.515 | 5.017 mV | — | — |
| 610 | 546.515 – 610.515 | 5.014 mV | — | — |
| 611 | 547.515 – 611.515 | 4.920 mV | — | — |
| 480 | 416.515 – 480.515 | — | 0 mV | 3.999 mV |

They agree with the evaluated span to within 1 µV (`sim_span_residual_e*` in `timings.json`), the
rounding of two six-digit readings.

## Agreement with row 12 at VCTRL = 0.600 V and 1 GHz

- Where the predicate holds (flat, ±4 mV per 64 cycles) the detector agrees with row 12 at tt, ss and
  ff: `LOCK` stays asserted and nothing releases.
- Where the predicate is false on a slow ramp (±6 mV per 64 cycles, 20 % above the limit) the detector
  disagrees at all three corners and in both polarities. "LOCK falls within 128 cycles after it stops
  holding" is not met, and neither is the lookback clause.
- The slope at which the miss begins is not located; it lies between 4 and 6 mV per 64 cycles. Read
  linearly, the measured differential would reach what a 3–5 mV step presents only at about 12–25 mV
  per 64 cycles. That is an extrapolation, not a measurement.

## What the detector needs before row 12 can be graded

A movement sensor that senses the clause row 12 states: the peak-to-peak span of VCTRL over the last
64 input cycles, in either polarity. Concretely, with the tap delay in window and `LOCK` asserted, a
sustained ramp above 5 mV per 64 cycles at 1 GHz must drop `LOCK` within 128 cycles of the first false
window, and a ramp below the limit must not. The present four-pin `vmov_cmp` has a 10 ns memory and
cannot: on a ramp it delivers 0.64–0.82 mV to the comparator, where decision 0019 puts its step
bracket at 1.6–2.7 mV. The sag at ss is not a detection: it neither crosses half the rail nor moves
`good`. The candidates are a peak and minimum tracker over a 64-cycle window on the REF time base, or
a low-pass with τ of the order of the window (decision 0019, "Alternatives considered"). The control
cases show that the false-release side of the present sensor is clean at 0 and ±4 mV per 64 cycles; a
replacement has to show both sides again, and its release and re-acquisition at ss with rail-level
clocks along with it.

Detector redesign and RC tuning are out of scope here.

## What this does not show

- One bias (0.600 V), one frequency (1 GHz), typical devices at three reduced-set points; no mismatch,
  no other supply, temperature or process point; ideal stimulus, no delay line, PFD or charge pump.
- The VCTRL level at which the ss sag begins (about 0.614 V here), whether it grows into a trip at a
  higher bias or a longer rising ramp, and whether it appears in the falling direction elsewhere: one
  unit shows it, and `sa`, `sb` are not probed.
- The low-pass time constant is not characterised. The differential varies by up to 0.05 mV across
  the window, and in ten of the twelve ramp units its smallest value is the window's first sample
  (364 ns); whether that is settling or ripple is not separated here.
- Nothing between 4 and 6 mV per 64 cycles, no other waveform than a straight ramp (ripple, triangle),
  no minimum ramp duration. The archived step test still sets no minimum detectable pulse width.
- The baseline assertion is context, not a graded result: the predicate is true from the first edges
  and `LOCK` rises about 129–130 ns after `good`, as in the tt smoke.

## Reproduce

```
( set -e
  source sim/harness/env.sh                                    # sets SG13G2_OSDI_DIR
  bench=sim/lock-detector-smoke
  out="$bench/results/$(date -u +%Y%m%dT%H%M%SZ)-rampprobe"   # make refuses an existing directory
  python3 -I "$bench/ramp_probe.py" make "$out"                # decks/ and requests/
  # Submit from a client of the fleet image's klt minor (0.9 here); another minor is refused on the instance (job exit 87).
  UV_CACHE_DIR=/tmp/klt-09 uvx --from "klayout-tools==0.9.*" klt sim --batch-set \
      "$out"/requests/up6.request.json "$out"/requests/dn6.request.json "$out"/requests/flat.request.json \
      "$out"/requests/up4.request.json "$out"/requests/dn4.request.json \
      --max-in-flight 4 --wait-for-capacity 600 --format json \
      -o "$out/artifacts" --report-out "$out/set-report.json" 2> "$out/set.stderr" || echo "klt exit $?"
  python3 -I "$bench/ramp_probe.py" collect "$out"             # artifacts/<case>.request/report.json -> <case>.envelope.json
  python3 -I "$bench/ramp_probe.py" evaluate "$out" )          # timings.json
```

`klt` exits 3 when a gate fails, which is the finding on the ±6 mV ramps. `make` prepends the committed
netlist of its own checkout: at `f665e1d` it reproduces the committed decks and requests byte for byte.
The committed envelopes need the same decks and requests, the pinned PDK and OSDI models of
`sim/README.md`, and a klt 0.9.x client.

## Files

- `decks/<case>.spice`, `requests/<case>.request.json`: as submitted.
- `<case>.envelope.json`: each member's report, where `klt sim --batch-set` wrote it under
  `artifacts/<case>.request/` and moved up by `collect`. `set-report.json` is the set's aggregate
  report (a different schema from a member envelope) and `set.stderr` the client's stderr.
  `artifacts/set-manifest.json` maps request to job.
- `artifacts/<case>.request/batch-receipt.json` and `artifacts/<case>.request/<corner>/corner.cir`:
  the batch receipts and the elaborated corner decks. The per-node `*.raw` files and the ngspice logs
  the runner returned are scratch (`*.raw` and `*.log` are ignored by policy) and are not committed.
- `timings.json`: the evaluation, per unit and per REF edge.
