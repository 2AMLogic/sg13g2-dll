# lock-detector-smoke record (vmov_cmp VCTRL step probe at candidate in-lock biases, issue #276)

**PROBE, not a graded spec result** (`sim/corners.json`: the reduced set is never a recorded result).
Simulated on the pre-#340 sensor at `b0f5060`. The five-bias results below describe that revision.

## Question

The archived step probe (`../20261124T024845Z-stepprobe/`) brackets the `STILL` response of the
replica-referenced sensor of decision
[0019](../../../../spec/decisions/0019-vmov-cmp-replica-threshold.md) at VCTRL = 0.600 V: held at ±3 mV,
dropped at ±5 mV, at tt / ss / ff. The delay-line sweeps put a 1 GHz lock near 0.9 V at tt and 0.78 V at ff
(linear interpolations on 100 mV grids; no closed-loop VCTRL exists). Does the fast-step threshold move at
those biases, and what does the consuming gate `XGN` do when `STILL` swings only partway?

## Method

- **Decks.** Five, one per VCTRL centre: 0.600 V (control), 0.783, 0.850, 0.895 and 1.000 V, written by
  `make_probe.py` (`python3 -I make_probe.py --check` exits 0 on the committed files). Each is the archived
  probe deck with its netlist head unchanged and its whole VCTRL waveform translated to the centre: the same
  twelve edges (±3, ±5, ±8 mV, one every 100 ns from 100 ns, 200 ps edges; each step is followed by the next
  edge, so the waveform is back at the centre from 1200.2 ns), the same `Vdd`, `Cl` (20 fF on `STILL`) and
  `Bhalf` cards. In the 0.600 V deck the `Vctrl` line starts with the archived PWL text.
- **Sensor identity against the reference.** On `main` at `b0f5060`, `design/netlist/lock_detector.spice` is
  byte-identical to lines 1–196 of the archived deck, and that file followed by the archived body reproduces
  the archived deck's `sha256:7182f426…`. These two pre-#340 runs share netlist `5bb219ec…`.
  #340 changed the sense and replica device widths and replaced the NAND/inverter reader with two
  flag inverters feeding a NOR (netlist `1ee0e3e6…`). The 0.600 V control repeats the 25 archived cards.
- **Added to every deck.** (a) Twelve more edges from 1400 ns, ±1, ±2 and ±4 mV with the same edge and
  spacing, so the ladder at each centre is 1, 2, 3, 4, 5, 8 mV; `.tran 20p 2600n`. (b) An XGN section: a
  second `vmov_cmp` (`XDUTG`) on the same VCTRL whose output is loaded only by `XGN` (`nand3_lv`), wired as
  in `lock_detector` (`XGN s1 s2_n still bad`), with `s1` and `s2_n` at `vdd` so lock qualification is
  enabled, plus `XGI` (`inv_lv`, output `good`) and one more `inv_lv` for the `srlatch` R-input load that
  `bad` carries in the detector. The committed detector loads `still` with that one `nand3_lv` input, not
  with 20 fF; the 20 fF is the archived probe's load, kept so the brackets compare like with like.
- **Measurements** (`requests/vmov_step_<centre>.request.json`, 196 entries each). Edges 1–12 keep the
  archived card names and windows (`STILL` minimum over 1–60 ns after the edge begins, `STILL` at 95 ns);
  edges 13–24 get the same. Per edge the deck also records the minimum of the gate input, the peak of the
  XGN output and the minimum of `good` over the same 1–60 ns, the XGN output at 95 ns, and the times
  `v(still)` and `v(badg)` cross half the corner's rail from 1 to 95 ns (`crossings`, supply-relative level).
  `options.timeout_s` is 600 s against the archived 1200 s, so the job bound (600 s × 3 units + 120 s) stays
  under the fleet's 3600 s ceiling.
- **Corners.** The archived three of the reduced set: tt 1.20 V 27 °C, ss 1.08 V 125 °C, ff 1.32 V −40 °C
  with `res_typ` and `cap_typ`. At ss the centres describe the sensor at high bias only: the cited delay-line
  sweep never reaches 1 ns at ss. The step deck has no clocked inputs, so the #336 overdrive does not apply;
  its only supply is `Vdd`, set per corner by `alter Vdd=`.
- **Submission.** `--backend batch --wait-for-capacity 600` through `sim_submit` in
  `sim/harness/preflight.sh`, one job per centre: `klt-sim-651168bb8c88` (0.600 V), `klt-sim-a6e514392562`
  (0.783 V), `klt-sim-b12194754ca9` (0.850 V), `klt-sim-8104a4e521cb` (0.895 V), `klt-sim-5558a963192c`
  (1.000 V). ngspice 47 with the reference run's version banner, on the fleet image
  `ami-09c14f55df4958cbd`, also the reference run's image. The five envelopes record worker binary
  SHA-256 `39ca1adb…`. The November reference records `e12148ba…`. All 15 units passed in about 70 s each
  with no diagnostics. The runner reports the same staged model digests as the reference for all
  18 files, including `cornerMOSlv.lib` (`07f15f24…`), the passive corner libraries, the four OSDI
  files and their dependencies.
