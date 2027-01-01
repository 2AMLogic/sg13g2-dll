# lock-detector-smoke record (bias-flat movement threshold, issue #542)

**PROBE, not a graded spec result.** Reduced corner set (`sim/corners.json`): tt / 1.20 V / 27 °C,
ss / 1.08 V / 125 °C, ff / 1.32 V / −40 °C, typical devices and passives, no mismatch. #323 owns PVT and
mismatch; the formal row 12 grade is part of the full row 8 runs. Schematic level. Simulated, never
measured.

## DUT and method

- DUT: `design/netlist/lock_detector.spice`, sha256
  `c1ad68d5953903b20fda0420dc20ef8ce7f1cee137d36af8633785e18936416c`
  (decision [0034](../../../../spec/decisions/0034-vmov-cmp-bias-flat-threshold.md));
  `design/netlist.sh --check --top lock_detector` clean. The export `main` carried before the change
  is sha256 `b9f7fd4234f479f854fdd256ba98db6c6d7cdfce45bfb17e7419896e145f0caa`; its ±6 mV ramps at
  0.895 V are in [`20270101T091721Z-ramp0895-baseline`](../20270101T091721Z-ramp0895-baseline/record.md).
- 1 GHz REF, rail-level clocks, TAPN = REF delayed by one period, `LOCK` into 20 fF.
- Four sub-directories, each with its own `decks/`, `requests/` and returned reports:
  - `thr/`: `thr_probe.py make|evaluate`, a settled `.dc` sweep of an ideal offset in place of the
    sensor's low-pass, on the earlier export (`duts/before.lock_detector.spice`) and the changed one
    (`duts/after.lock_detector.spice`) in one deck (`thresholds.json`).
  - `ramp0600/`: `ramp_probe.py make|collect|evaluate|grade`, the five #320 stimuli from a quiet
    0.600 V (`timings.json`, `verdicts.json`).
  - `ramp0895/`: the same with `--vbase 0.895`.
  - `hold/`: `hold_probe.py make|evaluate`, ±3 mV steps at 0.850, 0.895 and 1.000 V, at 30 ns
    (during qualification) and back at 250 ns (after acquisition) (`hold-timings.json`).
- Ramp stimulus: quiet for 300 ns, a linear ramp of ±4 or ±6 mV per 64 cycles to 600 ns, then flat to
  800 ns. On the ±6 mV runs the 64-cycle span is at least 5 mV from 353.515 to 610.515 ns; release is
  due by 481.515 ns and re-assertion by 739.515 ns.
- Predicate at measured REF rising edges over 64 complete cycles (delay error within 2 % of the
  period, VCTRL span strictly below 5 mV); `LOCK` crossings at half the corner supply; 128 cycles
  counted on the measured edges.
- `klt sim --batch-set` (`--wait-for-capacity 600`), client klt 0.10.19.dev32, runner 0.10.9,
  ngspice 47.
- Fleet. The three sets and the threshold probe were first submitted together (17 members, 14
  launching at once). Twelve launches were still waiting in fleet admission when the client's default 900 s
  launch limit ended them (`batch_launch_unknown`; nothing ran): `*/set.stderr`, `*/set-report.json`,
  `thr/thr-launch-timeout.*`. Those twelve jobs were cancelled. The five members that did run left
  their receipts under `artifacts/`. The twelve were resubmitted on the same decks: `requests-retry/` differs from
  `requests/` only by `"batch": {"launch_timeout_s": 2700}`, which is not part of the simulated
  request, with `--max-in-flight 2 --capacity-retries 3` (`set-retry.stderr`,
  `set-retry-report.json`, `artifacts-retry/`). The shared vCPU budget then refused several launches
  (`batch_no_capacity`), which the client re-submitted. The threshold probe's first resubmission
  used up its 600 s capacity wait (`thr/thr-retry.*`), was cancelled, and ran on the next
  (`thr/set-retry2*`, `thr/artifacts-retry2/`). Every evaluator rejects an envelope whose deck hash is
  not that of the archived deck.
