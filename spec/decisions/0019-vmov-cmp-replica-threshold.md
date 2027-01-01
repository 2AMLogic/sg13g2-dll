# 0019 — `vmov_cmp` takes its threshold from a replica-referenced stage, not from a width trim and an inverter trip

- **Status**: proposed. **This record relaxes no `spec/` row and redefines nothing in row 12**:
  the lock predicate, its 128-cycle timing and the 20 fF `LOCK` load are untouched. It changes how
  the VCTRL-movement clause of row 12 is sensed inside `vmov_cmp`. Its merge ratifies nothing.
- **Date**: 2026-11-24
- **Updated**: 2026-12-05, issue #276: the step probe repeated at 0.783, 0.850, 0.895 and 1.000 V on a
  1–8 mV ladder with a second sensor copy driving `XGN`; the step paragraph, the evidence table, the
  operating range and the cost section carry the result. These five-bias simulations used the
  pre-#340 `vmov_cmp` (`main` @ `b0f5060`), before #340 changed the
  sense/replica widths and the `STILL` output stage.
- **Updated 2026-12-06.** A paired 0.600 V, tt transient adds 4 mV to the #340 comparison and
  repeats it after the larger steps (see Fast steps at 0.600 V).
- **Updated 2026-12-06, issue #346.** The five-bias ladder and the `XGN` observation are repeated on the
  #340 `vmov_cmp` (`main` @ `a1cabe2`, netlist `sha256:1ee0e3e6…`): the evidence table carries the run and the
  operating range states the revised-sensor reading first, with the pre-#340 reading kept for comparison.
- **Subsequent sensor.** Decision 0031 changed the threshold and filter. The new receiver's first
  step bracket and quiet current at 0.600 V, tt, are recorded under [0031](0031-lock-detector-slow-ramp-release.md).
- **Decided by**: Builder agent, issue #196 (part of #148)
- **Consumes**: [0015](0015-pfd-buffered-lane-output.md) (premise: the 1 GHz target is retained;
  nothing here depends on the PFD change beyond that); the #189 DC probe
  `sim/lock-detector-smoke/results/20261121T004307Z-dcprobe/` (the baseline this record is written against)
- **Related**: #148 (parent), #195 (sibling supervisor-sampler remedy, a different block), #276 (the bias
  step probe), #323 (full PVT and
  Monte Carlo grade, which this record does not pre-empt)

## Baseline simulation

The #189 settled DC sweep (`vmov_cmp` alone, equal OTA inputs, reduced-set corners) gave the
`STILL = 1` quiet window of the committed sensor as `[0, 0.4774)` V at ss / 1.080 V / 125 °C,
`[0, 0.6125)` V at tt and `[0, 0.8523)` V at ff. The smoke stimulus sits at `VCTRL = 0.600 V`
(ripple band 0.585–0.615 V), so it is outside the window at ss and 12.5 mV inside the edge at tt.
At a quiet 0.600 V at ss, both OTA outputs rested at 0.580 V, above the trip of their
`inv_lv` readers, and `STILL` stayed low.

In each OTA the PMOS input transistor on the diode-loaded branch (`XMA1` or `XMB1`) was
3.59 µm wide. Its partner (`XMA2` or `XMB2`) was 4.00 µm wide, a **0.41 µm** difference.
The NMOS diode-connected mirror loads (`XMLA1` and `XMLB1`) were each 1 µm wide.
The pre-change design notes reported a change from never flagging to always flagging
over about **0.1 µm** of input-device width in an exploratory sizing experiment.
The archived DC sweep used the 3.59 µm trim throughout.

## Decision

Keep the four pins (`VCTRL`, `STILL`, `VDD`, `VSS`), the two source followers, the R-C low-pass
and the two OTAs, and the sole consumer (`XMOV` in `lock_detector`). Change two things inside
`vmov_cmp` (`design/tools/cells.py`):

1. **Balance the PMOS input pairs.** Widen `XMA1` and `XMB1` to match their 4 µm / 1 µm
   partners. At equal inputs each OTA output (`oa` or `ob`) rests near its NMOS mirror's
   diode node (`da` or `db`).
