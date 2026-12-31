# lock-detector-smoke record (vmov_cmp VCTRL step probe at candidate in-lock biases on the #340 sensor, issue #346)

**PROBE, not a graded spec result** (`sim/corners.json`: the reduced set is never a recorded result).
Simulated on the #340 sensor: `design/netlist/lock_detector.spice` at `main` @ `a1cabe2` (`sha256:1ee0e3e6…`).
This is the [#276 five-bias probe](../20261205T145942Z-biasstep/record.md) repeated on the revised interface. The
#276 archive describes the pre-#340 sensor and is not edited.

## Question

The [#276 probe](../20261205T145942Z-biasstep/record.md) stepped VCTRL by 1–8 mV at 0.600, 0.783, 0.850, 0.895 and
1.000 V on the pre-#340 sensor. From 0.783 V the smallest sampled drop was 4 mV at tt and ff, at tt the 3 mV
edges became partial swings from 0.850 V, and five of the 22 partial swings cleared unloaded `good`. #340 then
changed the sense and replica widths and the `STILL` output stage and re-measured only 3, 5 and 8 mV at 0.600 V
([control](../20261205T155120Z-stepprobe/record.md)) and 4 mV at tt
([order control](../20261206T055237Z-step-order-tt/record.md)). Does the five-bias picture hold on the revised
sensor, and what does the consuming gate `XGN` do with the swings that were partial before?

## Method

- **Decks.** Five, one per VCTRL centre: 0.600 V (control), 0.783, 0.850, 0.895 and 1.000 V. The
  [bench-level step probe](../../step_probe.py) reproduces all five. Each deck is the committed
  #340 `design/netlist/lock_detector.spice` (200 lines; `design/netlist.sh --check --top lock_detector` exits 0
  at `a1cabe2`) followed by the #276 body of that centre, byte for byte from the `Vdd` card to `XIR`: the same
  24 edges (±3, ±5, ±8 mV from 100 ns, then ±1, ±2, ±4 mV from 1400 ns, one every 100 ns, 200 ps edges, back at
  the centre from 2500.2 ns), the same `Cl` (20 fF on `STILL`), `Bhalf`, `XDUT`, the second sensor copy `XDUTG`
  driving `XGN` (`nand3_lv`) with `s1` and `s2_n` at `vdd`, `XGI` (`inv_lv`, output `good`) and the `srlatch`
  R-input inverter load `XIR`. That is still how `lock_detector` connects `XGN`, `XGI` and `XLAT`. The verifier
  regenerates the #276 decks and requests, checks the deck hashes against their envelopes, and uses the
  same stimulus and card generator for this repeat.
- **Requests.** The #276 requests with only the comment and the OSDI paths changed, the latter to the bench's
  `@OSDI_DIR@` placeholder. The 196 cards each are the archived cards: edges 1–12 keep the names and windows of
  the #196 step probe (`STILL` minimum over 1–60 ns after the edge begins, `STILL` at 95 ns), edges 13–24 get the
  same, and per edge the deck records the minimum of the gate input, the peak of the XGN output and the minimum
  of `good` over the same 1–60 ns, the XGN output at 95 ns, and the times `v(still)` and `v(badg)` cross half the
  corner's rail from 1 to 95 ns (`crossings`, supply-relative level). `.tran 20p 2600n`; `options.timeout_s`
  is 600 s, so the job bound (600 s × 3 units + 120 s = 1920 s) stays under the fleet's 3600 s ceiling.
- **Corners.** The archived three of the reduced set: tt 1.20 V 27 °C, ss 1.08 V 125 °C, ff 1.32 V −40 °C with
  `res_typ` and `cap_typ` with typical devices and local mismatch disabled. [#276](https://github.com/2AMLogic/sg13g2-dll/issues/276)
  chose 0.783 V from the ff one-period crossing and 0.895 V from the tt crossing of the
  [older two-stage-per-tap line](../../../delay-sanity/results/20261105T080322Z/record.md), with 0.850 V
  as an intermediate point and 1.000 V as a higher bias. At ss and 1 GHz that line has a minimum simulated
  delay of 1205.9 ps. Both [delay-sizing variants](../../../delay-sizing/results/20261114T071858Z-full/record.md)
  bracket 1 ns in open loop at ss. Their interpolated crossings near 0.79 V (a) and 0.86 V (b) give
  additional support for sampling this bias range. These are diagnostic sensor biases. VCTRL during
  sustained lock remains open in
  [decision 0019](../../../../spec/decisions/0019-vmov-cmp-replica-threshold.md#operating-range-this-evidence-supports).
  The step deck has no clocked inputs, so the #336 overdrive does not apply. Its only supply is `Vdd`,
  set per corner by `alter Vdd=`.
- **Control.** The 0.600 V deck's first twelve edges reproduce the [#340 step probe](../20261205T155120Z-stepprobe/record.md)
  (`klt-sim-a1bde95a1698`): the largest difference over its 25 archived cards is tt 1.1e-07 V, ss 1.0e-09 V and
  ff 2.8e-07 V. Every centre is also compared edge by edge with the #276 envelope of the same centre.
- **Submission.** `--backend batch --wait-for-capacity 600` through `sim_submit` in `sim/harness/preflight.sh`,
  one job per centre, in centre order: `klt-sim-1a5eb1ab0df8` (0.600 V), `klt-sim-ac557614ebe6` (0.783 V),
  `klt-sim-9b9b3838acac` (0.850 V), `klt-sim-70a8c8f293a3` (0.895 V), `klt-sim-441600b3980d` (1.000 V), launched
  between 15:16 and 15:32 UTC on 2026-12-06. The bench README records that the fleet runner refuses the worker's
  provisioned `klt` 0.10.x, so the client was a throwaway `klt` 0.9.2 (`klayout-tools==0.9.2` in a scratch
  virtual environment; the runner is 0.9.0, `runner_compatibility: match`). ngspice 47, worker binary SHA-256
  `39ca1adb…`, on the fleet image `ami-09c14f55df4958cbd` (`m6i.4xlarge` spot): the same image, binary and client
  version as the #276 and #340 runs. All 15 units passed in 73–75 s each with no diagnostics. The runner reports
  the same staged model digests as the #276 and #340 envelopes for all 18 files, including `cornerMOSlv.lib`
  (`07f15f24…`), the passive corner libraries, the four OSDI files and their dependencies. The 0.9.0 runner leaves
  the per-crossing rawfiles (952 MB per job) under `artifacts/`; they were deleted after collection and are not
  part of this record.
- **Deck check.** Before the first submission one unit (tt, 0.600 V) ran locally on the dispatch worker with the
  same client and the same ngspice build (142 s) to check the deck and the cards. It is not archived and is not
  evidence.
- klt's advisory pre-grid heuristic warned that 600 s "looks implausible" for 1.3e5 timepoints; the units took
  75 s.

## Result

Classes: H held (`STILL` minimum at least 99 % of the rail), D dropped (below 1 %), P partial (between). A
clear excursion is `good` reaching 10 % of the rail or less. The
[bench replay command](../../README.md#replaying-the-five-bias-step-probe) regenerates the tables below
from the five envelopes here, the #340 control and the five #276 envelopes. H and D in the
summary require both edges of a polarity to meet the class at the listed amplitude; P means at least one was
partial. The amplitudes ran in the order 3, 5, 8, 1, 2, 4 mV, as in #276. Compare matching edge positions
across centres, and against the pre-#340 reading at the same position.

- **0.600 V: held to 3 mV at tt and ss, to 4 mV at ff.** At tt and ss, 1, 2 and 3 mV are held (the largest held
  excursion is 0.30 mV below the rail) and 4 and 5 mV drop, both polarities. At ff, 4 mV is held and 5 mV drops.
  Against the pre-#340 sensor the four 4 mV edges at tt change from partial (33–88 % of the rail) to dropped;
  ss and ff are unchanged.
- **From 0.783 V: held to 2 mV at tt and ss, and from 0.850 V at all three corners.** At 0.783 V, tt and ss hold
  2 mV and drop at 3 mV; ff holds 2 mV, swings partial on all four 3 mV edges (93.5–95.5 % of the rail) and drops
  at 4 mV. From 0.850 V to 1.000 V every corner holds 1 and 2 mV (within 0.09 mV of the rail) and drops at 3, 4,
  5 and 8 mV, both polarities, all four edges of each amplitude. The smallest step that clears `good` is 4 mV at
  tt and ss and 5 mV at ff at 0.600 V, 3 mV at tt and ss and 4 mV at ff at 0.783 V, and 3 mV everywhere from
  0.850 V.
- **Against the pre-#340 sensor every class change is a tightening.** Of the 360 position-matched edges, 26 go
  from held to dropped and 22 from partial to dropped: between them all 3 mV edges at tt and ss from 0.783 V and
  at ff from 0.850 V, and the 4 mV edges at tt / 0.600 V. Four go from held to partial (ff / 0.783 V / 3 mV);
  none loosens. Held 166 → 136, partial 22 → 4, dropped 172 → 220. The ss response, which before #340 did not
  change from 0.600 to 1.000 V (held 3 mV, dropped 4 mV), now tightens with bias like tt: held 2 mV, dropped
  3 mV from 0.783 V.
- **What XGN does.** 220 of the 360 edges are clear excursions at unloaded `good` (pre-#340: 177). On every
  dropped edge the XGN output reached the rail (100.1–100.7 % of it) and `good` went to ground (highest minimum
  −0.66 %); the XGN output pulse is 5.5–46.8 ns wide and 0.06–0.23 ns shorter than the time `STILL` spent below
  half the rail. On held edges the XGN output stays below 0.001 % of the rail. The four partial swings at ff /
  0.783 V leave the XGN output below 0.005 % of the rail and `good` at the rail. Before #340, 7 of the 22 partial
  swings moved the XGN output by at least 1 % of the rail and 5 cleared `good` with 0.9–3.3 ns pulses. On #340
  no partial swing reaches the gate, and no edge moves the XGN output without clearing `good`. The bench load
  and the gate input now agree: on the four partial edges the 20 fF `STILL` and the unloaded gate input differ by
  at most 0.04 percentage points, where the pre-#340 sensor read 53.0 % against 41.5 % at tt / 0.895 V.
- **A swing is a pulse, not a level.** A dropped edge takes `STILL` below half the rail 1.9 ns (8 mV at ff) to
  13.2 ns (3 mV at ss / 1.000 V) after the edge begins; the pulse lasts 5.6 ns (3 mV at ff / 0.850 V, s04:
  5.569 ns) to 47.0 ns (8 mV at ss / 1.000 V) and closes within 51.1 ns of the edge. Its width grows with
  amplitude, and with bias except at ss / 3 mV between 0.895 and 1.000 V, where all four pulses shorten
  slightly (12.4–13.8 → 11.8–13.7 ns; e.g. s01 from 13.01 to 12.50 ns). Elsewhere bias widens the pulse (tt,
  5 mV: 14.2–14.8 ns at 0.600 V and 29.4–29.7 ns at 1.000 V; ss, 8 mV: 32.3–33.2 ns and 46.2–47.0 ns; ff, 5 mV:
  5.8–6.5 ns and 22.8–23.0 ns). At matched amplitude and bias the #340 pulse is longer than before (tt, 5 mV at
  1.000 V: 22.9–23.3 → 29.4–29.7 ns; ss, 8 mV at 1.000 V: 38.4–38.8 → 46.2–47.0 ns). The 3 mV edges at tt /
  1.000 V, which the pre-#340 sensor cut to 2.6–3.3 ns on three of four, last 15.8–16.2 ns on all four here.
- **Quiet baseline and recovery.** At every centre and corner `STILL` reaches the rail at the 95 ns sample, 5 ns
  before the first edge, and returns to the rail 95 ns after each of the 360 edges; the XGN output is at ground
  before the first edge and after every edge. No failed baseline and no failed recovery.
- **Against the paired tt order control** ([step-order](../20261206T055237Z-step-order-tt/record.md)): the four
  4 mV edges at tt / 0.600 V appear here at a third position, after the 1 and 2 mV rungs. Their `STILL` minima
  are 1.13 / 1.15 / 1.81 / 4.87 mV here against 1.05 / 1.15 / 1.81 / 4.87 mV early and 0.72 / 1.15 / 1.81 /
  4.87 mV late there. The other three edges agree within 0.003 mV in `STILL` and 0.09 mV in `good`; the outward
  0.600 → 0.604 V edge reads 1.13 mV and `good` −11.07 mV here against 1.05 mV and −10.86 mV early and 0.72 mV
  and −11.91 mV late. On #340, step history moves that minimum by at most 0.42 mV (0.04 % of the rail); on the
  pre-#340 sensor the same move changed it from 29.9 % to 15.0 % of the rail.
- **Against the review probe** ([EE review, rows 5–7](https://github.com/2AMLogic/sg13g2-dll/pull/229#issuecomment-7320935555),
  pre-#340 sensor, one edge per point): its three higher-bias 3 mV points, 38 % at tt / 0.900 V, 3.2 % at
  tt / 1.000 V and 60 % at ff / 1.000 V, correspond to edges that drop below 1 % of the rail here at the nearest
  centre.

## Tables

### Deck identity, jobs and the 0.600 V control

| centre | deck `sha256` | klt netlist identity | batch job | launched (UTC) | control against the #340 step probe envelope |
|---|---|---|---|---|---|
| 0.600 V | `sha256:635773242603ac6967107f7496ea5e61ac8f244196ed15b8f68812ec2c10d856` | `sha256:39efe3ef7ee6b2b0472a761c9ac4059e402d4f0705b5c87f3f0a77831db23f63` | `klt-sim-1a5eb1ab0df8` | 2026-12-06 15:16:09 | control: largest difference over the 25 archived cards is tt 1.1e-07 V, ss 1.0e-09 V, ff 2.8e-07 V |
| 0.783 V | `sha256:ab9bf9af8925f6539054f5321558d6b30f2a668ea8a81d82284bdfd8acd0810e` | `sha256:7184d615824259ae089f1489105ae2b9503cc65020788795a036c5b348d94cee` | `klt-sim-ac557614ebe6` | 2026-12-06 15:21:06 | candidate bias |
| 0.850 V | `sha256:8c2b3cc56f1841bc3c50398c7368906dd835f2ef4fcad04eeba82537fb9c79db` | `sha256:a85cbb43fee7e290eb15094d4ebd4fc76fe56b617d49b6fcd9da4e3e92d670b9` | `klt-sim-9b9b3838acac` | 2026-12-06 15:24:38 | candidate bias |
| 0.895 V | `sha256:f9d7de8f86af353f5e27a1b138d27a44bd00b913c5e87f51818b44f95c05870b` | `sha256:5c40d00707fc27abb11c7c701ea7335afc6065fc3c9fe96fb114abac212c28ea` | `klt-sim-70a8c8f293a3` | 2026-12-06 15:28:07 | candidate bias |
| 1.000 V | `sha256:9721da8776ed05e9749c17db328bdbbcf78e852d2e39d7139320965d21e466d8` | `sha256:62d3bd57e822e12505f415f5ffa1b780951c7093481fe9f5c751f3ea5ef8c165` | `klt-sim-441600b3980d` | 2026-12-06 15:31:42 | candidate bias |

### Totals over the 360 edge readings (5 centres × 3 corners × 24 edges)

- held (H): 136 (pre-#340 166); least `STILL` 99.97 % of the rail; greatest XGN output peak 0.00 %.
- partial (P): 4 (pre-#340 22); with a clear excursion at `good`: 0; with the XGN output reaching 1 % of the rail or more: 0.
- dropped (D): 220 (pre-#340 172); least XGN output peak 100.1 % of the rail; `good` highest edge minimum -0.66 % of the rail; clear excursion on every one: yes.
- clear excursion at `good`: 220 of 360 edges (pre-#340 177); class changes against the pre-#340 probe at the same centre, corner and edge: H→D 26, H→P 4, P→D 22.
- quiet baseline: least `STILL` at 95 ns (5 ns before the first edge) 100.00 % of the rail; greatest XGN output 0.00 %.
- recovery: least `STILL` 95 ns after an edge 100.00 % of the rail; greatest XGN output 95 ns after an edge 0.00 %.

### Sampled step sizes by centre and corner

| centre | corner | up steps (mV) | down steps (mV) | smallest sampled clear at `good` | against 0.600 V | against the pre-#340 sensor at this centre |
|---|---|---|---|---|---|---|
| 0.600 V | tt | H 1, 2, 3 · D 4, 5, 8 | H 1, 2, 3 · D 4, 5, 8 | up 4 mV, down 4 mV | reference row | up: smallest dropped 5 mV → 4 mV; partial at 4 mV → none; down: smallest dropped 5 mV → 4 mV; partial at 4 mV → none (tightened) |
| 0.600 V | ss | H 1, 2, 3 · D 4, 5, 8 | H 1, 2, 3 · D 4, 5, 8 | up 4 mV, down 4 mV | reference row | unchanged |
| 0.600 V | ff | H 1, 2, 3, 4 · D 5, 8 | H 1, 2, 3, 4 · D 5, 8 | up 5 mV, down 5 mV | reference row | unchanged |
| 0.783 V | tt | H 1, 2 · D 3, 4, 5, 8 | H 1, 2 · D 3, 4, 5, 8 | up 3 mV, down 3 mV | up: largest held 3 mV → 2 mV; smallest dropped 4 mV → 3 mV; down: largest held 3 mV → 2 mV; smallest dropped 4 mV → 3 mV (tightened) | up: largest held 3 mV → 2 mV; smallest dropped 4 mV → 3 mV; down: largest held 3 mV → 2 mV; smallest dropped 4 mV → 3 mV (tightened) |
| 0.783 V | ss | H 1, 2 · D 3, 4, 5, 8 | H 1, 2 · D 3, 4, 5, 8 | up 3 mV, down 3 mV | up: largest held 3 mV → 2 mV; smallest dropped 4 mV → 3 mV; down: largest held 3 mV → 2 mV; smallest dropped 4 mV → 3 mV (tightened) | up: largest held 3 mV → 2 mV; smallest dropped 4 mV → 3 mV; down: largest held 3 mV → 2 mV; smallest dropped 4 mV → 3 mV (tightened) |
| 0.783 V | ff | H 1, 2 · P 3 · D 4, 5, 8 | H 1, 2 · P 3 · D 4, 5, 8 | up 4 mV, down 4 mV | up: largest held 4 mV → 2 mV; smallest dropped 5 mV → 4 mV; partial at none → 3 mV; down: largest held 4 mV → 2 mV; smallest dropped 5 mV → 4 mV; partial at none → 3 mV (tightened) | up: largest held 3 mV → 2 mV; partial at none → 3 mV; down: largest held 3 mV → 2 mV; partial at none → 3 mV (tightened) |
| 0.850 V | tt | H 1, 2 · D 3, 4, 5, 8 | H 1, 2 · D 3, 4, 5, 8 | up 3 mV, down 3 mV | up: largest held 3 mV → 2 mV; smallest dropped 4 mV → 3 mV; down: largest held 3 mV → 2 mV; smallest dropped 4 mV → 3 mV (tightened) | up: smallest dropped 4 mV → 3 mV; partial at 3 mV → none; down: smallest dropped 4 mV → 3 mV; partial at 3 mV → none (tightened) |
| 0.850 V | ss | H 1, 2 · D 3, 4, 5, 8 | H 1, 2 · D 3, 4, 5, 8 | up 3 mV, down 3 mV | up: largest held 3 mV → 2 mV; smallest dropped 4 mV → 3 mV; down: largest held 3 mV → 2 mV; smallest dropped 4 mV → 3 mV (tightened) | up: largest held 3 mV → 2 mV; smallest dropped 4 mV → 3 mV; down: largest held 3 mV → 2 mV; smallest dropped 4 mV → 3 mV (tightened) |
| 0.850 V | ff | H 1, 2 · D 3, 4, 5, 8 | H 1, 2 · D 3, 4, 5, 8 | up 3 mV, down 3 mV | up: largest held 4 mV → 2 mV; smallest dropped 5 mV → 3 mV; down: largest held 4 mV → 2 mV; smallest dropped 5 mV → 3 mV (tightened) | up: largest held 3 mV → 2 mV; smallest dropped 4 mV → 3 mV; down: largest held 3 mV → 2 mV; smallest dropped 4 mV → 3 mV (tightened) |
| 0.895 V | tt | H 1, 2 · D 3, 4, 5, 8 | H 1, 2 · D 3, 4, 5, 8 | up 3 mV, down 3 mV | up: largest held 3 mV → 2 mV; smallest dropped 4 mV → 3 mV; down: largest held 3 mV → 2 mV; smallest dropped 4 mV → 3 mV (tightened) | up: smallest dropped 4 mV → 3 mV; partial at 3 mV → none; down: smallest dropped 4 mV → 3 mV; partial at 3 mV → none (tightened) |
| 0.895 V | ss | H 1, 2 · D 3, 4, 5, 8 | H 1, 2 · D 3, 4, 5, 8 | up 3 mV, down 3 mV | up: largest held 3 mV → 2 mV; smallest dropped 4 mV → 3 mV; down: largest held 3 mV → 2 mV; smallest dropped 4 mV → 3 mV (tightened) | up: largest held 3 mV → 2 mV; smallest dropped 4 mV → 3 mV; down: largest held 3 mV → 2 mV; smallest dropped 4 mV → 3 mV (tightened) |
| 0.895 V | ff | H 1, 2 · D 3, 4, 5, 8 | H 1, 2 · D 3, 4, 5, 8 | up 3 mV, down 3 mV | up: largest held 4 mV → 2 mV; smallest dropped 5 mV → 3 mV; down: largest held 4 mV → 2 mV; smallest dropped 5 mV → 3 mV (tightened) | up: largest held 3 mV → 2 mV; smallest dropped 4 mV → 3 mV; down: smallest dropped 4 mV → 3 mV; partial at 3 mV → none (tightened) |
| 1.000 V | tt | H 1, 2 · D 3, 4, 5, 8 | H 1, 2 · D 3, 4, 5, 8 | up 3 mV, down 3 mV | up: largest held 3 mV → 2 mV; smallest dropped 4 mV → 3 mV; down: largest held 3 mV → 2 mV; smallest dropped 4 mV → 3 mV (tightened) | up: smallest dropped 4 mV → 3 mV; partial at 3 mV → none; down: smallest dropped 4 mV → 3 mV; partial at 3 mV → none (tightened) |
| 1.000 V | ss | H 1, 2 · D 3, 4, 5, 8 | H 1, 2 · D 3, 4, 5, 8 | up 3 mV, down 3 mV | up: largest held 3 mV → 2 mV; smallest dropped 4 mV → 3 mV; down: largest held 3 mV → 2 mV; smallest dropped 4 mV → 3 mV (tightened) | up: largest held 3 mV → 2 mV; smallest dropped 4 mV → 3 mV; down: largest held 3 mV → 2 mV; smallest dropped 4 mV → 3 mV (tightened) |
| 1.000 V | ff | H 1, 2 · D 3, 4, 5, 8 | H 1, 2 · D 3, 4, 5, 8 | up 3 mV, down 3 mV | up: largest held 4 mV → 2 mV; smallest dropped 5 mV → 3 mV; down: largest held 4 mV → 2 mV; smallest dropped 5 mV → 3 mV (tightened) | up: smallest dropped 4 mV → 3 mV; partial at 3 mV → none; down: smallest dropped 4 mV → 3 mV; partial at 3 mV → none (tightened) |

### Least `STILL` minimum over the four edges of each amplitude, % of the corner's rail, pre-#340 / #340

| centre | corner | 1 mV | 2 mV | 3 mV | 4 mV | 5 mV | 8 mV |
|---|---|---|---|---|---|---|---|
| 0.600 V | tt | 100.0 / 100.0 | 100.0 / 100.0 | 100.0 / 100.0 | 33.0 / 0.1 | -0.0 / -0.0 | -0.0 / -0.0 |
| 0.600 V | ss | 100.0 / 100.0 | 100.0 / 100.0 | 100.0 / 100.0 | -0.0 / 0.0 | -0.0 / -0.0 | -0.0 / -0.0 |
| 0.600 V | ff | 100.0 / 100.0 | 100.0 / 100.0 | 100.0 / 100.0 | 100.0 / 100.0 | 0.1 / 0.0 | -0.0 / -0.0 |
| 0.783 V | tt | 100.0 / 100.0 | 100.0 / 100.0 | 99.0 / -0.0 | -0.0 / -0.0 | -0.0 / -0.0 | -0.0 / -0.0 |
| 0.783 V | ss | 100.0 / 100.0 | 100.0 / 100.0 | 100.0 / 0.0 | -0.0 / -0.0 | -0.0 / -0.0 | -0.0 / -0.0 |
| 0.783 V | ff | 100.0 / 100.0 | 100.0 / 100.0 | 100.0 / 93.5 | -0.0 / -0.0 | -0.0 / -0.0 | -0.0 / -0.0 |
| 0.850 V | tt | 100.0 / 100.0 | 100.0 / 100.0 | 92.2 / -0.0 | -0.0 / -0.0 | -0.0 / -0.0 | -0.0 / -0.0 |
| 0.850 V | ss | 100.0 / 100.0 | 100.0 / 100.0 | 100.0 / 0.0 | -0.0 / -0.0 | -0.0 / -0.0 | -0.0 / -0.0 |
| 0.850 V | ff | 100.0 / 100.0 | 100.0 / 100.0 | 99.6 / 0.2 | -0.0 / -0.0 | -0.0 / -0.0 | -0.0 / -0.0 |
| 0.895 V | tt | 100.0 / 100.0 | 100.0 / 100.0 | 53.0 / -0.0 | -0.0 / -0.0 | -0.0 / -0.0 | -0.0 / -0.0 |
| 0.895 V | ss | 100.0 / 100.0 | 100.0 / 100.0 | 100.0 / 0.0 | -0.0 / -0.0 | -0.0 / -0.0 | -0.0 / -0.0 |
| 0.895 V | ff | 100.0 / 100.0 | 100.0 / 100.0 | 98.1 / 0.0 | -0.0 / -0.0 | -0.0 / -0.0 | -0.0 / -0.0 |
| 1.000 V | tt | 100.0 / 100.0 | 100.0 / 100.0 | 5.3 / -0.0 | -0.0 / -0.0 | -0.0 / -0.0 | -0.0 / -0.0 |
| 1.000 V | ss | 100.0 / 100.0 | 100.0 / 100.0 | 100.0 / 0.0 | -0.0 / -0.0 | -0.0 / -0.0 | -0.0 / -0.0 |
| 1.000 V | ff | 100.0 / 100.0 | 100.0 / 100.0 | 60.1 / -0.0 | -0.0 / -0.0 | -0.0 / -0.0 | -0.0 / -0.0 |

### `STILL` by edge: minimum 1–60 ns after the edge begins, % of the corner's rail, class, and time below half the rail

#### 0.600 V (control)

| edge | tt (1.20 V) | ss (1.08 V) | ff (1.32 V) |
|---|---|---|---|
| quiet, at 95 ns | 100.0 | 100.0 | 100.0 |
| +3 mV (s01) | 100.0 H | 100.0 H | 100.0 H |
| −3 mV (s02) | 100.0 H | 100.0 H | 100.0 H |
| −3 mV (s03) | 100.0 H | 100.0 H | 100.0 H |
| +3 mV (s04) | 100.0 H | 100.0 H | 100.0 H |
| +5 mV (s05) | <1 D · 14.8 ns | <1 D · 21.0 ns | <1 D · 6.5 ns |
| −5 mV (s06) | <1 D · 14.6 ns | <1 D · 20.6 ns | <1 D · 6.3 ns |
| −5 mV (s07) | <1 D · 14.3 ns | <1 D · 20.6 ns | <1 D · 5.8 ns |
| +5 mV (s08) | <1 D · 14.2 ns | <1 D · 20.2 ns | <1 D · 5.8 ns |
| +8 mV (s09) | <1 D · 25.1 ns | <1 D · 33.2 ns | <1 D · 17.3 ns |
| −8 mV (s10) | <1 D · 24.9 ns | <1 D · 32.8 ns | <1 D · 17.1 ns |
| −8 mV (s11) | <1 D · 24.4 ns | <1 D · 32.5 ns | <1 D · 16.6 ns |
| +8 mV (s12) | <1 D · 24.4 ns | <1 D · 32.3 ns | <1 D · 16.7 ns |
| +1 mV (s13) | 100.0 H | 100.0 H | 100.0 H |
| −1 mV (s14) | 100.0 H | 100.0 H | 100.0 H |
| −1 mV (s15) | 100.0 H | 100.0 H | 100.0 H |
| +1 mV (s16) | 100.0 H | 100.0 H | 100.0 H |
| +2 mV (s17) | 100.0 H | 100.0 H | 100.0 H |
| −2 mV (s18) | 100.0 H | 100.0 H | 100.0 H |
| −2 mV (s19) | 100.0 H | 100.0 H | 100.0 H |
| +2 mV (s20) | 100.0 H | 100.0 H | 100.0 H |
| +4 mV (s21) | <1 D · 7.4 ns (pre-#340 P) | <1 D · 12.7 ns | 100.0 H |
| −4 mV (s22) | <1 D · 7.0 ns (pre-#340 P) | <1 D · 12.1 ns | 100.0 H |
| −4 mV (s23) | <1 D · 6.7 ns (pre-#340 P) | <1 D · 12.3 ns | 100.0 H |
| +4 mV (s24) | <1 D · 6.5 ns (pre-#340 P) | <1 D · 11.7 ns | 100.0 H |

#### 0.783 V

| edge | tt (1.20 V) | ss (1.08 V) | ff (1.32 V) |
|---|---|---|---|
| quiet, at 95 ns | 100.0 | 100.0 | 100.0 |
| +3 mV (s01) | <1 D · 10.3 ns (pre-#340 H) | <1 D · 10.6 ns (pre-#340 H) | 93.5 P (pre-#340 H) |
| −3 mV (s02) | <1 D · 10.1 ns (pre-#340 H) | <1 D · 10.2 ns (pre-#340 H) | 94.2 P (pre-#340 H) |
| −3 mV (s03) | <1 D · 10.3 ns (pre-#340 H) | <1 D · 11.1 ns (pre-#340 H) | 94.1 P (pre-#340 H) |
| +3 mV (s04) | <1 D · 10.0 ns (pre-#340 H) | <1 D · 9.9 ns (pre-#340 H) | 95.5 P (pre-#340 H) |
| +5 mV (s05) | <1 D · 24.5 ns | <1 D · 30.3 ns | <1 D · 17.5 ns |
| −5 mV (s06) | <1 D · 24.5 ns | <1 D · 30.1 ns | <1 D · 17.5 ns |
| −5 mV (s07) | <1 D · 24.5 ns | <1 D · 30.4 ns | <1 D · 17.4 ns |
| +5 mV (s08) | <1 D · 24.2 ns | <1 D · 29.8 ns | <1 D · 17.3 ns |
| +8 mV (s09) | <1 D · 33.9 ns | <1 D · 41.8 ns | <1 D · 26.3 ns |
| −8 mV (s10) | <1 D · 33.9 ns | <1 D · 41.7 ns | <1 D · 26.2 ns |
| −8 mV (s11) | <1 D · 33.7 ns | <1 D · 41.8 ns | <1 D · 26.1 ns |
| +8 mV (s12) | <1 D · 33.6 ns | <1 D · 41.3 ns | <1 D · 26.0 ns |
| +1 mV (s13) | 100.0 H | 100.0 H | 100.0 H |
| −1 mV (s14) | 100.0 H | 100.0 H | 100.0 H |
| −1 mV (s15) | 100.0 H | 100.0 H | 100.0 H |
| +1 mV (s16) | 100.0 H | 100.0 H | 100.0 H |
| +2 mV (s17) | 100.0 H | 100.0 H | 100.0 H |
| −2 mV (s18) | 100.0 H | 100.0 H | 100.0 H |
| −2 mV (s19) | 100.0 H | 100.0 H | 100.0 H |
| +2 mV (s20) | 100.0 H | 100.0 H | 100.0 H |
| +4 mV (s21) | <1 D · 19.3 ns | <1 D · 23.6 ns | <1 D · 12.6 ns |
| −4 mV (s22) | <1 D · 19.3 ns | <1 D · 23.4 ns | <1 D · 12.6 ns |
| −4 mV (s23) | <1 D · 19.3 ns | <1 D · 23.8 ns | <1 D · 12.5 ns |
| +4 mV (s24) | <1 D · 19.1 ns | <1 D · 23.1 ns | <1 D · 12.4 ns |

#### 0.850 V

| edge | tt (1.20 V) | ss (1.08 V) | ff (1.32 V) |
|---|---|---|---|
| quiet, at 95 ns | 100.0 | 100.0 | 100.0 |
| +3 mV (s01) | <1 D · 12.8 ns (pre-#340 P) | <1 D · 12.5 ns (pre-#340 H) | <1 D · 5.8 ns (pre-#340 H) |
| −3 mV (s02) | <1 D · 12.7 ns (pre-#340 P) | <1 D · 12.1 ns (pre-#340 H) | <1 D · 5.7 ns (pre-#340 H) |
| −3 mV (s03) | <1 D · 12.9 ns (pre-#340 P) | <1 D · 13.1 ns (pre-#340 H) | <1 D · 5.7 ns (pre-#340 H) |
| +3 mV (s04) | <1 D · 12.6 ns (pre-#340 P) | <1 D · 11.9 ns (pre-#340 H) | <1 D · 5.6 ns (pre-#340 H) |
| +5 mV (s05) | <1 D · 26.4 ns | <1 D · 31.9 ns | <1 D · 19.6 ns |
| −5 mV (s06) | <1 D · 26.5 ns | <1 D · 31.8 ns | <1 D · 19.6 ns |
| −5 mV (s07) | <1 D · 26.5 ns | <1 D · 32.1 ns | <1 D · 19.6 ns |
| +5 mV (s08) | <1 D · 26.2 ns | <1 D · 31.5 ns | <1 D · 19.4 ns |
| +8 mV (s09) | <1 D · 35.8 ns | <1 D · 43.6 ns | <1 D · 28.3 ns |
| −8 mV (s10) | <1 D · 35.8 ns | <1 D · 43.5 ns | <1 D · 28.3 ns |
| −8 mV (s11) | <1 D · 35.7 ns | <1 D · 43.7 ns | <1 D · 28.1 ns |
| +8 mV (s12) | <1 D · 35.5 ns | <1 D · 43.1 ns | <1 D · 28.0 ns |
| +1 mV (s13) | 100.0 H | 100.0 H | 100.0 H |
| −1 mV (s14) | 100.0 H | 100.0 H | 100.0 H |
| −1 mV (s15) | 100.0 H | 100.0 H | 100.0 H |
| +1 mV (s16) | 100.0 H | 100.0 H | 100.0 H |
| +2 mV (s17) | 100.0 H | 100.0 H | 100.0 H |
| −2 mV (s18) | 100.0 H | 100.0 H | 100.0 H |
| −2 mV (s19) | 100.0 H | 100.0 H | 100.0 H |
| +2 mV (s20) | 100.0 H | 100.0 H | 100.0 H |
| +4 mV (s21) | <1 D · 21.3 ns | <1 D · 25.2 ns | <1 D · 14.9 ns |
| −4 mV (s22) | <1 D · 21.3 ns | <1 D · 25.0 ns | <1 D · 14.9 ns |
| −4 mV (s23) | <1 D · 21.4 ns | <1 D · 25.4 ns | <1 D · 14.8 ns |
| +4 mV (s24) | <1 D · 21.1 ns | <1 D · 24.7 ns | <1 D · 14.7 ns |

#### 0.895 V

| edge | tt (1.20 V) | ss (1.08 V) | ff (1.32 V) |
|---|---|---|---|
| quiet, at 95 ns | 100.0 | 100.0 | 100.0 |
| +3 mV (s01) | <1 D · 14.0 ns (pre-#340 P) | <1 D · 13.0 ns (pre-#340 H) | <1 D · 7.8 ns (pre-#340 H) |
| −3 mV (s02) | <1 D · 14.0 ns (pre-#340 P) | <1 D · 12.7 ns (pre-#340 H) | <1 D · 7.7 ns (pre-#340 P) |
| −3 mV (s03) | <1 D · 14.2 ns (pre-#340 P) | <1 D · 13.8 ns (pre-#340 H) | <1 D · 7.8 ns (pre-#340 P) |
| +3 mV (s04) | <1 D · 13.8 ns (pre-#340 P) | <1 D · 12.4 ns (pre-#340 H) | <1 D · 7.6 ns (pre-#340 H) |
| +5 mV (s05) | <1 D · 27.5 ns | <1 D · 32.8 ns | <1 D · 20.8 ns |
| −5 mV (s06) | <1 D · 27.5 ns | <1 D · 32.7 ns | <1 D · 20.8 ns |
| −5 mV (s07) | <1 D · 27.6 ns | <1 D · 33.0 ns | <1 D · 20.8 ns |
| +5 mV (s08) | <1 D · 27.3 ns | <1 D · 32.3 ns | <1 D · 20.6 ns |
| +8 mV (s09) | <1 D · 36.9 ns | <1 D · 44.6 ns | <1 D · 29.4 ns |
| −8 mV (s10) | <1 D · 36.9 ns | <1 D · 44.5 ns | <1 D · 29.4 ns |
| −8 mV (s11) | <1 D · 36.9 ns | <1 D · 44.7 ns | <1 D · 29.3 ns |
| +8 mV (s12) | <1 D · 36.6 ns | <1 D · 44.1 ns | <1 D · 29.2 ns |
| +1 mV (s13) | 100.0 H | 100.0 H | 100.0 H |
| −1 mV (s14) | 100.0 H | 100.0 H | 100.0 H |
| −1 mV (s15) | 100.0 H | 100.0 H | 100.0 H |
| +1 mV (s16) | 100.0 H | 100.0 H | 100.0 H |
| +2 mV (s17) | 100.0 H | 100.0 H | 100.0 H |
| −2 mV (s18) | 100.0 H | 100.0 H | 100.0 H |
| −2 mV (s19) | 100.0 H | 100.0 H | 100.0 H |
| +2 mV (s20) | 100.0 H | 100.0 H | 100.0 H |
| +4 mV (s21) | <1 D · 22.4 ns | <1 D · 25.9 ns | <1 D · 16.1 ns |
| −4 mV (s22) | <1 D · 22.4 ns | <1 D · 25.7 ns | <1 D · 16.1 ns |
| −4 mV (s23) | <1 D · 22.5 ns | <1 D · 26.2 ns | <1 D · 16.1 ns |
| +4 mV (s24) | <1 D · 22.2 ns | <1 D · 25.4 ns | <1 D · 15.9 ns |

#### 1.000 V

| edge | tt (1.20 V) | ss (1.08 V) | ff (1.32 V) |
|---|---|---|---|
| quiet, at 95 ns | 100.0 | 100.0 | 100.0 |
| +3 mV (s01) | <1 D · 16.0 ns (pre-#340 P) | <1 D · 12.5 ns (pre-#340 H) | <1 D · 10.7 ns (pre-#340 P) |
| −3 mV (s02) | <1 D · 16.0 ns (pre-#340 P) | <1 D · 12.2 ns (pre-#340 H) | <1 D · 10.6 ns (pre-#340 P) |
| −3 mV (s03) | <1 D · 16.2 ns (pre-#340 P) | <1 D · 13.7 ns (pre-#340 H) | <1 D · 10.7 ns (pre-#340 P) |
| +3 mV (s04) | <1 D · 15.8 ns (pre-#340 P) | <1 D · 11.8 ns (pre-#340 H) | <1 D · 10.5 ns (pre-#340 P) |
| +5 mV (s05) | <1 D · 29.6 ns | <1 D · 34.3 ns | <1 D · 23.0 ns |
| −5 mV (s06) | <1 D · 29.7 ns | <1 D · 34.2 ns | <1 D · 23.0 ns |
| −5 mV (s07) | <1 D · 29.7 ns | <1 D · 34.7 ns | <1 D · 23.0 ns |
| +5 mV (s08) | <1 D · 29.4 ns | <1 D · 33.8 ns | <1 D · 22.8 ns |
| +8 mV (s09) | <1 D · 39.2 ns | <1 D · 46.7 ns | <1 D · 31.6 ns |
| −8 mV (s10) | <1 D · 39.2 ns | <1 D · 46.7 ns | <1 D · 31.6 ns |
| −8 mV (s11) | <1 D · 39.1 ns | <1 D · 47.0 ns | <1 D · 31.5 ns |
| +8 mV (s12) | <1 D · 38.9 ns | <1 D · 46.2 ns | <1 D · 31.4 ns |
| +1 mV (s13) | 100.0 H | 100.0 H | 100.0 H |
| −1 mV (s14) | 100.0 H | 100.0 H | 100.0 H |
| −1 mV (s15) | 100.0 H | 100.0 H | 100.0 H |
| +1 mV (s16) | 100.0 H | 100.0 H | 100.0 H |
| +2 mV (s17) | 100.0 H | 100.0 H | 100.0 H |
| −2 mV (s18) | 100.0 H | 100.0 H | 100.0 H |
| −2 mV (s19) | 100.0 H | 100.0 H | 100.0 H |
| +2 mV (s20) | 100.0 H | 100.0 H | 100.0 H |
| +4 mV (s21) | <1 D · 24.4 ns | <1 D · 26.9 ns | <1 D · 18.3 ns |
| −4 mV (s22) | <1 D · 24.4 ns | <1 D · 26.7 ns | <1 D · 18.4 ns |
| −4 mV (s23) | <1 D · 24.6 ns | <1 D · 27.4 ns | <1 D · 18.4 ns |
| +4 mV (s24) | <1 D · 24.2 ns | <1 D · 26.4 ns | <1 D · 18.2 ns |

### XGN section at the partial swings and at dropped edges without a clear excursion

| centre | corner | edge | `STILL` (20 fF) min % | gate input min % | XGN output peak % | `good` min % | XGN output pulse |
|---|---|---|---|---|---|---|---|
| 0.783 V | ff | +3 mV (s01) | 93.5 | 93.5 | 0.0 | 100.0 | none |
| 0.783 V | ff | −3 mV (s02) | 94.2 | 94.2 | 0.0 | 100.0 | none |
| 0.783 V | ff | −3 mV (s03) | 94.1 | 94.1 | 0.0 | 100.0 | none |
| 0.783 V | ff | +3 mV (s04) | 95.5 | 95.5 | 0.0 | 100.0 | none |

### Dropped edges: onset of the `STILL` pulse after the edge begins, its width, and the XGN output pulse against it (ns)

| centre | corner | amplitude | dropped / edges | `STILL` reaches half the rail | `STILL` below half the rail | XGN output pulse shorter than `STILL` low |
|---|---|---|---|---|---|---|
| 0.600 V | tt | 4 mV | 4 / 4 | 6.9–7.3 | 6.5–7.4 | 0.13–0.15 |
| 0.600 V | tt | 5 mV | 4 / 4 | 4.7–4.8 | 14.2–14.8 | 0.10–0.12 |
| 0.600 V | tt | 8 mV | 4 / 4 | 2.9–3.0 | 24.4–25.1 | 0.09–0.12 |
| 0.600 V | ss | 4 mV | 4 / 4 | 8.9–9.3 | 11.7–12.7 | 0.19–0.22 |
| 0.600 V | ss | 5 mV | 4 / 4 | 6.4–6.7 | 20.2–21.0 | 0.15–0.20 |
| 0.600 V | ss | 8 mV | 4 / 4 | 4.2–4.3 | 32.3–33.2 | 0.14–0.19 |
| 0.600 V | ff | 5 mV | 4 / 4 | 4.7–5.0 | 5.8–6.5 | 0.08–0.09 |
| 0.600 V | ff | 8 mV | 4 / 4 | 2.4–2.5 | 16.6–17.3 | 0.06–0.07 |
| 0.783 V | tt | 3 mV | 4 / 4 | 7.1–7.3 | 10.0–10.3 | 0.12–0.14 |
| 0.783 V | tt | 4 mV | 4 / 4 | 4.6–4.7 | 19.1–19.3 | 0.10–0.12 |
| 0.783 V | tt | 5 mV | 4 / 4 | 3.7–3.8 | 24.2–24.5 | 0.09–0.12 |
| 0.783 V | tt | 8 mV | 4 / 4 | 2.5–2.6 | 33.6–33.9 | 0.09–0.12 |
| 0.783 V | ss | 3 mV | 4 / 4 | 11.1–11.9 | 9.9–11.1 | 0.21–0.23 |
| 0.783 V | ss | 4 mV | 4 / 4 | 7.0–7.3 | 23.1–23.8 | 0.15–0.19 |
| 0.783 V | ss | 5 mV | 4 / 4 | 5.6–5.8 | 29.8–30.4 | 0.14–0.18 |
| 0.783 V | ss | 8 mV | 4 / 4 | 3.8–4.0 | 41.3–41.8 | 0.13–0.18 |
| 0.783 V | ff | 4 mV | 4 / 4 | 4.0–4.1 | 12.4–12.6 | 0.07–0.08 |
| 0.783 V | ff | 5 mV | 4 / 4 | 3.0–3.1 | 17.3–17.5 | 0.06–0.07 |
| 0.783 V | ff | 8 mV | 4 / 4 | 2.0 | 26.0–26.3 | 0.06–0.07 |
| 0.850 V | tt | 3 mV | 4 / 4 | 6.7–6.9 | 12.6–12.9 | 0.11–0.13 |
| 0.850 V | tt | 4 mV | 4 / 4 | 4.5–4.6 | 21.1–21.4 | 0.10–0.12 |
| 0.850 V | tt | 5 mV | 4 / 4 | 3.6–3.7 | 26.2–26.5 | 0.09–0.11 |
| 0.850 V | tt | 8 mV | 4 / 4 | 2.5–2.6 | 35.5–35.8 | 0.09–0.11 |
| 0.850 V | ss | 3 mV | 4 / 4 | 10.9–11.6 | 11.9–13.1 | 0.20–0.22 |
| 0.850 V | ss | 4 mV | 4 / 4 | 7.0–7.4 | 24.7–25.4 | 0.15–0.19 |
| 0.850 V | ss | 5 mV | 4 / 4 | 5.6–5.9 | 31.5–32.1 | 0.14–0.18 |
| 0.850 V | ss | 8 mV | 4 / 4 | 3.9–4.1 | 43.1–43.7 | 0.13–0.18 |
| 0.850 V | ff | 3 mV | 4 / 4 | 6.4–6.5 | 5.6–5.8 | 0.10 |
| 0.850 V | ff | 4 mV | 4 / 4 | 3.7–3.8 | 14.7–14.9 | 0.07 |
| 0.850 V | ff | 5 mV | 4 / 4 | 2.9 | 19.4–19.6 | 0.06–0.07 |
| 0.850 V | ff | 8 mV | 4 / 4 | 1.9–2.0 | 28.0–28.3 | 0.06–0.07 |
| 0.895 V | tt | 3 mV | 4 / 4 | 6.6–6.7 | 13.8–14.2 | 0.11–0.13 |
| 0.895 V | tt | 4 mV | 4 / 4 | 4.5–4.6 | 22.2–22.5 | 0.09–0.12 |
| 0.895 V | tt | 5 mV | 4 / 4 | 3.6–3.7 | 27.3–27.6 | 0.09–0.11 |
| 0.895 V | tt | 8 mV | 4 / 4 | 2.5–2.6 | 36.6–36.9 | 0.09–0.11 |
| 0.895 V | ss | 3 mV | 4 / 4 | 11.0–11.8 | 12.4–13.8 | 0.20–0.22 |
| 0.895 V | ss | 4 mV | 4 / 4 | 7.2–7.6 | 25.4–26.2 | 0.15–0.19 |
| 0.895 V | ss | 5 mV | 4 / 4 | 5.7–6.0 | 32.3–33.0 | 0.14–0.18 |
| 0.895 V | ss | 8 mV | 4 / 4 | 3.9–4.2 | 44.1–44.7 | 0.13–0.18 |
| 0.895 V | ff | 3 mV | 4 / 4 | 5.9–6.0 | 7.6–7.8 | 0.08–0.09 |
| 0.895 V | ff | 4 mV | 4 / 4 | 3.7 | 15.9–16.1 | 0.06–0.07 |
| 0.895 V | ff | 5 mV | 4 / 4 | 2.8–2.9 | 20.6–20.8 | 0.06–0.07 |
| 0.895 V | ff | 8 mV | 4 / 4 | 1.9–2.0 | 29.2–29.4 | 0.06–0.07 |
| 1.000 V | tt | 3 mV | 4 / 4 | 6.6–6.8 | 15.8–16.2 | 0.11–0.12 |
| 1.000 V | tt | 4 mV | 4 / 4 | 4.6–4.7 | 24.2–24.6 | 0.09–0.11 |
| 1.000 V | tt | 5 mV | 4 / 4 | 3.7–3.8 | 29.4–29.7 | 0.09–0.11 |
| 1.000 V | tt | 8 mV | 4 / 4 | 2.6–2.7 | 38.9–39.2 | 0.09–0.11 |
| 1.000 V | ss | 3 mV | 4 / 4 | 12.1–13.2 | 11.8–13.7 | 0.20–0.22 |
| 1.000 V | ss | 4 mV | 4 / 4 | 7.7–8.2 | 26.4–27.4 | 0.15–0.18 |
| 1.000 V | ss | 5 mV | 4 / 4 | 6.1–6.5 | 33.8–34.7 | 0.14–0.18 |
| 1.000 V | ss | 8 mV | 4 / 4 | 4.2–4.5 | 46.2–47.0 | 0.13–0.18 |
| 1.000 V | ff | 3 mV | 4 / 4 | 5.4–5.5 | 10.5–10.7 | 0.08 |
| 1.000 V | ff | 4 mV | 4 / 4 | 3.6 | 18.2–18.4 | 0.06–0.07 |
| 1.000 V | ff | 5 mV | 4 / 4 | 2.8–2.9 | 22.8–23.0 | 0.06–0.07 |
| 1.000 V | ff | 8 mV | 4 / 4 | 1.9–2.0 | 31.4–31.6 | 0.06–0.07 |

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
  and clears `good` at tt and ss from 0.783 V and at ff from 0.850 V. Which closed-loop VCTRL the loop takes,
  and whether it ever applies such a step, is for a loop-level bench.
- `good` here carries only its own gate. In the detector it drives the eight `CLRB` pins of the counter
  (32 `nand3_lv` inputs). On #340 the `badg` pulse on a dropped 3 mV edge is 9.9–16.1 ns at tt; whether
  its output clears the loaded counter was not measured.
- The ladder samples 1, 2, 3, 4, 5 and 8 mV. A full drop lies between 2 and 3 mV from 0.783 V at tt and ss
  and from 0.850 V at ff, between 3 and 4 mV at 0.600 V at tt and ss and at 0.783 V at ff, where 3 mV already
  swings partway, and between 4 and 5 mV at 0.600 V at ff. The spacing between rungs gives no estimate of
  threshold repeatability. Mismatch and
  the 45-corner grade are #323 and slow ramps #320; the `sa`/`sb` margin into the restored-`STILL` trip is
  measured in `../20261205T155120Z-flagtrip/` (#340).
- One edge shape (200 ps), typical devices and three corners. 1.100 V, above the ss rail, was not tested; no
  centre above 1.000 V, no other supply or temperature.

## Replaying

To replay from the repository root with the pinned PDK and compiled OSDI models, stage a fresh
directory and submit one centre. Submit from a `klt` 0.9.* client (`uvx --from "klayout-tools==0.9.*" klt …`,
or that environment's `bin` directory first on `PATH`); see [the bench README](../../README.md).

```bash
(
  set -e
  source sim/harness/preflight.sh
  sim_preflight
  probe=sim/lock-detector-smoke/results/20261206T150748Z-biasstep-post340
  run=$(mktemp -d)/biasstep
  sim_stage_inputs "$probe" "$run" requests
  sim_submit "$run" vmov_step_0600 "$run/requests/vmov_step_0600.request.json" --backend batch --wait-for-capacity 600
)
```

[Deck](decks/vmov_step_0600.spice) · [Request](requests/vmov_step_0600.request.json) ·
[Envelope](vmov_step_0600.envelope.json) · [Generated corner deck](artifacts/vmov_step_0600/mos_tt_1p200V_27C/corner.cir).
