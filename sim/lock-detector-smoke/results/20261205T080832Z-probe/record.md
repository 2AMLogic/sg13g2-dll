# lock-detector-smoke record (corner-scaled stimulus probe, issue #336)

**PROBE, not a graded spec result.** `sim/corners.json` states the reduced set
"is never a recorded result"; this run is a three-corner diagnostic and must
not be read as the lock detector's corner grade (the 45-corner grade is #41's).
It is not the tt smoke gate either: `requests/ld.request.json` is untouched.
Simulated, never measured.

## Question (issue #336)

The bench body drove REF and TAPN from hard-coded `PULSE(0 1.2 ...)` sources
while the corner deck alters Vdd, so every ss run of this bench overdrove its
clock inputs by 120 mV (and an ff run would have under-driven them by 120 mV).
`decks/ld_body.spice` now runs `Vck` / `Vt0` / `Vt1` at unit amplitude and
scales them by `v(vdd)` (`Bref`, `Btapn`; the `sim/supervisor-smoke` mechanism),
so the corner deck's `alter Vdd=` sets the clock high level. Does the DUT then
see 0 .. Vdd clocks at tt / ss / ff, and what do the crossings read against
what the hard-coded deck produced?

## Method

- Deck `decks/probe.spice` = `design/netlist/lock_detector.spice` (the committed
  export at `9b2a267`, sha256 `9dee4b4e...`; #336 does not touch the design) +
  `decks/ld_body.spice` as corrected for #336. Deck sha256 `be13f135...`,
  envelope `netlist_identity` `sha256:e4e2eed8...` -- byte-identical to the tt
  smoke rerun in `../20261205T083806Z/`.
- Negative control, `requests/overdriven.request.json`: the archived issue #145
  probe deck (`../20261115T185846Z-probe/decks/probe.spice`, sha256
  `5d5a07b3...`) copied byte-for-byte to `decks/overdriven.spice` (envelope
  `netlist_identity` `sha256:620133be...`, the #145 record's own), under the
  same capture and the same gate. By construction its gate reads 1.20 V - Vdd:
  0 V at tt, +0.120 V at ss, -0.120 V at ff. A failing ss / ff unit there is
  the gate working, not a regression.
- Three units per request: the reduced set as `corners.units` (tt / 1.2 V /
  27 C, ss / 1.08 V / 125 C, ff / 1.32 V / -40 C), the passive sections
  (`cornerRES res_typ` + `cornerCAP cap_typ`, needed by the `vmov_cmp` low-pass
  and its MIM cap) kept typ beside each MOS section, per `sim/corners.json`.
- Capture: the issue #145 probe's twelve crossing series unchanged (50 % of the
  corner's own rail, resolved per corner), plus the clock-level gate
  `ref_hi_minus_vdd` / `tapn_hi_minus_vdd` -- the maximum over the run of
  `v(ref) - v(vdd)` and of `v(tapn) - v(vdd)`, which must be 0 V +- 1 mV at
  every corner.
- Submitted through the grid/batch path (`--backend batch
  --wait-for-capacity 600`): probe job `klt-sim-7d33d8abd1c0` (done, exit 0,
  394 s) and control job `klt-sim-a348fcd7f793` (exit 3 = two units fail the
  gate, as constructed; 385 s). Client klt 0.9.2, fleet runner klt 0.9.0
  (`runner_compatibility: match`), ngspice 47 on c7i / m7i.4xlarge spot
  instances. Each `*.stderr` carries the client's job-bound warning (a
  5,520 s conservative serial bound against the fleet's 3,600 s whole-job
  ceiling); both jobs finished in under 400 s.
- Models, as the envelopes staged them: PDK `ihp-sg13g2` `fetched:0.3.0`
  (`sim/pdk.json`); `cornerMOSlv.lib` sha256 `03d50584...`; OSDI `psp103`
  `2e4299c4...`, `psp103_nqs` `839b1644...`, `r3_cmc` `4fead17b...`, `mosvar`
  `25e64a37...`; ngspice binary sha256 `39ca1adb...`.
- Per-node waveforms `artifacts/<probe|overdriven>/<corner>/crossings_N.raw`
  (the full transient of each probed node) were inspected for the stuck-level
  statements below but are not committed: the repo ignores `*.raw` by policy.
  The committed evidence is the envelopes (crossing counts, 50 % times, gate
  values) and the elaborated corner decks
  (`artifacts/<tag>/<corner>/corner.cir`).

## Result

**The corrected deck passes the clock-level gate at all three corners (3 / 3);
the hard-coded control fails it at ss and ff (1 / 3), as constructed.**

### Gate: clock high level against the corner's own rail

| corner | Vdd | corrected `ref_hi_minus_vdd` | corrected `tapn_hi_minus_vdd` | control `ref_hi_minus_vdd` | control `tapn_hi_minus_vdd` | raw max of `ref`: corrected / control |
|---|---|---|---|---|---|---|
| tt / 27 C | 1.20 V | 0 V | 0 V (+2.2e-16) | 0 V (+2.2e-16) | 0 V (+2.2e-16) | 1.200 / 1.200 V |
| ss / 125 C | 1.08 V | 0 V | 0 V | **+0.120 V** | **+0.120 V** | 1.080 / 1.200 V |
| ff / -40 C | 1.32 V | 0 V | 0 V (+2.2e-16) | **-0.120 V** | **-0.120 V** | 1.320 / 1.200 V |

In the generated decks (`grep -n PULSE`): `Vck`, `Vt0` and `Vt1` read
`PULSE(0 1 ...)` on the included deck, with no volt level left in them, and
each elaborated corner deck carries its own supply as `alter Vdd=1.2` (tt),
`alter Vdd=1.08` (ss) or `alter Vdd=1.32` (ff)
(`artifacts/probe/<corner>/corner.cir:15`), which `Bref` / `Btapn` multiply
onto the clocks. The stimulus's own 50 %-of-Vdd crossing shows the level: 0.515
ns at every corner on the corrected deck (half of the 30 ps rise time), against
0.5135 ns at ss and 0.5165 ns at ff on the control, whose fixed 1.20 V ramp
crosses 0.54 V and 0.66 V off-centre.

### LOCK timings: corrected stimulus against the hard-coded deck

50 %-of-Vdd crossings of `lock` in ns (R rise, F fall). The last column is what
the repo held before this run.

| corner | corrected stimulus | hard-coded deck (control, this run) | earlier overdriven record | shift from correcting the level |
|---|---|---|---|---|
| tt | 351.076 R, 521.102 F, 710.077 R | 351.076 R, 521.102 F, 710.077 R | 351.076 / 521.102 / 710.077 (the #145 probe's tt unit; smoke 351.1 / 521.1 / 710.1) | none |
| ss | none: LOCK never rises | none: LOCK never rises | none (the #145 probe: "LOCK never rises") | none -- there is no ss LOCK timing to be optimistic |
| ff | 189.550 R, 520.911 F, 709.550 R | 189.555 R, 520.916 F, 709.555 R | none: first run of this bench at ff | -5.3 / -4.7 / -5.1 ps |

### ss: what the 120 mV overdrive had actually shifted

The control reproduces the archived #145 ss unit exactly (all 1,604 crossing
times of the twelve series identical), so its column is the earlier overdriven
number itself, not a re-run of it.

| node | corrected (1.08 V clocks) | hard-coded (1.20 V clocks) | shift |
|---|---|---|---|
| `ref`, first 50 % rise | 0.515 ns | 0.5135 ns | +1.5 ps |
| `refd`, first rise | 0.661 ns | 0.650 ns | +10.3 ps |
| `refd` after `ref`, first edge | 145.6 ps | 136.8 ps | +8.8 ps |
| `s1`, R / F / R | 60.855 / 520.952 / 580.856 ns | 60.846 / 520.941 / 580.847 ns | +9.2 / +10.4 / +9.6 ps |
| `s2_n`, first rise | 0.873 ns | 0.863 ns | +10.0 ps |
| `still` | 0 crossings; raw max 5.70 mV | 0 crossings; raw max 5.76 mV | -- |
| `good`, `q1`, `to`, `pt`, `lockq`, `lock` | 0 crossings | 0 crossings | -- |
| `bad` | 0 crossings; raw min 1.044 V (stuck high) | 0 crossings; raw min 1.045 V | -- |

The overdrive made the input chain about 10 ps faster and nothing else. With
the clocks at the rail `vmov_cmp` still never asserts `still` at ss, `bad`
stays high, the counter stays cleared and LOCK never rises: the issue #145
attribution stands unchanged on the corrected stimulus, and **no ss LOCK
timing was ever optimistic, because none exists**.

### ff: first transient of this bench at ff

No transient of this bench at ff is committed (the only earlier ff unit under
`sim/lock-detector-smoke/` is the issue #189 DC probe of the standalone
`vmov_cmp`), so the control, under-driven by 120 mV, is the only "before".
Correcting the level moves the ff crossings by at most 5.3 ps (2,308 crossing
times compared). The behaviour is the sensor's, not the stimulus's, and is the
same on both decks:

- `still` never drops: 0 crossings, raw minimum 1.306 V over the whole 800 ns,
  where the tt unit bounces 32 times in the ripple window (63.075 .. 220.904 ns)
  before settling high. The +-15 mV, 50 MHz VCTRL ripple of 60-220 ns lies
  inside the sensor's quiet window at ff (issue #189 DC probe: edge at
  0.8523 V), so the movement sensor does not see it.
- LOCK therefore rises at **189.550 ns**, 128.9 ns after `s1` rose at 60.666 ns
  at the end of the injected-error window, with no wait for a quiet VCTRL. That
  is inside the 60-220 ns window in which the bench expects LOCK to stay 0;
  read from the raw waveform, the tt smoke gate `lock_max_before_220n` (limit
  0.1 V over 20-220 ns) is 1.320 V on this unit.
- LOCK then follows the stimulus: it falls at 520.911 ns (0.9 ns after the
  +240 ps error is applied at 520 ns) and rises again at 709.550 ns (128.9 ns
  after `s1` rises at 580.667 ns).
- `s1` has a fourth crossing at ff, a fall at 0.710 ns after the first `refd`
  rise (0.584 ns), and `s2_n` has none (tt: a single rise at 0.749 ns). Both
  are start-up samples from the t = 0 operating point, outside every timed
  window.

## What this does and does not show

- **Shows (simulated)**: with `decks/ld_body.spice` as corrected, REF and TAPN
  swing 0 .. Vdd at tt / ss / ff, and the gate detects the hard-coded deck's
  +-120 mV error at ss / ff. tt is unchanged: all 2,267 crossing times of the
  twelve series are identical between the corrected deck, the control and the
  #145 probe's tt unit, and the tt smoke rerun (`../20261205T083806Z/`) passes
  its five gates with the predecessor record's values.
- **Shows (simulated)**: the ss conclusion of issue #145 does not depend on the
  overdrive. Correcting the level moves the ss input chain by about 10 ps and
  leaves LOCK unasserted.
- **Records, does not fix**: at ff the movement sensor holds `still` high
  through the +-15 mV ripple, so LOCK asserts while VCTRL moves. That is a
  threshold question for #276 / #320 / #323, which take this stimulus; nothing
  here changes the sensor.
- **Does not show**: any graded corner result; a corner other than the three
  reduced-set points; the delay window's width; harmonic-lock rejection.
- **Not addressed by #336**: VCTRL is still an ideal 0.6 V source with +-15 mV
  ripple at every corner. That common mode is Vdd / 2 only at tt (0.556 Vdd at
  ss, 0.455 Vdd at ff) and the ss failure above is a common-mode window
  collapse (issue #189), so scaling VCTRL with the rail is a separate change
  with its own evidence, not part of this one.
