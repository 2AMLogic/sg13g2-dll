# win_det TAPH sampled on a delayed clock: setup, mismatch, rising and near-lock probes (issue #511)

**PROBE, not a graded spec result.** Schematic simulations at 1 GHz, SG13G2 v0.3.0, ngspice 47.
Simulated, never measured. The DUT is the committed `design/netlist/supervisor.spice`
(SHA-256 `346bd0f3…`) of [decision 0032](../../../../spec/decisions/0032-win-det-taph-delayed-sampling-clock.md):
`win_det.XBUP` (`dffr_fast`) is clocked by `refd`, REF delayed by the `inv_lv` pair
`XCK1`/`XCK2`. Nothing else in the cell, the spec or the smoke gates changed.

Every number below is printed by [`tab.py`](tab.py) into [`tables.txt`](tables.txt) from the
collected reports. "Before" numbers are the archived baselines of the unchanged cell, cited
where they are used; none was rerun here.

## Result

| quantity (pin lead or offset in ps, 50 % crossings) | before | after |
|---|---|---|
| ss falling-TAPH bracket, nominal | (100.01, 100.99] | (−11.21, −10.19] |
| tt falling-TAPH bracket, nominal | (59.0, 69.0] | (−9.00, −8.00] |
| ff falling-TAPH bracket, nominal | (34.9, 44.9] | (−9.15, −8.15] |
| `mos_sf` falling-TAPH bracket, nominal | not archived | (−15.24, −14.24] |
| ss MOS mismatch at 100 ps, 32 shared draws | 16 fail, 16 pass | 0 fail, 32 pass |
| ss / tt / ff rising-TAPH bracket | (−75.2, −65.2] / (−38.8, −28.8] / (−32.2, −22.2] | (34.84, 44.82] / (31.23, 41.21] / (17.76, 27.73] |
| periodic bench, RST sustained for d in 0.80–1.20 T | tt and ff at 0.95 T (0.05 T grid) | none at ss, tt or ff (41 delays, 0.01 T steps) |
| ss ordered sweep, RST sustained for d in 0.800–1.000 T | 0.845–0.950 T (22 plateaus) | none (29 plateaus) |

A negative falling lead means TAPH falls after the REF rise and is still captured low. Corners:
ss = `mos_ss` / 1.080 V / 125 °C, tt = `mos_tt` / 1.200 V / 27 °C, ff = `mos_ff` / 1.320 V /
−40 °C, `mos_sf` at 1.080 V / 125 °C. Baselines:
[buffered setup](../20261210T233500Z-tapbuf-setup/record.md) (tt, ff, ss first low),
[100 ps nominal](../20261229T193656Z-taph-100ps/record.md) (ss last stale-high),
[settled mismatch](../20261231T214338Z-taph-100ps-settle/record.md),
[rising](../20261210T233700Z-tapbuf-rise-hold/record.md),
[ss ordered sweep](../20261210T201000Z-near-lock/record.md),
[tt/ff periodic](../20261210T233600Z-nearlock-ttff/record.md).

## 1. Nominal falling-TAPH setup

Bench and scoring are the archived buffered setup bench: the committed `tap_buffer` drives the
TAPH pin, the pin lead is `t_ref_r2 − t_taph_f` (REF second rise and TAPH fall at half rail),
and `b_up` is scored at 2.4 ns against half rail. 57 pin leads per corner: a 5 ps source grid
(53 points) and 1 ps source steps across the bracket (4 points).

| corner | last stale-high | first low | bracket width | margin to 100 ps | pin leads sampled | REF→`refd` | first-low lead to `refd` |
|---|---:|---:|---:|---:|---|---:|---:|
| ss | −11.21 | −10.19 | 1.02 | 110.19 | −125.94 to 141.63 | 85.1 | 74.9 |
| tt | −9.00 | −8.00 | 1.00 | 108.00 | −70.95 to 190.07 | 56.1–56.2 | 48.1–48.2 |
| ff | −9.15 | −8.15 | 1.00 | 108.15 | −35.18 to 224.97 | 39.7 | 31.5 |
| `mos_sf` | −15.24 | −14.24 | 1.00 | 114.24 | −87.28 to 175.89 | 69.0 | 54.8 |

