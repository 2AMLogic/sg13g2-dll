# 0035 — `vmov_cmp` cascodes its sinks and balances its readers, so the movement threshold stops following VCTRL

- **Status**: proposed — issue #542. Relaxes no `spec/` row and redefines nothing in row 12.
- **Date**: 2027-01-01
- **Decided by**: Builder agent, issue #542
- **Consumes**: [0031](0031-lock-detector-slow-ramp-release.md) and its `…-ramp0895` record
- **Amends**: 0031's sink and reader. Its resistor-defined threshold, filter and 64-cycle count are kept.

## Problem

On the 0031 sensor, ±6 mV per 64-cycle ramps released `LOCK` at 0.600 V and were missed at tt and ff
at 0.895 V. The merged export (sha256 `b9f7fd42…`, after the #545 start-up clear) reproduces that:
four of six units miss
([baseline record](../../sim/lock-detector-smoke/results/20270101T091721Z-ramp0895-baseline/record.md)).

## Cause, measured

`thr_probe.py` replaces the sensor's low-pass with an ideal offset and sweeps it, which reads the trip
point on the filter lag directly
([threshold record](../../sim/lock-detector-smoke/results/20270101T095717Z-biasflat/record.md#trip-threshold-against-vctrl)).
On the 0031 sensor the trip point rises with VCTRL at every reduced corner, by a factor of 1.32 to
1.40 from 0.600 to 1.000 V. Two mechanisms add up:

1. **The sink current follows VCTRL.** The sink's drain sits one follower Vgs and two resistor drops
   below VCTRL, and its output conductance is not small, so the resistor drop I × R rises with VCTRL
   (at tt, 3.71 mV at 0.600 V and 4.09 mV at 0.895 V).
2. **The comparator's trip point is not at equal inputs, and the error moves with common mode.** The
   reader's sense branch was read by an inverter, so at the trip point the sense and replica
   branches carried different drain voltages. At tt the trip point was 0.56 to 0.58 mV below the
   resistor drop at 0.600 V and 0.15 to 0.16 mV below it at 0.895 V. The likely carrier is the
   OTA's tail, a grounded-gate PMOS whose current falls as the inputs rise; the sweep shows the
   offset moving, not which device moves it.

The ramp produces the same lag at both biases (3.72 mV at tt in the 0031 records), so a threshold
that rose from 3.13 to 3.93 mV (tt, rising VCTRL) passed it at 0.600 V and missed it at 0.895 V.

## Decision

1. **Cascode the two follower sinks.** `MCA`/`MCB` (8 µm / 0.5 µm) sit between each sink and its
   resistor string. The reference leg is a self-biased cascode: the mirrored current flows through a
   0.5 µm × 15 µm rppd (`RC`) into `MBC`'s drain, which is the mirror gate line; the top of `RC` is
   the cascode gate line. The sink's drain is then set by the cascode and no longer by VCTRL.
2. **Balance each reader with a replica stage.** The two `inv_lv` flag buffers are replaced by a
   PMOS that copies the reader's mirror diode against an NMOS that copies the replica device
   (`MXPA`/`MXNA`, `MXPB`/`MXNB`). That stage is balanced where the flag equals the reader's diode
   node, which is where the reader's two branches see equal voltages as well as equal currents. The
   comparator therefore trips at equal OTA inputs whatever the tail current is, and the threshold
   is the resistor drop itself.
3. **Re-centre the threshold.** With the offset gone the threshold would sit at the full resistor
   drop, above the ramp's lag. The bias resistor `RS` goes from 6 × 8.6 µm to 6 × 10.2 µm, which
   lowers the sink current and puts the threshold back between the ±4 mV and ±6 mV ramp lags.

Sizes were chosen on sensor-only batch runs at the reduced set (three candidate `RS` lengths and two
`RC` lengths; exploratory, not archived) and then verified on the full detector.

## What the records show

All at the reduced set (tt / 1.20 V / 27 °C, ss / 1.08 V / 125 °C, ff / 1.32 V / −40 °C), typical
passives, no mismatch, schematic level, simulated:

- **Threshold against VCTRL.** From 0.600 to 1.000 V the trip point moves by 3.2 % at tt (3.25 to
  3.35 mV), 3.5 % at ss (2.97 to 3.07 mV) and 2.3 % at ff (3.33 to 3.41 mV), and lies within
  0.06 mV of the resistor drop at every bias and corner. The same sweep on the 0031 sensor gives
  3.13 to 4.20 mV, 2.77 to 3.88 mV and 3.33 to 4.41 mV.
- **Ramps and controls.** All 30 units pass `ramp_probe.py grade` from quiet baselines of 0.600 and
  0.895 V: the 18 flat and ±4 mV units acquire and never fall, and the 12 ±6 mV units release between
  414.1 and 464.3 ns (deadline 481.515 ns), stay low through the violation and re-assert between
  683.4 and 725.7 ns (deadline 739.515 ns), with no lookback gap. On the 0031 sensor four of the six
  ±6 mV units at 0.895 V never released.
- **In-span steps.** All 18 units pass `hold_probe.py evaluate`: with ±3 mV steps during qualification
  and after acquisition at 0.850, 0.895 and 1.000 V, `LOCK` starts low, rises 2.9 to 5.2 ns after the
  first qualifying window and stays high; `STILL` never falls.

## Costs and limits

- **The window is narrow and the corners pull against it.** The threshold must sit above the lag a
  ±4 mV ramp builds and below the lag a ±6 mV ramp has built by the release deadline. Across the
  three reduced corners the threshold is lowest at ss, where the lag is largest, and highest at ff,
  where the lag is smallest. The three corners move process, supply and temperature together, so
  which of them does it is not separated. At the reduced set the ±4 mV ramps come within 0.22 mV
  of the settled trip point (ss, 0.600 V) and the ±6 mV ramps exceed it by as little as 0.37 mV
  (ff, 0.895 V), where release lands 17.2 ns inside its deadline. No passive corner,
  supply-temperature cross or mismatch draw has been run, so whether the window stays open there
  is not established (#323).
- **Recovery is slower.** The threshold at 0.895 V is lower than it was (ss: 3.05 mV against
  3.56 mV), so the lag has further to decay after a ramp ends before `STILL` returns. At ss the
  ±6 mV ramps from 0.895 V now re-assert at 721.7 and 725.7 ns, against 685.7 and 688.7 ns on the
  0031 sensor (baseline record), which leaves 13.8 ns to the deadline.
- **Headroom at low VCTRL.** The cascode and the sink are stacked under the resistor string's foot
  (`vsal`), which falls with VCTRL. At VCTRL = 0.600 V the foot is at 0.288 V (tt), 0.303 V (ss) and
  0.295 V (ff), and the threshold there is the lowest of the sweep. Below 0.600 V the threshold has
  not been measured on this sensor.
- **Noise is not simulated.** The hold margin is of the order of 0.2 mV. The transients carry no
  device noise, so the rate of false `STILL` drops on a real ±4 mV ramp is not established.
- **Supply current** is not measured on this sensor.
- **Layout.** When this decision was written `layout/vmov_cmp` and everything that contains it
  drew the 0031 sensor, and the top-level LVS citation that #553 restored was withdrawn from the
  manifest (4 of 11 T1 items instead of 6). #562 redrew the sensor with the three cascodes, `RC`,
  the four replica-stage devices and the longer `RS`, and without the two flag inverters; LVS
  matches at all three levels and items 4 and 11 are cited again
  ([run record](../../layout/runs/20270101T131528Z/record.md)). Nothing in this record is
  simulated on that layout or its extraction.
- **Frequency.** As in 0031: τ and the threshold are not scaled with the input frequency.
