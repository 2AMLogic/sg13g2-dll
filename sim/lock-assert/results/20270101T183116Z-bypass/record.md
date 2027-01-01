# lock-assert record 20270101T183116Z-bypass (issue #557)

**SIMULATED, never measured. Diagnostic on a MIXED MODEL at the reduced corner set. An INCOMPLETE
capture: four of six mixed-loop units and no isolated sensor replay. It gives no decision on the
decision-0033 bypass. No schematic, export or spec row changes on this evidence, and it does not
satisfy T1 item 9.**

## State

The paired inputs are those of the [staged record](../20270101T134232Z-bypass-staged/record.md),
rebuilt on a batch-capable host at `938938e2`: the control is `design/netlist/lock_detector.spice`
(sha256 `c1ad68d5…`, the 0035 sensor with the #545 start-up clear) and the candidate
(`7f5ae20f…`) adds the `TRACK` pin, phase NAND, inverter and a complementary switch across
`vsb0`–`vsb`. Every grid went through `klt sim --backend batch --wait-for-capacity 600`.
No simulator ran on the submitting host.

| part | side | corner | fleet job | submitted | launched | collected | state at the end of the step |
|---|---|---|---|---|---|---|---|
| loop | control | tt / 1.20 V / 27 °C | `klt-sim-103cbb232f538a0f1e9d081d3cb8` | 18:33:06 | - | - | **never launched**: every launch refused for capacity; staged, fleet status `pending` |
| loop | control | ss / 1.08 V / 125 °C | `klt-sim-103cbb232f538a0f8f162ee0751d` | 18:33:06 | 18:44:28 | 19:11:31 | collected |
| loop | control | ff / 1.32 V / −40 °C | `klt-sim-103cbb232f538a0f1bfa08be1b47` | 18:33:05 | 20:10:44 | 20:38:19 | collected |
| loop | bypass | tt / 1.20 V / 27 °C | `klt-sim-43dcfe2b44b5184081c4d1190cc5` | 18:33:24 | 18:52:39 | 19:22:02 | collected |
| loop | bypass | ss / 1.08 V / 125 °C | `klt-sim-43dcfe2b44b5184070507a528551` | 18:33:23 | 19:42:23 | 20:08:04 | collected |
| loop | bypass | ff / 1.32 V / −40 °C | `klt-sim-43dcfe2b44b518409679d70aaa8f` | 18:33:23 | - | - | **never launched**: every launch refused for capacity; staged, fleet status `pending` |
| sensor | control | all three | `klt-sim-b89e263da83a08f5acd1bb5a8f42` | 18:33:05 | 18:49:41 | 18:50:23 | collected, status pass, 3 of 3 corners; unit run times 31.9, 31.1, 31.4 s |
| sensor | bypass | all three | `klt-sim-9f735f06cf9cf43ed220c555c9d2` | 19:03:05 | 19:08:08 | 19:09:11 | collected, status pass, 3 of 3 corners; unit run times 34.9, 34.5, 34.2 s |

Times are UTC on 2027-01-01. The fleet's shared vCPU budget (`BATCH_MAX_VCPU=1024`, shared with
other sweeps) refused launches from the first submission at 18:33 to the end of the step
("Submission history"). That leaves both nominal sensor sweeps, one matched pair of loop units at
ss, the candidate alone at tt and the control alone at ff. The control at tt and the candidate at
ff never launched, and no replay was submitted.

`assert_probe.py evaluate` and `bypass_probe.py replay` refuse a run with a lost unit, so this
directory has no `timings.json`, `loop-trace.json` or `comparison.json`. The loop numbers below
are a **per-unit preview**. [`partial/loop_preview.py`](partial/loop_preview.py) applies those
tools' own per-unit functions to each collected unit and writes
[`partial/loop-preview.json`](partial/loop-preview.json) (see "Method"). They are not the graded
result, and the 41 and 26 mV figures are 0031 estimates for the previous sensor, not limits.

## What the collected units show

**No decision.** #557 rules that an incomplete capture yields none. The candidate passes only if
both acquisitions are on time at tt and ss. In the collected candidate units three of four
acquisitions are late, so a complete capture that confirms them is a miss whatever the
missing units show.

### ss / 1.08 V / 125 °C, the matched pair (times in ns, lags in mV)

| acquisition | side | first sustained window end | deadline | `LOCK` rise | margin (deadline − rise) | `STILL` last rise | `vsa − vsb` at the candidate's last opening | at quiet |
|---|---|---|---|---|---|---|---|---|
| power-up | control | 119.065 | 247.065 | 366.239 | −119.174 | 299.833 | −214.06 (36.550) | −176.85 |
| power-up | candidate | 120.064 | 248.064 | 355.239 | −107.174 | 288.710 | −169.05 (36.550) | −141.95 |
| re-enable | control | 1016.064 | 1144.064 | 1179.239 | −35.175 | 1111.881 | −24.93 (936.503) | −30.77 |
| re-enable | candidate | 1016.064 | 1144.064 | 1194.239 | −50.175 | 1127.700 | −40.88 (936.503) | −43.60 |

Row 8 passes on both sides and neither has a `row12_faults` entry. Both detectors are late in both
acquisitions. The candidate is 12.0 ns less late from power-up and **15.0 ns later after the
re-enable**. On both sides the phase flags are settled by 37.4 and 936.4 ns, before the first
sustained window begins, and `LOCK` follows `good` by 65.6 to 66.4 ns after the re-enable. Each
miss is the sensor's lag, not an unsettled flag.