- **Monotonic.** At each corner every stale-high point lies below every low point over the
  whole sampled range, so the capture is monotonic across all 57 leads, not only locally.
- **Resolution.** The bracket is 1.00–1.02 ps wide. Crossings are reported to six significant
  digits, 0.01 ps near 1.5 ns. The ss first low is below 100 ps by 110.19 ps.
- **At 100 ps.** The two sampled leads next to 100 ps settle low at every corner: ss 97.70 and
  103.07 ps (−0.15 mV), tt 99.14 and 104.16 ps (−0.01 mV), ff 99.85 and 104.85 ps (0.05 mV),
  `mos_sf` 98.73 and 103.84 ps (0.10 mV). All four corners capture low at 100 ps.
- **Effective sampling edge.** The clocking changed: the sampling edge is the 50 % rise of
  `refd`, 85.1 ps (ss), 56.1–56.2 ps (tt), 39.7 ps (ff) and 69.0 ps (`mos_sf`) after the REF
  rise, read in the 1 ps units. Against that edge the first low lead is 74.9 / 48.1–48.2 /
  31.5 / 54.8 ps.
- The ss boundary moved by 111.18 ps (100.99 → −10.19), 26.1 ps more than the clock delay.
  No run separates that remainder, so its cause is not stated.

## 2. ss MOS mismatch

`mos_ss_mismatch` / 1.080 V / 125 °C, 32 draws, seed `20261211`, `vary: mismatch`,
`seed_scope: shared`; 19 source leads per draw, 608 units, all completed. The leads are 134 to
176 ps in 3 ps steps across the nominal bracket, plus 255, 260, 262 and 265 ps next to the
100 ps pin lead. The reducer checks that each draw's seeds are identical across its leads.

**At a 100 ps pin lead: 0 fail, 32 pass, 0 unresolved** (archived baseline 16 fail, 16 pass).
This is a simulated sample count at one corner, not a yield.

- Per draw, [`tables.txt`](tables.txt) lists the last stale-high and first low pin leads, the
  bracket width, the margin `100 − first low`, and the archived bracket and class beside them.
- Brackets are 3.04–3.06 ps wide (3 ps source steps); crossings read to 0.01 ps.
- First low over the 32 draws: −21.01 to 1.89 ps, median −8.11, mean −8.71, sample sigma
  4.97 ps. The smallest margin to 100 ps is 98.11 ps (draw 24). Each draw's first low moved
  earlier than its archived value by 99.77 to 123.32 ps.
- Directly near the limit: 128 units (4 source leads × 32 draws) have pin leads of 86.61 to
  113.26 ps; none is stale high.
- REF→`refd` delay over all units: 82.0 to 87.9 ps.
- **Builds.** Both shards ran ngspice binary `8b94cdad49b3…`. One request on one build, so no
  builds are pooled and the archived reducer's common-source-point check has nothing to compare.

## 3. Rising TAPH

The archived rising bench (TAPH one rising edge through the `tap_buffer`), offset
`t_taph_r − t_ref_r2` at the pins, 42 source offsets per corner in 10 ps steps (pin step
9.70–10.22 ps), extended upward from the archived grid because the boundary moved later.

| corner | latest rise captured high | first rise not captured | offsets sampled | late rises settling low: peak `b_up` | peak OVER | half rail |
|---|---:|---:|---|---:|---:|---:|
| ss | 34.84 | 44.82 | −125.45 to 283.38 | 16.1 mV | 0.54 mV | 540 mV |
| tt | 31.23 | 41.21 | −188.77 to 220.81 | 11.1 mV | 0.70 mV | 600 mV |
| ff | 17.76 | 27.73 | −222.25 to 187.33 | 14.3 mV | 0.87 mV | 660 mV |

