# sim/lock-detector-smoke

Smoke bench for the lock detector (`design/lock_detector.sch`, issue #54). One
typical-corner transient (mos_tt + res_typ + cap_typ, 1.2 V, 27 °C, 1 GHz), **one
unit**. It runs through the shared single-unit runner
`sim/harness/smoke-run.sh`, which is where the backend policy for one unit --
why it runs locally and why it is never widened into a corner or Monte Carlo
grid here -- is defined.

The stimulus is ideal (`decks/ld_body.spice`): TAPN is REF delayed by T plus an
error e, VCTRL an ideal source, LOCK loaded with 20 fF. REF and TAPN swing
between 0 and the live rail: `Vck` / `Vt0` / `Vt1` are unit-amplitude and
`Bref` / `Btapn` scale them by `v(vdd)` (the `sim/supervisor-smoke` mechanism,
issue #336), so a corner deck's `alter Vdd=` sets the clock high level.
VCTRL's 0.6 V common mode is not scaled. Timeline:

| ns | e | VCTRL | expected |
|---|---|---|---|
| 0-60 | +240 ps | quiet | LOCK stays 0 |
| 60-220 | 0 | ±15 mV, 50 MHz | LOCK stays 0 |
| 220-520 | 0 | quiet | LOCK rises within 192 cycles of 220 ns (64-cycle predicate + 128 lag) |
| 520-580 | +240 ps (60 cycles) | quiet | LOCK falls within 128 cycles |
| 580-800 | 0 | quiet | LOCK rises again |

```
design/netlist.sh && sim/lock-detector-smoke/run.sh
```

Writes `results/<UTC stamp>/` (decks, request, envelope, `record.md`; append-only).
Exit 0 pass, 3 missing prerequisite, 6 a gate failed or the run is NOT-RUN (the
record then quotes the backend/engine error verbatim). Takes several minutes.

Limits are smoke gates derived from row 12, not spec numbers; the `td=` values in
`requests/ld.request.json` follow the timeline above. In the committed record the
`lock_max_before_220n` row is in volts although the column header says seconds
(the shared summariser has one unit column). Results are simulated, never
measured.

What it does **not** show: the width of the delay window (e = 0 accepted and
e = +240 ps rejected only; the window is swept separately, see "Phase window with
the 100 ps input edge" below), rejection of a harmonic lock, the 5 mV threshold, or
any other corner or frequency.
No negative control (e.g. window forced open) was run.

## Evidence currency and the ss probe (issue #145)

`results/20261205T083806Z/` is the record on the **current bench body**, the
**three-stage device-level `edgedet`** (`XMPD1..XMND3`, 0.16 µm devices, PR
#141) with the clocks scaled to the rail (issue #336, below), and passes all
five gates with its predecessor's values; its provenance section states the
commit and the chain. That predecessor, `results/20261115T184954Z/`, is the same
design on the body with hard-coded 1.20 V clocks, which at tt is the same
stimulus, and is superseded for the bench source. The two earlier records
(`20261105T091102Z`, `20261114T091558Z`) pre-date the three-stage chain and are
superseded for it.

The ss corner is covered by a **probe, not a graded result**:
`results/20261115T185846Z-probe/` runs the same stimulus at ss / 1.080 V / 125 °C
plus a tt control unit, graded on crossing counts (corner-portable; no `td=`
re-derivation), and **measures a failure**: `vmov_cmp` never asserts `still` at
ss, so `bad` holds, the counter stays cleared, and LOCK never rises. That probe
drove REF and TAPN at a hard-coded 1.20 V, 120 mV above the ss rail; the
corner-scaled rerun below leaves its finding unchanged. See that directory's
`record.md` for method and attribution, and `design/NOTES.md`
"Not met / not established" for the summary.

`results/20261121T004307Z-dcprobe/` (issue #189) is the follow-up **DC probe**
of that failure: a settled `.dc` sweep of VCTRL through the standalone
`vmov_cmp` at the reduced-set corners. Simulated: the `STILL=1` quiet window is
[0, 0.477) V at ss (the smoke's 0.585–0.615 V band is outside it — the failure
is static common-mode bias, not ripple or settling), [0, 0.6125) V at tt
(12.5 mV above the nominal 0.600 V) and [0, 0.8523) V at ff. See that
directory's `record.md`. The isolated one-shot/latch set path the ss probe
left unexercised is covered by `sim/edgedet-srlatch-ss/` (it works at ss).

## Evidence currency after the `vmov_cmp` remedy (issue #196, decision 0019)

The three records above describe the **previous** `vmov_cmp` (width trim + inverter trip). Against the replica-referenced
sensor of [decision 0019](../../spec/decisions/0019-vmov-cmp-replica-threshold.md), the current records are:

*Numbering note.* This decision was numbered 0017 when the evidence below was produced; `main` then took 0017 for
the row-4 Monte Carlo record, so it became 0018, and PR #211's `win_det` TAPH sampler record also proposes 0018, so
it is now 0019. The two `requests/vmov_dc.request.json` files (append-only evidence of what was submitted to the
batch fleet) keep their original "decision 0017" prose unedited; read it as 0019.
The `record.md` links were updated so they resolve.

*Tool-gap note.* The `vmov_dc` requests and decks (`requests/vmov_dc.request.json`, `decks/vmov_dc.spice`) keep their
submitted text citing 2AMLogic/klayout-tools#6997 as blocking tail-current reports. That issue was closed on
2026-11-23 (klayout-tools PR #7250), before these runs; the currents were simply not measured here.

- `results/20261124T023824Z-smoke/` -- the tt smoke bench on the regenerated netlist, batch backend (this host's local
  ngspice does not finish the 800 ns transient inside the request's 900 s timeout, so `run.sh`, which forces
  `--backend local`, was not used; the request is byte-identical): **PASS**, all five gates.
- `results/20261124T023824Z-probe/` repeats the #145 request. At ss, REF and both TAPN source
  pulses reach 1.20 V on a 1.08 V supply. With those overdriven clocks `LOCK` rises, falls
  and reacquires at 356.952 / 521.422 / 711.953 ns. At tt, with 1.20 V clocks and supply,
  the times are 353.076 / 521.102 / 710.077 ns. The envelope's `t_lock` measurement stores
  these times and directions in its `crossings` object. During the 60–220 ns ripple there
  are 15 `STILL` crossings at ss, 31 at tt and zero `LOCK` crossings at either corner.
- `results/20261124T025009Z-dcprobe/` shows quiet `STILL` high over 0–1.32 V for typical devices at tt/ss/ff.
  The DC record corrects its original inference of a 0.85 V cutoff. The archived movement
  test covers a 0.600 V baseline; the bias step probe below covers the candidate in-lock biases (#276).

  `results/20261124T023824Z-dcprobe/` is its first, errored submission (the `WHEN` transition cards found no transition)
  and is kept as evidence of that.
- The [step probe](results/20261124T024845Z-stepprobe/record.md) applies ±3, ±5 and ±8 mV steps about
  0.600 V with typical devices at tt/ss/ff. From 1 to 60 ns after edge onset, `STILL` stayed high
  at ±3 mV and dropped below 1 % of the rail at ±5 mV.
- The [`nand2_lv` transfer](results/20261205T150157Z-nand2trip/record.md) (#230) sweeps the gate that reads `sa`/`sb`,
  standalone, at tt/ss/ff (batch job `klt-sim-2d869579b99a`). With one input at the rail it trips at 49 % of the rail.
  With both inputs at one level, as the flags rest, it trips at 54.6–55.5 %, and the restored `STILL` flips 11.8 mV
  below the ss flag minimum (51.1 mV at tt, 61.5 mV at ff). #340 tracks the thin ss margin.
- The [bias step probe](results/20261205T145942Z-biasstep/record.md) (issue #276) repeats the step probe at
  0.600 V (control), 0.783, 0.850, 0.895 and 1.000 V on a 1–8 mV ladder, with a second copy of the sensor
  driving `XGN` under enabling inputs. In the same ladder position, 4 mV changes from partial at tt and held at ff
  to dropped at both from 0.783 V. The ss classes are unchanged. At tt the 3 mV steps swing partway
  from 0.850 V and produce a clear excursion at unloaded `good` on one edge at 0.895 V and three of four at 1.000 V. At 0.600 V itself the 4 mV edges already
  clear `good` to ground on one of four at tt and all four at ss. **Simulated on the pre-#340 `vmov_cmp`**
  (`main` @ `b0f5060`, deck `sha256:7182f426…`): #340 later changed the sense/replica widths and the `STILL`
  output stage; the [repeat on that interface](results/20261206T150748Z-biasstep-post340/record.md) (issue #346)
  is in the #340 list below. The 1 mV grid reports
  sampled edge classes. In the paired tt control below, repeating the 0.600 → 0.604 V step
  after the 5 and 8 mV steps lowered the pre-#340 `STILL` minimum from 29.9 % to 15.0 %
  of the rail (14.9 percentage points).
  The #276 archive retains its `make_probe.py --check` and `summarize.py --check` commands.
  For later runs, use the [bench-level bias-step verifier](#replaying-the-five-bias-step-probe).
  `results/20261205T150641Z-biasstep-kltmismatch/` keeps the refused first submission: the worker's
  `klt` 0.10.1 client against the fleet image's `klt` 0.9.0 runner.
- Issue #340 revises the `vmov_cmp` output interface (`MQPxR`/`MQPxS` 4 µm / 1 µm, `MQNxS` 1.73 µm / 0.5 µm, per-flag
  `inv_lv` buffers + 2-input CMOS NOR; shared `nand2_lv` untouched):
  [`20261205T155120Z-flagtrip`](results/20261205T155120Z-flagtrip/record.md) measures a common-mode restored-`STILL` trip of
  0.6260 / 0.5647 / 0.6918 V (52.2–52.4 % of rail) and a quiet margin at `sa_min_085` of **+147.2 / +116.2 / +184.3 mV
  (12.3 / 10.8 / 14.0 % of rail)** at tt / ss / ff;
  [`20261205T155120Z-dcprobe`](results/20261205T155120Z-dcprobe/record.md) confirms `STILL` at the exact rail over 0–1.32 V
  (`sa_min_085` = 0.7731 / 0.6809 / 0.8762 V);
  [`20261205T155120Z-stepprobe`](results/20261205T155120Z-stepprobe/record.md) preserves the ±3 mV / ±5 mV fast-step bracket
  at 0.600 V across tt / ss / ff; and [`20261205T155120Z-smoke`](results/20261205T155120Z-smoke/record.md) passes all five tt
  smoke gates (all ngspice 47, typical devices, no mismatch).
  The [paired tt order control](results/20261206T055237Z-step-order-tt/record.md) extends that 0.600 V
  ladder with 4 mV before and after the 5 and 8 mV steps.
  The [five-bias ladder on this sensor](results/20261206T150748Z-biasstep-post340/record.md) (issue #346; jobs
  `klt-sim-1a5eb1ab0df8`, `klt-sim-ac557614ebe6`, `klt-sim-9b9b3838acac`, `klt-sim-70a8c8f293a3`,
  `klt-sim-441600b3980d`) repeats the #276 decks on the committed netlist with the same stimulus, cards and corners.
  At 0.600 V, 1–3 mV hold and 4 mV drops at tt and ss while ff holds 4 mV; at 0.783 V, tt and ss hold 2 mV and drop
  at 3 mV while ff swings partial at 3 mV (93.5–95.5 % of the rail). At 0.850, 0.895 and 1.000 V all three
  reduced-set corners hold 2 mV and drop at 3 mV. Of the 360 position-matched edges, 52 change class against the pre-#340 probe and every change is a
  tightening. 220 clear unloaded `good`, every dropped edge among them; the four partial swings do not reach `XGN`.
  Its 0.600 V control reproduces the #340 step probe within 2.8e-07 V.
- Issue #320's [slow-ramp probe](results/20261205T162028Z-rampprobe/record.md) runs the full detector of that netlist with TAPN one
  period behind REF and `LOCK` acquired on a quiet 0.600 V baseline, then ramps VCTRL linearly for 300 cycles at 0, ±4 or ±6 mV per
  64 cycles. On the ±6 mV ramps the 64-cycle span is at least 5 mV from REF edge 353 to edge 610 (258 windows) and `LOCK` never
  falls at tt / ss / ff, in either polarity: no release, 129 ns past the 128-cycle deadline. The ramp delivers 0.64–0.82 mV to the
  OTA pair. At the same 0.600 V bias, [decision 0019](../../spec/decisions/0019-vmov-cmp-replica-threshold.md#cost-and-what-is-not-shown)
  estimates 1.42–1.90 mV at the OTA inputs for the #346 tt fast-step bracket (3 mV held, 4 mV dropped).
  Flat and ±4 mV release nothing. At ss on the rising ramp `STILL` sags to
  11.8 mV below the rail without moving `good`. Decks, requests, envelopes and `timings.json` come from `ramp_probe.py` here
  (`make`, `collect`, `evaluate`). `evaluate` never replaces a result: to replay an archived
  directory, pass that run's `--vbase` and `--cases` and a new `--output NAME`.

All are probes at the reduced-set corner points, not graded results (#323). Simulated, never measured.

### Replaying the five-bias step probe

Run the bench tool from the commit containing the archive. From the repository root,
these commands regenerate the decks, requests and every line in the record’s Tables section
in memory. They also check the simulated deck hashes and require successful envelopes,
corners and measurements. Each crossing card can record zero crossings or one complete
pulse (fall then rise for `STILL`, rise then fall for `badg`). Clipped, multiple or
truncated crossings fail replay with a diagnostic for the affected card.

```bash
bench=sim/lock-detector-smoke
runs="$bench/results"
baseline="$runs/20261205T145942Z-biasstep"
repeat="$runs/20261206T150748Z-biasstep-post340"

# #276 used the pre-#340 circuit.
(
  set -e
  netlist=$(mktemp)
  trap 'rm -f "$netlist"' EXIT
  git show b0f5060:design/netlist/lock_detector.spice > "$netlist"
  python3 -I "$bench/step_probe.py" "$baseline" --archive-format 276 --check \
    --reference "$runs/20261124T024845Z-stepprobe" --netlist "$netlist" \
    --sha256 5bb219ec885d7159f3b736f7d31b9fd43408bd1713161f5583974dbaebf9f627
)

# #346 used the revised circuit and compared every edge with #276.
python3 -I "$bench/step_probe.py" "$repeat" --archive-format 346 --check \
  --reference "$runs/20261205T155120Z-stepprobe" --compare "$baseline" \
  --netlist design/netlist/lock_detector.spice \
  --sha256 1ee0e3e6da1f4f9f94c22eff667975d307bca933349aa9bc46d785347508de36
```

For a new run, pass a fresh output directory, the single-centre reference archive, and the
netlist with its expected SHA-256. Omit `--archive-format` to generate new annotations.
The default action writes five decks and five requests. After collecting the envelopes, use
the same arguments with `--tables` to print the reduced-set tables for `record.md`, then use
`--check` to verify the saved archive. Pass `--compare DIR` to include an edge-by-edge
comparison with an earlier five-bias run.

### Replaying the tt smoke result on the batch fleet

The original smoke run used the batch fleet after local attempts failed to finish. To reproduce the batch submission from the
repository root, use the pinned PDK and OSDI installation described in `sim/README.md` and a
fleet-enabled `klt`. This stages the request with the local model paths and uses the archived deck.

```bash
(
  set -e
  source sim/harness/preflight.sh
  sim_preflight
  bench=sim/lock-detector-smoke
  out="$bench/results/$(date -u +%Y%m%dT%H%M%SZ)-smoke"
  sim_stage_inputs "$bench" "$out" requests
  # Historical replay: stage the archived body AND the archived input. The current
  # ld_body.spice scales the clock with the rail (`Bref`); the archived ld_1GHz.spice
  # still carries PULSE(0 1.2 ...), so a mismatched pair attributes the run to the wrong body.
  cp "$bench/results/20261124T023824Z-smoke/decks/ld_body.spice" "$out/decks/"
  cp "$bench/results/20261124T023824Z-smoke/decks/ld_1GHz.spice" "$out/decks/"
  for f in ld_body.spice ld_1GHz.spice; do
    cmp "$bench/results/20261124T023824Z-smoke/decks/$f" "$out/decks/$f"
  done
  rc=0
  sim_submit "$out" ld "$out/requests/ld.request.json" --backend batch --wait-for-capacity 600 || rc=$?
  python3 -I sim/harness/smoke_summarize.py "$out" "$rc" lock-detector-smoke ld
)
```

The batch image's runner was `klt` 0.9.0 on 2026-12-05 and on 2026-12-06 (the #346 submissions). The runner refuses a client of another
major.minor after the instance launches (exit 87, `batch_runner_version_mismatch`), and the worker's
provisioned `klt` was 0.10.1, so submit from a matching client: for example
`uvx --from "klayout-tools==0.9.*" klt sim …`, or put that environment's `bin` directory first on
`PATH` so `sim_submit` finds it (`results/20261205T150641Z-biasstep-kltmismatch/record.md`).

## Corner-scaled clocks (issue #336)

Until #336 the body drove REF and TAPN with `PULSE(0 1.2 ...)`, so an ss run of
this bench overdrove its clock inputs by 120 mV, and an ff run would have
under-driven them. `results/20261205T080832Z-probe/` runs the corrected body at
the reduced-set corners (tt / ss / ff) with a clock-level gate, the high level
of REF and of TAPN minus the live rail (0 V ± 1 mV), and, as negative control,
the archived #145 deck (`results/20261115T185846Z-probe/decks/probe.spice`)
under the same gate. The control fails at ss (+0.120 V) and ff (−0.120 V) and
passes at tt; the corrected deck passes 3 / 3. A probe, not a graded result;
simulated, never measured. See that directory's `record.md`.

- **tt is unchanged**: all 2,267 crossing times equal the #145 probe's tt unit,
  and `results/20261205T083806Z/` passes the five smoke gates.
- **ss** (this #336 run uses the **old inverter reader** and rail-scaled 1.08 V clocks): the overdrive had made the input chain about 10 ps faster and nothing
  else. With the clocks at 1.08 V `still` still never asserts and LOCK never
  rises, so no ss `LOCK` timing was ever optimistic: none exists *for the old inverter reader*.
- **ff**, the first transient of this bench there: `still` never drops through
  the ±15 mV ripple, so LOCK rises at 189.550 ns, inside the 60-220 ns window
  where the bench expects it to stay 0. A threshold question for #276 / #320 /
  #323; recorded, not fixed.

### Slow-corner results by sensor and clock voltage

| run | sensor | ss clock high level | ss LOCK crossings |
|---|---|---|---|
| `20261205T080832Z-probe` (#336, main) | old inverter reader | rail-scaled, 1.08 V | none |
| `20261124T023824Z-probe` (#196, this PR) | replica reader (decision 0019) | fixed 1.20 V on a 1.08 V rail (overdriven) | 3: 356.952 / 521.422 / 711.953 ns |

Both are preserved. The replica sensor's three ss crossings belong to the overdriven-clock case only. The #336 rerun used
the old reader, so it does not establish the direction or size of the timing change for the replica sensor. The
corrected-clock ss timing for the replica sensor is **unverified**. The archived comparison stays relevant because
#196 asks for the original #145 stimulus. The issue #320 probe above observes its ss assertion (132.961 ns on a quiet
baseline); ss release and re-acquisition remain unverified.

## Slow-ramp repair (issue #539, decision 0031)

The movement sensor, its filter and the count (now 64) changed. Three records, all
full-detector `klt sim` batch runs, diagnostic only (the first two at the reduced set):

- `results/*-rampfix/`: the five #320 ramp stimuli (`ramp_probe.py`) and the isolated
  ±3 mV steps (`hold_probe.py`). The steps hold after acquisition in 18 of 18 units; 16 of 18 pass
  overall, because `up_0895` and `dn_0895` at ff start with `LOCK` high before any qualifying window.
  That start-up behaviour is left to row 12's start-state grading in the row 8 runs.
- `results/*-ramp0895/`: the ±6 mV ramps repeated at 0.895 V, which records the
  remaining bias dependence.
- `results/*-smoke-batch/`: the `run.sh` smoke deck on the batch fleet. It covers the single nominal
  tt corner only, not the reduced set.

Earlier records, and the timings quoted from them above, belong to the previous circuit.

## Bias-flat threshold (issue #542, decision 0035)

The sensor's sinks are cascoded and each reader is followed by a replica-balanced stage, so the
movement threshold is the resistor drop and no longer rises with VCTRL. Two records, both
`klt sim` batch runs at the reduced set, diagnostic only:

- `results/20270101T091721Z-ramp0895-baseline/`: the ±6 mV ramps at 0.895 V on the export `main`
  carried before the change. Four of six units miss, as in `…-ramp0895`.
- `results/20270101T095717Z-biasflat/`: the changed detector. `thr/` is the trip threshold
  against VCTRL for the earlier and the changed sensor (`thr_probe.py`), `ramp0600/` and
  `ramp0895/` the five ramp stimuli at each bias (`ramp_probe.py`), `hold/` the isolated ±3 mV
  steps (`hold_probe.py`). The trip point moves by 2.3 to 3.5 % from 0.600 to 1.000 V (factor 1.32
  to 1.40 before); 30 of 30 ramp and control units and 18 of 18 step units pass. The smallest
  margins are 0.22 mV of hold (ss, 0.600 V), 17.2 ns of release (ff, 0.895 V) and 13.8 ns of
  recovery (ss, 0.895 V).

`ramp_probe.py grade DIR [--vbase V] [--cases …]` turns a collected ramp run into one row 12
verdict per unit (`verdicts.json`): start low, first rise between the first true window and
128 cycles after it, high when the ramp starts, on-time release, low through the violation,
on-time recovery, and the lookback clause over every interval in which `LOCK` is high. It reads
the same decks and envelopes as `evaluate`, under the same identity checks, and never replaces a
file.

`thr_probe.py make DIR --dut NAME=NETLIST …` builds one deck in which each named export's
`vmov_cmp` has its low-pass replaced by an ideal offset, one copy per VCTRL bias, and a settled
sweep of that offset; `thr_probe.py evaluate DIR` writes `thresholds.json`. It reads where the
comparators trip, not how fast.

## Initial LOCK state (#545)

The start-up record probes the set and reset inputs of the output latch at
time zero, the maximum on the loaded pin through the first 64 cycles, and
all subsequent half-rail crossings. It includes the original detector, the
four reported ff stimuli on the revised detector and a static-high clock
pause and restart control. [Simulation record](results/20270101T033816Z-startup/record.md)

## Phase window with the 100 ps input edge (#556, decision 0034)

`window_probe.py` sweeps a static TAPN error through the committed detector with the
spec's 100 ps REF edge, at the reduced set, for a 30 ps and a 100 ps TAPN edge. It
brackets both ends of the accepted range to 1 ps and records the swing of `s1`, `s2_n`
and `good` and the loaded `LOCK` pin through the 128-cycle assertion deadline. A
diagnostic, not a graded result; simulated, never measured.

| corner | accepted e, 30 ps TAPN edge (ps) | accepted e, 100 ps TAPN edge (ps) |
|---|---|---|
| tt / 1.20 V / 27 °C | 0 to +129 | −17 to +113 |
| ss / 1.08 V / 125 °C | −15 to +186 | −34 to +171 |
| ff / 1.32 V / −40 °C | +4 to +89 | −15 to +75 |

A static −20 ps is rejected in five of the six cases, and zero error at ff with the
30 ps edge. `s2_n` sets the early end and `s1` the late end in every case.
[Simulation record](results/20270101T082402Z-phasewindow/record.md)

The requests give each unit its own `params`. The fleet runner accepts that only from a
sharded submit, so pass `--hosts 2` or more (2AMLogic/klayout-tools#12441).