- Jobs of record: threshold probe `klt-sim-a1736a05cf55378cc510250f62d5`; `ramp0600` `flat` `klt-sim-4f210c6ae99b5305d91369ece65d`, `up4` `klt-sim-6dbba1b0ce30af867802775c653f`, `dn4` `klt-sim-8bb4c1db9418fcc0d405d4327019`, `up6` `klt-sim-0ce3f2edc68c06c2720a23d646ef`, `dn6` `klt-sim-123b7b9c82c239e7409af8e6a385`; `ramp0895` `flat` `klt-sim-c080cf2f9aeaa0aed9ae81f9f87d`, `up4` `klt-sim-bdfe921b115fcb950d0d3c2fa22b`, `dn4` `klt-sim-148854b493180a4be8cc8c858977`, `up6` `klt-sim-36c9645792f06f1ecff9bbcd1161`, `dn6` `klt-sim-0a36eccdf195166694e2ec77cbc5`; `hold` `up_0850` `klt-sim-14b1b9f2a8a2b38d0c354adf6dd0`, `dn_0850` `klt-sim-ce304820c263fcdaee443db8f802`, `up_0895` `klt-sim-3887bc3f89d1c7ef24ebcd5c9b9c`, `dn_0895` `klt-sim-586d5dcaa46f778e9a6d84e39a35`, `up_1000` `klt-sim-1fd9c148713985637da4c2ca08e3`, `dn_1000` `klt-sim-2fd39b9ceaa4c343ac63637f88d7`.

## Trip threshold against VCTRL

`thr/thresholds.json`, in mV. `before` is the earlier export, `after` the changed one. The trip rows
are the offset between the filtered and the direct copy at which `STILL` crosses half the supply,
for each direction of VCTRL movement; the drop is the upper tap resistor's I × R with no offset (the
lower one equals it to the digits shown). The last column is the largest over the smallest trip
magnitude across the five biases and both directions.

| DUT | corner | reading (mV) | 0.600 V | 0.750 V | 0.850 V | 0.895 V | 1.000 V | max / min over bias |
|---|---|---|---|---|---|---|---|---|
| `before` | mos_tt/1.200V/27C | trip, VCTRL falling | 3.149 | 3.570 | 3.829 | 3.939 | 4.203 | 1.343 |
| `before` | mos_tt/1.200V/27C | trip, VCTRL rising | 3.130 | 3.553 | 3.811 | 3.929 | 4.189 |  |
| `before` | mos_tt/1.200V/27C | upper resistor drop | 3.705 | 3.911 | 4.036 | 4.089 | 4.207 |  |
| `after` | mos_tt/1.200V/27C | trip, VCTRL falling | 3.247 | 3.289 | 3.311 | 3.328 | 3.348 | 1.032 |
| `after` | mos_tt/1.200V/27C | trip, VCTRL rising | 3.245 | 3.289 | 3.311 | 3.327 | 3.347 |  |
| `after` | mos_tt/1.200V/27C | upper resistor drop | 3.196 | 3.264 | 3.301 | 3.316 | 3.347 |  |
| `before` | mos_ss/1.080V/125C | trip, VCTRL falling | 2.786 | 3.190 | 3.452 | 3.574 | 3.876 | 1.400 |
| `before` | mos_ss/1.080V/125C | trip, VCTRL rising | 2.770 | 3.176 | 3.441 | 3.563 | 3.857 |  |
| `before` | mos_ss/1.080V/125C | upper resistor drop | 3.386 | 3.545 | 3.640 | 3.681 | 3.771 |  |
| `after` | mos_ss/1.080V/125C | trip, VCTRL falling | 2.966 | 3.011 | 3.039 | 3.049 | 3.070 | 1.035 |
| `after` | mos_ss/1.080V/125C | trip, VCTRL rising | 2.966 | 3.012 | 3.038 | 3.050 | 3.070 |  |
| `after` | mos_ss/1.080V/125C | upper resistor drop | 2.913 | 2.988 | 3.029 | 3.046 | 3.082 |  |
| `before` | mos_ff/1.320V/-40C | trip, VCTRL falling | 3.347 | 3.788 | 4.049 | 4.154 | 4.410 | 1.325 |
| `before` | mos_ff/1.320V/-40C | trip, VCTRL rising | 3.329 | 3.770 | 4.031 | 4.149 | 4.397 |  |
| `before` | mos_ff/1.320V/-40C | upper resistor drop | 3.838 | 4.080 | 4.228 | 4.291 | 4.431 |  |
| `after` | mos_ff/1.320V/-40C | trip, VCTRL falling | 3.334 | 3.369 | 3.389 | 3.390 | 3.409 | 1.023 |
| `after` | mos_ff/1.320V/-40C | trip, VCTRL rising | 3.333 | 3.369 | 3.388 | 3.390 | 3.409 |  |
| `after` | mos_ff/1.320V/-40C | upper resistor drop | 3.294 | 3.347 | 3.375 | 3.386 | 3.408 |  |

On the earlier sensor the trip point rises with VCTRL by a factor of 1.32 to 1.40, faster than the resistor drop, which it also sits below at low bias. On the changed sensor it moves by 2.3 to 3.5 % and follows the resistor drop. A settled sweep: it places the trip point and says nothing about speed.

