# Supervisor near-lock false reset at 0.8, 1.0 and 1.2 GHz over ss, tt and ff

**The false-reset interval is present at every frequency and corner tested, and it widens as a fraction of T with frequency at all three corners.** With ideal taps, 30 ps edges and a 0.004 T TAPN phase step, RST is held high from entry to release over:

| Corner | 0.8 GHz (T = 1.25 ns) | 1 GHz (T = 1 ns) | 1.2 GHz (T = 0.8333 ns) | Width in T, 0.8 / 1.0 / 1.2 GHz |
|---|---|---|---|---|
| ss / 1.080 V / 125 °C | (0.872, 0.876] to (0.960, 0.964] | (0.844, 0.848] to (0.952, 0.956] | (0.828, 0.832] to (0.944, 0.948] | 0.088 / 0.108 / 0.116 |
| tt / 1.200 V / 27 °C | (0.920, 0.924] to (0.976, 0.980] | (0.900, 0.904] to (0.968, 0.972] | (0.880, 0.884] to (0.964, 0.968] | 0.056 / 0.068 / 0.084 |
| ff / 1.320 V / −40 °C | (0.948, 0.952] to (0.984, 0.988] | (0.932, 0.936] to (0.980, 0.984] | (0.920, 0.924] to (0.976, 0.980] | 0.036 / 0.048 / 0.056 |

