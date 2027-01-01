# lock-assert record 20270101T071638Z (issue #554)

**SIMULATED, never measured. Diagnostic on a MIXED MODEL at the reduced corner set: a behavioural
loop around the pre-#545 transistor-level lock detector. Not a graded spec result; it does not
satisfy T1 item 9 and no corner count here is the spec's.**

## Outcome

After a disable at 800 ns and a re-enable at 900 ns that sends VCTRL to the VDD rail and back to lock,
the loaded `LOCK` pin (20 fF) misses row 12's 128-cycle assertion deadline at all three reduced
corners of this model:

| corner | deadline (ns) | `LOCK` rises at VDD/2 (ns) | result |
|---|---|---|---|
| tt / 1.20 V / 27 °C | 1153.058 | 1157.451 | late by 4.393 ns |
| ss / 1.08 V / 125 °C | 1146.064 | 1162.239 | late by 16.175 ns |
| ff / 1.32 V / −40 °C | 1165.054 | never | low from the deadline to the end of the run, 834.9 ns later |

Row 8 passed at all three corners over the completed launches. **The archive lacks VCTRL
extrema for the last 950 ps.** The assertion results assume the loop remained locked
through that gap. Two things hold `LOCK` back.

1. **tt and ss: the movement sensor.** `STILL` returns 129.3 ns (tt) and 141.5 ns (ss) after VCTRL
   is within 5 mV of its final value, which is 67.2 and 77.5 ns after the first sustained qualifying
   window ends. The 64-cycle count starts only then, and `LOCK` rises 64.65 and 65.94 ns after `good`.
2. **ff: a phase flag, not the sensor.** `STILL` is back at 1086.647 ns, but `s2_n` never settles: it
   crosses VDD/2 up and down once per input cycle to the end of the run, with the loop at a REF-to-T8
   delay of 1004.25 ps. `good` fell through VDD/2 once at 0.594 ns and stayed low. The counter never
   timed out and `LOCK` stayed low throughout the run.

The sensor alone, after a 1 ns slew from the VDD rail to the lock bias, takes 235.7 ns (tt), 262.4 ns
(ss) and 223.1 ns (ff) to return `STILL`, all recovered inside the observation interval. That
includes the ff excursion reported on PR #550 (1.32 V to 0.823 V).

Decision record [`0033`](../../../../spec/decisions/0033-vmov-cmp-track-until-phase-flags-pass.md)
proposes testing a filter bypass for item 1 against the #545 baseline (#557). The bypass
alone is expected to miss at ss. Item 2 is a separate finding, carried by #556.

## What ran

| part | DUT | corners | fleet jobs | unit run time |
|---|---|---|---|---|
| `loop/` | `dll_mixed_loop` (`sim/lock-assert/dut.json`): behavioural PFD, charge pump and delay line; `XLOCK`, the committed `lock_detector`, is the only driver of `lock` | the three reduced-set corners of `sim/corners.json`, typical passives | tt `klt-sim-d7eb61bca1f4bda9111ec94f81f4`, ss `klt-sim-d7eb61bca1f4bda9bbfe2ed68309`, ff `klt-sim-d7eb61bca1f4bda94e0c4e78315a` (one job per corner) | 1605.8, 1578.5, 1534.9 s |
| `sensor/` | `vmov_cmp` from the same file, five copies, each `STILL` loaded with the detector's `nand3_lv` and `inv_lv` | the same three | `klt-sim-0b3f201d8e8889bd5903b9014ebd` | 28.4 to 28.9 s |

Both ran through `klt sim` on the batch fleet (spot, c6i/c7i.4xlarge) with `--wait-for-capacity 600`;
the envelopes record no capacity wait. Client klt 0.10.19.dev28+ge492ab71b5db, runner klt 0.10.9,
ngspice 47. Both envelopes have status pass, 3 of 3 corners, every card evaluated. Simulator notices:
`dc_homotopy_recovery` (info; the operating point was found by gmin stepping) at all three loop corners
and at tt and ff of the sensor deck. Both envelopes warn that the runners omitted the process
section names and library hashes from their reports (`batch_process_sections_unconfirmed`).
`loop/f100.stderr` also carries klt's warning that a worker read no init file.