Capture is monotonic at each corner. A TAPH rise up to 34.84 ps (ss), 31.23 ps (tt) or
17.76 ps (ff) **after** the REF rise is now sampled high; before, TAPH had to rise 65–75 ps
(ss), 29–39 ps (tt) or 22–32 ps (ff) before REF. Every later rise settles low with a `b_up`
peak of at most 16.1 mV, against the archived 15.0 / 11.6 / 20.4 mV.

## 4. Periodic near-lock and over-delay

The archived tt/ff periodic bench (ideal taps, TAPN lagging REF by d and TAPH by d/2, one d
per unit, EN at 1.20 V at every corner), now at ss as well. H means the minimum over 12–20 ns
is above half rail, L the maximum below, M neither.

**Near lock, d = 0.80 to 1.20 T in 0.01 T steps (41 delays) and the 1.80 T control.**

| corner | `b_up` high from | `a_up` high to | `a_dn_n` high to | OVER, set, RST for 0.80–1.20 T | at 1.80 T |
|---|---|---|---|---|---|
| ss | 1.07 T (L to 1.06 T) | 0.95 T (L from 0.96 T) | 0.99 T | L at all 41 delays | H |
| tt | 1.05 T (L to 1.04 T) | 0.97 T (L from 0.98 T) | 0.99 T | L at all 41 delays | H |
| ff | 1.03 T (L to 1.02 T) | 0.98 T (L from 0.99 T) | 0.99 T | L at all 41 delays | H |

- **Boundaries around one period.** No OVER or RST assertion is sampled between 0.80 and
  1.20 T at any of the three corners, so there is no assertion or release boundary in that
  range at 0.01 T resolution. `b_up` and `a_up` are never both high there: `a_up` falls at
  (0.95, 0.96] / (0.97, 0.98] / (0.98, 0.99] T and `b_up` rises at (1.06, 1.07] / (1.04, 1.05] /
  (1.02, 1.03] T at ss / tt / ff.
- **Against the baselines.** tt and ff used this bench on a 0.05 T grid and held RST at
  0.95 T only; 0.95 T is sampled here and is low at both. The ss baseline is a different
  bench, one ordered transient stepping through the delays, and held RST at all 22 sampled
  delays from 0.845 to 0.950 T. The ss row above is therefore a cross-bench comparison;
  section 6 reruns the baseline's own bench.
- **Intended reset.** The 1.80 T control asserts OVER, set and RST at ss, tt and ff.

**Over-delay, d = 1.25 to 2.05 T in 0.05 T steps (17 delays), ss.** OVER, set and RST are L
from 1.25 to 1.50 T, M at 1.55 T, H from 1.60 to 1.95 T and L at 2.00 and 2.05 T. `b_up` is H
at all 17 delays. The M at 1.55 T follows `a_dn_n` (M at 1.50 and 1.55 T), the TAPN sample
taken on the falling REF edge by a cell this change does not touch. No over-delay sweep of
the unchanged cell is archived, so these boundaries have no baseline.

**Over-delay at tt and ff, same grid.** OVER, set and RST are L from 1.25 to 1.50 T, H from
1.55 to 1.95 T and L at 2.00 and 2.05 T at both corners, with `b_up` H at all 17 delays.
`a_dn_n` is M at 1.50 T at both; `a_up` is M at 1.45 T at ff.

## 5. tt smoke gates

`sim/supervisor-smoke/run.sh` on the changed export (tt / 1.200 V / 27 °C, one local unit):
all six gates pass. [Record](../20270101T005927Z/record.md)

| gate | before (`20261210T201400Z-smoke`) | after |
|---|---:|---:|
| `t_release0` (power-up release) | 3.549 ns | 3.549 ns |
| `t_over` (reset at 1.8 T) | 25.93 ns | 25.99 ns |
| `t_release_over` (release at 0.8 T) | 51.33 ns | 51.39 ns |
| `t_timeout` | 78.55 ns | 78.55 ns |
| `d_mask0` | 1.026 ns | 1.026 ns |
| `d_mask_timeout` | 0.9508 ns | 0.9508 ns |

The over-delay assertion and its release each move 0.06 ns later. No gate limit changed.