## Ramp cases (times in ns)

`ramp_probe.py grade`: **30 of 30 units pass** (18 flat and ±4 mV controls, 12 ±6 mV ramps). A unit passes when `LOCK` starts low, first rises between the first true window and 128 cycles after it, is high before the stimulus, is never high without a true window ending in the preceding 128 cycles (lookback gaps), and ends high; a ±6 mV unit must also fall by the release deadline, stay low through the violation and rise again by the recovery deadline; a control must never fall.

| bias (V) | case | corner | first true window | `LOCK` rise | rise deadline | first false window | release | release deadline | first recovered true window | recovery | recovery deadline | lookback gaps | verdict |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 0.600 | `flat` | mos_tt/1.200V/27C | 64.515 | 67.906 | 192.515 | none | none | none | none | none | none | 0 | pass |
| 0.600 | `flat` | mos_ss/1.080V/125C | 64.515 | 69.690 | 192.515 | none | none | none | none | none | none | 0 | pass |
| 0.600 | `flat` | mos_ff/1.320V/-40C | 64.515 | 67.440 | 192.515 | none | none | none | none | none | none | 0 | pass |
| 0.600 | `up4` | mos_tt/1.200V/27C | 64.515 | 67.906 | 192.515 | none | none | none | none | none | none | 0 | pass |
| 0.600 | `up4` | mos_ss/1.080V/125C | 64.515 | 69.690 | 192.515 | none | none | none | none | none | none | 0 | pass |
| 0.600 | `up4` | mos_ff/1.320V/-40C | 64.515 | 67.440 | 192.515 | none | none | none | none | none | none | 0 | pass |
| 0.600 | `dn4` | mos_tt/1.200V/27C | 64.515 | 67.906 | 192.515 | none | none | none | none | none | none | 0 | pass |
| 0.600 | `dn4` | mos_ss/1.080V/125C | 64.515 | 69.690 | 192.515 | none | none | none | none | none | none | 0 | pass |
| 0.600 | `dn4` | mos_ff/1.320V/-40C | 64.515 | 67.440 | 192.515 | none | none | none | none | none | none | 0 | pass |
| 0.600 | `up6` | mos_tt/1.200V/27C | 64.515 | 67.906 | 192.515 | 353.515 | 432.488 | 481.515 | 611.515 | 691.907 | 739.515 | 0 | pass |
| 0.600 | `up6` | mos_ss/1.080V/125C | 64.515 | 69.690 | 192.515 | 353.515 | 415.645 | 481.515 | 611.515 | 711.691 | 739.515 | 0 | pass |
| 0.600 | `up6` | mos_ff/1.320V/-40C | 64.515 | 67.440 | 192.515 | 353.515 | 442.216 | 481.515 | 611.515 | 683.441 | 739.515 | 0 | pass |
| 0.600 | `dn6` | mos_tt/1.200V/27C | 64.515 | 67.906 | 192.515 | 353.515 | 430.422 | 481.515 | 611.515 | 691.907 | 739.515 | 0 | pass |
| 0.600 | `dn6` | mos_ss/1.080V/125C | 64.515 | 69.690 | 192.515 | 353.515 | 414.109 | 481.515 | 611.515 | 710.691 | 739.515 | 0 | pass |
| 0.600 | `dn6` | mos_ff/1.320V/-40C | 64.515 | 67.440 | 192.515 | 353.515 | 439.911 | 481.515 | 611.515 | 683.441 | 739.515 | 0 | pass |
| 0.895 | `flat` | mos_tt/1.200V/27C | 64.515 | 67.906 | 192.515 | none | none | none | none | none | none | 0 | pass |
| 0.895 | `flat` | mos_ss/1.080V/125C | 64.515 | 69.690 | 192.515 | none | none | none | none | none | none | 0 | pass |
| 0.895 | `flat` | mos_ff/1.320V/-40C | 64.515 | 67.440 | 192.515 | none | none | none | none | none | none | 0 | pass |
| 0.895 | `up4` | mos_tt/1.200V/27C | 64.515 | 67.906 | 192.515 | none | none | none | none | none | none | 0 | pass |
| 0.895 | `up4` | mos_ss/1.080V/125C | 64.515 | 69.690 | 192.515 | none | none | none | none | none | none | 0 | pass |
| 0.895 | `up4` | mos_ff/1.320V/-40C | 64.515 | 67.440 | 192.515 | none | none | none | none | none | none | 0 | pass |
| 0.895 | `dn4` | mos_tt/1.200V/27C | 64.515 | 67.906 | 192.515 | none | none | none | none | none | none | 0 | pass |
| 0.895 | `dn4` | mos_ss/1.080V/125C | 64.515 | 69.690 | 192.515 | none | none | none | none | none | none | 0 | pass |
| 0.895 | `dn4` | mos_ff/1.320V/-40C | 64.515 | 67.440 | 192.515 | none | none | none | none | none | none | 0 | pass |
| 0.895 | `up6` | mos_tt/1.200V/27C | 64.515 | 67.906 | 192.515 | 353.515 | 461.066 | 481.515 | 611.515 | 698.907 | 739.515 | 0 | pass |
| 0.895 | `up6` | mos_ss/1.080V/125C | 64.515 | 69.690 | 192.515 | 353.515 | 448.016 | 481.515 | 611.515 | 725.691 | 739.515 | 0 | pass |
| 0.895 | `up6` | mos_ff/1.320V/-40C | 64.515 | 67.440 | 192.515 | 353.515 | 464.274 | 481.515 | 611.515 | 687.441 | 739.515 | 0 | pass |
| 0.895 | `dn6` | mos_tt/1.200V/27C | 64.515 | 67.906 | 192.515 | 353.515 | 456.281 | 481.515 | 611.515 | 696.907 | 739.515 | 0 | pass |
| 0.895 | `dn6` | mos_ss/1.080V/125C | 64.515 | 69.690 | 192.515 | 353.515 | 442.596 | 481.515 | 611.515 | 721.691 | 739.515 | 0 | pass |
| 0.895 | `dn6` | mos_ff/1.320V/-40C | 64.515 | 67.440 | 192.515 | 353.515 | 460.492 | 481.515 | 611.515 | 686.441 | 739.515 | 0 | pass |