Entry is the bracket of the first phase at which RST settled high; release the bracket at which it settled low again. RST was high at every sampled phase between the two and low at every sampled phase from 0.752 T up to entry and from release to 1.000 T. The 1.8 T over-delay control asserted RST in all nine sweeps; the time-out pulse `pt` never exceeded 2.2 mV. All values are schematic simulations of the committed supervisor export (SHA-256 `567be887…`, `main` @ `1cb98a1`), nominal devices, no mismatch, 2 ps step. They are simulated, never measured, and grade no row. [Bands](bands.json) · [Per-phase tables](tables.md) · [Envelopes](#provenance)

## Method

The ordered sweep of [0023](../../../../spec/decisions/0023-supervisor-near-lock-bound.md): TAPN at d and TAPH at d/2 move together, both copies of a REF with 50 % duty and 30 ps linear edges, high time 0.5 T. d/T runs 0.752, 0.756, …, 1.000 (63 phases; 0.800 T is a grid point) and then 1.8 T. The step is 0.004 T (5, 4 and 3.33 ps at 0.8, 1.0 and 1.2 GHz), finer than the 0.005 T of the archived 1 GHz ss sweep. Fourteen cycles share the first plateau and ten every other; each window is two cycles, beginning eleven cycles into the first plateau and seven into every other, after the ss power-up release. The unit-amplitude PWLs are scaled by `v(vdd)` through B-sources as in `decks/sup_body.spice`. At ss this gives the 1.080 V amplitude used in the archived PWL. The 0.6 V source drives VCTRL through 20 kΩ with 0.05 pF at the node and EN rises at 3 ns, as in #211.

**Bridge to the archived ss 1 GHz sweep.** The new sweep brackets entry at (0.844, 0.848] T and release at (0.952, 0.956] T. The archived sweep brackets them at (0.840, 0.845] T and (0.950, 0.955] T. The brackets overlap at both transitions, so the runs are consistent at their respective 0.004 T and 0.005 T grid resolutions. The archived 0.955 T release sample used 478 ps of TAPH delay against the specified 477.5 ps. Its release bracket applies to that deck as simulated. At 0.900 T both sweeps show RST, `a_up`, `b_up` and `a_dn_n` high. [Archived stimulus timing qualification](../20261210T201000Z-near-lock/record.md#reproduction-and-limits)

## Apertures behind the brackets

With the half-delay stimulus the TAPH fall leads REF rise by (T − d)/2 at entry, and the TAPN rise leads REF rise by T − d at release. Those leads are the sampler apertures of 0023's fixed-aperture model, read at each bracket edge:

| Corner | TAPH fall lead at entry (ps), 0.8 / 1.0 / 1.2 GHz | TAPN rise lead at release (ps), 0.8 / 1.0 / 1.2 GHz |
|---|---|---|
| ss | 80 → 77.5 / 78 → 76 / 71.7 → 70 | 50 → 45 / 48 → 44 / 46.7 → 43.3 |
| tt | 50 → 47.5 / 50 → 48 / 50 → 48.3 | 30 → 25 / 32 → 28 / 30 → 26.7 |
| ff | 32.5 → 30 / 34 → 32 / 33.3 → 31.7 | 20 → 15 / 20 → 16 / 20 → 16.7 |

The apertures are close to fixed in picoseconds at each corner, so the band, which is 2·(TAPH lead) − (TAPN lead) wide, keeps its picosecond width (ss 110 / 108 / 97 ps, tt 70 / 68 / 70 ps, ff 45 / 48 / 47 ps) while growing as a fraction of T with frequency, as the model predicts. The ss entry aperture narrows by about 8 ps from 0.8 to 1.2 GHz, so the model's fixed-aperture assumption is approximate at ss, not exact. The 0023 arithmetic that scaled only the ss 1 GHz apertures (entry about 0.872–0.876 T at 0.8 GHz and 0.808–0.814 T at 1.2 GHz) gave the right 0.8 GHz entry and an entry 0.02 T too low at 1.2 GHz; the tt and ff bands were not predicted at all.

For a simulated release in (a, b] T, the remaining gap to one period is [1 − b, 1 − a) T. The ratios divide the sampled ss width by the tt or ff width at the same frequency.

| REF (GHz) | ss gap (T) | tt gap (T) | ff gap (T) | ss/tt width | ss/ff width |
|---:|---|---|---|---:|---:|
| 0.8 | [0.036, 0.040) | [0.020, 0.024) | [0.012, 0.016) | 1.57 | 2.44 |
| 1.0 | [0.044, 0.048) | [0.028, 0.032) | [0.016, 0.020) | 1.59 | 2.25 |
| 1.2 | [0.052, 0.056) | [0.032, 0.036) | [0.020, 0.024) | 1.38 | 2.07 |

## The #195 checks at 0.8, 1.0 and 1.2 GHz

The bench of `decks/sup_body.spice` with every time restated in units of T, one transient per corner: 0.8 T with EN rising at 3 T, 1.8 T from 25 T to 50 T, then 0.8 T with the loop model at the low rail. The gates are the committed 1 GHz tt limits restated in units of T; they are smoke gates, not spec numbers. The six checks are derived from the half-rail crossing series of RST, REFM and the time-out output, because a `.meas when v(rst)=<value>` card cannot follow `corners.supply_v`. [Checks](checks.json)

| Check | Gate (T) | 0.8 GHz ss / tt / ff (ns) | 1.2 GHz ss / tt / ff (ns) |
|---|---|---|---|
| 0.8 T release `t_release0` | 3.1–6 | 4.587 / 4.316 / 4.150 pass | 3.305 / 3.038 / 2.874 pass |
| intended 1.8 T fault `t_over` | 25–28.5 | 32.534 / 32.302 / 32.168 pass | 21.912 / 21.676 / 21.542 pass |
| return to 0.8 T `t_release_over` | 50–55 | 64.416 / 63.951 / 63.680 pass | 43.467 / 42.911 / 42.638 pass |
| rail time-out `t_timeout` | 66–90 | 99.764 / 95.427 / 92.578 pass | 72.052 / 67.301 / 65.285 pass |
| power-up release-to-REFM delay `d_mask0` | 0.3–2 | 1.146 / 1.384 / 1.533 pass | 0.553 / 0.787 / 0.934 pass |
| time-out release-to-REFM delay `d_mask_timeout` | 0.3–2 | 0.850 pass / 0.200 **fail** / 0.554 pass | 0.020 **fail** / 0.618 pass / 0.140 **fail** |

The 1 GHz tt control reproduces the six committed values to four digits (3.5492, 25.926, 51.3264, 78.5515, 1.0259 and 0.9508 ns). For `d_mask_timeout` the committed card triggers on the third RST fall. Its `td=78.6n` starts the search for the REFM target at that corner. The crossing reader takes the one TO rise after 50 T, the one RST pulse that follows it (`t_timeout` is its rise) and the first REFM rise after its fall, using half rail for every signal; a missing edge fails and an ambiguous sequence is flagged. In all nine traces that fall is the third. At tt and 1 GHz these crossings are at 78.62424 and 79.57508 ns, a delay of 0.95084 ns. The 1 GHz latency gate also passes at ss (0.351 ns) and ff (0.305 ns). [Committed tt control](../20261210T201400Z-smoke/record.md)

### First REF edge after the time-out reset

Decision 0008 requires the first REF rising edge after every supervisor reset to be masked. In each of the nine simulated traces, REFM rose between the first and second REF rises after the time-out release. The first edge therefore passed in all nine cases, including the six that passed the separate `d_mask_timeout` latency gate. [Mask requirement in 0008](../../../../spec/decisions/0008-false-lock-argument.md#start-up-requirement-on-the-not-yet-drawn-supervisor)

All times below are half-rail crossings in ns. RST and REFM come from the check envelopes. The REF times follow from each deck's ideal clock source, halfway up its 30 ps ramp, 15 ps after each rise starts. The REFM column lists every rise after RST release and before the second REF rise. [0.8 GHz envelope](checks-f0800.envelope.json) · [1.0 GHz envelope](checks-f1000.envelope.json) · [1.2 GHz envelope](checks-f1200.envelope.json) · [Clock sources](decks)

| GHz | Corner | RST release | First REF rise | REFM rises | Second REF rise |
|---:|---|---:|---:|---:|---:|
| 0.8 | ss | 99.88288 | 100.64000 | 100.73285 | 101.89000 |
| 0.8 | tt | 95.50028 | 95.64000 | 95.70008 | 96.89000 |
| 0.8 | ff | 92.62814 | 93.14000 | 93.18258 | 94.39000 |
| 1.0 | ss | 83.25699 | 83.51500 | 83.60786 | 84.51500 |
| 1.0 | tt | 78.62424 | 79.51500 | 79.57508 | 80.51500 |
| 1.0 | ff | 76.25269 | 76.51500 | 76.55758 | 77.51500 |
| 1.2 | ss | 72.17116 | 72.93164 | 72.19118, 73.02449 | 73.76497 |
| 1.2 | tt | 67.37391 | 67.93164 | 67.99172 | 68.76497 |
| 1.2 | ff | 65.33454 | 65.43164 | 65.47422 | 66.26497 |

At ss and 1.2 GHz, REFM also rose 20 ps after release while REF was already high. Its *next* rise, at 73.02449 ns, followed the first post-release REF rise. The time-out RST pulses were about 119 ps at ss, 73 ps at tt and 50 ps at ff. The internal cause of the masking failure remains open.

**What the checks do not say.** They are nine single transients at three corners with ideal taps. The VCTRL decay is one 1 ns time constant at every frequency, so the time-out's analog settling (about 12 ns at tt, 15 ns at ss) is a smaller share of T at 0.8 GHz and a larger one at 1.2 GHz; `t_timeout` stayed inside [66, 90] T at all nine with 2.5 ns to spare at ss 1.2 GHz. No negative control (mask removed) was run. The transient ends at 100 T, long enough for one time-out pulse.

## Provenance

Six `klt sim` requests over the batch backend, collected with `--attach` on 2026-12-27: sweeps [f0800](sweep-f0800.envelope.json), [f1000](sweep-f1000.envelope.json), [f1200](sweep-f1200.envelope.json) as jobs `klt-sim-02aadc328250`, `klt-sim-ba47f982ff57`, `klt-sim-5654b07b9b5c` (simlong, m6i.4xlarge spot, 42, 34 and 34 min per job) and checks [f0800](checks-f0800.envelope.json), [f1000](checks-f1000.envelope.json), [f1200](checks-f1200.envelope.json) as `klt-sim-d3d316e54bba`, `klt-sim-5278ccc1de8b`, `klt-sim-42bdfa7e6fc6`. Every unit returned `pass` with `nonconvergence` and `dc_homotopy_recovery` notices; none errored, so no unit is ungraded. ngspice 47 (binary `b53a1e33…`) on the fleet, runner klt 0.10.0 (`runner_compatibility: match`), PDK `ihp-sg13g2` with `cornerMOSlv.lib` `03d50584…` and OSDI `psp103` `2e4299c4…`, `psp103_nqs` `839b1644…`, `r3_cmc` `4fead17b…`, `mosvar` `25e64a37…`, as the envelopes staged them. Each unit's `artifacts/<case>/<corner>/corner.cir` is the elaborated deck and `ngspice.log` its log. The shared fleet budget refused the first five launches for 35 minutes (`batch_no_capacity`, [stderr](artifacts/simlong-refused/)); each request was then submitted on its own with `--wait-for-capacity 600`. The dispatch host's ngspice aborts with `illegal instruction`, so nothing ran locally. [Decks](decks) · [Requests](requests) · [Submit receipts](artifacts)

To regenerate with the installed models and collect (append-only; the directory must be new):

```bash
source sim/harness/env.sh
out=sim/supervisor-smoke/results/$(date -u +%Y%m%dT%H%M%SZ)-near-lock-f0
for f in 0.8 1.0 1.2; do
  python3 -I sim/supervisor-smoke/near_lock.py "$out" "$SG13G2_OSDI_DIR" --f0-ghz $f
  python3 -I sim/supervisor-smoke/checks.py stage "$out" --f0-ghz $f "$SG13G2_OSDI_DIR"
done
for stem in sweep-f0800 sweep-f1200 checks-f0800 checks-f1200 sweep-f1000 checks-f1000; do
  klt sim "$out/requests/$stem.request.json" --backend batch --submit-only --wait-for-capacity 600
done
klt sim "$out/requests/<stem>.request.json" --backend batch --attach <job id> \
    -o "$out/artifacts/<stem>" --report-out "$out/<stem>.envelope.json"
python3 -I sim/supervisor-smoke/near_lock_report.py "$out" > "$out/tables.md"
python3 -I sim/supervisor-smoke/near_lock_report.py "$out" --json > "$out/bands.json"
python3 -I sim/supervisor-smoke/checks.py facts "$out" > "$out/checks.json"
```

These are discrete tests with nominal devices and ideal tap drive. They bound nothing between samples, on a decreasing sweep, with mismatch, at other PVT, or on the loaded line. There, at 1 GHz, decision 0026 finds a stale sample at a sampled delay of about 0.752 T at tt. At ff, decision 0023 reports last passing samples at 0.786–0.790 T and first assertions at 0.807–0.809 T, which leaves 0.800 T itself unresolved. Real-tap acquisition at 0.8 and 1.2 f0 is #496.