- **Power-up.** VCTRL starts near the VDD rail and the reference tap `vsa` falls at 22.5 mV/ns
  5 ns into the run. With its switch conducting (220 to 403 µS) the candidate's copy `vsb` falls at
  4.5 to 5.1 mV/ns with 7.5 to 8.1 µA in the switch, whether it is 101 or 196 mV behind. A rate
  that does not follow the lag is a current limit, not the filter resistance. The inferred
  source is the leg's own sink, the only path that discharges `XCL` once the follower is cut
  off; the sink's current was not saved. When the flags pass the copy is 169 mV behind, against
  214 mV without the switch.
- **Re-enable.** The closed switch lets the copy follow the brief rail excursion upwards: at
  905 ns it rises at 9.2 mV/ns with 14 µA in the switch. The control's filter rejects most of that
  peak. At 920.5 ns the control's copy is still 11.9 mV below the reference tap while the
  candidate's is 26.6 mV above it. On the way back down the candidate's copy falls at 1.5 mV/ns
  at 920 ns with 2.0 µA in the switch, while the reference tap falls at 5.1 mV/ns. It reaches
  its last opening 40.9 mV behind, against 24.9 mV on the control at the same instant, with
  VCTRL 20.6 mV from its final value. At quiet the lags are 43.6 and 30.8 mV,
  17.6 and 4.8 mV more than the 26 mV estimate. `STILL` returns 15.8 ns later than on the
  control.

Decision 0033 expected a miss at ss for these two reasons, with 33 to 43 mV at opening on the
0031 sensor. The pair shows both on the 0035 sensor.

### tt / 1.20 V / 27 °C, the candidate alone

| acquisition | first sustained window end | deadline | `LOCK` rise | margin (deadline − rise) | `STILL` last rise | `vsa − vsb` at the last opening | at quiet |
|---|---|---|---|---|---|---|---|
| power-up | 126.058 | 254.058 | 309.451 | −55.393 | 243.677 | −75.20 (61.353) | −74.78 |
| re-enable | 1027.059 | 1155.059 | 1149.451 | +5.608 | 1083.705 | −17.94 (961.354) | −18.31 |

Row 8 passes with no `row12_faults` entry. From power-up the candidate is late by 55.4 ns: its
copy falls at 5.4 to 5.6 mV/ns with 9.0 to 9.7 µA in the switch from 5 to 30 ns, at lags of 103
to 201 mV, while `vsa` falls at 22.8 mV/ns 5 ns into the run. It is 75.2 mV behind at the last
opening and 74.8 mV at quiet, 33.8 mV beyond
the 41 mV estimate. After the re-enable it is on time by 5.6 ns with 17.9 mV at the last opening
and 18.3 mV at quiet. **The tt control did not
run**, so this run cannot say whether the switch helped at tt. The #554 figure of 4.4 ns late
belongs to the 0031 sensor.

### Switch conduction

Every low pulse of `s2_n` coincided with conduction: it closed the switch or found it closed
(34 and 33 pulses at tt, 19 and 19 at ss, power-up and re-enable). None was suppressed by gate
delay or switch capacitance. While `s2_n` toggles near the edge of the phase window the switch
opens and closes once per input cycle: 24 and 29 conducting intervals at tt, 12 and 17 at ss.
`s1` was also low during two pulses after power-up and one after the re-enable at each corner,
where attribution to `s2_n` alone is ambiguous. Over ±50 ps around an opening `vsb` moves by at
most 0.65 mV (tt) and 0.74 mV (ss), underlying slew included, beside tap drops of 2.85 to
3.32 mV.

### ff / 1.32 V / −40 °C, the control alone

Row 8 passes (T8 delay 1004.06 ps). `LOCK` never rises in either acquisition: the verdict is
absent at both deadlines, 265.054 and 1165.054 ns. `s2_n` never settles. It crosses VDD/2 1523
times before the disable, last at 799.347 ns, and 2126 times after the re-enable, last at 1999.220
and 1999.342 ns, and ends low. `s1` is high from 3.217 and 903.217 ns. `STILL` returns at 263.089
and 1107.642 ns, 2.0 and 57.4 ns before the deadlines, less than the 65 to 66 ns the count took at
the other corners.

Assertion at ff on the 0035 control is therefore **not demonstrated**, for the phase-window reason
#554 reported and #556 and decision 0034 carry. That the sensor alone would have left too little
time for the count is an estimate from those two intervals, not a run. The candidate at ff did not
run.

### Nominal sensor sweeps, complete on both sides

The five original slew cases ran at all three corners on both decks with the candidate's `TRACK`
held low, and both envelopes pass the probe's per-envelope checks
([`partial/sensor-nominal.json`](partial/sensor-nominal.json)).

- **The off switch costs 0.5 to 1.1 ns** across the four slews. After the 1 ns slew from the VDD
  rail `STILL` returns in 260.9 / 287.4 / 252.2 ns (tt / ss / ff) on the control and
  261.7 / 288.5 / 252.9 ns on the candidate. The settled tap drops are the same on both,
  3.26 / 2.95 / 3.37 mV. At ss the candidate's copy settles 10 µV from the reference tap
  (−0.0102 mV against −0.0001 mV); at tt and ff the two decks differ by 0.1 µV or less. The cause
  is not separated by a run.
- **The 0035 sensor alone is slower than the 0031 sensor** after the same slew: #554 read
  235.7 / 262.4 / 223.1 ns.