Smallest release margin: 17.2 ns (`up6` at 0.895 V, mos_ff/1.320V/-40C). Smallest recovery margin: 13.8 ns (`up6` at 0.895 V, mos_ss/1.080V/125C). On the earlier export the ±6 mV ramps at 0.895 V had no release at tt and ff (baseline record).

Filter lag against the settled trip point. The lag is the largest |vsa − vsb| between 364 and 599 ns
(`lag_max_ramp`, `lag_min_ramp` in `timings.json`); the trip point is the `after` row above at the
ramp's start bias and direction (the ramp moves VCTRL by up to 28 mV from there).

| bias (V) | case | corner | largest lag (mV) | settled trip (mV) | lag − trip (mV) |
|---|---|---|---|---|---|
| 0.600 | `up4` | mos_tt/1.200V/27C | 2.576 | 3.245 | -0.670 |
| 0.600 | `up4` | mos_ss/1.080V/125C | 2.749 | 2.966 | -0.217 |
| 0.600 | `up4` | mos_ff/1.320V/-40C | 2.489 | 3.333 | -0.844 |
| 0.600 | `dn4` | mos_tt/1.200V/27C | 2.578 | 3.247 | -0.669 |
| 0.600 | `dn4` | mos_ss/1.080V/125C | 2.750 | 2.966 | -0.216 |
| 0.600 | `dn4` | mos_ff/1.320V/-40C | 2.492 | 3.334 | -0.842 |
| 0.600 | `up6` | mos_tt/1.200V/27C | 3.862 | 3.245 | +0.617 |
| 0.600 | `up6` | mos_ss/1.080V/125C | 4.123 | 2.966 | +1.157 |
| 0.600 | `up6` | mos_ff/1.320V/-40C | 3.733 | 3.333 | +0.400 |
| 0.600 | `dn6` | mos_tt/1.200V/27C | 3.866 | 3.247 | +0.619 |
| 0.600 | `dn6` | mos_ss/1.080V/125C | 4.124 | 2.966 | +1.158 |
| 0.600 | `dn6` | mos_ff/1.320V/-40C | 3.737 | 3.334 | +0.403 |
| 0.895 | `up4` | mos_tt/1.200V/27C | 2.585 | 3.327 | -0.741 |
| 0.895 | `up4` | mos_ss/1.080V/125C | 2.744 | 3.050 | -0.306 |
| 0.895 | `up4` | mos_ff/1.320V/-40C | 2.506 | 3.390 | -0.884 |
| 0.895 | `dn4` | mos_tt/1.200V/27C | 2.589 | 3.328 | -0.739 |
| 0.895 | `dn4` | mos_ss/1.080V/125C | 2.751 | 3.049 | -0.299 |
| 0.895 | `dn4` | mos_ff/1.320V/-40C | 2.509 | 3.390 | -0.882 |
| 0.895 | `up6` | mos_tt/1.200V/27C | 3.875 | 3.327 | +0.549 |
| 0.895 | `up6` | mos_ss/1.080V/125C | 4.112 | 3.050 | +1.062 |
| 0.895 | `up6` | mos_ff/1.320V/-40C | 3.757 | 3.390 | +0.367 |
| 0.895 | `dn6` | mos_tt/1.200V/27C | 3.884 | 3.328 | +0.556 |
| 0.895 | `dn6` | mos_ss/1.080V/125C | 4.129 | 3.049 | +1.079 |
| 0.895 | `dn6` | mos_ff/1.320V/-40C | 3.763 | 3.390 | +0.373 |