| file | sha256 |
|---|---|
| `design/netlist/lock_detector.spice` (detector and sensor as run) | `ee52940f94e8feb354e7eea1c3a0ed71774072d9d9c6d7b6c736e0016b792540` |
| `sim/lock-assert/dll_mixed_loop.spice` (behavioural loop) | `367ff4c8f7ebbecb1671fabbaf112a65d95bb630f944e8d37296a9d0aca02c2a` |
| `loop/decks/dut/mixed_lock.spice` (the two above, staged) | `5e4ab88f822a998e720d0dd278efb9051e30a5cd53a434a3c44fa20915a50357` |
| `loop/decks/tb_f100.spice` | `7c7b59165ca71089b961bb316baddd4ea26b20601d664257cd7615158407878a` |
| `sensor/decks/slew.spice` | `85451fab1a55a3aad70a230a0b493f4e92f209315b2a268b804eb31dea143f84` |

Each envelope's `provenance.input.content_hash` is its deck's hash, and the fleet's
`runner_netlist_closure` lists the staged DUT (loop) and the deck (sensor). The run used `becb418c`
plus this bench, before #545 added the startup clear to the detector.

## Stimulus

**Loop.** 1 GHz input, 50 % duty, 100 ps edges (the harness testbench `sim/harness/dll_tb.spice.in`),
2 µs. Start state `s5c_reenable`: enabled from power-up, `EN` low at 800 ns, high again at 900 ns.
Every enable rising edge ties the model's VCTRL to VDD for about 0.8 ns, the minimum-delay end, and
the loop then slews it down to lock at 70 µA into 1 pF. At power-up VCTRL also starts near VDD, so the
run holds two rail-to-lock excursions; the first is reported separately below. `LOCK` carries the
harness's 20 fF. The model's line reaches one period at 0.6236 × VDD. That fraction is the model's,
chosen so the ff excursion ends at the 0.823 V reported on PR #550; it is not `dll_top`'s lock bias.

**Sensor.** VCTRL is held at the rail for 300 ns, slewed linearly to the nominal lock bias
of 0.6235 × VDD (0.7482, 0.6734 and 0.8230 V), then held to 1800 ns. At ss the simulated loop
settles at 0.6643 V. `STILL` does not cross VDD/2 in the first 300 ns in any case.
`fast`, `w64` and `w256` slew from the VDD rail in 1, 64 and 256 ns. `low` slews from the
VSS rail in 1 ns and `hold` stays at the nominal lock bias throughout as a control. The
observation interval after the slew ends is 1499, 1436 and 1244 ns for the 1, 64 and 256 ns slews.

## Method

`assert_probe.py evaluate` reads VDD/2 crossings at each corner's own supply. Window j requires
64 fully enabled input cycles j−63 to j. Each REF rise must pair with the T8 rise of the same index
within 20 ps of 1 ns, and VCTRL must move less than 5 mV peak to peak over those cycles. The probe
uses each cycle's maximum and minimum. Qualification waits for both REF rise j+1 and T8 rise j.
T8 arrived last for the first qualifying window in all six acquisitions. Each such window began
an uninterrupted run of qualifying windows through the last complete cycle before disable
or the end of capture. The deadline
is 128 periods after qualification. The probe checks the directions of the `LOCK` crossings
against its level at 100 ps and the bench's samples at every 16th REF edge and at 1997 ns. It starts low at all
three corners and falls within 1.6 ns of the re-enable at tt and ss, so each assertion is a rise from
a low level.

The assertion table's "first false window launched after it" gives the T8 arrival for REF edge
901, the first launch after re-enable. Its history includes disabled cycles. Re-enable also falls
inside cycle 900 (899.05 to 900.05 ns), where VCTRL leaves lock for the rail and breaks the 5 mV
limit. The two T8 arrivals are about 0.47 ns apart.

| corner | VCTRL in cycle 900, min to max (V) | T8 rise 900 (ns) | T8 rise 901 (ns) |
|---|---|---|---|
| tt | 0.744093 to 0.931669 | 900.053 | 900.522 |
| ss | 0.664226 to 0.814118 | 900.058 | 900.523 |
| ff | 0.824318 to 1.034420 | 900.049 | 900.522 |

