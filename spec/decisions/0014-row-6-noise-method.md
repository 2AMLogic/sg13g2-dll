# 0014 — Row 6 noise method: one thermal `trnoise` equivalent per delay stage, target taken from `.noise` at the operating point, amplitude calibrated per deck, validated on a known case

- **Status**: proposed
- **Date**: 2026-11-14 (revised same day, before any validated run — see Revision)
- **Decided by**: Builder agent, issue #115
- **Related**: `spec/target-spec.md` row 6 ("Jitter method"), 0009 (spec ratification), 0008 (false-lock argument), [klayout-tools#5772](https://github.com/2AMLogic/klayout-tools/issues/5772) (seed gap), `sim/noise-method/` (the validating bench)

This record fixes what `spec/target-spec.md` row 6 deferred to it: "which devices,
what bandwidth and where the equivalents sit is fixed in a decision record,
validated on a known case, before the first jitter result is recorded". It also
settles the open question the spec states: "whether the PSP103 OSDI models
contribute noise in a transient run is not established". It produces **no DLL
jitter figure**; row 6 stays `blocked` until a DLL deck exists. It lands as
`proposed`; ratification is out of scope (issue #115).

## Revision (2026-11-14, before any validated run)

The first formulation of this record (committed earlier the same day) derived a
white equivalent **density** `NA = sigma_v/(sqrt(2/3)*sqrt(ENBW))` for a
**series-voltage** `trnoise` source at the stage input, with `ENBW` from a
series reference-resistor identity. The bench's first run falsified it: every
seeded transient measured **zero** output noise at the derived amplitude —
about 3 orders below the prediction. Probing isolated two errors, both kept
here because they are tool facts any later jitter deck will hit again:

1. **ngspice's `trnoise` amplitude is a process rms, not a spot density.**
   `trnoise(NA NT)` generates a waveform whose rms is about `NA·sqrt(2/3)`
   (linear interpolation between Gaussian breakpoints every `NT`; measured
   `0.818` against `0.8165` theory on a bare RC). Its spectral density is
   `S0 = NA²·2·NT` — measured on a bare RC (f3dB = 159 MHz, ENBW = 2.5e8 Hz)
   to 0.2 % for the voltage form (`S0/NA² = 2.008e-12` vs `2·NT = 2e-12`) —
   so at `NT = 1 ps` an `NA` of millivolts carries nanovolt-scale density.
   A density-matching formula therefore overpredicts the delivered noise by
   orders of magnitude. Worse, the delivered multiplier is not stable across
   deck contexts (measured 1×, 1.6×, 7.4× of the bare-RC law on deck
   variants of this bench), so no fixed formula can size the source.
2. **The series reference-resistor ENBW identity is biased for gate
   injection.** The resistor's noise reaches a MOS gate through the
   gate-capacitance divider, so the identity measured the transfer *from the
   resistor*, not *from a stiff source* — the quantity the series equivalent
   needed. It is dropped from the method.
3. **Subtractive rms estimators are print-limited.** ngspice prints `.meas`
   results with 6 significant digits, so `sqrt(RMS² − AVG²)` on a 0.6 V node
   is blind below ~1 mV of noise (the difference term needs 1e-6 resolution).
   The estimators read the noise off an AC-coupled monitor node instead
   (0.1 pF / 1 MOhm, high-pass 1.6 kHz), where the
   RMS card carries full precision at millivolt scale.
4. **Single-window readings of this process scatter by several percent.**
   The stage's noise correlation time is ~8 ns, so an 85 ns estimator window
   holds ~5 independent samples; successive runs of an identical request
   (pid-seeded streams) delivered window rms values ±4.5-6 % apart across
   stamps, and two identical-amplitude probes 12 % apart. Calibration
   therefore averages two refinement readings, and the graded statistic is
   the 8-run mean, not individual runs.

The corrected method sizes the equivalent **by calibration on the very deck
that runs it** (no transfer model of the injection path is needed), and places
the source as a **shunt current at the output node**, which additionally turns
out to coexist with a PULSE drive (see the edge-drive section): the known case
can validate `sigma_t` **directly** on edge transients, which the first
formulation held impossible. The criteria and the `sigma_v` tolerance
are unchanged from the first formulation; they were fixed before the first run
and the first run failed against them — that failure is part of this record.
The `sigma_v` target value itself was amended after the first validated stamp
(the derivation deck was made identical to the monitored decks — see the
Amendment below); every other value stands as first fixed.

## The OSDI intrinsic-noise answer (spec's open question)

**The PSP103 OSDI models contribute no noise by themselves in an ngspice
transient; an ngspice transient contains only the noise of explicitly declared
`trnoise` / `trrandom` sources.** Two kinds of evidence, kept distinct:

- **Tool assertion.** For any ngspice transient whose netlist declares a
  `trnoise`/`trrandom` source, klt adds an
  `environment.transient_noise` block to the result envelope stating
  `"intrinsic_device_noise": false, "intrinsic_resistor_noise": false` and
  listing the declared sources. This is klt telling the caller what the
  transient contains; it is not a measurement.
- **Committed measurement.** `sim/noise-method/` runs the known case as a
  90 ns transient **without** any declared noise source: the rms on the
  AC-coupled monitor node (0.1 pF / 1 MOhm to ground, high-pass 1.6 kHz; the
  monitor is part of the decks that measure or derive monitor-referred
  quantities — the derivation, sigma, edge and control decks; the `.dc`
  sweep (`nm_vth.spice`), the slew-rate (`nm_sr.spice`) and abort-probe
  (`nm_abort.spice`) decks carry `Cl` only — see the Amendment below) reads
  zero to the solver's numerical floor (measured
  6.8e-14 V, equal to the monitor's DC residual, so the AC content is
  identically zero) at mos_tt/27 °C. The same stage **with** a declared
  `trnoise` source shows a non-zero monitor rms and carries the
  `transient_noise` block above. Both runs are committed in the bench's
  results stamps.

Complementarily, the models **do** contribute noise in a `.noise` analysis
(frequency domain): the known case's output-referred density is non-zero
(725.6 nV/sqrt(Hz) at 10 MHz; 79.2 nV/sqrt(Hz) at 1 GHz). That is what makes
the derivation below possible, and it does not contradict the transient
answer: `.noise` computes device noise sums explicitly; the ngspice transient
engine does not.

## The equivalent (what row 6's jitter deck represents)

1. **Sources represented: thermal noise of the delay cell's devices, collapsed
   into one equivalent per delay stage.** No per-device equivalents: the
   `.noise` analysis already sums every device's contribution into the
   output-referred band integral the equivalent must reproduce, and the
   figure row 6 grades is the stage-to-stage timing error, not a device
   breakdown. Flicker is **excluded**: the spec's own limitation note grades
   row 6 as "simulated added jitter, thermal-noise class", and ngspice's
   transient noise underestimates 1/f.
2. **Target figure from `.noise` at the operating point.** At the locked
   operating point (the delay cell biased to its switching threshold), run
   `analysis.kind: "noise"`, `args: "v(out) <input-source> dec <pts> <f_lo> <f_hi>"`
   and take, through klt's native `measurements[].noise` form, the `onoise`
   band integral over **[1 MHz, 300 GHz]** as `sigma_v` — the total output rms
   noise the equivalent must reproduce. The derivation deck carries the same
   AC-coupled monitor as the estimator decks (see the Amendment below): the
   target is measured on the same circuit the seeded runs use, not on an
   unmonitored twin. Deck requirements the first probes
   hit: the `.noise` input reference source must carry an AC value
   (`ac 1`), or ngspice aborts the noise analysis ("ac input not found").
3. **Bandwidth: 1 MHz to 300 GHz, fixed before any run.** Justification: the
   upper edge is set by the stage itself — the output-referred density of the
   known case falls to 82.5 pV/sqrt(Hz) at 100 GHz (-40 dB/dec, two poles), so
   the tail above 300 GHz contributes under 1e-6 of `sigma_v^2`. The lower
   edge excludes less than 1e-5 of `sigma_v^2` (plateau density 725.6
   nV/sqrt(Hz) times 1 MHz against the 6.27e-5 V² total). 1 MHz also stays
   above the flicker-corner region the method excludes. `NT = 1 ps` keeps the
   generated process white to 1/(2 NT) = 500 GHz, above the band top, so no
   folding error enters the band.
4. **Placement: one shunt current source at the delay cell's output node**,
   `Ieq <out> 0 dc=0 trnoise(IA 1p)`. There rather than in series with the
   input: the series-voltage form cannot coexist with a switching drive (the
   abort below) and its injection strength proved deck-context-dependent;
   the output node is where the DLL's tap signal lives and where the timing is
   read, the injection stays small-signal at the calibrated amplitude
   (millivolt-scale excursions on a 1.2 V rail), and one source per tap keeps
   a DLL deck (8+ cells) tractable.
5. **Amplitude by per-deck calibration, not by formula.** `trnoise`'s
   amplitude semantics (process rms; context-dependent delivered density; see
   Revision) make a fixed density formula unreliable. The method calibrates
   on the very deck that runs: a probe transient at `IA_probe = 1e-9 A`
   measures the delivered output rms `sigma_probe`, giving a first amplitude
   `IA_1 = IA_probe · sigma_v / sigma_probe`; one refinement run at `IA_1`
   measures the delivered rms again and rescales
   (`IA = IA_1 · sigma_v / sigma_refine`), correcting the residual
   non-linearity of the scaling (~7 % over the ~1000× first step, measured).
   The network is linear at these excursions (millivolt-scale on a 1.2 V
   rail), and the seeded runs verify the end-to-end result at the final
   amplitude.
6. **Slew rate and the timing figure.** `SR` comes from a separate
   **noiseless** transient at the same operating point and corner
   (dV/dt at the crossing, measured as 0.1 V between the 0.65 V and 0.55 V
   crossings of the same edge; deterministic — edges 2 and 3 of the same run
   agree to 10 digits). The known case's expected timing spread is

   `sigma_t = sigma_v / SR`.

   This is a pointwise identity: each crossing samples the instantaneous
   output noise divided by the instantaneous slope, so it holds whether or not
   the noise is correlated from edge to edge; correlation only widens the
   estimator's confidence interval, which the tolerance below accounts for.

## The edge-drive limitation (form-specific, measured both ways)

`trnoise` combined with a non-DC independent source **aborts the ngspice
transient at the first edge when the noise source is the series-voltage
form** — klt documents it (`timestep_too_small` diagnostic, "known ngspice
limitation"), and the bench reproduces it on ngspice-47 at mos_tt/27 °C:

> ngspice aborted the transient: timestep too small at time = 2.5e-10 s
> (trouble with node "vdd#branch"); no results exist past the abort
> (engine log: doAnalyses: TRAN: Timestep too small; time = 2.5e-10,
> timestep = 1.25e-24: trouble with node "vdd#branch").

The same stage with the **shunt-current** equivalent (`Ieq out 0 dc=0
trnoise(...)`) and the same PULSE drive **runs to completion** (the bench's
edge runs do it 8 times with calibrated amplitude). So the limitation is
form-specific: a DLL jitter deck must not use series-voltage `trnoise`
equivalents anywhere in a switched circuit; the shunt-current form is the one
this record's method uses. The bench re-checks the abort every run; if it
disappears, the bench fails loudly and this record re-opens.

## The seed story (what "seeds recorded" means on this toolchain)

The spec asks for ">= 8 independent seeds per corner; seed values recorded".
On klt 0.9.2.dev1029 + ngspice-47 **no mechanism pins or reports the RNG seed
governing a `trnoise` stream**; three were probed empirically before this
record was written:

1. `monte_carlo.seed` — klt's own `environment.transient_noise.unseeded_sources_note`
   states "trnoise()/trrandom() sources are not governed by monte_carlo.seed
   (ngspice seeds them from the process id)". Confirmed: re-running an
   identical request redraws the noise.
2. `options.ngspice_options` — `seed` is not in klt's `NGSPICE_SOLVER_OPTIONS`
   allowlist, so a request cannot emit `.options seed=N`.
3. A deck-body `.options seed=N` — the card passes through the `.include`d
   body, but **ngspice-47 does not honor it for the transient-noise
   generator**: three runs with identical `.options seed=42` produced three
   different noise waveforms (point samples at fixed times). A control-block
   `rndseed` command does not exist in ngspice-47 ("no such command").

Filed as [klayout-tools#5772](https://github.com/2AMLogic/klayout-tools/issues/5772).
Consequence for row 6: **independence is real, seed values are not
recordable.** A campaign runs >= 8 sequential fresh-process `klt sim`
invocations on one host (sequential processes cannot share a pid, closing the
shared-stream caveat klt's note raises for parallel batch jobs), reports the
per-run figures, and states beside them that the streams are pid-seeded and
unreproducible. No jitter result may claim recorded seed values on this
toolchain.

## Known case: expected values and criteria, fixed before the runs

The case: one minimum-size `sg13_lv_*` inverter (w = 0.15 u, l = 0.13 u,
`Cl` = 2 fF, Vdd = 1.2 V) at **mos_tt / 1.20 V / 27 °C** (the 1.2 V comes
from the deck's `Vdd` card; the corner descriptor pins process and
temperature only), DC-biased at its
switching threshold. Derivation values below were measured before this record
was committed and are re-derived by every `sim/noise-method/run.sh`
invocation (the analyses involved are deterministic; the bench fails if a
re-derivation drifts beyond the tolerances in the last column). The
`sigma_v`-derived rows carry the values amended by the derivation-deck fix
(Amendment below); `vth` and the OP output level are monitor-independent and
stand as first measured (`vth` from a `.dc` sweep, where `Cm` blocks DC;
`op_out` re-measured 0.600319 V on the monitored control deck, identical to
its unmonitored value). `SR` is **not** monitor-independent: measured on a
monitored copy of `nm_sr.spice` (deck and request identical to the bench's,
`Cm out m 0.1p` / `Rm m 0 1Meg` appended and nothing else changed;
mos_tt/27 °C, klt 0.9.2.dev1029 / ngspice-47; verification probe run outside
the repo, so no stamp carries it), the falling-edge slew rate drops to
3.076923e10 V/s on falling edge 2 and 3.086420e10 V/s on edge 3, against
the unmonitored 3.115265e10 V/s — −1.23 %/−0.93 %, outside the ±1 %
tolerance this table assigns `SR` — while the 0.605→0.595 V crossing slope
is unchanged (3.125000e10 V/s). `SR` therefore stays on its unmonitored
deck, and the `sigma_t` target combines a monitored `sigma_v` with an
unmonitored `SR`; that inconsistency is bounded at ~1 % of the target and is
absorbed into the finding reported in the Outcome (arithmetic, not a
measurement: a consistently-monitored `SR` would move the target to
2.232–2.239e-13 s and the pooled verdict from −39.9 % to −40.5 %…−40.7 % —
same direction, same magnitude).

| quantity | value | source | reproduction tolerance |
|---|---|---|---|
| switching threshold `vth` | 0.570258 V | `.dc` sweep, `v(out)=0.6` | ±0.1 % |
| OP output level | 0.600319 V | control transient, `AVG v(out)` | ±0.1 % |
| `sigma_v` (onoise, 1 MHz–300 GHz) | 6.889353e-3 V | `.noise` band integral, monitored deck | ±1 % |
| inoise band integral | 4.527237e-3 V | `.noise` band integral, monitored deck | ±1 % |
| density, 10 MHz / 1 GHz / 100 GHz | 578.3 n / 78.1 n / 830.2 pV/sqrt(Hz) | `.noise` spot, monitored deck | ±1 % |
| slew rate `SR` | 3.115265e10 V/s | noiseless edge transient, unmonitored deck (`nm_sr.spice`), 0.65→0.55 V crossings, falling edges 2 and 3 (identical) | ±1 % |
| **expected timing spread `sigma_t`** | **2.211482e-13 s (221.15 fs)** | `sigma_v / SR` (monitored / unmonitored decks, see above) | derived |
| control monitor rms (no source) | ≈ 0 (floor 6.8e-14 V) | `RMS(v(m))`, 90 ns | ≤ 1e-12 V |

**Validation criteria (fixed before the runs; the first formulation's run
failed the first of them, which drove the Revision above):**

- **`sigma_v` (8 seeded runs, DC-biased deck at the calibrated `IA`):** the
  **mean of the 8 runs within ±10 %** of 6.889353e-3 V (target value amended
  2026-11-15 with the derivation-deck fix, see the Amendment below; the ±10 %
  clause and its basis are unchanged). Per-run values are
  reported (not graded): each 85 ns window holds only ~5 independent
  correlation times of the process (~8 ns), so a single run's rms scatters
  by several percent regardless of the method — measured ±4.5-6 % across
  stamps — and a per-run bound would grade that scatter, not the method.
  The basis for the mean bound: the calibration averages two refinement
  readings (~±4 % calibration uncertainty) and the 8-run mean tightens the
  scatter further (~±2 %); 10 % leaves margin while still catching a wrong
  target or a broken scaling. (Amendment: the first formulation graded each
  run at ±10 %; the first seeded sets failed that clause on scatter alone —
  runs at −14 % and +10 % of target with a sound mean — and the clause was
  replaced before the final validated run. The tolerance has not moved since;
  only the target value has, with the derivation-deck fix.) One property of
  the target kept visible here rather than only in the Amendment's honesty
  note: the target is the monitored circuit's output rms noise, `Rm`'s
  Johnson noise included — a share no transient reproduces (an ngspice
  transient contains only declared sources) — and the calibration absorbs it
  by construction when it sizes `IA` against the same measured target.
- **`sigma_t` (8 seeded runs, PULSE-driven deck at the same `IA`):** per run,
  the rms of the 45 crossing-time errors against the deterministic grid;
  the **pooled** rms across the 8 runs within **±25 %** of 2.211482e-13 s
  (amended with the `sigma_v` target, see the Amendment below),
  per-run values reported individually. The basis: the stage's ~8 ns noise
  correlation time makes edges within a run correlated (~12 independent
  windows per run, ~95 pooled), so the pooled estimator's relative standard
  deviation is ~7 %; 25 % leaves over 3× margin. Per-run scatter is expected
  and reported, not graded.
- **Seed count:** 8 independent runs per set (fresh process each, sequential
  on one host; seed values not recordable — see the seed story).
- **Run lengths:** each sigma transient 90 ns and each edge transient 95 ns
  (trnoise step `NT = 1 ps`; sigma estimator window 5–90 ns; 45 falling edges
  per edge run at a 2 ns period).
- **Estimators:** per run, `sigma = RMS(v(m))` on the AC-coupled monitor node
  (0.1 pF / 1 MOhm; high-pass 1.6 kHz; the monitor is part of the derivation
  deck too, so target and estimator are the same circuit — see the Amendment
  below) from one plain `.meas tran` RMS card — no subtractive estimator, so
  ngspice's 6-digit measurement print carries full precision at the
  millivolt scale (a subtractive `sqrt(RMS² − AVG²)` on the output node is
  print-limited and blind below ~1 mV); `sigma_t = sqrt(mean((t_i -
  t_det_i)^2))` with `t_i` from plain `.meas tran WHEN v(out)=0.65` cards and
  `t_det_i = 0.2n + (i-1)·2n + dt65`, `dt65` taken from the SR derivation.
  No hand-rolled waveform arithmetic.
- The 8 run outputs of each set must additionally be pairwise distinct (two
  identical results would mean a shared noise stream — the pid caveat).

## Amendment (2026-11-15, after the first validated stamp — derivation deck made identical to the estimator decks)

The first validated stamp (`20261115T004032Z`) derived `sigma_v` on an
**unmonitored** deck (`nm_noise.spice` carried `Cl` only) while the seeded
runs were graded on **monitored** decks (`Cm out m 0.1p` / `Rm m 0 1Meg`
appended), on the stated ground that the monitor loads the output "well under
0.1 % across the band". That ground was false, measured false with one
single-corner `.noise` probe (ngspice-47, mos_tt/27 °C, deck otherwise
byte-identical):

| | unmonitored (original target) | monitored | Δ |
|---|---|---|---|
| `sigma_v` (1 MHz–300 GHz) | 7.916701e-3 V | 6.889353e-3 V | −13.0 % |
| density, 10 MHz | 725.6 nV/√Hz | 578.3 nV/√Hz | −20.3 % |
| density, 1 GHz | 79.2 nV/√Hz | 78.1 nV/√Hz | −1.3 % |

In band the monitor branch is ≈ `Rm` = 1 MΩ resistive (`|1/ωCm|` ≈ 17 kΩ at
90 MHz ≪ `Rm`), not 0.1 pF of added capacitance, and the stage's own output
resistance at the operating point is of the same order — hence tens of
percent, not 0.1 %. Since the `sigma_v` target was derived on one circuit and
delivered on another, target and measurement were not the same circuit; the
calibration hid this (the equivalent is sized until the estimator reads the
target), but a future row-6 deck attaching this monitor on the strength of
the 0.1 % claim would silently perturb the node it measures.

Fix: `nm_noise.spice` now carries the same monitor as the sigma/edge/control
decks, and every `sigma_v`-derived value in this record is re-measured on
that monitored circuit (the tables and criteria above carry the amended
values; the original unmonitored numbers are preserved in this section and in
stamp `20261115T004032Z`, kept as evidence). The control run reads `v(out)`
directly again (`AVG v(out)` as the `op_out` derivation quantity, graded at
±0.1 %), so the OP-level row states what the bench actually checks. The
`sigma_t` criterion's form and tolerance are unchanged; only its target moves
with `sigma_v` (to 2.211482e-13 s), and the finding's direction is untouched
— re-measured in the Outcome stamp below.

Noted for honesty: `Rm`'s Johnson noise enters the monitored `.noise` target
(an ngspice `.noise` analysis sums resistor noise) but has no transient
counterpart (an ngspice transient carries only declared noise sources), so
the calibration absorbs that share by construction when it sizes `IA` against
the same measured target. It is part of the defined quantity — the monitored
circuit's output rms noise — not an unmodelled error.

## Outcome (2026-11-15, `sim/noise-method/results/20261115T041503Z/`)

Stamp `20261115T041503Z` (17 local `klt sim` runs: 4 deterministic derivation,
1 abort probe, 3 calibration, 8 + 8 seeded). Verdict: **the `sigma_v` criteria
PASS; the `sigma_t` criterion FAILS, and that failure is the record's finding.**

- **The noise machinery delivers the derived target.** With the iterated
  calibration the 8 seeded DC-biased runs average 6.916399e-3 V — **+0.39 %**
  against the `.noise` target 6.889353e-3 V measured on the monitored deck,
  inside ±10 % (per-run values −6.4 % to +4.1 %, reported in the stamp; the
  scatter is the window statistic, see Revision 4). Control run 6.8e-14 V ≈ 0;
  the 8 streams are pairwise distinct; the abort probe reproduced the
  `timestep_too_small` diagnostic (quoted above, at t = 2e-10 s).
- **The derived timing figure does not survive a switched stage.** The 8
  seeded PULSE-driven edge runs measure `sigma_t` = 1.25–1.43e-13 s per run,
  pooled 1.328167e-13 s over 360 edges — **39.9 % below** the derived
  `sigma_v / SR` = 2.211482e-13 s, far outside the ±25 % criterion, and
  tightly clustered (8/8 runs at −35.2 % to −43.6 %): a systematic deficit,
  not scatter. The static slope measured exactly at the crossing (0.595–0.605 V)
  is 3.125e10 V/s — within 0.3 % of the 0.55→0.65 V figure — so the slew
  rate is not the cause. The leading explanation: the `.noise` derivation
  integrates the noise of the *statically biased* stage, whose low-frequency
  wander accumulates indefinitely; the PULSE-driven stage spends most of each
  period at the rails, where its output resistance collapses (~picosecond
  decay) and that accumulated wander is reset before each crossing — the
  crossing samples only what the last transition window rebuilt. The known
  case measures that switched/static ratio at **≈ 0.60**.
- **What this means for row 6.** The −40 % deficit bounds how **this
  equivalent — its amplitude calibrated statically and then transplanted onto
  a switched deck — behaves**: the derived `sigma_v / SR` figure over-predicts
  the edge timing spread the calibrated source delivers on a PULSE-driven deck
  by ~1.7× on this bench. It does **not** establish that a real switching
  stage's jitter is 1.7× smaller than `sigma_v / SR`. An ngspice transient
  contains only the declared `trnoise` sources (the OSDI section above), so no
  run in this bench exhibits what a switching delay stage actually exhibits: a
  real stage's device noise is itself modulated with the operating point — it
  collapses at the rails along with `r_out`, the very mechanism invoked above —
  so the deficit is at least as consistent with the static calibration
  over-sizing the equivalent for a switched deck as with `sigma_v / SR` being
  conservative about real jitter, and this bench cannot separate the two. No
  row-6 jitter figure may claim the ratio as headroom. Conversely the
  shunt-current equivalent **can** ride a PULSE-driven deck (the edge runs do
  it 8 times), so row 6's deck is not forced into the derived figure: it can
  measure edge jitter directly on the switched loop and use `sigma_v / SR` as
  the static reference the result is reported against.
- **Seeds:** 8 independent pid-seeded runs per set, streams pairwise
  distinct; seed values not recordable ([klayout-tools#5772](https://github.com/2AMLogic/klayout-tools/issues/5772)).
- Earlier stamps kept as evidence: `20261114T233835Z` (the first
  formulation's falsified run: every seeded transient measured zero noise at
  the density-derived amplitude), `20261115T000238Z` (the per-run ±10 %
  clause failing on window scatter with a sound mean, which drove the
  criteria amendment), and `20261115T004032Z` (the first validated stamp,
  graded against the unmonitored-derivation target superseded by the
  Amendment above: +1.87 % `sigma_v` mean, pooled `sigma_t` −42.6 % — same
  finding, different target).

The record stays `proposed`. Row 6 remains `blocked` in `sim/bench-rows.json`
until a DLL jitter deck exists.

## Amendment (2026-12-07, wording correction — method item 5 says one refinement run; the calibration averages two)

**This is a wording correction to the record, not a method change.** The
numerical method, the bench and every recorded result stand as they were; the
Decision text above is left as written, including the sentence corrected here.
Raised as #363 — the spec-side half of #250, whose report-side half PR #360
fixed in the generated `record.md` (its Method paragraph no longer states a
run count and defers to the Injection calibration section, which reports the
two-reading mean).

Method item 5 ("Amplitude by per-deck calibration", under The equivalent)
says that after the probe fixes `IA_1`, "one refinement run at `IA_1` measures
the delivered rms again and rescales (`IA = IA_1 · sigma_v / sigma_refine`)".
That is the one statement in this record that still describes a single
refinement run. It predates **Revision item 4**, which found that single-window
readings of this process scatter by several percent and therefore made the
calibration average **two** refinement readings. Item 5 is to be read under
Revision item 4: its "one refinement run" is the two-reading mean.

What the bench does, and what item 5 means:

- After the probe fixes `IA_1`, `sim/noise-method/run.sh` stages the sigma deck
  once at `IA_1` and submits it twice, as `sigma-refine1` and `sigma-refine2`
  (two fresh pid-seeded streams at the same amplitude).
- `sim/noise-method/summarize.py` (`refinement_mean`) takes the mean of the two
  runs' `vmrms` as `sigma_refine`, and the final amplitude is
  `IA = IA_1 · sigma_v / sigma_refine` with **that mean** in the denominator.
- Both validated stamps carry the pair. At `20261115T041503Z` the two readings
  at `IA_1 = 1.015449e-06 A` are 7.032760e-03 V and 6.341570e-03 V, 10.9 %
  apart (mean 6.687165e-03 V); at `20261115T004032Z`, at `IA_1 = 1.131573e-06 A`,
  7.131810e-03 V and 7.619750e-03 V, 6.8 % apart (mean 7.375780e-03 V); both spreads are the readings'
  difference relative to the smaller reading. The
  same two-reading mean is what the `sigma_v` criterion above relies on when
  it bounds the calibration uncertainty at ~±4 % ("the calibration averages
  two refinement readings").

Why the wording matters: row 6 is a jitter result, and every jitter number
states the method that produced it. Every seeded-run figure the record reports
as a validated result (the `sigma_v` means and `sigma_t` values of
`20261115T004032Z` and `20261115T041503Z`) was taken at an `IA` fixed by the
two-reading calibration, and no validated stamp was produced by a single
refinement reading. The earlier evidence stamps were not: `20261114T233835Z`
ran at a density-derived amplitude and `20261115T000238Z` at a probe-only `IA`
with no refinement run; the record keeps them as falsified/superseded
evidence. A reader or agent reproducing row 6 from item 5 as written
would build a one-refinement-run bench, whose amplitude carries the
single-reading scatter instead of removing it — by arithmetic on the recorded
readings, a one-reading `IA` sits −4.9 % or +5.4 % from the recorded `IA` at
`20261115T041503Z` (+3.4 % / −3.2 % at `20261115T004032Z`). The two procedures
are not interchangeable. The archived `record.md` Method paragraph at
`20261115T004032Z` and `20261115T041503Z` still says "one refinement run": it
is append-only evidence and stays as written
(`sim/harness/tests/test_noise_summarize.py` pins that case).