- **`STILL` is high with VCTRL at the VSS rail** on both decks, where the taps collapse
  (`vsah − vsa` under 0.02 mV). It drops 1.0 to 1.6 ns into the `low` slew. On the 0031 sensor
  it was low at that rail (#554).

## Method

**Stimulus and decks** are the paired experiment's, unchanged: 1 GHz, 2 µs, `s5c_reenable`
(disable at 800 ns, re-enable at 900 ns), 20 fF on `LOCK`, typical passives, and the five nominal
slew cases for the sensor. Both loop requests carry the same 5,024 measurement cards.

| file | sha256 |
|---|---|
| [`control/lock_detector.spice`](control/lock_detector.spice) (byte-identical to `design/netlist/lock_detector.spice`) | `c1ad68d5953903b20fda0420dc20ef8ce7f1cee137d36af8633785e18936416c` |
| [`bypass/lock_detector.spice`](bypass/lock_detector.spice) | `7f5ae20f7012ca1a302ef506417041a86df427f01a5f6a48c2f863ba011bbb44` |
| `control/loop/decks/tb_f100.spice`, `bypass/loop/decks/tb_f100.spice` | `7c7b59165ca71089b961bb316baddd4ea26b20601d664257cd7615158407878a` |
| `control/loop/decks/dut/mixed_lock.spice` | `f2f846383ac7374752ac57706325f461411f42eab56759347a549e2e051dd713` |
| `bypass/loop/decks/dut/mixed_lock.spice` | `de50864590333f4eaa01defeec151faf1c2e5ad0a2178ca5954166910de521a4` |
| `control/sensor/decks/slew.spice` | `9f0e37b5a353df00b08e7629a0b7fef5835074d145199a5afeefae92ad926c25` |
| `bypass/sensor/decks/slew.spice` | `1487bd448353e0a924cc0c6fb84e8d6ce0ffe2f80dee423709ca12d849e41fac` |
| `sim/lock-assert/dll_mixed_loop.spice` | `367ff4c8f7ebbecb1671fabbaf112a65d95bb630f944e8d37296a9d0aca02c2a` |

**Loop preview.** For each collected unit `partial/loop_preview.py` calls

- `assert_probe.loop_corner`, the function `evaluate` applies to each unit: the exact 64-cycle
  predicate, the 128-cycle deadline and the row 12 interval rules, from the unit's envelope
  measurements alone;
- `bypass_probe.assertion_summary`: the signed margin and each acquisition's flag edges;
- `bypass_probe.loop_wave` and `observations` where the candidate's waveform exists: the waveform
  must agree with the envelope's tap samples (1 µV) and flag crossings (1 fs) before it is
  sampled at each switch opening and at quiet, with the 50 µS conduction convention of the
  [probe README](../../README.md#reading-the-comparison);
- its own `tracking` table: the candidate's `vsb` and `vsa` slopes over ±0.5 ns, the summed
  channel conductance and the summed absolute channel current, at fixed times where the switch
  conducts throughout.

**Not run:** `evaluate`'s envelope-level checks (three units, deck and DUT identity, model
sections, capture duration), `dllbench.py grade`, and the isolated sensor replays. Quiet is
the probe's timing diagnostic, the first solver point after the last VCTRL excursion more than
5 mV from the acquisition's last sample. It does not change the Locked predicate.

**Sensor tables.** `partial/sensor_preview.py` runs `check_results`, `check_duration` and
`check_simulated` on each sensor envelope and then `sensor_corner`. `check_identity` needs the
loop envelope and was not run.

**One tool gap met on the way.** `klt sim --resume` harvests a finished unit into
`artifacts/f100/<corner>/`, and the resumed envelope records that path. The first submission
kept it under `artifacts/f100/<job>/<corner>/`. `lock_history.waveform_path` accepts only the
second shape for a run of several jobs, so `bypass_probe.py` refuses the waveform of a resumed
run ("raw artifact path disagrees with request, corner or shard", #571). The preview replaces
that lookup alone and accepts exactly those two shapes for the corner's own directory and job.
The candidate's archived report is a resumed one. The control's came from
`klt sim --attach <batch-shards.json> --collect-partial`, which keeps the first shape.

## Limits

- **Incomplete.** One matched corner, ss. No control at tt, no candidate at ff, no isolated
  replay, no `evaluate`. The regressions of 0035 were not attempted.
- **The loop is a model** (70 µA into 1 pF, behavioural T8 edge, no PDK device). How fast
  `dll_top` approaches lock decides the lag when VCTRL goes quiet, and `dll_top` does not lock at
  a reduced corner yet.
- **Three reduced corners at most, typical passives, no mismatch, no extraction, one bias per
  corner, 1 GHz.** The switch widths are trial values.
- **Transients carry no device noise.**

## Submission history

All times UTC, 2027-01-01, from `loom-crew-1`. Client klt `0.10.19.dev147+ge529ab2cdb5c`, runner
klt `0.10.9` (`runner_compatibility: match`), ngspice 47, spot `c7i.4xlarge` for the sensor jobs.

- 18:31 `bypass_probe.py make`, `sim/check-pins.sh` ok, both `dllbench.py check` runs ok
  (3 units, 5,024 measurements each). Four batch dry runs valid
  (`*/loop/dry-run.json`, `*/sensor/dry-run.json`).
- 18:32:44 to 18:32:49 the four grids were submitted. Every launch was refused with
  `batch_no_capacity` (limit `shared_vcpu_budget`): the refusals report 352 to 480 vCPU running,
  480 to 672 vCPU in admitted launches not yet in the inventory and further held launches,
  against `BATCH_MAX_VCPU=1024`. The budget is shared with other sweeps.
- **Sensor, control.** `klt-sim-b89e263da83a08f5acd1bb5a8f42` launched at 18:49:41 after one
  refusal and passed (3 of 3).
- **Sensor, candidate.** The same request took three submissions. `…4f1d0a1faaed` and
  `…80f112b25f87` each exhausted the 600 s wait (`slew.attempt1.*`, `slew.attempt2.*`); each was
  cancelled before the next submission so it held no launch. `klt-sim-9f735f06cf9cf43ed220c555c9d2`
  launched at 19:08 and passed (3 of 3).
- **Loop, control.** One job per corner. ss launched at 18:44:28 and was collected at 19:11:31.
  tt and ff were refused through the first 600 s wait and three capacity retry passes; the
  client ended at 19:54:25 with exit 4 (`f100.attempt1.stderr`). `klt sim --resume` at 19:54:48
  harvested ss and retried both. ff launched at 20:10:44, 28 s before that client was stopped for
  its report, ran on in the fleet and was collected at 20:38:19 with `klt sim --attach
  <batch-shards.json> --collect-partial`, which launches nothing (`f100.collect.stderr`). tt was
  never launched.
- **Loop, candidate.** tt launched at 18:52:39 (collected 19:22:02) and ss at 19:42:23. The
  submitting session's own 90 minute limit stopped the client at 20:02 before ss finished
  (`f100.attempt1.stderr`); the fleet job ran on. `--resume` at 20:07:30 harvested tt and ss
  (collected 20:08:04). That client was then stopped for its report. ff was never launched.
- No batch job was launched for the isolated replays, which need all six loop captures.

Simulator notices: `dc_homotopy_recovery` (info, the operating point was found by gmin stepping)
at every collected unit, and at tt of the control sensor deck a `singular_matrix` warning on
`xhold.lp3` ahead of the same recovery. The sensor envelopes warn that the runners omitted the
process section names and library hashes (`batch_process_sections_unconfirmed`).

## Tables

Printed by `partial/loop_preview.py` and `partial/sensor_preview.py`.

### Collected loop units: row 8 on the final 64-cycle window

| corner | side | T8 delay mean / min / max (ps) | ripple (mV) | VCTRL final (V) | clear of VSS / VDD (V) | row 8 | unit run time (s) | simulator notices |
|---|---|---|---|---|---|---|---|---|
| tt / 1.20 V / 27 °C | bypass | 1009.03 / 1008.89 / 1009.18 | 0.033 | 0.7438 | 0.744 / 0.456 | pass | 1722.7 | dc_homotopy_recovery |
| ss / 1.08 V / 125 °C | control | 1013.31 / 1013.27 / 1013.35 | 0.026 | 0.6650 | 0.665 / 0.415 | pass | 1602.3 | dc_homotopy_recovery |
| ss / 1.08 V / 125 °C | bypass | 1013.43 / 1013.37 / 1013.47 | 0.030 | 0.6649 | 0.665 / 0.415 | pass | 1496.4 | dc_homotopy_recovery |
| ff / 1.32 V / −40 °C | control | 1004.06 / 1004.04 / 1004.09 | 0.031 | 0.8246 | 0.825 / 0.495 | pass | 1577.6 | dc_homotopy_recovery |

### Collected loop units: assertion, exact predicate (times in ns)

| corner | acquisition | side | first sustained window end | deadline | `LOCK` rise | margin (deadline − rise) | verdict | `row12_faults` |
|---|---|---|---|---|---|---|---|---|
| tt / 1.20 V / 27 °C | power-up | bypass | 126.058 | 254.058 | 309.451 | -55.393 | late | none |
| tt / 1.20 V / 27 °C | re-enable | bypass | 1027.059 | 1155.059 | 1149.451 | +5.608 | on time | none |
| ss / 1.08 V / 125 °C | power-up | control | 119.065 | 247.065 | 366.239 | -119.174 | late | none |
| ss / 1.08 V / 125 °C | power-up | bypass | 120.064 | 248.064 | 355.239 | -107.174 | late | none |
| ss / 1.08 V / 125 °C | re-enable | control | 1016.064 | 1144.064 | 1179.239 | -35.175 | late | none |
| ss / 1.08 V / 125 °C | re-enable | bypass | 1016.064 | 1144.064 | 1194.239 | -50.175 | late | none |
| ff / 1.32 V / −40 °C | power-up | control | 137.054 | 265.054 | - | - | absent | none |
| ff / 1.32 V / −40 °C | re-enable | control | 1037.054 | 1165.054 | - | - | absent | none |

### Collected loop units: flag edges in each acquisition (VDD/2 crossings; count / last edge in ns
/ level at its end)

| corner | acquisition | side | `s1` | `s2_n` | `STILL` |
|---|---|---|---|---|---|
| tt / 1.20 V / 27 °C | power-up | bypass | 1 / 3.300 / high | 67 / 61.305 / high | 2 / 243.677 / high |
| tt / 1.20 V / 27 °C | re-enable | bypass | 4 / 903.300 / high | 66 / 961.305 / high | 2 / 1083.705 / high |
| ss / 1.08 V / 125 °C | power-up | control | 3 / 4.409 / high | 41 / 37.418 / high | 2 / 299.833 / high |
| ss / 1.08 V / 125 °C | power-up | bypass | 3 / 4.423 / high | 37 / 36.432 / high | 2 / 288.710 / high |
| ss / 1.08 V / 125 °C | re-enable | control | 4 / 903.409 / high | 40 / 936.418 / high | 2 / 1111.881 / high |
| ss / 1.08 V / 125 °C | re-enable | bypass | 4 / 903.423 / high | 38 / 936.432 / high | 2 / 1127.700 / high |
| ff / 1.32 V / −40 °C | power-up | control | 1 / 3.217 / high | 1523 / 799.347 / low | 2 / 263.089 / high |
| ff / 1.32 V / −40 °C | re-enable | control | 4 / 903.217 / high | 2126 / 1999.342 / low | 2 / 1107.642 / high |

### Collected loop units: what gated the count after the re-enable (times in ns)

| corner | side | VCTRL within 5 mV | both flags high from | VCTRL left then (mV) | window end | `STILL` last rise | after 5 mV settle | after window end | `good` last rise | `good` to `LOCK` |
|---|---|---|---|---|---|---|---|---|---|---|
| tt / 1.20 V / 27 °C | bypass | 965.05 | 961.305 | 5.9 | 1027.059 | 1083.705 | 118.655 | 56.647 | 1084.286 | 65.165 |
| ss / 1.08 V / 125 °C | control | 952.05 | 936.418 | 21.4 | 1016.064 | 1111.881 | 159.831 | 95.817 | 1112.807 | 66.432 |
| ss / 1.08 V / 125 °C | bypass | 951.05 | 936.432 | 20.6 | 1016.064 | 1127.700 | 176.650 | 111.637 | 1128.619 | 65.620 |
| ff / 1.32 V / −40 °C | control | 973.05 | - | - | 1037.054 | 1107.642 | 134.592 | 70.588 | - | - |

### tt / 1.20 V / 27 °C: switch conduction on the candidate (50 µS threshold)

| interval | conducting intervals | first closes (ns) | last opens (ns) | `s2_n` low pulses | closed the switch | switch already on | no conduction | `s1` also low | peak gds (µS) | peak abs ids (µA) |
|---|---|---|---|---|---|---|---|---|---|---|
| power-up | 24 | 0.000 | 61.353 | 34 | 23 | 13 | 0 | 2 | 860 | 23.6 |
| disabled | 0 | - | - | 0 | 0 | 0 | 0 | 0 | - | - |
| re-enable | 29 | 901.432 | 961.354 | 33 | 29 | 4 | 0 | 1 | 1005 | 98.5 |

### tt / 1.20 V / 27 °C: the candidate's copy while its switch conducts

| t (ns) | VCTRL (V) | `vsa − vsb` (mV) | `vsb0 − vsb` (mV) | `vsb` slew (mV/ns) | `vsa` slew (mV/ns) | switch gds (µS) | switch abs ids (µA) |
|---|---|---|---|---|---|---|---|
| 5 | 1.0438 | -102.53 | -11.70 | -5.41 | -22.79 | 772 | 9.27 |
| 10 | 0.9506 | -155.46 | -13.78 | -5.54 | -11.46 | 676 | 9.65 |
| 20 | 0.8494 | -201.21 | -17.18 | -5.62 | -6.44 | 504 | 9.24 |
| 30 | 0.7989 | -191.09 | -20.48 | -5.57 | -2.99 | 390 | 8.99 |
| 905 | 1.0200 | 143.58 | 45.53 | 13.03 | -21.01 | 350 | 21.61 |
| 910 | 0.9374 | 34.82 | 7.56 | 2.01 | -12.31 | 439 | 3.47 |
| 920 | 0.8457 | -38.39 | -8.45 | -2.80 | -5.61 | 471 | 4.17 |
| 930 | 0.7972 | -50.44 | -9.25 | -3.26 | -3.09 | 547 | 5.29 |

### tt / 1.20 V / 27 °C: taps at switch openings and at quiet (mV, common timestamps; sides: bypass)

| t (ns) | event | `TRACK` (V) | control `vsa − vsb` | candidate `vsa − vsb` | candidate `vsb` step | candidate tap drops up / down | control tap drops up / down | 0031 estimate minus abs lag, control / candidate |
|---|---|---|---|---|---|---|---|---|
| 38.401 | open | 0.535 | - | -164.60 | -0.20 | 3.17 / 3.17 | - | - / - |
| 39.392 | open | 0.436 | - | -161.04 | -0.17 | 3.18 / 3.18 | - | - / - |
| 58.353 | open | 0.905 | - | -86.09 | -0.61 | 3.32 / 3.32 | - | - / - |
| 60.353 | open | 0.906 | - | -78.74 | -0.60 | 3.32 / 3.32 | - | - / - |
| 61.353 | open | 0.911 | - | -75.20 | -0.60 | 3.32 / 3.32 | - | - / - |
| 62.290 | bypass_power_up_quiet | 0.002 | - | -74.78 | -0.15 | 3.23 / 3.23 | - | - / -33.8 |
| 933.362 | open | 0.937 | - | -49.63 | -0.44 | 3.25 / 3.25 | - | - / - |
| 934.358 | open | 0.919 | - | -48.84 | -0.49 | 3.26 / 3.27 | - | - / - |
| 939.351 | open | 0.931 | - | -43.52 | -0.65 | 3.29 / 3.29 | - | - / - |
| 960.354 | open | 0.900 | - | -18.91 | -0.46 | 3.28 / 3.29 | - | - / - |
| 961.354 | open | 0.900 | - | -17.94 | -0.46 | 3.28 / 3.29 | - | - / - |
| 964.093 | bypass_reenable_quiet | 0.000 | - | -18.31 | -0.04 | 3.25 / 3.25 | - | - / 22.7 |

The table keeps the first two and last two openings of each interval and its largest lag and step;
all 53 are in the JSON. Over all openings the candidate's absolute lag spans 17.94 to 164.60 mV
and its absolute `vsb` step 0.004 to 0.647 mV.

### ss / 1.08 V / 125 °C: switch conduction on the candidate (50 µS threshold)

| interval | conducting intervals | first closes (ns) | last opens (ns) | `s2_n` low pulses | closed the switch | switch already on | no conduction | `s1` also low | peak gds (µS) | peak abs ids (µA) |
|---|---|---|---|---|---|---|---|---|---|---|
| power-up | 12 | 0.000 | 36.550 | 19 | 11 | 9 | 0 | 2 | 477 | 15.9 |
| disabled | 0 | - | - | 0 | 0 | 0 | 0 | 0 | - | - |
| re-enable | 17 | 901.655 | 936.503 | 19 | 17 | 2 | 0 | 1 | 486 | 45.8 |

### ss / 1.08 V / 125 °C: the candidate's copy while its switch conducts

| t (ns) | VCTRL (V) | `vsa − vsb` (mV) | `vsb0 − vsb` (mV) | `vsb` slew (mV/ns) | `vsa` slew (mV/ns) | switch gds (µS) | switch abs ids (µA) |
|---|---|---|---|---|---|---|---|
| 5 | 0.9281 | -100.76 | -17.52 | -4.54 | -22.50 | 403 | 7.47 |
| 10 | 0.8383 | -158.86 | -22.09 | -4.98 | -10.35 | 335 | 8.05 |
| 20 | 0.7464 | -196.37 | -29.26 | -5.06 | -5.63 | 220 | 7.56 |
| 905 | 0.8971 | 146.88 | 45.99 | 9.17 | -19.73 | 227 | 14.00 |
| 910 | 0.8212 | 49.58 | 12.98 | 2.22 | -10.80 | 267 | 3.75 |
| 920 | 0.7388 | -23.64 | -6.28 | -1.50 | -5.06 | 301 | 1.96 |

### ss / 1.08 V / 125 °C: taps at switch openings and at quiet (mV, common timestamps; sides:
control, bypass)