- **Client.** The first submission from this host's provisioned `klt` (0.10.1.dev441) was refused by the
  fleet runner (klt 0.9.0) with exit 87 before any unit ran; its receipts are kept in
  `../20261205T150641Z-biasstep-kltmismatch/`. The recorded jobs were submitted with a throwaway `klt` 0.9.2
  (`uvx --from "klayout-tools==0.9.2"`, the runner's major.minor) and the same request and deck files. The
  0.9.0 runner leaves the per-crossing rawfiles (48 × 6.9 MB per unit) under `artifacts/`; they were deleted
  after collection and are not part of this record. The crossing series are in the envelopes.
- Before each submission one unit (tt, 0.895 V) ran locally on the dispatch worker, ngspice 47, to check
  the deck and the cards; the two clients (klt 0.10.1 and 0.9.2) gave identical values. These runs are not
  archived and are not evidence.
- klt's advisory pre-grid heuristic warned that 600 s "looks implausible" for 1.3e5 timepoints; the units
  took 70 s.

## Result

Classes: H held (`STILL` minimum at least 99 % of the rail), D dropped (below 1 %), P partial (between). A
clear excursion is `good` reaching 10 % of the rail or less. `python3 -I summarize.py --check` exits 0: every
line of the tables below is generated from the five envelopes. H and D in the summary require both
edges of that polarity to meet the class at the listed amplitude. P means at least one was partial.
The amplitudes ran in the order 3, 5, 8, 1, 2, 4 mV. Compare matching edge positions across centres.
A change in the smallest sampled drop describes those edges only. The spacing between rungs gives
no estimate of threshold repeatability.

- **tt: the first sampled drop moves from 5 to 4 mV. Some 3 mV edges swing partway from 0.850 V.** At 0.600 V: held at
  3 mV, partial at 4 mV (33–88 % of the rail), dropped at 5 mV; XGN clears on one of the four 4 mV edges. At
  0.783 V the 3 mV edges still count as held, but their minima fall to 99.0–99.8 % of the rail (1.3–12.0 mV
  below it), and 4 mV drops. From 0.850 V on it is held at 2 mV, partial at 3 mV and dropped at 4 mV, both
  polarities; the 3 mV excursions reach 52–93 mV below the rail at 0.850 V, 167–564 mV at 0.895 V and
  523–1136 mV at 1.000 V.
- **ff: one step tighter from 0.783 V; partial 3 mV swings from 0.895 V.** At 0.600 V held at 4 mV and
  dropped at 5 mV; at every higher centre held at 3 mV or less and dropped at 4 mV. The 3 mV edges are
  partial on two of four at 0.895 V (98 % of the rail) and on all four at 1.000 V (60–98 %).
- **ss: unchanged from 0.600 to 1.000 V.** Held at 3 mV (the 3 mV excursions stay within 0.3 mV of the
  rail), dropped at 4 mV, XGN clears from 4 mV, at every centre.
- **What XGN does with a partial swing.** Of the 22 partial readings, 7 move the XGN output by at least 1 %
  of the rail. On five of those edges, unloaded `good` fell below 10 % of the rail. At tt the XGN output
  (`badg`) stayed above half the rail for 2.2 ns on one 4 mV edge at 0.600 V, 0.9 ns on one 3 mV edge
  at 0.895 V, and 2.7–3.3 ns on three 3 mV edges at 1.000 V. The `goodg` minima establish the clear
  excursions. Their durations were not measured. Fifteen of the 22 partial swings leave the
  XGN output below 0.5 % of the rail: the other three 4 mV edges at tt / 0.600 V, the other three 3 mV edges at
  tt / 0.895 V, the four 3 mV edges at tt / 0.850 V and five of the six partial edges at ff. Two move it partway without a clear excursion (43 % at
  tt / 1.000 V with `good` to 98 %, 6 % at ff / 1.000 V). At tt / 0.895 V the
  20 fF `STILL` stays above half the rail (53.0 %) while the gate input without that load crosses it
  (41.5 %): the archived bench load hides a rejection that the real fanout passes on.
- **A partial swing is a pulse, not a level.** A dropped edge takes `STILL` below half the rail 2–3 ns
  (8 mV at tt) to 8–11 ns (4 mV at ss) after the edge begins; the pulse lasts at most 39 ns and closes within 44 ns of the edge. Its width
  grows with amplitude and with bias (tt, 5 mV: 11.6–12.1 ns at 0.600 V and 22.9–23.3 ns at 1.000 V; ss, 8 mV:
  30.5–31.6 ns and 38.4–38.8 ns; ff, 5 mV: 3.7–5.4 ns and 18.0–18.8 ns). On all 172 dropped edges the XGN
  output reached the rail and `good` went to ground, the XGN pulse being 0.06–0.32 ns shorter than the time
  `STILL` spent below half the rail.
- **Quiet baseline and recovery.** At every centre and corner `STILL` reaches the rail at the 95 ns sample, 5 ns
  before the first edge, and returns to the rail 95 ns after each of the 360 edges; the XGN output is at ground before the
  first edge and after every edge. No failed baseline and no failed recovery.
- **Against the review probe** ([EE review, rows 5–7](https://github.com/2AMLogic/sg13g2-dll/pull/229#issuecomment-7320935555),
  job `klt-sim-38e399127ad6`, one edge per point, no archived deck): quiet `STILL` at the rail and ±5 mV to
  ground at every bias, as there. Its 3 mV minima (38 % at tt / 0.900 V, 3.2 % at tt / 1.000 V, 60 % at
  ff / 1.000 V) follow the same trend, and one of them equals one of these edges (60.1 %). The spread across
  the four edges of one amplitude, 5.3–56.4 % for 3 mV at tt / 1.000 V, is not visible in a single edge.

The [#340 control](../20261205T155120Z-stepprobe/record.md) at 0.600 V used 3, 5 and 8 mV
(job `klt-sim-a1bde95a1698`). The [4 mV order control](../20261206T055237Z-step-order-tt/record.md)
repeats both revisions at tt before and after the larger steps. On the pre-#340 sensor the same
outward +4 mV edge reached 29.9 % and 15.0 % of rail. On #340 all eight 4 mV edges dropped.

## Tables

### Deck identity, jobs and the 0.600 V control

| centre | deck `sha256` | klt netlist identity | batch job | launched (UTC) | control against the archived envelope |
|---|---|---|---|---|---|
| 0.600 V | `sha256:3ae702bbe64efc2ad5d7d85515c67eb7268913392ca75595d36da1e17a6a9226` | `sha256:690f7ef5e2401cc166c8379e07b2bdb73b441c4498de14a98f43ad1cf2b42b02` | `klt-sim-651168bb8c88` | 2026-12-05 15:16:37 | control: largest difference over the 25 archived cards is tt 8.6e-08 V, ss 1.0e-09 V, ff 4.1e-06 V |
| 0.783 V | `sha256:4667cb8476ab3e3126dcf4fb807bf889107b39783f8e46e01df09e69975fb440` | `sha256:d41ca527eeb18a89938a69bcc2ef6d72cfde5d450a960faaf06ec2db2268bb50` | `klt-sim-a6e514392562` | 2026-12-05 15:19:58 | candidate bias |
| 0.850 V | `sha256:f1172932eedf06ba91e763a0916762d69473b2397251f6645b1cf8edad9982d7` | `sha256:7f7709c9e5db8241aadd3cb7ea5ceb6e2fec5c405dea8e05fd17d9a1388c758d` | `klt-sim-b12194754ca9` | 2026-12-05 15:23:16 | candidate bias |
| 0.895 V | `sha256:1a04420c46ff0bd5bbe8c3359207644e3b6513416e4f936d7a71b4e80fea19c8` | `sha256:fe2fca36d21ee1ab6007cc9e6ce4b41ebcf0ed7269b432cfe2ca41f2ae0c64f5` | `klt-sim-8104a4e521cb` | 2026-12-05 15:26:32 | candidate bias |
| 1.000 V | `sha256:25b9f1b599abef91f48ea9c01744e5feaa3c08e7ce72317f377e030c8f680012` | `sha256:ce8428c132549aab183b6d11b6347fa4d632ca0e8c7cef71a8bc9db6f51f1b25` | `klt-sim-5558a963192c` | 2026-12-05 15:29:51 | candidate bias |

### Totals over the 360 edge readings (5 centres × 3 corners × 24 edges)

- held (H): 166; least `STILL` 99.00 % of the rail; greatest XGN output peak 0.00 %.
- partial (P): 22; with a clear excursion at `good`: 5; with the XGN output reaching 1 % of the rail or more: 7.
- dropped (D): 172; least XGN output peak 100.1 % of the rail; `good` highest edge minimum -0.74 % of the rail; clear excursion on every one: yes.
- quiet baseline: least `STILL` at 95 ns (5 ns before the first edge) 100.00 % of the rail; greatest XGN output 0.00 %.
- recovery: least `STILL` 95 ns after an edge 100.00 % of the rail; greatest XGN output 95 ns after an edge 0.00 %.

### Sampled step sizes by centre and corner

| centre | corner | up steps (mV) | down steps (mV) | smallest sampled clear at `good` | against 0.600 V |
|---|---|---|---|---|---|
| 0.600 V | tt | H 1, 2, 3 · P 4 · D 5, 8 | H 1, 2, 3 · P 4 · D 5, 8 | up 4 mV, down 5 mV | reference row |
| 0.600 V | ss | H 1, 2, 3 · D 4, 5, 8 | H 1, 2, 3 · D 4, 5, 8 | up 4 mV, down 4 mV | reference row |
| 0.600 V | ff | H 1, 2, 3, 4 · D 5, 8 | H 1, 2, 3, 4 · D 5, 8 | up 5 mV, down 5 mV | reference row |
| 0.783 V | tt | H 1, 2, 3 · D 4, 5, 8 | H 1, 2, 3 · D 4, 5, 8 | up 4 mV, down 4 mV | up: smallest dropped 5 mV → 4 mV; partial at 4 mV → none; down: smallest dropped 5 mV → 4 mV; partial at 4 mV → none (tightened) |
| 0.783 V | ss | H 1, 2, 3 · D 4, 5, 8 | H 1, 2, 3 · D 4, 5, 8 | up 4 mV, down 4 mV | unchanged |
| 0.783 V | ff | H 1, 2, 3 · D 4, 5, 8 | H 1, 2, 3 · D 4, 5, 8 | up 4 mV, down 4 mV | up: largest held 4 mV → 3 mV; smallest dropped 5 mV → 4 mV; down: largest held 4 mV → 3 mV; smallest dropped 5 mV → 4 mV (tightened) |
| 0.850 V | tt | H 1, 2 · P 3 · D 4, 5, 8 | H 1, 2 · P 3 · D 4, 5, 8 | up 4 mV, down 4 mV | up: largest held 3 mV → 2 mV; smallest dropped 5 mV → 4 mV; partial at 4 mV → 3 mV; down: largest held 3 mV → 2 mV; smallest dropped 5 mV → 4 mV; partial at 4 mV → 3 mV (tightened) |
| 0.850 V | ss | H 1, 2, 3 · D 4, 5, 8 | H 1, 2, 3 · D 4, 5, 8 | up 4 mV, down 4 mV | unchanged |
| 0.850 V | ff | H 1, 2, 3 · D 4, 5, 8 | H 1, 2, 3 · D 4, 5, 8 | up 4 mV, down 4 mV | up: largest held 4 mV → 3 mV; smallest dropped 5 mV → 4 mV; down: largest held 4 mV → 3 mV; smallest dropped 5 mV → 4 mV (tightened) |
| 0.895 V | tt | H 1, 2 · P 3 · D 4, 5, 8 | H 1, 2 · P 3 · D 4, 5, 8 | up 3 mV, down 4 mV | up: largest held 3 mV → 2 mV; smallest dropped 5 mV → 4 mV; partial at 4 mV → 3 mV; down: largest held 3 mV → 2 mV; smallest dropped 5 mV → 4 mV; partial at 4 mV → 3 mV (tightened) |
| 0.895 V | ss | H 1, 2, 3 · D 4, 5, 8 | H 1, 2, 3 · D 4, 5, 8 | up 4 mV, down 4 mV | unchanged |
| 0.895 V | ff | H 1, 2, 3 · D 4, 5, 8 | H 1, 2 · P 3 · D 4, 5, 8 | up 4 mV, down 4 mV | up: largest held 4 mV → 3 mV; smallest dropped 5 mV → 4 mV; down: largest held 4 mV → 2 mV; smallest dropped 5 mV → 4 mV; partial at none → 3 mV (tightened) |
| 1.000 V | tt | H 1, 2 · P 3 · D 4, 5, 8 | H 1, 2 · P 3 · D 4, 5, 8 | up 3 mV, down 3 mV | up: largest held 3 mV → 2 mV; smallest dropped 5 mV → 4 mV; partial at 4 mV → 3 mV; down: largest held 3 mV → 2 mV; smallest dropped 5 mV → 4 mV; partial at 4 mV → 3 mV (tightened) |
| 1.000 V | ss | H 1, 2, 3 · D 4, 5, 8 | H 1, 2, 3 · D 4, 5, 8 | up 4 mV, down 4 mV | unchanged |
| 1.000 V | ff | H 1, 2 · P 3 · D 4, 5, 8 | H 1, 2 · P 3 · D 4, 5, 8 | up 4 mV, down 4 mV | up: largest held 4 mV → 2 mV; smallest dropped 5 mV → 4 mV; partial at none → 3 mV; down: largest held 4 mV → 2 mV; smallest dropped 5 mV → 4 mV; partial at none → 3 mV (tightened) |

### `STILL` by edge: minimum 1–60 ns after the edge begins, % of the corner's rail, class, and time below half the rail

#### 0.600 V (control)

| edge | tt (1.20 V) | ss (1.08 V) | ff (1.32 V) |
|---|---|---|---|
| quiet, at 95 ns | 100.0 | 100.0 | 100.0 |
| +3 mV (s01) | 100.0 H | 100.0 H | 100.0 H |
| −3 mV (s02) | 100.0 H | 100.0 H | 100.0 H |
| −3 mV (s03) | 100.0 H | 100.0 H | 100.0 H |
| +3 mV (s04) | 100.0 H | 100.0 H | 100.0 H |
| +5 mV (s05) | <1 D · 12.1 ns | <1 D · 19.7 ns | <1 D · 4.6 ns |
| −5 mV (s06) | <1 D · 11.8 ns | <1 D · 18.3 ns | <1 D · 5.4 ns |
| −5 mV (s07) | <1 D · 11.6 ns | <1 D · 18.5 ns | <1 D · 5.0 ns |
| +5 mV (s08) | <1 D · 11.6 ns | <1 D · 19.2 ns | <1 D · 3.7 ns |
| +8 mV (s09) | <1 D · 22.6 ns | <1 D · 31.6 ns | <1 D · 15.6 ns |
| −8 mV (s10) | <1 D · 22.3 ns | <1 D · 30.6 ns | <1 D · 16.1 ns |
| −8 mV (s11) | <1 D · 22.0 ns | <1 D · 30.5 ns | <1 D · 15.7 ns |
| +8 mV (s12) | <1 D · 22.0 ns | <1 D · 31.0 ns | <1 D · 15.0 ns |
| +1 mV (s13) | 100.0 H | 100.0 H | 100.0 H |
| −1 mV (s14) | 100.0 H | 100.0 H | 100.0 H |
| −1 mV (s15) | 100.0 H | 100.0 H | 100.0 H |
| +1 mV (s16) | 100.0 H | 100.0 H | 100.0 H |
| +2 mV (s17) | 100.0 H | 100.0 H | 100.0 H |
| −2 mV (s18) | 100.0 H | 100.0 H | 100.0 H |
| −2 mV (s19) | 100.0 H | 100.0 H | 100.0 H |
| +2 mV (s20) | 100.0 H | 100.0 H | 100.0 H |
| +4 mV (s21) | 33.0 P · 2.0 ns | <1 D · 11.8 ns | 100.0 H |
| −4 mV (s22) | 84.8 P | <1 D · 8.8 ns | 100.0 H |
| −4 mV (s23) | 88.2 P | <1 D · 9.3 ns | 100.0 H |
| +4 mV (s24) | 81.3 P | <1 D · 11.0 ns | 100.0 H |

#### 0.783 V

| edge | tt (1.20 V) | ss (1.08 V) | ff (1.32 V) |
|---|---|---|---|
| quiet, at 95 ns | 100.0 | 100.0 | 100.0 |
| +3 mV (s01) | 99.8 H | 100.0 H | 100.0 H |
| −3 mV (s02) | 99.2 H | 100.0 H | 100.0 H |
| −3 mV (s03) | 99.0 H | 100.0 H | 100.0 H |
| +3 mV (s04) | 99.9 H | 100.0 H | 100.0 H |
| +5 mV (s05) | <1 D · 19.7 ns | <1 D · 24.0 ns | <1 D · 14.2 ns |
| −5 mV (s06) | <1 D · 19.7 ns | <1 D · 23.3 ns | <1 D · 14.8 ns |
| −5 mV (s07) | <1 D · 19.7 ns | <1 D · 23.6 ns | <1 D · 14.7 ns |
| +5 mV (s08) | <1 D · 19.5 ns | <1 D · 23.7 ns | <1 D · 14.0 ns |
| +8 mV (s09) | <1 D · 29.3 ns | <1 D · 36.1 ns | <1 D · 23.0 ns |
| −8 mV (s10) | <1 D · 29.4 ns | <1 D · 35.6 ns | <1 D · 23.6 ns |
| −8 mV (s11) | <1 D · 29.3 ns | <1 D · 35.8 ns | <1 D · 23.4 ns |
| +8 mV (s12) | <1 D · 29.1 ns | <1 D · 35.7 ns | <1 D · 22.8 ns |
| +1 mV (s13) | 100.0 H | 100.0 H | 100.0 H |
| −1 mV (s14) | 100.0 H | 100.0 H | 100.0 H |
| −1 mV (s15) | 100.0 H | 100.0 H | 100.0 H |
| +1 mV (s16) | 100.0 H | 100.0 H | 100.0 H |
| +2 mV (s17) | 100.0 H | 100.0 H | 100.0 H |
| −2 mV (s18) | 100.0 H | 100.0 H | 100.0 H |
| −2 mV (s19) | 100.0 H | 100.0 H | 100.0 H |
| +2 mV (s20) | 100.0 H | 100.0 H | 100.0 H |
| +4 mV (s21) | <1 D · 14.0 ns | <1 D · 16.4 ns | <1 D · 8.8 ns |
| −4 mV (s22) | <1 D · 13.9 ns | <1 D · 15.1 ns | <1 D · 9.5 ns |
| −4 mV (s23) | <1 D · 14.0 ns | <1 D · 15.6 ns | <1 D · 9.5 ns |
| +4 mV (s24) | <1 D · 13.8 ns | <1 D · 16.0 ns | <1 D · 8.6 ns |

#### 0.850 V

| edge | tt (1.20 V) | ss (1.08 V) | ff (1.32 V) |
|---|---|---|---|
| quiet, at 95 ns | 100.0 | 100.0 | 100.0 |
| +3 mV (s01) | 92.2 P | 100.0 H | 100.0 H |
| −3 mV (s02) | 95.2 P | 100.0 H | 99.6 H |
| −3 mV (s03) | 92.7 P | 100.0 H | 99.6 H |
| +3 mV (s04) | 95.7 P | 100.0 H | 100.0 H |
| +5 mV (s05) | <1 D · 21.0 ns | <1 D · 24.6 ns | <1 D · 15.8 ns |
| −5 mV (s06) | <1 D · 21.1 ns | <1 D · 23.9 ns | <1 D · 16.4 ns |
| −5 mV (s07) | <1 D · 21.1 ns | <1 D · 24.3 ns | <1 D · 16.3 ns |
| +5 mV (s08) | <1 D · 20.8 ns | <1 D · 24.2 ns | <1 D · 15.6 ns |
| +8 mV (s09) | <1 D · 30.7 ns | <1 D · 37.0 ns | <1 D · 24.6 ns |
| −8 mV (s10) | <1 D · 30.8 ns | <1 D · 36.6 ns | <1 D · 25.1 ns |
| −8 mV (s11) | <1 D · 30.8 ns | <1 D · 36.8 ns | <1 D · 25.0 ns |
| +8 mV (s12) | <1 D · 30.5 ns | <1 D · 36.6 ns | <1 D · 24.3 ns |
| +1 mV (s13) | 100.0 H | 100.0 H | 100.0 H |
| −1 mV (s14) | 100.0 H | 100.0 H | 100.0 H |
| −1 mV (s15) | 100.0 H | 100.0 H | 100.0 H |
| +1 mV (s16) | 100.0 H | 100.0 H | 100.0 H |
| +2 mV (s17) | 100.0 H | 100.0 H | 100.0 H |
| −2 mV (s18) | 100.0 H | 100.0 H | 100.0 H |
| −2 mV (s19) | 100.0 H | 100.0 H | 100.0 H |
| +2 mV (s20) | 100.0 H | 100.0 H | 100.0 H |
| +4 mV (s21) | <1 D · 15.4 ns | <1 D · 16.6 ns | <1 D · 10.6 ns |
| −4 mV (s22) | <1 D · 15.3 ns | <1 D · 15.4 ns | <1 D · 11.3 ns |
| −4 mV (s23) | <1 D · 15.4 ns | <1 D · 16.0 ns | <1 D · 11.3 ns |
| +4 mV (s24) | <1 D · 15.2 ns | <1 D · 16.2 ns | <1 D · 10.5 ns |

#### 0.895 V

| edge | tt (1.20 V) | ss (1.08 V) | ff (1.32 V) |
|---|---|---|---|
| quiet, at 95 ns | 100.0 | 100.0 | 100.0 |
| +3 mV (s01) | 53.0 P | 100.0 H | 100.0 H |
| −3 mV (s02) | 86.1 P | 100.0 H | 98.4 P |
| −3 mV (s03) | 73.0 P | 100.0 H | 98.1 P |
| +3 mV (s04) | 72.1 P | 100.0 H | 100.0 H |
| +5 mV (s05) | <1 D · 21.7 ns | <1 D · 24.8 ns | <1 D · 16.6 ns |
| −5 mV (s06) | <1 D · 21.8 ns | <1 D · 24.2 ns | <1 D · 17.2 ns |
| −5 mV (s07) | <1 D · 21.9 ns | <1 D · 24.7 ns | <1 D · 17.2 ns |
| +5 mV (s08) | <1 D · 21.5 ns | <1 D · 24.5 ns | <1 D · 16.4 ns |
| +8 mV (s09) | <1 D · 31.5 ns | <1 D · 37.5 ns | <1 D · 25.4 ns |
| −8 mV (s10) | <1 D · 31.6 ns | <1 D · 37.2 ns | <1 D · 25.9 ns |
| −8 mV (s11) | <1 D · 31.6 ns | <1 D · 37.4 ns | <1 D · 25.9 ns |
| +8 mV (s12) | <1 D · 31.2 ns | <1 D · 37.1 ns | <1 D · 25.2 ns |
| +1 mV (s13) | 100.0 H | 100.0 H | 100.0 H |
| −1 mV (s14) | 100.0 H | 100.0 H | 100.0 H |
| −1 mV (s15) | 100.0 H | 100.0 H | 100.0 H |
| +1 mV (s16) | 100.0 H | 100.0 H | 100.0 H |
| +2 mV (s17) | 100.0 H | 100.0 H | 100.0 H |
| −2 mV (s18) | 100.0 H | 100.0 H | 100.0 H |
| −2 mV (s19) | 100.0 H | 100.0 H | 100.0 H |
| +2 mV (s20) | 100.0 H | 100.0 H | 100.0 H |
| +4 mV (s21) | <1 D · 16.1 ns | <1 D · 16.5 ns | <1 D · 11.5 ns |
| −4 mV (s22) | <1 D · 16.0 ns | <1 D · 15.4 ns | <1 D · 12.1 ns |
| −4 mV (s23) | <1 D · 16.2 ns | <1 D · 16.1 ns | <1 D · 12.2 ns |
| +4 mV (s24) | <1 D · 15.9 ns | <1 D · 16.1 ns | <1 D · 11.4 ns |

#### 1.000 V

| edge | tt (1.20 V) | ss (1.08 V) | ff (1.32 V) |
|---|---|---|---|
| quiet, at 95 ns | 100.0 | 100.0 | 100.0 |
| +3 mV (s01) | 5.3 P · 3.3 ns | 100.0 H | 97.6 P |
| −3 mV (s02) | 56.4 P | 100.0 H | 74.1 P |
| −3 mV (s03) | 29.1 P · 2.6 ns | 100.0 H | 60.1 P |
| +3 mV (s04) | 18.7 P · 2.6 ns | 100.0 H | 98.4 P |
| +5 mV (s05) | <1 D · 23.1 ns | <1 D · 25.1 ns | <1 D · 18.2 ns |
| −5 mV (s06) | <1 D · 23.2 ns | <1 D · 24.6 ns | <1 D · 18.8 ns |
| −5 mV (s07) | <1 D · 23.3 ns | <1 D · 25.1 ns | <1 D · 18.8 ns |
| +5 mV (s08) | <1 D · 22.9 ns | <1 D · 24.7 ns | <1 D · 18.0 ns |
| +8 mV (s09) | <1 D · 33.1 ns | <1 D · 38.8 ns | <1 D · 27.0 ns |
| −8 mV (s10) | <1 D · 33.3 ns | <1 D · 38.5 ns | <1 D · 27.5 ns |
| −8 mV (s11) | <1 D · 33.3 ns | <1 D · 38.8 ns | <1 D · 27.5 ns |
| +8 mV (s12) | <1 D · 32.9 ns | <1 D · 38.4 ns | <1 D · 26.8 ns |
| +1 mV (s13) | 100.0 H | 100.0 H | 100.0 H |
| −1 mV (s14) | 100.0 H | 100.0 H | 100.0 H |
| −1 mV (s15) | 100.0 H | 100.0 H | 100.0 H |
| +1 mV (s16) | 100.0 H | 100.0 H | 100.0 H |
| +2 mV (s17) | 100.0 H | 100.0 H | 100.0 H |
| −2 mV (s18) | 100.0 H | 100.0 H | 100.0 H |
| −2 mV (s19) | 100.0 H | 100.0 H | 100.0 H |
| +2 mV (s20) | 100.0 H | 100.0 H | 100.0 H |
| +4 mV (s21) | <1 D · 17.2 ns | <1 D · 15.7 ns | <1 D · 13.1 ns |
| −4 mV (s22) | <1 D · 17.3 ns | <1 D · 14.5 ns | <1 D · 13.7 ns |
| −4 mV (s23) | <1 D · 17.4 ns | <1 D · 15.4 ns | <1 D · 13.8 ns |
| +4 mV (s24) | <1 D · 17.1 ns | <1 D · 15.1 ns | <1 D · 13.0 ns |

### XGN section at the partial swings

| centre | corner | edge | `STILL` (20 fF) min % | gate input min % | XGN output peak % | `good` min % | XGN output pulse |
|---|---|---|---|---|---|---|---|
| 0.600 V | tt | +4 mV (s21) | 33.0 | 16.8 | 100.1 | -0.8 | clear, 2.2 ns |
| 0.600 V | tt | −4 mV (s22) | 84.8 | 82.0 | 0.0 | 100.0 | none |
| 0.600 V | tt | −4 mV (s23) | 88.2 | 86.7 | 0.0 | 100.0 | none |
| 0.600 V | tt | +4 mV (s24) | 81.3 | 76.4 | 0.0 | 100.0 | none |
| 0.850 V | tt | +3 mV (s01) | 92.2 | 91.7 | 0.0 | 100.0 | none |
| 0.850 V | tt | −3 mV (s02) | 95.2 | 95.1 | 0.0 | 100.0 | none |
| 0.850 V | tt | −3 mV (s03) | 92.7 | 92.4 | 0.0 | 100.0 | none |
| 0.850 V | tt | +3 mV (s04) | 95.7 | 95.5 | 0.0 | 100.0 | none |
| 0.895 V | tt | +3 mV (s01) | 53.0 | 41.5 | 88.0 | -0.3 | clear, 0.9 ns |
| 0.895 V | tt | −3 mV (s02) | 86.1 | 83.8 | 0.0 | 100.0 | none |
| 0.895 V | tt | −3 mV (s03) | 73.0 | 64.6 | 0.3 | 100.0 | none |
| 0.895 V | tt | +3 mV (s04) | 72.1 | 63.3 | 0.4 | 100.0 | none |
| 0.895 V | ff | −3 mV (s02) | 98.4 | 98.4 | 0.0 | 100.0 | none |
| 0.895 V | ff | −3 mV (s03) | 98.1 | 98.1 | 0.0 | 100.0 | none |
| 1.000 V | tt | +3 mV (s01) | 5.3 | 3.3 | 100.2 | -1.1 | clear, 3.3 ns |
| 1.000 V | tt | −3 mV (s02) | 56.4 | 45.5 | 43.1 | 97.9 | moves, no clear |
| 1.000 V | tt | −3 mV (s03) | 29.1 | 13.7 | 100.1 | -0.7 | clear, 2.8 ns |
| 1.000 V | tt | +3 mV (s04) | 18.7 | 7.2 | 100.2 | -0.9 | clear, 2.7 ns |
| 1.000 V | ff | +3 mV (s01) | 97.6 | 97.6 | 0.0 | 100.0 | none |
| 1.000 V | ff | −3 mV (s02) | 74.1 | 69.4 | 0.2 | 100.0 | none |
| 1.000 V | ff | −3 mV (s03) | 60.1 | 52.0 | 6.2 | 100.0 | moves, no clear |
| 1.000 V | ff | +3 mV (s04) | 98.4 | 98.4 | 0.0 | 100.0 | none |

### Quiet baseline and recovery

| centre | quiet `STILL` tt / ss / ff, % | least `STILL` 95 ns after an edge, tt / ss / ff, % | greatest XGN output 95 ns after an edge, tt / ss / ff, % |
|---|---|---|---|
| 0.600 V | 100.0 / 100.0 / 100.0 | 100.0 / 100.0 / 100.0 | 0.0 / 0.0 / 0.0 |
| 0.783 V | 100.0 / 100.0 / 100.0 | 100.0 / 100.0 / 100.0 | 0.0 / 0.0 / 0.0 |
| 0.850 V | 100.0 / 100.0 / 100.0 | 100.0 / 100.0 / 100.0 | 0.0 / 0.0 / 0.0 |
| 0.895 V | 100.0 / 100.0 / 100.0 | 100.0 / 100.0 / 100.0 | 0.0 / 0.0 / 0.0 |
| 1.000 V | 100.0 / 100.0 / 100.0 | 100.0 / 100.0 / 100.0 | 0.0 / 0.0 / 0.0 |

## What this does not show

- An ideal step on a pin bounds the sensor at a sampled bias. It does not establish a closed-loop lock
  voltage, and it does not show row-12 peak-to-peak compliance: a 3 mV step is inside the 5 mV span limit
  and is still flagged at tt from 0.895 V. Which closed-loop VCTRL the loop takes, and whether it ever
  applies such a step, is for a loop-level bench.
- `good` here carries only its own gate. In the detector it drives the eight `CLRB` pins of the counter
  (32 `nand3_lv` inputs). At tt / 0.895 V the 0.9 ns width belongs to `badg`, upstream of the
  `XGI` inverter. Whether its output clears the loaded counter remains open.
- At tt / 0.600 V the +4 mV edge from 0.600 V (s21) takes `STILL` to 33.0 % of the rail,
  while the +4 mV return from 0.596 V (s24) takes it to 81.3 %. The 48.3 percentage-point spread
  confounds the starting voltage with preceding edges. Recovery of `STILL` alone cannot identify
  the internal state responsible. The five-bias run does not establish a 1 mV trip threshold.
  Mismatch and the 45-corner grade are #323 and slow ramps #320;
  the `sa`/`sb` margin into `nand2_lv` is measured in `../20261205T150157Z-nand2trip/` (#230).
- 1.100 V, above the ss rail, was not tested; no centre above 1.000 V, no other supply or temperature.