Neither arrival starts the assertion clock. The first grade, `timings.json`, adds 128 cycles to the
second arrival and calls the result `release_deadline_ns`. It is only a reference for the re-enable
excursion, and the regrade `timings-r2.json` names it `excursion_reference_ns`. Its own
`release_deadline_ns` is when release was due. The release check uses the end of
the cycle interrupted by the recorded EN fall. REF edge 801 is at 800.050 ns. EN falls just
before it at tt (800.049207 ns) and just after it at ss (800.050341 ns) and ff (800.050295 ns).
The first false window thus ends at REF 801 at tt and REF 802 at ss and ff. Adding 128 cycles
gives **928.05 ns at tt and 929.05 ns at ss and ff**. At tt and ss `LOCK` falls before
901.6 ns. At ff it was already low.

The bench VCTRL cards cover 1933–1997 ns. The last 64 complete cycles cover
1935.050–1999.050 ns. No VCTRL card covers 1999.050–2000 ns, so the tables cannot
establish ripple or rail clearance through the stop. A late excursion could change the row 8
verdict and require `LOCK` to stay low throughout under row 12. New requests also measure
1936–2000 ns. Only the original loop envelope can replay without those cards. New loop and sensor
requests also record the last simulated time. Neither original envelope does: the requested stops and
the decks as run are 2 µs and 1.8 µs, and ngspice exited normally.

`evaluate` checks every REF edge, both enable edges, VCTRL extrema in every complete cycle,
every T8 arrival owed within tolerance and the identity of the decks, DUT and three corners. A `LOCK` rise with
no qualifying window in the preceding 128 cycles is graded premature, and `LOCK` is checked against
row 12 over the whole capture. The six acquisitions pass the original capture checks.
None of the rises is premature. The tables give the missed deadlines.

Sensor recovery is the last VDD/2 rise of `STILL` after which it stays high through 1800 ns. The
probe checks the crossing history against the samples at 299 and 1799 ns.

## Tables

### Mixed loop: row 8 on the final 64-cycle window

| corner | T8 delay mean / min / max (ps) | ripple (mV) | VCTRL final (V) | clear of VSS / VDD (V) | row 8 |
|---|---|---|---|---|---|
| mos_tt/1.200V/27C | 1008.97 / 1008.67 / 1009.17 | 0.301 | 0.7439 | 0.744 / 0.456 | pass |
| mos_ss/1.080V/125C | 1013.99 / 1013.29 / 1014.22 | 0.734 | 0.6643 | 0.664 / 0.415 | pass |
| mos_ff/1.320V/-40C | 1004.25 / 1004.24 / 1004.27 | 0.031 | 0.8244 | 0.824 / 0.496 | pass |

### Mixed loop: VCTRL after the re-enable

| corner | before disable (V) | peak after re-enable (V) | below rail (mV) | within 50 mV of final (ns) | within 5 mV (ns) | final (V) |
|---|---|---|---|---|---|---|
| mos_tt/1.200V/27C | 0.7440 | 1.1970 | 3.0 | 931.05 | 963.05 | 0.7439 |
| mos_ss/1.080V/125C | 0.6642 | 1.0769 | 3.1 | 926.05 | 954.05 | 0.6643 |
| mos_ff/1.320V/-40C | 0.8243 | 1.3170 | 3.0 | 936.05 | 973.05 | 0.8244 |

### Mixed loop: assertion after the re-enable (times in ns)

| corner | first false window launched after it | `LOCK` fall | first sustained window (edges) | window end | deadline | `LOCK` rise | verdict |
|---|---|---|---|---|---|---|---|
| mos_tt/1.200V/27C | 900.522 | 901.065 | 962-1025 | 1025.058 | 1153.058 | 1157.451 | **LATE by 4.393 ns** |
| mos_ss/1.080V/125C | 900.523 | 901.597 | 955-1018 | 1018.064 | 1146.064 | 1162.239 | **LATE by 16.175 ns** |
| mos_ff/1.320V/-40C | 900.522 | - | 974-1037 | 1037.054 | 1165.054 | - | **ABSENT**: LOCK low from the deadline to the end of the run (834.9 ns past it) |

### Mixed loop: what gated the count (times in ns)