| t (ns) | event | `TRACK` (V) | control `vsa − vsb` | candidate `vsa − vsb` | candidate `vsb` step | candidate tap drops up / down | control tap drops up / down | 0031 estimate minus abs lag, control / candidate |
|---|---|---|---|---|---|---|---|---|
| 25.576 | open | 0.362 | -230.91 | -194.59 | -0.07 | 2.88 / 2.88 | 2.93 / 2.93 | - / - |
| 26.565 | open | 0.289 | -230.56 | -193.18 | -0.10 | 2.88 / 2.88 | 2.93 / 2.93 | - / - |
| 35.551 | open | 0.307 | -216.19 | -171.83 | -0.21 | 2.93 / 2.93 | 2.94 / 2.94 | - / - |
| 36.550 | open | 0.322 | -214.06 | -169.05 | -0.23 | 2.93 / 2.93 | 2.94 / 2.94 | - / - |
| 52.102 | control_power_up_quiet | 0.000 | -176.85 | -141.95 | -0.26 | 2.89 / 2.89 | 2.89 / 2.89 | -150.9 / -115.9 |
| 52.106 | bypass_power_up_quiet | 0.000 | -176.86 | -142.00 | -0.26 | 2.85 / 2.86 | 2.90 / 2.90 | -150.9 / -116.0 |
| 920.520 | open | 0.916 | 11.91 | -26.59 | -0.26 | 2.92 / 2.92 | 2.92 / 2.92 | - / - |
| 921.506 | open | 0.915 | 7.69 | -29.70 | -0.43 | 2.93 / 2.93 | 2.93 / 2.93 | - / - |
| 930.500 | open | 0.897 | -17.26 | -40.94 | -0.74 | 2.96 / 2.96 | 2.94 / 2.94 | - / - |
| 935.503 | open | 0.888 | -23.75 | -40.87 | -0.74 | 2.96 / 2.96 | 2.93 / 2.93 | - / - |
| 936.503 | open | 0.883 | -24.93 | -40.88 | -0.74 | 2.96 / 2.96 | 2.94 / 2.94 | - / - |
| 950.105 | bypass_reenable_quiet | 0.000 | -30.77 | -43.60 | -0.08 | 2.86 / 2.86 | 2.89 / 2.89 | -4.8 / -17.6 |
| 951.105 | control_reenable_quiet | 0.000 | -30.66 | -43.40 | -0.08 | 2.86 / 2.86 | 2.85 / 2.86 | -4.7 / -17.4 |

