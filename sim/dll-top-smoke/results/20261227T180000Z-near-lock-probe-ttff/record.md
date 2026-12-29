# `win_det` sampler probe at the asserting REF edge (issue #477)

**At tt the stale `b_up` sample is the term that asserts OVER, and T4 is 69 ps later than half the delay.** At the REF rise where OVER asserts, T4 had fallen 54 ps earlier; the `b_up` master started to take that 0, was cut off before it completed, and delivered a 1. `a_up` and `a_dn_n` are correct samples of T8. The hold follows: RST latched, VCTRL at VDD, the line at its minimum delay, the same 54 ps lead at every REF rise.

**At ff the same stale `b_up` resets the loop on its way up.** The last passing sampled launches are 785.5–789.7 ps, and the first stale samples use launches of 806.7–808.6 ps. The ramp stalls because RST returns VCTRL to the rail. RST then releases and the ramp repeats about every 93 ns in s2 and s3. The 793.6–797.2 ps values on the asserting REF rows are the delays of the newly launched pulses.

All results are schematic simulations at 1 GHz with the committed `dll_top` (supervisor driven by the loaded line's T4 and T8), nominal devices, typical resistors and capacitors, no mismatch: tt / 1.200 V / 27 °C and ff / 1.320 V / −40 °C. Each unit is the start of its 2026-12-22 replay unit, stopped after its recorded OVER assertions, with the three `win_det` samples and the `b_up` master saved. These are reduced-set diagnostics and grade no row. Simulated, never measured.

## What ran

The probe requests were derived by [near_lock_probe.py](../../near_lock_probe.py) from the replay requests of [20261222T000300Z-near-lock-ttff](../20261222T000300Z-near-lock-ttff/record.md), which the replay commands regenerate byte-identically. A probe request changes only the unit (one per request), the transient stop, the measurements (optional OVER/RST edge and sampler-level cross-checks in place of the row's 141) and the saved vectors (16 more: the three samples, `over_n`, `refb`, the `b_up` master's `dn`, `ckb`, `qm`, `qmb`, `ckd`, the `a_up` and `a_dn` masters' `qm`, and the supervisor's `set`, `nhi`, `near`, `rstb`). Deck, models, start-state sources, 5 ps step and 20 ps maximum step are the replay's. [Manifest](manifest.json) · [requests](requests/) · [deck and DUT export](decks/)

| Tag | Replay unit | Stop | Why this unit |
|---|---|---:|---|
| `tt_s1` | f100 unit 0, s1 min rail | 5 ns | OVER at 1.42 ns, then the hold |
| `tt_s5b` | f100 unit 4, s5b enable while running (EN still low) | 5 ns | the hold from a second start; OVER does not depend on EN |
| `tt_s3` | f100 unit 2, s3 mid | 45 ns | three assertions at 2.29, 22.38 and 40.42 ns, then the hold |
| `ff_s3` | f100 unit 8, s3 mid | 110 ns | the repeated ff reset, two cycles |
| `ff_s2` | f100 unit 7, s2 max rail | 195 ns | the repeated ff reset after the longest ramp |

[probe_trace.py](probe_trace.py) reads each collected waveform: for every REF rise, the T4 and T8 edges around it, the delay of the new launch at that rise, the levels of `b_up`, `a_up` and `a_dn_n` just before it and their transitions after it, and the OVER transitions; for every OVER rise, the `b_up` master internals. Output [probe_trace.json](probe_trace.json); the tables below are [probe_table.py](probe_table.py) on that file. Taps and REF are recorded as fractions of the supply; the rest in volts. Waveforms are saved at the solver's steps (20 ps at most) and crossings are linearly interpolated. Times are ps relative to the REF rise of the row unless specified. A sampled delay uses the preceding REF launch, identified by its T8 crossing before the current REF rise. A new delay uses the launch at the current REF rise.

## tt / 1.200 V / 27 °C, s1 min rail

REF rises: 5; REF rise 10–90 % 81.7 ps. OVER rises at 1.4201 ns, RST at 1.5908 ns; neither falls. At the end RST 1.200 V, OVER 1.200 V, VCTRL 1.199 V. The 2026-12-22 trace has OVER at 1.4201 ns and RST at 1.5908 ns.

| Tap | rise after REF: first | min | max | last | rise 10–90 | fall 90–10 |
|---|---:|---:|---:|---:|---:|---:|
| T0 | +144.0 | +144.0 | +144.0 | +144.0 | 87.2 | 81.9 |
| T1 | +219.3 | +219.3 | +219.4 | +219.3 | 87.7 | 82.5 |
| T2 | +291.2 | +291.2 | +291.3 | +291.3 | 86.7 | 80.5 |
| T3 | +362.9 | +362.9 | +363.0 | +362.9 | 88.0 | 82.8 |
| T4 | +444.8 | +444.8 | +444.9 | +444.8 | 106.3 | 102.1 |
| T5 | +506.5 | +506.5 | +506.7 | +506.6 | 87.7 | 82.7 |
| T6 | +578.4 | +578.4 | +578.5 | +578.5 | 87.5 | 81.2 |
| T7 | +650.3 | +650.3 | +650.4 | +650.3 | 86.6 | 82.2 |
| T8 | +751.8 | +751.8 | +752.3 | +752.3 | 166.8 | 144.9 |

T4 rises 68.7 to 68.9 ps after half the REF-to-T8 delay of the same launch, at all five launches. The T4 fall leads the next REF rise by 53.7 to 54.0 ps.

The tap columns give crossings within half a period on either side of REF, in signed ps. The logic columns give the level just before REF (H/L) and transitions in the following period.

| REF rise (ns) | Sampled delay | New delay | New T4 rise | T4 fall | T8 rise | T8 fall | b_up | a_up | a_dn_n | OVER | RST (V) | VCTRL (V) |
|---:|---:|---:|---:|---:|---:|---:|---:|:---:|:---:|:---:|:---:|---:|
| 0.0500 | – | +751.8 | +444.8 | - | - | - | L | L | H | L | 0.000 | 1.200 |
| 1.0500 | +751.8 | +752.3 | +444.8 | -54.0 | -248.2 | +248.1 | L, rises +291.3 | L, rises +108.8 | H | L, rises +370.1 | 0.000 | 1.200 |
| 2.0500 | +752.3 | +752.3 | +444.9 | -53.7 | -247.7 | +248.4 | H | H | H | H | 1.198 | 1.190 |
| 3.0500 | +752.3 | +752.3 | +444.8 | -53.9 | -247.7 | +248.1 | H | H | H | H | 1.200 | 1.199 |
| 4.0500 | +752.3 | +752.3 | +444.8 | -53.9 | -247.7 | +248.1 | H | H | H | H | 1.200 | 1.199 |

The `b_up` master at the asserting edge, 1.0500 ns: [window](windows/tt_s1/mos_tt_edge2.csv)

| Event | ps from REF rise |
|---|---:|
| T4 falls (half rail) | -54.0 |
| `dn` rises | -10.8 |
| `ckb` falls | +69.4 |
| `qmb` rises | +79.5 |
| `ckd` rises (slave opens) | +82.0 |
| `qmb` falls back | +157.6 |
| `qm` reaches its minimum, 0.597 V, and returns high | +175.6 (min) |
| `qmb` reaches its maximum, 0.861 V, and falls back | +157.6 (fall) |
| `b_up` rises | +291.3 |
| OVER rises | +370.1 |
| RST rises | +540.8 |

`a_up` rises at +108.8 ps: T8 rose 248 ps before the REF rise and is still high, so 1 is the right answer. `a_dn_n` stays high: T8 is low at the REF fall, so `a_dn` = 0 is the right answer. `b_up` rises with TAPH at 0 V.

## tt / 1.200 V / 27 °C, s5b enable while running

Same line, EN low throughout. OVER rises at 1.4185 ns; RST is high from t = 0 (`set` includes !EN). At the 1.0500 ns rise: T4 fall −54.0, T8 rise −248.1, `b_up` rises +289.4, `a_up` +108.8, OVER +368.5; master `dn` −10.8, `ckb` +69.4, `qmb` +79.5 / +157.2, `qm` dip +174.6 to +176.8, `ckd` +82.0. [Window](windows/tt_s5b/mos_tt_edge2.csv)

## tt / 1.200 V / 27 °C, s3 mid

REF rises: 45; run to 45 ns. OVER rises at 2.2938, 22.3764 and 40.4160 ns. RST is high from t = 0, releases at 13.9649 and 36.0261 ns, and latches at 22.5452 and 40.5846 ns; at the end RST 1.200 V, OVER 1.200 V, VCTRL 1.199 V. The 2026-12-22 trace has the same three OVER rises and RST latched from 40.6 ns.

The mid-range preset starts the line at 0.9615 T while RST holds VCTRL at the rail; the delay falls to 0.7445 T by 14 ns, RST releases, VCTRL falls and the delay climbs again. The initial OVER assertion follows a valid high `b_up` and a rising `a_up`. The two later assertions follow stale `b_up` samples on the ramps:

| OVER rise (ns) | REF rise (ns) | Sampled delay (ps) | New delay (ps) | T4 fall lead | T8 rise lead | b_up before | b_up rise | a_up | a_dn_n | `dn` rise | `ckb` fall | `qmb` rise | `qmb` fall | `qm` minimum in the 0.4 ns after REF | Result |
|---:|---:|---:|---:|---:|---:|:---:|---:|:---:|:---:|---:|---:|---:|---:|:---:|---|
| 2.2938 | 2.0500 | 939.3 | 936.6 | -16.1 (T4 still high) | 60.7 | H | - | rises +156.8 | H | +59.6 | +74.7 | - | - | - | RST already high |
| 22.3764 | 22.0500 | 752.2 | 755.5 | 53.3 | 247.8 | L | +247.6 | H | H | -10.1 | +69.5 | +80.8 | +151.9 | 0.66 V at +176 | RST latches 22.55 |
| 40.4160 | 40.0500 | 751.5 | 752.9 | 53.9 | 248.5 | L | +286.9 | H | H | -10.7 | +69.4 | +79.5 | +156.8 | 0.60 V at +176 | RST latches 40.58, holds |

At 2.0500 ns T4 falls 16 ps after the REF rise, so `b_up` = 1 is the right answer and the assertion comes from `a_up` rising: T8 rose 60.7 ps before REF and `a_up` took it. At 1.0500 ns (T8 lead 38.5 ps) `a_up` stayed low and OVER stayed low. So on real taps at tt the `a_up` mask ends between T8 leads of 38.5 and 60.7 ps, that is between sampled delays of 939.3 ps (asserts) and 961.5 ps (masked).

On entry with RST low, `b_up` stayed low at 21.0500 and 39.0500 ns (54.5 ps lead), then rose one cycle later at 53.3 and 53.9 ps. At s1 and s5b startup it rose at a 54.0 ps lead. These observations put the entry aperture in (54.0, 54.5] ps for the observed launch conditions. With RST already held, `b_up` stayed high at 33.0500 ns (54.9 ps) and 34.0500 ns (55.3 ps). At 35.0500 ns the sampled launch delay was 748.5 ps with a 55.5 ps lead. `b_up` fell at +385.9 ps, OVER fell at +470.8 ps, and RST released at 36.0261 ns. After the third assertion, the sampled lead settled at 52.7–53.2 ps and `b_up` stayed high.

Tap rises after REF over the run: T0 +144.0; T1 218.1 to 266.2; T2 289.0 to 365.0; T3 359.7 to 461.4; T4 440.6 to 566.2; T5 501.4 to 650.4; T6 572.3 to 744.2; T7 643.0 to 838.1; T8 744.5 to 961.5 ps. T4 minus half the delay is 68.2 to 85.5 ps (the larger values are the first launches, while the preset delay is still settling). Windows: [2.05](windows/tt_s3/mos_tt_edge3.csv), [22.05](windows/tt_s3/mos_tt_edge23.csv), [40.05](windows/tt_s3/mos_tt_edge41.csv).

## ff / 1.320 V / −40 °C, s3 mid

REF rises: 110; run to 110 ns. OVER rises at 8.2455 and 101.2549 ns, RST at 8.3613 and 101.3693 ns; RST releases at 10.5229 and 103.5287 ns. At the end RST 0.000 V, OVER 0.000 V, VCTRL 1.241 V. The 2026-12-22 trace has OVER at 8.2455 and 101.2549 ns.

The mid-range preset starts the line at 0.702 T with VCTRL at 0.660 V. VCTRL falls to 0.612 V by 8 ns while the T4 rise moves from 399 to 464 ps after REF; at 8.0500 ns `b_up` goes stale and OVER asserts. RST latches, `XMRST` drives VCTRL to 1.321 V by 9 ns, RST releases at 10.52 ns, and VCTRL then falls for 90 ns while the delay climbs from 0.51 T to 0.80 T and the cycle repeats at 101.25 ns. `a_up` and `a_dn_n` are both high before the two asserting REF rises (8.0500 and 101.0500 ns), but not throughout the ramps. `a_dn_n` is low at every REF rise from 17.05 to 32.05 ns and from 38.05 to 44.05 ns, when the delay is near its minimum; in each of those periods it pulses high, for example rising at +624.5 ps and falling at +702.5 ps after the 17.05 ns rise. A low `a_dn_n` masks `OVER` on those edges.

| OVER rise (ns) | REF rise (ns) | Sampled delay (ps) | New delay (ps) | T4 fall lead | T8 rise lead | b_up before | b_up rise | `dn` rise | `ckb` fall | `qmb` rise | `qmb` fall | `qm` minimum | `ckd` rise | OVER rise |
|---:|---:|---:|---:|---:|---:|:---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 8.2455 | 8.0500 | 808.6 | 797.2 | 27.0 | 191.4 | L | +144.4 | +1.0 | +55.7 | +68.2 | +104.5 | 0.883 V at +119 | +61.5 | +195.5 |
| 101.2549 | 101.0500 | 807.9 | 796.5 | 27.6 | 192.1 | L | +152.3 | +0.8 | +55.5 | +66.7 | +106.8 | 0.808 V at +116 | +62.6 | +204.9 |

At the last passing REF rises of 7.0500 and 100.0500 ns, the sampled delays were 785.5 and 789.1 ps, with leads of 37.6 and 37.1 ps. The first stale samples used 808.6 and 807.9 ps. At 8.0500 ns the preceding launch's T4 rose 452.0 ps after its own REF rise and fell 27.0 ps before the sampling edge, giving a 521.0 ps pulse and a 47.7 ps offset from half the sampled delay. The 65.2 ps offset belongs to the new launch, whose T8 rise at 8.8472 ns occurs after OVER and RST.

Tap rises after REF over the run: T0 +101.9 to +103.1 ps and T8 509.5 to 808.6 ps. Near the first assertion the T8 delays are 785.5, 808.6 and 797.2 ps for launches at 6.05, 7.05 and 8.05 ns. The last launch traverses the line while OVER and RST are changing. The T4 rise offsets from their own launch edges are 441.3, 452.0 and 463.8 ps respectively. The first recorded T4 fall takes 74 ps (90–10 %) and the first T8 rise takes 115 ps (10–90 %). Windows: [8.05](windows/ff_s3/mos_ff_edge9.csv), [101.05](windows/ff_s3/mos_ff_edge102.csv).

## ff / 1.320 V / −40 °C, s2 max rail

REF rises: 195; run to 195 ns. OVER rises at 98.2478 and 191.2488 ns, RST at 98.3612 and 191.3642 ns; RST releases at 2.2612, 100.5209 and 193.5228 ns. At the end RST 0.000 V, OVER 0.000 V, VCTRL 1.303 V. The 2026-12-22 trace has OVER at 98.2478 and 191.2488 ns.

On the first REF rise (0.050 ns), VCTRL was 0.0563 V. The first eight REF intervals had no T8 rise. RST released at 2.2612 ns. The first traceable REF-to-T8 delay was 927.0 ps (0.927 T) for the 8.050 ns launch, when VCTRL was 1.2874 V. The traced delays then fell to about 0.51 T before climbing back to 0.80 T as VCTRL fell.

At 98.0500 ns `b_up` goes stale and OVER asserts. The cycle repeats at 191.25 ns. `a_up` and `a_dn_n` are both high before the two asserting REF rises (98.0500 and 191.0500 ns), but not throughout the ramps. `a_up` is low at the REF rises from 1.05 to 9.05 ns. `a_dn_n` is low from 14.05 to 29.05 ns and from 37.05 to 41.05 ns on the first ramp, and from 108.05 to 122.05 ns and from 128.05 to 134.05 ns on the second.

| OVER rise (ns) | REF rise (ns) | Sampled delay (ps) | New delay (ps) | T4 fall lead | T8 rise lead | b_up before | b_up rise | `dn` rise | `ckb` fall | `qmb` rise | `qmb` fall | `qm` minimum | `ckd` rise | OVER rise |
|---:|---:|---:|---:|---:|---:|:---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 98.2478 | 98.0500 | 807.2 | 793.6 | 26.7 | 192.8 | L | +145.3 | +1.8 | +55.6 | +68.3 | +103.5 | 0.901 V at +115 | +62.7 | +197.8 |
| 191.2488 | 191.0500 | 806.7 | 794.4 | 27.2 | 193.3 | L | +146.8 | +0.2 | +55.3 | +65.2 | +104.4 | 0.885 V at +108 | +62.2 | +198.8 |

The last passes at 97.0500 and 190.0500 ns used sampled delays of 789.7 and 786.5 ps with leads of 35.9 and 37.4 ps. The first stale samples used 807.2 and 806.7 ps. Across all four ff assertions, the observed entry aperture lies in (27.6, 35.9] ps. The sampled T4 offset was 47.7–48.9 ps and its high time was 520.3–521.8 ps. Windows: [98.05](windows/ff_s2/mos_ff_edge99.csv), [191.05](windows/ff_s2/mos_ff_edge192.csv).

## Reading

1. **T4 arrives late.** At tt s1 its sampled rise was 68.9 ps after half the sampled T8 delay, close to half of T0's 144 ps offset. Its high time was 501.2 ps. This leaves 54.0 ps of lead at the next REF rise, against about 124 ps in the ideal-tap approximation of 0018 and 0023.
2. **`b_up` is stale at entry.** At tt s1 the D = 0 path had started to switch. `dn` rose 10.8 ps before REF and `qmb` crossed half rail 10 ps after `ckb` fell. The cut-off regenerated the latch high. The tt entry and release observations above apply to their respective trajectories.
3. **The TAPN qualifiers sample correctly on the stale-`b_up` assertions.** T8 is high at REF rise and low at REF fall in these cases. The initial tt s3 assertion follows `a_up` capturing an already-high T8 while T4 is still high.
4. **Pulse shape contributes to the timing budget.** In tt s1 T4's fall takes 102 ps and REF's rise 82 ps (10–90 % or 90–10 %), against 30 ps edges in the [ideal-tap sweep](../../../supervisor-smoke/results/20261227T201600Z-taph-offset/record.md). The ff sampled pulse is high about 21 ps longer than half a period. Its roughly 48 ps rise offset and 21 ps width excess together take about 69 ps from the ideal lead.
5. **The ff ramps reach the stale-capture region.** RST then returns VCTRL to the rail, releases there, and the loop ramps back into the region. This describes the repeated resets in s2 and s3. The ff power-up s5a rail park is recorded separately in the [2026-12-22 run](../20261222T000300Z-near-lock-ttff/record.md).

## Provenance

Submitted 2026-12-27 17:59–18:28 UTC from `main` at `1cb98a1` through the klt batch backend (client klt 0.10.14.dev1239, ngspice 47 on the worker) with `--submit-only --wait-for-capacity 600`, re-run until every receipt carried a `job_id` ([submit-loop.sh](artifacts/submit-loop.sh)), then attached by job id ([attach-loop.sh](artifacts/attach-loop.sh)). The fleet was over its shared vCPU budget for most of the window; the ten capacity refusals and klt's receipt per attempt are in [submit-attempts.txt](artifacts/submit-attempts.txt), the attach times in [attach-attempts.txt](artifacts/attach-attempts.txt). Job ids and launch times: `tt_s1` `klt-sim-b9d897ec32ca` 18:07:40, `tt_s5b` `klt-sim-3c161e871303` 18:09:27, `tt_s3` `klt-sim-f2ec7023a260` 18:14:36, `ff_s3` `klt-sim-6488e7a8254b` 18:16:39, `ff_s2` `klt-sim-d77b8e4ba828` 18:28:02, all 2026-12-27 UTC; the [submit receipts](artifacts/) (`<tag>.receipt.json`) and [batch receipts](artifacts/) carry the rest. Fleet run times 10 to 130 s per unit. Envelopes: [tt_s1](tt_s1.envelope.json), [tt_s5b](tt_s5b.envelope.json), [tt_s3](tt_s3.envelope.json), [ff_s3](ff_s3.envelope.json), [ff_s2](ff_s2.envelope.json). `tt_s1`, `tt_s5b` and `tt_s3` recovered the DC operating point by homotopy and carry that notice in their envelope diagnostics. `tt_s5b`, `ff_s3` and `ff_s2` carry a `nonconvergence` warning (dynamic gmin stepping failed); at ff no homotopy recovery was recorded, so the transient's own retry found the operating point, as in the 2026-12-25 retry.

The waveforms (14 MB) are not committed. Their SHA-256 sums are in [waveform.sha256](artifacts/waveform.sha256). The [replay instructions](../../README.md#sampler-probe-at-the-asserting-edge-issue-477) regenerate the per-unit JSON and merge it into `probe_trace.json`.