| corner | `s1` last rise | `s2_n` last rise | `STILL` last rise | after 5 mV settle | after window end | `good` last rise | first time-outs | `good` to `LOCK` |
|---|---|---|---|---|---|---|---|---|
| mos_tt/1.200V/27C | 903.291 | 959.295 | 1092.305 | 129.255 | 67.247 | 1092.800 | 1157.186, 1285.186 | 64.651 |
| mos_ss/1.080V/125C | 903.409 | 936.418 | 1095.526 | 141.476 | 77.463 | 1096.296 | 1161.819, 1289.819 | 65.942 |
| mos_ff/1.320V/-40C | 903.217 | 1999.220 | 1086.647 | 113.597 | 49.593 | - | - | - |

### Mixed loop: when the phase flags `s1` and `s2_n` settled after the re-enable (times in ns)

| corner | both flags high from | T8 delay then / one edge earlier (ps) | VCTRL then (V) | left to go (mV) | `STILL` returns after | final T8 delay (ps) |
|---|---|---|---|---|---|---|
| mos_tt/1.200V/27C | 959.295 | 1003.40 / 1002.94 | 0.7503 | 6.5 | 133.010 | 1008.97 |
| mos_ss/1.080V/125C | 936.418 | 992.73 / 991.00 | 0.6864 | 22.1 | 159.108 | 1013.99 |
| mos_ff/1.320V/-40C | **never**: `s2_n` low at the end; `s2_n` crossed VDD/2 2126 times after the re-enable, last 1999.220 to 1999.348 | - | - | - | - | 1004.25 |

### Mixed loop: the bench's sampled grade beside the exact one (times in ns)

| corner | row 8 | sampled lock at | sampled deadline | graded sample | `LOCK` there | latency | end of run | exact window end | exact deadline |
|---|---|---|---|---|---|---|---|---|---|
| mos_tt/1.200V/27C | pass | 943.050 | 1071.050 | 1071.050 | 0.000 | FAIL | pass | 1025.058 | 1153.058 |
| mos_ss/1.080V/125C | pass | 943.050 | 1071.050 | 1071.050 | 0.000 | FAIL | pass | 1018.064 | 1146.064 |
| mos_ff/1.320V/-40C | pass | 943.050 | 1071.050 | 1071.050 | 0.000 | FAIL | FAIL | 1037.054 | 1165.054 |

### Mixed loop: first acquisition, before the disable (times in ns)

| corner | VCTRL at start (V) | `LOCK` starts | first sustained window end | deadline | `LOCK` rise | verdict |
|---|---|---|---|---|---|---|
| mos_tt/1.200V/27C | 1.1900 | low | 126.058 | 254.058 | 317.451 | **LATE by 63.393 ns** |
| mos_ss/1.080V/125C | 1.0755 | low | 118.064 | 246.064 | 343.239 | **LATE by 97.175 ns** |
| mos_ff/1.320V/-40C | 1.2998 | low | 137.054 | 265.054 | - | **ABSENT** to the disable |

### Sensor alone: `STILL` after a slew to the lock bias (times in ns)