The table keeps the first two and last two openings of each interval and its largest lag and step;
all 29 are in the JSON. Over all openings the candidate's absolute lag spans 26.59 to 194.59 mV
and its absolute `vsb` step 0.072 to 0.740 mV.

### Nominal sensor sweeps

#### control

##### Sensor alone: `STILL` after a slew to the lock bias (times in ns)

| corner | case | VCTRL from -> to (V) | slew | `STILL` before | drop | sustained recovery | after slew end | observed after slew | class |
|---|---|---|---|---|---|---|---|---|---|
| mos_tt/1.200V/27C | `fast` | 1.2000 -> 0.7482 | 1 | high | 302.345 | 561.942 | 260.942 | 1499 | recovered |
| mos_tt/1.200V/27C | `w64` | 1.2000 -> 0.7482 | 64 | high | 309.562 | 592.217 | 228.217 | 1436 | recovered |
| mos_tt/1.200V/27C | `w256` | 1.2000 -> 0.7482 | 256 | high | 318.068 | 729.032 | 173.032 | 1244 | recovered |
| mos_tt/1.200V/27C | `low` | 0.0000 -> 0.7482 | 1 | high | 301.228 | 553.716 | 252.716 | 1499 | recovered |
| mos_tt/1.200V/27C | `hold` | 0.7482 -> 0.7482 | - | high | - | - | - | - | control: no drop |
| mos_ss/1.080V/125C | `fast` | 1.0800 -> 0.6734 | 1 | high | 302.983 | 588.420 | 287.420 | 1499 | recovered |
| mos_ss/1.080V/125C | `w64` | 1.0800 -> 0.6734 | 64 | high | 311.554 | 619.479 | 255.479 | 1436 | recovered |
| mos_ss/1.080V/125C | `w256` | 1.0800 -> 0.6734 | 256 | high | 321.310 | 753.248 | 197.248 | 1244 | recovered |
| mos_ss/1.080V/125C | `low` | 0.0000 -> 0.6734 | 1 | high | 301.611 | 579.080 | 278.080 | 1499 | recovered |
| mos_ss/1.080V/125C | `hold` | 0.6734 -> 0.6734 | - | high | - | - | - | - | control: no drop |
| mos_ff/1.320V/-40C | `fast` | 1.3200 -> 0.8230 | 1 | high | 301.925 | 553.165 | 252.165 | 1499 | recovered |
| mos_ff/1.320V/-40C | `w64` | 1.3200 -> 0.8230 | 64 | high | 307.606 | 581.253 | 217.253 | 1436 | recovered |
| mos_ff/1.320V/-40C | `w256` | 1.3200 -> 0.8230 | 256 | high | 314.468 | 719.400 | 163.400 | 1244 | recovered |
| mos_ff/1.320V/-40C | `low` | 0.0000 -> 0.8230 | 1 | high | 300.982 | 545.642 | 244.642 | 1499 | recovered |
| mos_ff/1.320V/-40C | `hold` | 0.8230 -> 0.8230 | - | high | - | - | - | - | control: no drop |