2. **Replace the inverter that read each OTA output with a replica-referenced stage.** The
   original pre-#340 stage uses a PMOS diode `MQPxR` loaded by a replica NMOS `MQNxR`
   (2 µm / 0.5 µm, gate = the OTA's diode node `da`/`db`), a PMOS mirror `MQPxS`, and a
   sense NMOS `MQNxS` (1.6 µm / 0.5 µm, gate = the OTA output `oa`/`ob`). As that output rises, its sense device draws
   more current and pulls `sa` or `sb` down against the PMOS load. The existing
   `nand2_lv` and `inv_lv` read the flags as `STILL = sa AND sb`. The #340 revision uses 1.73 µm
   sense NMOS devices and two flag inverters feeding a NOR, as described in the
   [operating-range section](#operating-range-this-evidence-supports).

At rest the pre-#340 reader's NMOS gates see nearly equal voltages. Their 1.6/2 = 0.80
width ratio estimates the sense-to-replica current ratio only at matched terminal biases.
At tt and VCTRL = 0.600 V the simulated drain voltages were 0.7465 V (`sa`) and
0.2550 V (`ra`), a 0.4915 V difference. The quiet flag settles where the PMOS mirror
load supplies the sense NMOS current. The DC archive gives node voltages and total supply
current. Establishing the branch-current ratio and the PMOS operating region would require
the individual branch currents and the PMOS saturation margin at that bias.

In the [pre-#340 DC sweep](../../sim/lock-detector-smoke/results/20261124T025009Z-dcprobe/record.md),
quiet `sa` reached 62.2 / 61.6 / 62.5 % of the rail at 0.600 V (tt / ss / ff).
#230 compares these levels with the downstream `nand2_lv` trip. The VCTRL step needed to
switch `STILL` also depends on follower gain, OTA transconductance, output conductance
and the NAND trip level.

During a fast step the direct follower responds before the low-pass copy (τ ≈ 10 ns).
One OTA's sense device pulls its flag low. At 0.600 V the archived step test with typical
devices at each of tt, ss and ff found `STILL` high at ±3 mV and low at ±5 mV in the
interval from 1 to 60 ns after each edge began. The pre-#340 bias probe (#276, `b0f5060`)
sampled a 4 mV rung at the end of its sequence.
At 0.600 V the four edges swung partway at tt, dropped at ss and held at ff. Larger centres
changed the response to position-matched edges (see Operating range). On #340 the same four edges
drop at tt and ss and hold at ff, and at every sampled higher bias a 3 mV step drops at tt and ss (#346). Row 12 instead
evaluates peak-to-peak movement over 64 cycles. At 1 GHz a 5 mV ramp over that window
produces about 0.78 mV between the direct and filtered paths for ideal unity-gain followers (slope × τ).
In the #320 ramp probe, `LOCK` stayed high through sustained predicate loss (see Slow ramps).

## Archived simulations at tt, ss and ff

The runs in this table are batch-fleet jobs, ngspice 47, deck = the `design/netlist/lock_detector.spice`
committed at the time of the run (each record names its revision; the #276 bias step row ran on
`b0f5060`, before #340, and the #346 row on the #340 netlist) plus the bench body, the bench's own passive sections
(`cornerRES res_typ`, `cornerCAP cap_typ`) added beside each corner's MOS section as in the #189
probe. Each corner uses typical devices for that process with local mismatch disabled.
The reduced set is a diagnostic set and is never a recorded spec grade (`sim/corners.json`).

| evidence | location | result |
|---|---|---|
| Quiet-input DC sweep, 0–1.32 V at 5 mV (job `klt-sim-e0f3decc1a82`) | `sim/lock-detector-smoke/results/20261124T025009Z-dcprobe/` | `STILL` is high over the **whole** 0–1.32 V sweep at tt, ss and ff (minimum 1.2 V / 1.0796 V / 1.32 V, i.e. the rail less 0.4 mV at ss, at VCTRL = 0.05 V). At the smoke band 0.585 / 0.600 / 0.615 V `STILL` = rail at all three corners. The old quiet-window edges disappear at all three corners. |
| VCTRL step test, ±3, ±5, ±8 mV, 200 ps edge, 20 fF `STILL` load (job `klt-sim-9a2a88a9b045`) | `sim/lock-detector-smoke/results/20261124T024845Z-stepprobe/` | The `STILL` minimum from 1 to 60 ns after edge onset is near the rail for ±3 mV steps and below 1 % of the rail for ±5 mV steps at all three corners. At ff the ±5 mV minima are 1.4–10.7 mV. Each step has recovered by 95 ns. The previous topology's tt step test held 4 mV up / 5 mV down and dropped at 5 mV up / 8 mV down. |
| `nand2_lv` switching-threshold transfer, 0–1.32 V at 0.5 mV, typical devices (job `klt-sim-2d869579b99a`) | `sim/lock-detector-smoke/results/20261205T150157Z-nand2trip/` | The pre-#340 gate that reads `sa`/`sb` trips at 49 % of the rail with one input at the rail (0.5880 / 0.5277 / 0.6510 V at tt / ss / ff): below VDD/2 and 34–37 mV below the `inv_lv` trip. **With both inputs at one level, as `sa` and `sb` rest, it trips at 54.6–55.5 %** (0.6564 / 0.5902 / 0.7324 V), and the restored `STILL` flips within 1.3 mV below that. Margin `sa_min_085 − V_trip` in that connection: **10.8 mV at ss**, 50.0 mV at tt, 60.2 mV at ff (1.0 / 4.2 / 4.6 % of the rail); at the 0.600 V bias 75.5 / 90.1 / 92.1 mV. At the flag minimum the gate output is 0.309 V at ss and `XSI` restores `STILL`. The revised #340 reader is compared below under Quiet VCTRL. |
| VCTRL step test at candidate in-lock biases: 0.600 V control, 0.783, 0.850, 0.895 and 1.000 V; ladder 1, 2, 3, 4, 5, 8 mV, both polarities; a second sensor copy driving `XGN` with its other inputs high (jobs `klt-sim-651168bb8c88`, `klt-sim-a6e514392562`, `klt-sim-b12194754ca9`, `klt-sim-8104a4e521cb`, `klt-sim-5558a963192c`) | `sim/lock-detector-smoke/results/20261205T145942Z-biasstep/` | Against 0.600 V the smallest dropped step is 4 mV instead of 5 mV at tt and ff from 0.783 V to 1.000 V; at tt the largest held step is 2 mV from 0.850 V; at ss nothing changes to 1.000 V (held 3 mV, dropped 4 mV). At tt the 3 mV edges become partial swings from 0.850 V (92–96 % of the rail), reaching 53–86 % at 0.895 V and 5–56 % at 1.000 V. On 5 of the 22 partial swings, the XGN output (`badg`) stayed above half the rail for 0.9–3.3 ns and unloaded `good` reached its clear level. Three occurred on 3 mV edges at tt / 1.000 V. Quiet `STILL` is at the rail at every centre and corner, and every reading recovers by 95 ns. The 0.600 V control reproduces the archived cards within 4.1 µV. |
| VCTRL step test at candidate in-lock biases on the #340 sensor: the row above repeated with the same five centres, ladder and `XGN` copy on the committed #340 netlist (jobs `klt-sim-1a5eb1ab0df8`, `klt-sim-ac557614ebe6`, `klt-sim-9b9b3838acac`, `klt-sim-70a8c8f293a3`, `klt-sim-441600b3980d`) | `sim/lock-detector-smoke/results/20261206T150748Z-biasstep-post340/` | At 0.600 V, 1–3 mV held and 4 mV dropped at tt and ss, and 4 mV held at ff. At 0.783 V, tt and ss hold 2 mV and drop at 3 mV; ff holds 2 mV, swings partial at 3 mV (93.5–95.5 % of the rail) and drops at 4 mV. At 0.850, 0.895 and 1.000 V all three reduced-set corners hold 2 mV and drop at 3 mV on all four edges of each amplitude. Against the pre-#340 row, 52 of the 360 position-matched edges change class and every change is a tightening (26 held to dropped, 22 partial to dropped, 4 held to partial); the partial swings fall from 22 to 4. 220 edges clear unloaded `good`, every dropped edge among them, with the XGN output at the rail; the four partial swings do not reach `XGN`. Every reading recovers by 95 ns. The 0.600 V control reproduces the #340 step probe within 2.8e-07 V. |
| Two-unit smoke transient, #145 request (job `klt-sim-4e6f46403325`) | `sim/lock-detector-smoke/results/20261124T023824Z-probe/` | The archived `t_lock` crossings are rise/fall/rise at 356.952 / 521.422 / 711.953 ns at ss and 353.076 / 521.102 / 710.077 ns at tt. Both runs keep `LOCK` low through the 60–220 ns ripple. The ss crossings are diagnostic. REF and TAPN both swing to 1.20 V on a 1.08 V supply, overdriving both sampling and data paths by 120 mV. Determining the sign and size of any `LOCK` timing shift requires the same reader and ripple stimulus with 1.08 V clocks. #336 used the old inverter reader, and #320 timed the #340 reader's assertion on a quiet baseline. |
| Existing tt smoke bench (job `klt-sim-2bc256fbc022`) | `sim/lock-detector-smoke/results/20261124T023824Z-smoke/` | All five existing smoke gates pass: `t_rise1` 353.1 ns (gate 284–412), `t_fall1` 521.1 ns (gate 520–648), `t_rise2` 710.1 ns (gate 644–772), `lock_max_before_220n` 41 µV, `t_edge_lock` 86 ps. |

The probe envelope stores times in seconds and edge directions in each corner measurement's
`crossings.times` and `crossings.edges`. In the 60–220 ns window `t_still` has 15 crossings
at ss and 31 at tt. Each corner has one further rise, at 225.55 ns and 222.88 ns respectively,
when `STILL` settles. At ss `to` first rises at 356.53 ns, `pt` at 356.65 ns and `lockq` at
356.78 ns. This exercises the counter and latch path that stayed idle on the identical #145 stimulus.

## Operating range this evidence supports

- **Quiet VCTRL.** With typical devices in the equal-input DC sweep, `STILL` stayed high from 0 to 1.32 V at
  tt, ss and ff. Both OTA inputs follow the same settled voltage throughout this sweep. Testing
  sensitivity at a given bias requires applying a disturbance there. At the quiet flag minimum,
  the pre-#340 margin to the NAND's common-mode trip was 50.0 / 10.8 / 60.2 mV (tt / ss / ff).
  At the restored `STILL` half-rail crossing, the corresponding margins were 51.1 / 11.8 / 61.5 mV
  before #340 and 147.2 / 116.2 / 184.3 mV after it.
  [Pre-#340 NAND transfer](../../sim/lock-detector-smoke/results/20261205T150157Z-nand2trip/record.md)
  and [#340 reader transfer](../../sim/lock-detector-smoke/results/20261205T155120Z-flagtrip/record.md).
- **Fast steps at 0.600 V.** The 3–5 mV bracket describes the sampled `STILL` response
  in both polarities with typical devices at all three corners. The pre-#340 probe at `b0f5060`
  sampled 3 mV held, 4 mV partial (33–88 % of rail) and 5 mV dropped at tt.
  At ss, 3 mV held and 4 mV dropped. At ff, 4 mV held and 5 mV dropped. `XGN` clears on one of the four
  4 mV edges at tt and on every 4 mV edge at ss. The minimum excludes
  the 200 ps edge and the next 0.8 ns, so an earlier brief pulse remains untested. The two-unit
  transient also uses 0.600 V as the centre of its 0.585–0.615 V smoke band.
  On the revised sensor, the [#340 probe](../../sim/lock-detector-smoke/results/20261205T155120Z-stepprobe/record.md)
  sampled 3, 5 and 8 mV at tt/ss/ff (`klt-sim-a1bde95a1698`).
  The [paired tt control](../../sim/lock-detector-smoke/results/20261206T055237Z-step-order-tt/record.md)
  adds the 4 mV rung twice at 0.600 V. On #340 all eight edges dropped below 1 % of rail and
  cleared unloaded `good`. The [#346 ladder](../../sim/lock-detector-smoke/results/20261206T150748Z-biasstep-post340/record.md)
  agrees at tt (all four 4 mV edges drop; `STILL` minima 1.13 / 1.15 / 1.81 / 4.87 mV after the 1 and 2 mV
  rungs) and reads 4 mV dropped at ss and held at ff, as before #340.
- **Fast steps at higher VCTRL (0.783, 0.850, 0.895 and 1.000 V; #276 on the pre-#340 sensor, #346 on #340).**
  On the #340 `vmov_cmp` (`main` @ `a1cabe2`;
  [#346 record](../../sim/lock-detector-smoke/results/20261206T150748Z-biasstep-post340/record.md)), at 0.783 V
  tt and ss hold 2 mV and drop at 3 mV, and ff holds 2 mV, swings partial on the four 3 mV edges (93.5–95.5 % of
  the rail; `XGN` does not respond) and drops at 4 mV. At the three sampled centres 0.850, 0.895 and 1.000 V,
  all three reduced-set corners hold 1 and 2 mV (within 0.09 mV of the rail) and drop at 3 mV, both polarities,
  all four edges of each amplitude. Every dropped edge clears unloaded `good` with the XGN output at the rail.
  The minimum sampled clear amplitude is 3 mV at tt and ss at all four higher biases, and at ff at the three
  highest biases. At 0.600 V it is 4 mV at tt and ss and 5 mV at ff. Against the pre-#340 sensor at the same
  centre, corner and edge, 52 of the 360 readings change class
  and every change is a tightening: 26 held to dropped, 22 partial to dropped and 4 held to partial. The partial
  swings fall from 22 to 4, and ss, unchanged from 0.600 to 1.000 V before #340, now tightens with bias like tt.
  A plausible contributor is the wider sense NMOS: the sense/replica width ratio rises from
  1.6/2 = 0.80 to 1.73/2 = 0.865, reducing the sense-current deficit at equal gate and drain bias.
  A smaller rise in OTA output can then bring the sense current up to the mirror current.
  #340 also widens both PMOS mirror devices from 2 µm to 4 µm at 1 µm length and changes the
  flag readout to buffers and a NOR. The paired ladders vary all three changes together, so
  the contribution of each to the transient threshold remains unquantified.
  On #340 no partial swing reaches `XGN` and no edge moves the XGN output without clearing `good`. A dropped
  edge takes `STILL` below half the rail 1.9–13.2 ns after the edge, lasts 5.6–47.0 ns and closes within 51.1 ns
  of the edge. At matched amplitude and bias the #340 pulse is longer than before (tt, 5 mV at 1.000 V:
  22.9–23.3 → 29.4–29.7 ns), and the 3 mV edges at tt / 1.000 V, cut to 2.6–3.3 ns on three of four before,
  last 15.8–16.2 ns on all four. Every reading is back at the rail by 95 ns.
  On the pre-#340 sensor the same ladder read as follows. Against 0.600 V the smallest sampled drop was 4 mV instead of
  5 mV at tt and ff from 0.783 V to 1.000 V, and at tt the largest held step was 2 mV instead of 3 mV from
  0.850 V. At ss nothing changed to 1.000 V: held at 3 mV, dropped at 4 mV. At tt the 3 mV edges were partial
  swings from 0.850 V (92–96 % of the rail; `XGN` does not respond), 53–86 % at 0.895 V and 5–56 % at
  1.000 V; at ff they were partial from 0.895 V. Five of the 22 partial swings cleared unloaded `good` at tt.
  One was a 4 mV edge at 0.600 V, one a 3 mV edge at 0.895 V, and three were 3 mV edges at 1.000 V. On these
  edges the XGN output (`badg`) stayed above half the rail for 0.9–3.3 ns. The probe recorded only minima
  at `good` after each edge, so its clear duration is unknown. Two more partial swings moved the XGN
  output partway (43 % and 6 % of the rail) without a clear and fifteen left it below 0.5 %.
  A dropped edge took `STILL` below half the rail 2–11 ns after the edge, lasted at most 39 ns and closed within
  44 ns of the edge; a partial swing is that pulse cut short, not a level, and every reading was back at the
  rail by 95 ns. The reviewer's
  higher-bias points (38 % at tt / 0.900 V, 3.2 % at tt / 1.000 V, 60 % at ff / 1.000 V;
  [EE review, rows 5–7](https://github.com/2AMLogic/sg13g2-dll/pull/229#issuecomment-7320935555)) are pre-#340
  single edges: on that sensor they follow the same trend, the ff / 1.000 V point equalling one of these edges (60.1 %)
  and the single tt edges lying somewhat deeper than the deepest edge at the nearest centre.
  On #340 the four 3 mV edges dropped below 1 % of the rail at tt, ss and ff at each of
  0.850, 0.895 and 1.000 V. Only the earlier single-edge probe sampled 0.900 V in this comparison.
  1.100 V, above the 1.080 V ss
  rail, was not tested. The earlier 0.85 V cutoff inference is superseded. The PMOS gates see the
  follower outputs, and an equal-input DC sweep cannot locate a motion cutoff.
- **Limits of the bias evidence.** A transient response bounds the sensor behaviour at a sampled point:
  typical devices, three corners, one edge shape. The original sequence ran 3, 5, 8, 1, 2 and 4 mV in
  that order. In the paired tt control, the pre-#340 `STILL` minimum for the same 0.600 → 0.604 V
  step fell from 29.9 % of the rail before the 5 and 8 mV steps to 15.0 % after them, a difference
  of 14.9 percentage points. The 0.596 → 0.600 V return reached 81.3 % in both positions.
  The device-level cause remains unresolved. On #340 the outward +4 mV minimum moved by at most 0.42 mV
  across its three positions in that control and the #346 ladder (1.05, 0.72 and 1.13 mV). The sampled amplitudes give no 1 mV resolution
  for an order-independent trip point. Settled DC alone cannot distinguish quiet
  recognition from insensitivity, which is why each bias carries a step ladder. A pin-level step does not
  establish a closed-loop lock voltage or row-12 peak-to-peak compliance. In the detector `good` drives
  the eight `CLRB` pins of the counter. The probe records the minimum at unloaded `good`.
  Clearing the loaded counter still needs verification.
- **Candidate lock voltages.** The detector bench drives VCTRL with an ideal source.
  In the [older two-stage-per-tap sweep](../../sim/delay-sanity/results/20261105T080322Z/record.md), the
  1 GHz open-loop delay `d8` crosses 1 ns near 0.783 V at ff and 0.895 V at tt. [#276](https://github.com/2AMLogic/sg13g2-dll/issues/276)
  chose those interpolated crossings, 0.850 V as an intermediate point and 1.000 V as a higher bias.
  #346 repeats that ladder. At ss the older line reaches a minimum of 1205.9 ps at 1.08 V, with no
  output edge at or below 0.60 V. In the
  [candidate sizing sweeps](../../sim/delay-sizing/results/20261114T071858Z-full/record.md) at 1 GHz and ss,
  variant a brackets `d8 = 1 ns` between 1359.2 ps at 0.70 V and 959.9 ps at 0.80 V (about 0.79 V),
  and variant b between 1042.4 ps at 0.80 V and 976.6 ps at 0.90 V (about 0.86 V). These ss
  interpolations on 100 mV grids give additional support for sampling this bias range.

  The [false-lock](../../sim/false-lock/results/20261207T145221Z/record.md) and
  [lock-time](../../sim/lock-time/results/20261207T145221Z/record.md) closed-loop simulations at 1 GHz
  used ideal `VBP = VDD − VCTRL` and started from `s5b_enable_while_running`. Both report zero
  locked corners out of tt, ss and ff. The lock-time bench records no acquisition in any corner.
  At ss, VCTRL ranged from 0.7171 to 0.7185 V in the final 64-cycle
  evaluation window. The [closed-loop smoke with on-chip `vbp_gen`](../../sim/dll-top-smoke/results/20261209T234213Z/record.md)
  also missed lock at ss, with VCTRL spanning 0.762–0.787 V in the last 64 cycles.
  VCTRL during sustained 1 GHz lock remains to be established.
- The reduced set samples tt, ss and ff. The 45-point PVT sweep in #323 includes `mos_sf` and `mos_fs`,
  where NMOS and PMOS strengths skew in opposite directions. These corners stress the
  sense-NMOS/PMOS-mirror current balance and may limit the threshold or the quiet margin.
  The five-bias run also leaves local mismatch and Monte Carlo to #323.

## Cost and what is not shown

- **Sensor supply current at VCTRL = 0.600 V.** The #189 baseline drew 128 / 65 / 194 µA (tt / ss / ff).
  The pre-#340 replica sensor drew **217 / 123 / 364 µA** with its two replica branches and mirrors always on.
  Its output gate accounted for 6.7 / 5.0 / 10.5 % of the increase. With both flags at their 0.600 V level,
  `XSN nand2_lv` drew 6.0 / 2.9 / 17.9 µA and `XSI inv_lv` drew under 0.2 nA
  ([#230 transfer](../../sim/lock-detector-smoke/results/20261205T150157Z-nand2trip/record.md)). The
  pre-#340 replica NMOS (2 µm, gate ≈ 0.5 V) pulled its diode node to 0.23–0.30 V, giving the mirror
  devices a large overdrive. On #340 the two flag buffers together drew 2.6 / 1.5 / 6.5 µA and the
  NOR drew under 0.5 nA. Total sensor current was **224.2 / 127.4 / 369.1 µA**. At ff / 1.32 V /
  −40 °C the sensor alone drew **0.487 mW** on #340 and **0.480 mW** before #340. Row 10's 5 mW
  limit applies to the whole DLL averaged over 64 locked cycles.
  [#340 reader currents](../../sim/lock-detector-smoke/results/20261205T155120Z-flagtrip/record.md)
  and [#340 sensor current](../../sim/lock-detector-smoke/results/20261205T155120Z-dcprobe/record.md).
- **Local mismatch.** For one device of multiplicity one, the pinned PDK gives σ(ΔVth) =
  `delvto_mm` / √(WL), with W and L in µm. The coefficients are 3.9 mV·µm for LV NMOS
  and 2.2 mV·µm for LV PMOS. Independent equal devices have √2 times the single-device
  σ for their difference. [PDK coefficients](https://github.com/IHP-GmbH/IHP-Open-PDK/blob/v0.3.0/ihp-sg13g2/libs.tech/ngspice/models/sg13g2_moslv_mismatch.lib) and [device equation](https://github.com/IHP-GmbH/IHP-Open-PDK/blob/v0.3.0/ihp-sg13g2/libs.tech/ngspice/models/sg13g2_moslv_mod_mismatch.lib)

  Replaying the [#340 tt DC deck](../../sim/lock-detector-smoke/results/20261205T155120Z-dcprobe/artifacts/vmov_dc/mos_tt_1p200V_27C/corner.cir)
  at 1.200 V and 27 °C with the pinned PDK in ngspice 47 gives `vsa` = 0.215773 V
  at VCTRL = 0.783 V and 0.348178 V at 1.000 V. These readings come from
  `.meas dc … find v(xdut.vsa) at=…` on the deck's 5 mV sweep grid, interpolated at
  0.783 V. The average slope is (0.348178 − 0.215773) / (1.000 − 0.783) = 0.610 V/V.
  Multiplying the 2 mV held and 3 mV dropped VCTRL steps by this average gives
  **1.22 and 1.83 mV** as a first-order scale for the differential at the OTA inputs.
  The local gains below use the same replay, taking G = Δ`vsa` / ΔVCTRL over
  the indicated interval. The 0.600 and 0.850 V `vsa` readings reproduce the
  [archived DC envelope](../../sim/lock-detector-smoke/results/20261205T155120Z-dcprobe/vmov_dc.envelope.json).

  | VCTRL bias (V) | DC interval (V) | G (V/V) | #346 tt step, held / dropped (mV) | Estimated OTA differential magnitude, G × step (mV) |
  |---:|---:|---:|---:|---:|
  | 0.600 | 0.595–0.605 | 0.474 | 3 / 4 | 1.42 / 1.90 |
  | 0.783 | 0.780–0.785 | 0.566 | 2 / 3 | 1.13 / 1.70 |
  | 0.850 | 0.845–0.855 | 0.594 | 2 / 3 | 1.19 / 1.78 |
  | 0.895 | 0.890–0.900 | 0.612 | 2 / 3 | 1.22 / 1.84 |
  | 1.000 | 0.995–1.005 | 0.652 | 2 / 3 | 1.30 / 1.96 |

  The last column assumes the direct follower responds with its DC gain while the
  filtered path holds its initial value. The #346 transient records the response
  of `STILL`, `XGN` and unloaded `good`. The peak of `vsa − vsb` for either step
  polarity remains unverified.

  At tt and VCTRL = 0.600 V, follower sink `XMSA` has VGS = 1.200 V and VDS =
  0.120 V. Its simulated transconductance is 14.64 µS, versus 143.74 µS for
  follower `XMFA`. Across the five biases the ratio increases from 0.102 to 0.205.
  The [single-corner DC replay](../../sim/lock-detector-smoke/results/20261230T014857Z-sink-gm-tt/record.md)
  gives the individual device transconductances and the endpoints used to calculate G.

  For one sensing polarity, the following estimates refer each pair's differential
  threshold mismatch to the OTA inputs (`vsa − vsb`). They treat a small threshold shift
  as an equivalent gate-voltage shift about the nominal operating point.

  | Device pair (W × L per device) | First-order rms contribution at the OTA inputs |
  |---|---|
  | 2 × 1 µm followers `XMFA/XMFB` | G × 3.90 mV, where 3.90 mV is the pair's threshold mismatch. |
  | 0.5 × 1 µm follower sinks `XMSA/XMSB` | G × (gm_sink / gm_follower) × 7.80 mV. The transconductance ratio refers the sink current change to the follower gate, and G transfers that voltage to the source. |
  | 4 × 1 µm PMOS OTA inputs `XMA1/XMA2` or `XMB1/XMB2` | 1.56 mV for the pair, directly at the OTA inputs. |
  | 1 × 0.5 µm NMOS mirror loads `XMLA1/XMLA2` or `XMLB1/XMLB2` | (gm_load / gm_OTA) × 7.80 mV, a first-order current-balance estimate using the nominal `XMLA1` and `XMA1` operating points. |

  | VCTRL (V) | Follower (mV rms) | Sink (mV rms) | OTA input (mV rms) | Mirror load (mV rms) | Four-term RSS (mV rms) |
  |---:|---:|---:|---:|---:|---:|
  | 0.600 | 1.85 | 0.38 | 1.56 | 10.86 | 11.14 |
  | 0.783 | 2.21 | 0.64 | 1.56 | 10.47 | 10.83 |
  | 0.850 | 2.32 | 0.75 | 1.56 | 10.37 | 10.76 |
  | 0.895 | 2.39 | 0.83 | 1.56 | 10.30 | 10.72 |
  | 1.000 | 2.54 | 1.04 | 1.56 | 10.15 | 10.63 |

  The root-sum-square assumes independent threshold shifts in these four pairs.
  It estimates their input-referred offset to first order and excludes mismatch in
  the replica reader itself. By the same PDK rule, `XMQNAS/XMQNAR` (1.73 × 0.5 µm and
  2 × 0.5 µm) have about 5.7 mV rms differential threshold mismatch at the replica-stage
  gates. That term is divided by the OTA voltage gain when referred to the inputs. An
  independent term can only raise the total.

  **Consequence: the reader as sized is not a production threshold, and offset reduction
  is expected to be required.** At the same bias, the rms offset is 5.4–9.6 times the
  estimated trip differential in the gain table above. An offset of that size can hold a
  reader tripped with VCTRL quiet, or, with the opposite sign, let movement beyond row
  12's 5 mV span pass. The candidate remedies are per-part trim, offset cancellation and
  larger devices. None is chosen or sized here. All 360 step observations used typical
  devices with local mismatch disabled, so this rests on a first-order estimate. The
  fraction of parts that fail is unknown. #323 will check the quiet state and both
  polarity thresholds across PVT and seeded local mismatch, to size the remedy. It
  withdraws this expectation only if the simulated spread is small enough for both bounds
  without compensation.

  A threshold below 3 mV can falsely flag movement while the predicate holds.
  Repeated flags can reset the counter often enough to keep `LOCK` low past
  the assertion deadline, 128 input cycles after the predicate first holds
  and continues to hold.
  A threshold above 5 mV can miss a disqualifying excursion. Row 12 allows
  `LOCK` to stay high for up to 128 cycles after the predicate stops holding.
  A high pin violates the lookback if the predicate never held in the preceding
  128 cycles, including at initial assertion or after a sustained loss.

- **In-span movement and lock timing.** In the pre-#340 0.600 V sequence, 3 mV held and
  5 mV dropped at all three corners. At 4 mV, all four `STILL` minima were partial at tt,
  dropped at ss and held at ff. The unloaded `good` went to ground on one of those edges at tt
  and all four at ss. The paired tt test on #340 cleared unloaded `good` on all eight 4 mV edges
  at 0.600 V, and the #346 ladder clears at tt and ss there. On the older circuit a 3 mV edge could also
  clear `good` at tt from 0.895 V. On #340 it does so at tt and ss at 0.783 V and at all three
  reduced-set corners at 0.850, 0.895 and 1.000 V. Either amplitude
  can occur within a qualifying 64-cycle window whose VCTRL span stays below 5 mV.
  The detector uses a fixed window and count, with no programmable threshold or hysteresis.
  A high `bad` from `XGN` drives the active-high reset of `XLAT` directly. An in-span flag can
  therefore de-assert an already-high `LOCK` while the predicate still holds. On the five pre-#340
  partial swings that cleared unloaded `good`, the probe's `badg` drove both inverter input loads
  (`XGI` and the latch's reset inverter) and stayed above half the rail for 0.9–3.3 ns; on #340 every
  clear is a full drop with `badg` above half the rail for 5.5–46.8 ns.
  If `XGI` also clears the loaded counter, `LOCK` can reassert only after 128 consecutive
  qualifying REF cycles. Repeated clears can postpone assertion past row 12's 128-cycle deadline.
  The probe did not time the loaded `LOCK` pin and gives no finite upper bound on that delay.

  Row 7 allows 1 µs at 1 GHz from the later of enable and the first input edge to the
  first persistent **Locked predicate**, from the worst row-8 start state. A late `LOCK` can conceal a timely acquisition at the pin. The probe
  drives VCTRL ideally and times neither closed-loop acquisition nor the loaded pin. The loop
  bench must time the predicate and `LOCK` separately to grade rows 7 and 12. #346 repeats the
  five-bias observations on the revised sensor. Loaded-pin assertion under repeated
  in-span steps and worst-start acquisition of the persistent predicate remain unverified.

- **Slow ramps and row-12 release (#320).** The revised #340 detector acquired `LOCK` at a quiet
  0.600 V with TAPN one period behind REF at 1 GHz. For both ±6 mV per 64-cycle ramps, the VCTRL
  span was at least 5 mV for 258 consecutive windows (REF edges 353–610) at tt, ss and ff.
  The ideal low-pass lag is 0.94 mV (slope × 10 ns). The simulated OTA input differential was
  0.64–0.82 mV. `STILL` stayed above half the rail and the 20 fF `LOCK` pin stayed high through
  edge 610, 129 cycles past the release deadline at edge 481. All six runs failed the row-12
  release check. Flat and ±4 mV controls kept `LOCK` high at all three corners.
  [#320 ramp record and timing table](../../sim/lock-detector-smoke/results/20261205T162028Z-rampprobe/record.md).

  **The first-order model predicts that a fixed threshold would miss the ramp or flag
  an in-span step.** At tt, starting at 0.600 V, #320 recorded `vsa − vsb` up to
  +0.706 mV on the rising ramp and down to −0.681 mV on the falling ramp during the
  sustained violation. At that same corner and starting bias, #346 recorded clears at
  unloaded `good` on the 4 mV steps of both polarities. The local DC gain predicts
  a step differential of about 1.90 mV in magnitude. If the actual step peaks exceed
  the corresponding ramp magnitudes, a static threshold sensitive to the ramp would
  also flag the in-span step in that polarity. Testing this prediction requires
  recording the positive and negative step peaks of `vsa − vsb` and comparing each
  with its same-bias, same-corner ramp. The observed loaded-pin release failure and
  the 128-cycle requirement stand independently of this model.

  For a detector revision, evaluate the predicate at each REF rising edge with 64 complete
  cycles of history. The REF-to-TAPN delay must stay within 2 % of one period on every
  cycle, and the VCTRL span over the whole window must stay below 5 mV. Time assertion
  from the first persistent true window and release from the first sustained false window.
  Compare the 20 fF `LOCK` pin's half-supply crossings with both 128-cycle deadlines.
  Every high `LOCK` sample must have a true window in the preceding 128 cycles.
- The tt smoke gates are unchanged. `t_fall1` is 1.1 ns above its lower gate edge, as it was in the previous tt
  record (both 5.211e-7 s), so that gate's margin is thin independent of this change.

The SG13G2 PLL bounded its phase-error threshold at the endpoints of its reference-frequency
range. The GF180 PLL exercised the complete detector over 13 PVT bundles after its isolated
delay-chain result differed from the flag response. Here the archived transient records the
sampled response of the standalone sensor (both revisions) at five VCTRL biases from 0.600 to 1.000 V, with the consuming gate observed on
a second copy of the sensor. The in-lock VCTRL itself is still an interpolation on delay-line
sweeps: a pin-level step at a chosen bias does not establish it, and a loop-level bench is still
required before an operating-range claim. [SG13G2 PLL DR-006](https://github.com/2AMLogic/sg13g2-pll/blob/main/spec/decision-records/DR-006-lock-detector-fref-dependent-threshold.md) and [GF180 PLL DR-013](https://github.com/2AMLogic/gf180-pll/blob/main/spec/decision-records/DR-013-lock-detector-t2-reach-and-window-spread.md)

## Alternatives considered

- **Re-trim the PMOS input pair.** At the 0.600 V smoke bias, the archived 3.59/4.00 µm
  pair held `STILL` low even at rest at ss. We chose the replica reader because it held
  `STILL` high at rest and distinguished ±3 mV from ±5 mV in the sampled interval
  with typical devices at that bias at tt, ss and ff.
  [Baseline DC sweep](../../sim/lock-detector-smoke/results/20261121T004307Z-dcprobe/record.md),
  [replica DC sweep](../../sim/lock-detector-smoke/results/20261124T025009Z-dcprobe/record.md)
  and [step probe](../../sim/lock-detector-smoke/results/20261124T024845Z-stepprobe/record.md).
  The 3.3–4.0 µm sweep and the 3.75 µm trial were exploratory scratch runs.
  Whether a different trim could meet the same tests remains open.
- **Per-part trim code set at test.** The gf180-pll lock detector compensates process spread by
  selecting a static code for each part. Applying that approach here would require a way to
  measure the movement threshold during test and supply the selected code to `vmov_cmp`.
  The four-pin cell has no trim input. The replica stage fits that interface. Per-part
  trim could compensate static offset if its range and resolution cover the spread in both
  polarities.

  Choosing the replica reader diverges from gf180-pll, whose DR-014 rejected a
  bias-referenced lock-window fix with unmeasured spread in favor of a trim whose spread
  was already characterized. No trim sweep exists for `vmov_cmp`, so this record has no
  characterized trim spread to choose. The failure being repaired also appears at typical
  devices: the single archived 3.59/4.00 µm setting held `STILL` low at rest at ss. Sizing
  a trim range would require sweeping trim settings and recording quiet state and both
  polarity thresholds across PVT and local mismatch. The divergence is bounded. The
  replica reader is accepted only as the repair of the nominal quiet state at the three
  diagnostic corners, **not** as a production threshold (see Local mismatch). For that
  second step this record follows DR-014: choose and size the compensation against the
  spread characterized in #323. [gf180-pll DR-014](https://github.com/2AMLogic/gf180-pll/blob/main/spec/decision-records/DR-014-lock-detector-window-trim-mechanism.md) and [DR-022](https://github.com/2AMLogic/gf180-pll/blob/main/spec/decision-records/DR-022-lock-detector-trim-execution-on-silicon.md)
- **Skew the inverter**: still reads the OTA output against a trip that does not track the OTA's own rest point.
- **Clocked or switched-capacitor offset cancellation**: changes the four-pin interface and adds a clock to
  a block that has none. When #323 sizes the offset remedy, compare this approach with
  per-part trim and larger devices.
- **Track VCTRL extrema over 64 cycles.** Comparing the maximum and minimum in each
  sliding window would test row 12's span directly, including a slow ramp. It requires
  a REF timebase and storage for the window history. The present four-pin sensor has
  neither. In #320 the existing 10 ns low-pass missed both disqualifying ramp polarities at all three corners.
- **Shift the smoke stimulus below 0.47 V, relax row 12's VCTRL clause, or bypass `vmov_cmp`**: out of scope
  or prohibited (no harness change, no spec relaxation).

## Follow-ups

- #323: characterize threshold and quiet-state spread over the full PVT grid, including `mos_sf`
  and `mos_fs`, and run local-mismatch Monte Carlo. Record the sensor's supply current in the
  same pass. Use the spread to size the offset remedy (see Local mismatch).
- #276 is recorded (2026-12-05, on the pre-#340 `vmov_cmp` (`main` @ `b0f5060`)): how the positive and negative step thresholds vary with VCTRL
  across candidate in-lock biases, with the intermediate `STILL` levels and how `nand3_lv` (`XGN`)
  reads them, is in the operating-range section above
  (`sim/lock-detector-smoke/results/20261205T145942Z-biasstep/`).
- #346 is recorded (2026-12-06, on the #340 `vmov_cmp` (`main` @ `a1cabe2`)): the same bias ladder (0.600 V control,
  0.783–1.000 V, 1 mV steps) and `XGN` observation on the revised interface
  (`sim/lock-detector-smoke/results/20261206T150748Z-biasstep-post340/`). The sensor holds 2 mV and drops at 3 mV
  at tt and ss at 0.783 V and at all three reduced-set corners at 0.850, 0.895 and 1.000 V.
  Every dropped edge clears unloaded `good`.
  VCTRL during sustained lock, biases above 1.000 V and `good` under the counter's real load remain open.
- #320 documented the row-12 release failure on #340 (see Slow ramps). A detector change and
  verification against the same ramp and controls remain open.
- #230, measured before #340 (`sim/lock-detector-smoke/results/20261205T150157Z-nand2trip/`): the `sa`/`sb` outputs are analog
  mid-rail levels (`sa` minimum 0.706 / 0.601 / 0.793 V at tt / ss / ff, about 56 % of the rail at ss) read by a
  `nand2_lv` in a different sizing family. Its trip is 49 % of the rail with one input at the rail and 54.6–55.5 % with
  both at one level, so the interface one node downstream is the same uncoupled-threshold class: trip and rest point
  do not move together, and the margin at the ss flag minimum is 10.8 mV. #340 widens `MQPxR`/`MQPxS` to 4 µm / 1 µm
  (`MQNxS` 1.73 µm / 0.5 µm) and replaces `XSN` + `XSI` inside `vmov_cmp` with per-flag `inv_lv` buffers into a 2-input
  NOR (shared `nand2_lv` untouched), raising `sa_min_085` to 0.7731 / 0.6809 / 0.8762 V and the quiet margin to the
  restored-`STILL` flip to **+147.2 / +116.2 / +184.3 mV (12.3 / 10.8 / 14.0 % of rail)** at tt / ss / ff while keeping
  the 0–1.32 V quiet state and the ±3 mV / ±5 mV step bracket at 0.600 V (`sim/lock-detector-smoke/results/20261205T155120Z-flagtrip/`,
  `-dcprobe/`, `-stepprobe/`, `-smoke/`).
- The OTA tail and replica/sense branch currents were **not measured here**; the block supply current is recorded
  instead. The OSDI current-vector gap filed as 2AMLogic/klayout-tools#6997 is **closed** (klayout-tools PR #7250,
  2026-11-23, nested PSP103 currents via `@n.<instance-path>.<model-name>[ids]`), so the measurement is available
  for #323's pass.