| corner | case | VCTRL from -> to (V) | slew | `STILL` before | drop | sustained recovery | after slew end | observed after slew | class |
|---|---|---|---|---|---|---|---|---|---|
| mos_tt/1.200V/27C | `fast` | 1.2000 -> 0.7482 | 1 | high | 301.686 | 536.657 | 235.657 | 1499 | recovered |
| mos_tt/1.200V/27C | `w64` | 1.2000 -> 0.7482 | 64 | high | 307.957 | 569.279 | 205.279 | 1436 | recovered |
| mos_tt/1.200V/27C | `w256` | 1.2000 -> 0.7482 | 256 | high | 315.885 | 708.132 | 152.132 | 1244 | recovered |
| mos_tt/1.200V/27C | `low` | 0.0000 -> 0.7482 | 1 | low | - | 532.973 | 231.973 | 1499 | recovered |
| mos_tt/1.200V/27C | `hold` | 0.7482 -> 0.7482 | - | high | - | - | - | - | control: no drop |
| mos_ss/1.080V/125C | `fast` | 1.0800 -> 0.6734 | 1 | high | 302.111 | 563.411 | 262.411 | 1499 | recovered |
| mos_ss/1.080V/125C | `w64` | 1.0800 -> 0.6734 | 64 | high | 309.276 | 595.904 | 231.904 | 1436 | recovered |
| mos_ss/1.080V/125C | `w256` | 1.0800 -> 0.6734 | 256 | high | 317.889 | 731.741 | 175.741 | 1244 | recovered |
| mos_ss/1.080V/125C | `low` | 0.0000 -> 0.6734 | 1 | low | - | 557.444 | 256.444 | 1499 | recovered |
| mos_ss/1.080V/125C | `hold` | 0.6734 -> 0.6734 | - | high | - | - | - | - | control: no drop |
| mos_ff/1.320V/-40C | `fast` | 1.3200 -> 0.8230 | 1 | high | 301.370 | 524.083 | 223.083 | 1499 | recovered |
| mos_ff/1.320V/-40C | `w64` | 1.3200 -> 0.8230 | 64 | high | 306.535 | 556.345 | 192.345 | 1436 | recovered |
| mos_ff/1.320V/-40C | `w256` | 1.3200 -> 0.8230 | 256 | high | 313.312 | 696.853 | 140.853 | 1244 | recovered |
| mos_ff/1.320V/-40C | `low` | 0.0000 -> 0.8230 | 1 | low | - | 523.425 | 222.425 | 1499 | recovered |
| mos_ff/1.320V/-40C | `hold` | 0.8230 -> 0.8230 | - | high | - | - | - | - | control: no drop |

### Sensor alone: filter lag `vsa - vsb` after the 1 ns slews (mV), and the settled thresholds

| corner | case | +10 | +20 | +40 | +60 | +80 | +100 | +120 | +160 | +200 | +250 | +300 | +400 | end | `vsah - vsa` / `vsa - vsal` at end |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| mos_tt/1.200V/27C | `fast` | -324.72 | -267.60 | -178.58 | -117.79 | -77.23 | -50.47 | -32.92 | -14.02 | -6.00 | -2.08 | -0.72 | -0.09 | -0.000 | 3.91 / 3.91 |
| mos_tt/1.200V/27C | `low` | 320.12 | 257.09 | 166.08 | 107.75 | 70.16 | 45.83 | 30.01 | 12.90 | 5.55 | 1.93 | 0.67 | 0.08 | -0.000 | 3.91 / 3.91 |
| mos_ss/1.080V/125C | `fast` | -290.43 | -243.53 | -168.57 | -115.39 | -78.49 | -53.18 | -35.96 | -16.40 | -7.50 | -2.83 | -1.07 | -0.15 | -0.000 | 3.47 / 3.47 |
| mos_ss/1.080V/125C | `low` | 282.37 | 231.10 | 154.12 | 103.22 | 69.38 | 46.78 | 31.62 | 14.51 | 6.66 | 2.52 | 0.95 | 0.14 | -0.000 | 3.47 / 3.47 |
| mos_ff/1.320V/-40C | `fast` | -361.85 | -295.87 | -193.41 | -124.83 | -80.10 | -51.24 | -32.73 | -13.38 | -5.50 | -1.82 | -0.60 | -0.07 | -0.001 | 4.19 / 4.19 |
| mos_ff/1.320V/-40C | `low` | 374.99 | 298.20 | 189.09 | 120.40 | 76.94 | 49.33 | 31.70 | 13.12 | 5.42 | 1.80 | 0.59 | 0.06 | -0.001 | 4.19 / 4.19 |

## Reading the tables

**Row 8.** In the last 64 complete cycles at all three corners the delay is within 20 ps of one
period, ripple is under 1 mV and VCTRL stays more than 0.4 V clear of both rails.
The loop rests 4 to 14 ps long of one period.
That offset is the model's: its phase detector reads both clocks at fixed 0.45/0.75 V thresholds
while the input has 100 ps edges. It is inferred from the model's equations, not separated by a run.

**VCTRL trajectory.** The re-enable takes VCTRL from lock to within 3.1 mV of the VDD rail, and it is
back within 50 mV of its final value 26 to 36 ns later and within 5 mV 54 to 73 ns later.