##### Sensor alone: filter lag `vsa - vsb` after the 1 ns slews (mV), and the settled thresholds

| corner | case | +10 | +20 | +40 | +60 | +80 | +100 | +120 | +160 | +200 | +250 | +300 | +400 | end | `vsah - vsa` / `vsa - vsal` at end |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| mos_tt/1.200V/27C | `fast` | -339.49 | -286.70 | -197.26 | -132.81 | -88.51 | -58.67 | -38.77 | -16.88 | -7.38 | -2.63 | -0.94 | -0.12 | -0.000 | 3.26 / 3.26 |
| mos_tt/1.200V/27C | `low` | 328.81 | 265.61 | 172.77 | 112.95 | 74.17 | 48.87 | 32.30 | 14.18 | 6.22 | 2.21 | 0.80 | 0.10 | -0.000 | 3.26 / 3.26 |
| mos_ss/1.080V/125C | `fast` | -299.28 | -255.65 | -181.53 | -126.73 | -87.65 | -60.29 | -41.33 | -19.32 | -9.05 | -3.51 | -1.36 | -0.21 | -0.000 | 2.95 / 2.95 |
| mos_ss/1.080V/125C | `low` | 290.58 | 240.47 | 161.76 | 109.24 | 74.10 | 50.44 | 34.43 | 16.14 | 7.58 | 2.95 | 1.14 | 0.18 | -0.000 | 2.95 / 2.95 |
| mos_ff/1.320V/-40C | `fast` | -383.52 | -326.78 | -223.81 | -148.04 | -96.69 | -62.77 | -40.62 | -16.98 | -7.13 | -2.42 | -0.82 | -0.10 | -0.001 | 3.37 / 3.37 |
| mos_ff/1.320V/-40C | `low` | 384.12 | 306.65 | 195.69 | 125.52 | 80.87 | 52.30 | 33.93 | 14.33 | 6.05 | 2.04 | 0.70 | 0.08 | -0.001 | 3.37 / 3.37 |