## 6. ss ordered phase sweep (same bench as the ss baseline)

The ss baseline's own bench, rerun on the changed export: one transient stepping TAPN through
30 delay plateaus (ten cycles each, increasing), TAPH at half the delay, scored over two
settled periods per plateau. ss / 1.080 V / 125 °C, typical resistors, one local unit,
1574 s, all 365 readings returned.

| d/T | `b_up` | `a_up` | `a_dn_n` | OVER, set, RST | baseline RST |
|---|:---:|:---:|:---:|:---:|:---:|
| 0.800, 0.820, 0.840 | L | H | H | L | L |
| 0.845 to 0.950 in 0.005 steps (22 plateaus) | L | H | H | L | **H** |
| 0.955, 0.960, 0.980 | L | L | H | L | L |
| 1.000 | L | L | L | L | L |
| 1.800 (control) | H | H | H | H | H |

RST stays between −0.45 and 0.41 mV on every plateau from 0.800 to 1.000 T and spans
1.07982–1.08015 V at 1.800 T. No assertion or release boundary is sampled below one period;
the baseline's were (0.840, 0.845] T and (0.950, 0.955] T.

The deck ([`ss-ordered/decks/sweep.spice`](ss-ordered/decks/sweep.spice), SHA-256 `7d1c8f04…`)
is `sim/supervisor-smoke/near_lock.py`'s current output on the changed export. Against the
archived deck it differs in the three DUT lines and in 81 TAPH breakpoint lines that move by
0.5 ps, the half-picosecond rounding the archived record discloses; the other changed lines
differ in number format only. It is a new run of that bench, not a byte replay.

## Method and provenance

- **Decks** (`decks/`): the current `supervisor.spice` verbatim, plus the committed
  `tap_buffer.spice` where the baseline bench used it, plus the archived probe body copied
  unchanged. [`gen.py`](gen.py) and [`gen_fine.py`](gen_fine.py) regenerate the three decks and
  18 requests byte for byte from the committed sources. SHA-256: `setup_tapbuf.spice`
  `60d5e1e7…`, `rise_hold.spice` `7a61393a…`, `nearlock.spice` `c540cf01…`. Each report's
  `environment.netlist_sha256` equals its deck's hash.
- **Requests** (`requests/`): the archived requests with only the process, temperature,
  supply, lead grid, timeout and batch block replaced. `t_bup_r` is dropped (it has no value
  when capture is low) and the fine and mismatch requests add `t_refd_r2`.
- **Batch.** Every sweep and the mismatch run went to the batch fleet with a 600 s capacity
  wait (`--wait-for-capacity 600`; the reports record `capacity_wait.requested_s: 600`).
  Client klt `0.10.18.dev66+g347c12aa5569`, runner klt `0.10.9`. Every collected batch unit ran
  ngspice binary `8b94cdad49b3cf0e3ff5ce20421ac44e9051e6aa4f1756d1d6144542ac3aaa3c`.
- **Reports** (`out/<request>/report.json`, with `batch-receipt.json` and
  `batch-run-history.json`). Job IDs:

| request | units | job |
|---|---:|---|
| `setup_ss` / `fine_ss` | 53 / 4 | `klt-sim-2d21ccb153b5bacef8fc7b828a15` / `klt-sim-8677b9ab309a9ccc2e091e9f9d7d` |
| `setup_tt` / `fine_tt` | 53 / 4 | `klt-sim-953419d56d826d9a560aefc0631f` / `klt-sim-07e4d045157d8b22c4eda0798392` |
| `setup_ff` / `fine_ff` | 53 / 4 | `klt-sim-af4cf4598f2cceb3c74a88a32c29` / `klt-sim-6fd9744090b69fc442073ffa8a6e` |
| `setup_sf` / `fine_sf` | 53 / 4 | `klt-sim-8a6c023a61fb9ed8a803e66509e7` / `klt-sim-6fe23b6a0c2f7f5bd4391c5497d2` |
| `mc_ss` | 608 | `klt-sim-e5ac9297b54783a0584281cc0ccd`, `klt-sim-e5ac9297b54783a07bf396898468` |
| `rise_ss` / `rise_tt` / `rise_ff` | 42 each | `klt-sim-759e115406f3b750a96cd6f7ff1d` / `klt-sim-5d58bfe48e6a058817948d2e0668` / `klt-sim-8e750e9b3952c9f787838756e4cc` |
| `nearlock_ss` / `nearlock_tt` / `nearlock_ff` | 42 each | `klt-sim-d062ae8a9caa362b160cc80e684a` / `klt-sim-7a791181b89e45868554b193c7d2` / `klt-sim-cc7e579281454289a8af3df60c0c` |
| `overdelay_ss` | 17 | `klt-sim-caa92a97a2827d43ff3a2b191492` |
| `overdelay_tt` / `overdelay_ff` | 17 each | `klt-sim-936421be119e4a632faffbc75738` / `klt-sim-8be87d2022b8b62ec09dee414242` |