**How `STILL` and `good` gated qualification (tt, ss).** The predicate's first sustained window ends
at 1025.058 ns (tt) and 1018.064 ns (ss). `STILL` is low then and rises 67.2 and 77.5 ns later;
`good` follows within 0.8 ns, and the counter's first time-out and `LOCK` come 64.65 and 65.94 ns
after `good`. To meet the deadline with that count, `good` had to rise no later than about 63 ns (tt)
and 62 ns (ss) after the window ended. The phase flags were not the limit at these corners: both were
high from 959.295 ns (tt) and 936.418 ns (ss), before the window began.

**ff.** `s1` is high from 903.217 ns and `STILL` from 1086.647 ns, 49.6 ns after the window ended.
`s2_n` crosses VDD/2 2126 times after the re-enable, last at 1999.220 (up) and 1999.348 ns (down),
and is low at the end. `good` never crosses VDD/2 after 0.594 ns. The amplitude of the `s2_n`
excursions was not recorded. The inferred reading is that the flip-flop `XS2` samples `tapd` inside
its own aperture on every cycle at a delay of 1004.25 ps, so the early edge of the detector's phase
window lies near +4 ps at this corner with these edges; that is an inference from crossings, not a
bracketed boundary. At tt `s2_n` settles as the delay passes from 1002.94 to 1003.40 ps, and at ss
from 991.00 to 992.73 ps. Had `good` followed `STILL` at ff as it did at the other corners, `LOCK`
would have risen roughly 12 to 13 ns before the deadline; that is an estimate, not a run.

The edges matter to that boundary. REF has the spec's 100 ps edges. T8 is the behavioural stage's
output, a `tanh` of an RC node, with an edge of roughly 30 ps (estimated from the model, not read from
a waveform). `ramp_probe.py` and `hold_probe.py` in `sim/lock-detector-smoke/` drive both clocks with
30 ps edges; this run does not show the phase window graded anywhere with the input edge the spec fixes.

**Sampled grade against the exact one.** `dllbench.py grade` (`loop/record.md`, exit 6) reports row 8
pass at 3 of 3, row 7 pass (sampled lock time 43 ns after the re-enable), row 12 end-of-run not all
pass (ff `LOCK` low) and row 12 latency not all pass (3 corners). Its latency verdict agrees with the
exact one at every corner, but its deadline is earlier: it dates lock from the first 16-cycle sample
where the delay alone is within tolerance (943.050 ns) and reads `LOCK` at 1071.050 ns. The exact
predicate also needs 64 consecutive cycles and a quiet VCTRL, which puts the deadline at 1146 to
1165 ns. At tt the sampled grade therefore fails a `LOCK` that is 82 ns short of the exact deadline
at the graded sample, and the exact evaluation shows it still misses, by 4.4 ns.

**First acquisition.** From power-up the model starts 4.5 to 20 mV below the VDD rail, and the run
begins from a DC operating point, so the sensor's filtered copy begins at that level. `LOCK` starts low, and rises 63.4 ns (tt) and 97.2 ns (ss) after its
deadline; at ff it never rises. The re-enable is less late because the filter was settled at lock and
the rail excursion was brief, so the filtered copy had moved only part of the way.

**Sensor alone.** At all three corners, `STILL` starts high, falls and recovers in the three sweeps
from VDD. Recovery takes 223 to 262 ns after the 1 ns slew and 141 to 176 ns after the 256 ns
slew. In each `low` case `STILL` starts **low at the VSS rail**, where the follower taps collapse
to 0 V. Its only crossing is a rise 222 to 256 ns after the slew. The `hold` control stays high.

The lag `vsa − vsb` decays as a single pole of 47.0 ns (tt), 51.0 ns (ss) and 44.8 ns (ff), fitted
between the +100 and +200 ns rows of the `fast` case. The settled tap drops are 3.91, 3.47 and
4.19 mV (4.41, 3.83 and 4.81 mV at the VDD rail), and `STILL` returns when the lag is about 2.8,
2.2 and 3.3 mV.

**Budget.** The first window ends 64 cycles after VCTRL and the phase go quiet, the deadline is 128
cycles after that, and the count takes 64 to 66 ns once `good` is high. `STILL` therefore has about
126 ns from the moment VCTRL goes quiet. With the fitted time constants, that absorbs a lag of roughly
41 mV (tt), 26 mV (ss) and 55 mV (ff) at that moment. A rail-sized excursion that the filter has
followed leaves several hundred millivolts.