#### bypass

##### Sensor alone: `STILL` after a slew to the lock bias (times in ns)

| corner | case | VCTRL from -> to (V) | slew | `STILL` before | drop | sustained recovery | after slew end | observed after slew | class |
|---|---|---|---|---|---|---|---|---|---|
| mos_tt/1.200V/27C | `fast` | 1.2000 -> 0.7482 | 1 | high | 302.343 | 562.720 | 261.720 | 1499 | recovered |
| mos_tt/1.200V/27C | `w64` | 1.2000 -> 0.7482 | 64 | high | 309.561 | 592.915 | 228.915 | 1436 | recovered |
| mos_tt/1.200V/27C | `w256` | 1.2000 -> 0.7482 | 256 | high | 318.063 | 729.617 | 173.617 | 1244 | recovered |
| mos_tt/1.200V/27C | `low` | 0.0000 -> 0.7482 | 1 | high | 301.229 | 554.353 | 253.353 | 1499 | recovered |
| mos_tt/1.200V/27C | `hold` | 0.7482 -> 0.7482 | - | high | - | - | - | - | control: no drop |
| mos_ss/1.080V/125C | `fast` | 1.0800 -> 0.6734 | 1 | high | 302.982 | 589.511 | 288.511 | 1499 | recovered |
| mos_ss/1.080V/125C | `w64` | 1.0800 -> 0.6734 | 64 | high | 311.550 | 620.512 | 256.512 | 1436 | recovered |
| mos_ss/1.080V/125C | `w256` | 1.0800 -> 0.6734 | 256 | high | 321.296 | 754.162 | 198.162 | 1244 | recovered |
| mos_ss/1.080V/125C | `low` | 0.0000 -> 0.6734 | 1 | high | 301.615 | 579.611 | 278.611 | 1499 | recovered |
| mos_ss/1.080V/125C | `hold` | 0.6734 -> 0.6734 | - | high | - | - | - | - | control: no drop |
| mos_ff/1.320V/-40C | `fast` | 1.3200 -> 0.8230 | 1 | high | 301.924 | 553.916 | 252.916 | 1499 | recovered |
| mos_ff/1.320V/-40C | `w64` | 1.3200 -> 0.8230 | 64 | high | 307.605 | 581.898 | 217.898 | 1436 | recovered |
| mos_ff/1.320V/-40C | `w256` | 1.3200 -> 0.8230 | 256 | high | 314.464 | 719.932 | 163.932 | 1244 | recovered |
| mos_ff/1.320V/-40C | `low` | 0.0000 -> 0.8230 | 1 | high | 300.983 | 546.232 | 245.232 | 1499 | recovered |
| mos_ff/1.320V/-40C | `hold` | 0.8230 -> 0.8230 | - | high | - | - | - | - | control: no drop |

##### Sensor alone: filter lag `vsa - vsb` after the 1 ns slews (mV), and the settled thresholds