The ±4 mV controls come closest to tripping at mos_ss/1.080V/125C (dn4 at 0.600 V): 0.22 mV below the trip point. The ±6 mV ramps overdrive it least at mos_ff/1.320V/-40C (up6 at 0.895 V): 0.37 mV above.

## In-span step cases (times in ns)

`hold_probe.py evaluate` (`hold/hold-timings.json`): **18 of 18 units pass** (start-up 18, acquisition 18, hold 18 of 18). `STILL` never falls in 18 of 18 units.

| case | corner | largest span (mV) | `LOCK` rise | deadline | falls after rise | falls before rise | start-up | acquisition | hold | verdict |
|---|---|---|---|---|---|---|---|---|---|---|
| `up_0850` | mos_tt/1.200V/27C | 3.000 | 67.906 | 192.515 | 0 | none | pass | pass | pass | pass |
| `up_0850` | mos_ss/1.080V/125C | 3.000 | 69.690 | 192.515 | 0 | none | pass | pass | pass | pass |
| `up_0850` | mos_ff/1.320V/-40C | 3.000 | 67.440 | 192.515 | 0 | none | pass | pass | pass | pass |
| `dn_0850` | mos_tt/1.200V/27C | 3.000 | 67.906 | 192.515 | 0 | none | pass | pass | pass | pass |
| `dn_0850` | mos_ss/1.080V/125C | 3.000 | 69.690 | 192.515 | 0 | none | pass | pass | pass | pass |
| `dn_0850` | mos_ff/1.320V/-40C | 3.000 | 67.440 | 192.515 | 0 | none | pass | pass | pass | pass |
| `up_0895` | mos_tt/1.200V/27C | 3.000 | 67.906 | 192.515 | 0 | none | pass | pass | pass | pass |
| `up_0895` | mos_ss/1.080V/125C | 3.000 | 69.690 | 192.515 | 0 | none | pass | pass | pass | pass |
| `up_0895` | mos_ff/1.320V/-40C | 3.000 | 67.440 | 192.515 | 0 | none | pass | pass | pass | pass |
| `dn_0895` | mos_tt/1.200V/27C | 3.000 | 67.906 | 192.515 | 0 | none | pass | pass | pass | pass |
| `dn_0895` | mos_ss/1.080V/125C | 3.000 | 69.690 | 192.515 | 0 | none | pass | pass | pass | pass |
| `dn_0895` | mos_ff/1.320V/-40C | 3.000 | 67.440 | 192.515 | 0 | none | pass | pass | pass | pass |
| `up_1000` | mos_tt/1.200V/27C | 3.000 | 67.906 | 192.515 | 0 | none | pass | pass | pass | pass |
| `up_1000` | mos_ss/1.080V/125C | 3.000 | 69.690 | 192.515 | 0 | none | pass | pass | pass | pass |
| `up_1000` | mos_ff/1.320V/-40C | 3.000 | 67.440 | 192.515 | 0 | none | pass | pass | pass | pass |
| `dn_1000` | mos_tt/1.200V/27C | 3.000 | 67.906 | 192.515 | 0 | none | pass | pass | pass | pass |
| `dn_1000` | mos_ss/1.080V/125C | 3.000 | 69.690 | 192.515 | 0 | none | pass | pass | pass | pass |
| `dn_1000` | mos_ff/1.320V/-40C | 3.000 | 67.440 | 192.515 | 0 | none | pass | pass | pass | pass |

## Limits

- Reduced corner set with typical passives: no passive corner, no supply-temperature cross, no
  mismatch draw (#323). The hold margin above is a fraction of a millivolt and the corners pull
  against it (decision 0034, "Costs and limits").
- No device noise in these transients.
- Two start biases for the ramps (0.600 and 0.895 V) and three for the steps; the settled sweep covers
  0.600 to 1.000 V. Below 0.600 V nothing is measured on this sensor.
- Schematic level. `layout/vmov_cmp` still draws the earlier sensor (#553).