## Limits

- **The loop is a model.** Its slew (70 µA into 1 pF), settling, static phase offset and T8 edge are
  its own. How much lag the sensor carries when VCTRL goes quiet depends on how `dll_top` approaches
  lock, and `dll_top` does not lock at any reduced corner yet (`ROADMAP.md`). The lateness at tt and
  ss and the delay at which ff rests are results about this model with the pre-#545 detector.
- **The loop uses no PDK device.** Process and temperature move the detector only.
- **Three corners, typical passives, no mismatch, no extraction.** One lock bias per corner, 1 GHz.
- **The ff phase boundary is not bracketed.** One operating delay per corner; no offset sweep.
- **Detector revision.** `LOCK` starts low at all three corners here. This run predates the
  #545 start-up clear and the #542 changes to the movement sensor in decision 0035.

## Submission history

- Local ngspice could not be used on the submitting host: every PSP103 OSDI device evaluation dies
  with an illegal instruction, including the repository's own `sim/harness/common/build-osdi.sh
  --check`. All checks below ran on the fleet.
- Loop model calibration, single corner ff: `klt-sim-8cc492006fde41df94e2ed42913a` (200 ns; an
  earlier delay law locked at 0.69 V and paired T8 one edge late) and
  `klt-sim-6c907248cfc93389bd40da6349ab` (120 ns; the law as committed).
- First full loop submission, stamp `20270101T070418Z`, jobs `klt-sim-588eb712ed2dbe28158f891e6ded`,
  `klt-sim-588eb712ed2dbe28d66641496c0c` and `klt-sim-588eb712ed2dbe288b9c2181721d`: all three
  failed in ngspice with "More than 99 function calls to par()" (377 calls). No result. The cards were
  rewritten without `par()`, the tool now refuses a request over the limit, and the set was rebuilt
  under this stamp. Not archived. A 20 ns parse check of the rewritten cards
  (`klt-sim-3fbd9b979c522c5211687db10719`) parsed and ran; its only failed cards were those timed
  beyond 20 ns.
- The sensor deck ran three times on byte-identical inputs (`klt-sim-aa8174e568ad84a55d8464e0e968`,
  `klt-sim-0b3f201d8e8889bd47732db290f5`, and the archived `klt-sim-0b3f201d8e8889bd5903b9014ebd`);
  every card agrees between the three.

## Replay

Regrading needs no simulator. From the repository root:

```bash
s=sim/lock-assert/results/20270101T071638Z
replay=$(mktemp -d)
cp "$s/loop/manifest.json" "$s/loop/f100.envelope.json" "$replay/"
python3 -I sim/harness/dllbench.py grade sim/lock-assert "$replay"    # exit 6
python3 -I sim/lock-assert/assert_probe.py evaluate "$s" --output "$replay/timings-r2.json"
cmp "$s/timings-r2.json" "$replay/timings-r2.json"
```

`evaluate` reproduces `timings-r2.json` byte for byte. It differs from the first grade,
`timings.json`, only in the release fields described under Method. The original `dllbench.py` at `becb418c` also
reproduces `loop/record.md` byte for byte. At `657f9f12` the only difference is the column heading
"LOCK consistent at end", previously "LOCK consistent". For a new run, build fresh
requests with `assert_probe.py make` as described in [the probe README](../../README.md).
The archived loop request lacks the cards needed to check the final 950 ps.

## Files

- `loop/`: `base/`, `decks/`, `requests/`, `manifest.json` (as `dllbench.py build` wrote them, plus
  the history cards), `f100.envelope.json`, `f100.stderr`, `record.md` (the bench grade) and
  `artifacts/f100/` (per-corner decks as run, fleet receipts and run history).
- `sensor/`: `decks/slew.spice`, `requests/slew.request.json`, `slew.envelope.json`, `slew.stderr`,
  `artifacts/slew/`.
- `timings-r2.json`: every number in the tables above, with the event lists behind them.
- `timings.json`: the first grade of the same envelopes, kept as written.