| corner | case | +10 | +20 | +40 | +60 | +80 | +100 | +120 | +160 | +200 | +250 | +300 | +400 | end | `vsah - vsa` / `vsa - vsal` at end |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| mos_tt/1.200V/27C | `fast` | -340.08 | -287.45 | -198.08 | -133.54 | -89.11 | -59.13 | -39.12 | -17.07 | -7.48 | -2.67 | -0.96 | -0.12 | -0.000 | 3.26 / 3.26 |
| mos_tt/1.200V/27C | `low` | 329.10 | 265.99 | 173.21 | 113.36 | 74.51 | 49.15 | 32.52 | 14.30 | 6.29 | 2.25 | 0.81 | 0.10 | -0.000 | 3.26 / 3.26 |
| mos_ss/1.080V/125C | `fast` | -299.77 | -256.26 | -182.22 | -127.38 | -88.21 | -60.75 | -41.69 | -19.54 | -9.18 | -3.58 | -1.40 | -0.22 | -0.010 | 2.95 / 2.95 |
| mos_ss/1.080V/125C | `low` | 290.84 | 240.81 | 162.16 | 109.62 | 74.43 | 50.71 | 34.65 | 16.27 | 7.66 | 2.98 | 1.15 | 0.17 | -0.010 | 2.95 / 2.95 |
| mos_ff/1.320V/-40C | `fast` | -384.14 | -327.66 | -224.83 | -148.93 | -97.39 | -63.30 | -41.02 | -17.18 | -7.24 | -2.46 | -0.84 | -0.10 | -0.001 | 3.37 / 3.37 |
| mos_ff/1.320V/-40C | `low` | 384.44 | 307.07 | 196.17 | 125.97 | 81.24 | 52.60 | 34.15 | 14.45 | 6.12 | 2.07 | 0.71 | 0.08 | -0.001 | 3.37 / 3.37 |

## Finishing the run

Still owed for #557: the control at tt and the candidate at ff, then `dllbench.py grade`,
`evaluate`, `replay`, the three replay
grids, `report` and the nine-entry waveform manifest. Two ways to get there, both from the
repository root on a batch-capable host.

**A fresh directory** needs nothing but fleet capacity: follow the
[probe README](../../README.md#paired-bypass-experiment) with a new output path. The units
collected here run again.

**Resuming this directory** keeps them. It needs the pinned PDK under `/home/ubuntu/share/pdk`
(the requests name that path), the fleet jobs still in the job bucket (objects expire after
30 days) and, for `replay` and `report`, the harness change in #571.

```bash
set -eu
source sim/harness/env.sh
sim/check-pins.sh
bench=sim/lock-assert
out="$bench/results/20270101T183116Z-bypass"
klt artifact get "$out/waveforms.manifest.json" --all -o .    # the collected units' waveforms

for side in control bypass; do
    dir="$out/$side/loop"
    klt sim "$dir/requests/f100.request.json" --backend batch --wait-for-capacity 600 --resume \
        --format json -o "$dir/artifacts/f100" --report-out "$dir/f100.envelope.json" \
        > /dev/null 2> "$dir/f100.resume2.stderr" || test "$?" -eq 3
    python3 -I sim/harness/dllbench.py grade "$bench" "$dir" || test "$?" -eq 6
    python3 -I "$bench/assert_probe.py" evaluate "$out/$side"
done
```

`klt sim` exits 4 while a launch is still refused; repeat the resume. It collects every unit
whose fleet job finished, polls one still running and launches a staged job under the id the
shard map records. `batch-shards.json`, `batch-run-history.json` and `checkpoint.json` are klt's
state for these submissions and change when one is resumed. The evidence of this step is in the
other files listed below, which a resume does not write to. Whether `evaluate` accepts a resumed
envelope is not established (#571).

## Regenerating the preview

From the repository root, with the three waveforms restored:

```bash
run=sim/lock-assert/results/20270101T183116Z-bypass
klt artifact get "$run/waveforms.manifest.json" --all -o .
tmp=$(mktemp -d)
python3 -I "$run/partial/loop_preview.py" "$run" "$tmp/loop-preview.json" > "$tmp/loop-preview.md"
python3 -I "$run/partial/sensor_preview.py" "$run" "$tmp/sensor-nominal.json" > "$tmp/sensor-nominal.md"
cmp "$run/partial/loop-preview.json" "$tmp/loop-preview.json"
cmp "$run/partial/sensor-nominal.json" "$tmp/sensor-nominal.json"
```

The sensor preview needs no waveform. Neither needs a simulator or the fleet.

## Files

- `control/`, `bypass/`: `lock_detector.spice`, `dut.json`, and for `loop/` and `sensor/` the decks,
  requests, `dry-run.json` and `manifest.json` as `bypass_probe.py make` wrote them.
- `*/sensor/slew.envelope.json`, `slew.stderr`, `artifacts/slew/`: the two complete sensor sweeps.
  `bypass/sensor/slew.attempt{1,2}.*`: the two refused submissions of the same request
  (stderr, gzipped error envelope, cancel receipt).
- `*/loop/f100.partial.envelope.json.gz`: each side's last `klt sim` report, with `lost_shard`
  for the units that did not run. `f100.attempt1.stderr` and `f100.resume1.stderr`: the client
  logs. `artifacts/f100/`: klt's shard map, run history and checkpoint, the fleet receipts and
  each collected unit's deck as run, in both layouts described under "Method".
- `partial/loop_preview.py`, `partial/loop-preview.json`: the per-unit preview, every number in
  the loop tables above and the event lists behind them. The tool prints the tables.
- `partial/sensor_preview.py`, `partial/sensor-nominal.json`: the same for the sensor tables.
- `waveforms.manifest.json`: the four collected loop waveforms in the artifact store, each
  `ok` in `klt artifact verify`. The complete run owes nine.