- The tt smoke run and the ss ordered sweep are single units and ran locally (ngspice
  launcher `39ca1adb8266…`, target binary `b53a1e335ff2…`).
- **Run identity.** The runs were made on the #511 branch from base `c85f4b1`; commit
  `959d2d1` holds that tree, and `supervisor.spice` and `tap_buffer.spice` are byte-identical
  in the merged tree of this record. PDK: IHP SG13G2 `v0.3.0` (`sim/pdk.json`; fleet image
  stamp `store:0.3.0`), `cornerMOSlv.lib` SHA-256 `03d505847c88…`. OSDI binaries, identical in
  every batch report: `psp103` `2e4299c46839…`, `psp103_nqs` `839b16448320…`, `r3_cmc`
  `4fead17bc2e9…`, `mosvar` `25e64a374ab5…`. ngspice 47 throughout.

## Ungraded

No graded request is missing a unit: every unit of every collected report completed with all
its readings. Two attempts produced nothing and are not results:

- **First `overdelay_tt` submission.** Job `klt-sim-936421be119e4a6386873efd619f` (17 units)
  was staged but never launched: no runner status after 72 minutes, no instance and no
  reservation, with the fleet at its vCPU budget. It was withdrawn with `klt sim --cancel`.
  Its receipt is kept in `out/overdelay_tt-unlaunched/`. The resubmission is the job in the
  table above. It went in one set with `overdelay_ff`; inside the 600 s wait the fleet refused
  the tt launch once and the ff launch twice for capacity before both ran
  ([`logs/overdelay-set.stderr`](logs/overdelay-set.stderr)).
- **First ss ordered sweep.** The local unit hit its 1800 s limit with no reading
  ([`ss-ordered/sweep-local-timeout.envelope.json`](ss-ordered/sweep-local-timeout.envelope.json)).
  The rerun with a 3660 s limit is the result of section 6.

## Not established

- **Real loaded taps.** Every bench here drives TAPH from an ideal source, directly or through
  one reference `tap_buffer`. No `dll_top` run with the loaded delay line was made, so the
  real-tap mechanism of [decision 0026](../../../../spec/decisions/0026-real-tap-reset-region-ttff.md)
  is not retested and no loaded-line remedy is claimed.
- Mismatch at tt, ff or `mos_sf`, of resistors or capacitors, and of the rising boundary, the
  near-lock states or the `a_up` mask.
- PVT beyond the four points above. No supply or temperature axis was swept.
- Delays between the sampled points of the periodic bench, a decreasing sweep, and any
  closed-loop acquisition (rows 2, 7 and 8).
- Metastability, jitter and supply current of the added inverters.
- The extracted layout: no simulation of the new extraction is recorded.

## Reproduce

From this directory, `python3 -I tab.py > tables.txt` rebuilds the tables from the committed
reports. To rerun the fleet units, from the repository root into a new result directory:

```bash
python3 -I <dir>/gen.py && python3 -I <dir>/gen_fine.py
klt sim <dir>/requests/<name>.request.json --backend batch --wait-for-capacity 600 \
  -o <dir>/out/<name> --report-out <dir>/out/<name>/report.json
```
