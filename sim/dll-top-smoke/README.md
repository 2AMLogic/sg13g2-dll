# sim/dll-top-smoke

Closed-loop smoke bench for `design/dll_top.sch` (issue #58): the first run
that puts the delay line, PFD, charge pump and its bias, loop filter,
false-lock supervisor and lock detector in one loop.

**Diagnostic bench, not a graded spec result.** It runs the reduced corner set
(`sim/corners.json`: tt, ss, ff, each with the `res_typ` and `cap_typ` sections
this design's resistors and MIM capacitor need), which is never a recorded
spec result (spec/decisions/0001), from one start state. Results are simulated, never measured.

## What it runs

- DUT: the committed `design/netlist/dll_top.spice`, unmodified.
- 1 GHz. REF per `spec/target-spec.md` "Conventions": 50 % duty, 100 ps
  rise/fall, swinging 0 to the corner's VDD. 20 fF to VSS on every tap and on
  LOCK.
- Start: EN low for the first 5 ns, so the supervisor holds RST and VCTRL at
  VDD (the minimum-delay start of 0005 part 1); EN high to 300 ns. A working
  loop then releases RST, pulls VCTRL down until tap N lags REF by one period,
  and raises LOCK.
- `VBP`, the delay line's PMOS-head bias, is generated inside `dll_top` by
  `vbp_gen` (issue #356, `spec/decisions/0021-delay-line-pmos-head-bias.md`);
  the deck drives no bias. Runs before 2026-12-09 drove `VBP` at VDD − VCTRL
  with an ideal source and are kept as recorded.

## Gates

S1–S9 are in `summarize.py` and were fixed, with their tests in
`sim/harness/tests/test_dll_top_smoke_summarize.py`, before the first recorded
run. They are smoke gates, not spec numbers; S5, S7 and S9 take their limits
from the spec's Locked predicate (2 % of T, 5 mV, 64 cycles). Every measurement
is a min, max or avg over a stated window or a REF-to-tap-N delay at one REF
edge, so a corner where nothing happens still produces a value and grades.
When a gate fails, the record names the first stage that stopped the loop;
that attribution is an order of precedence on the same measurements.

```
design/netlist.sh && sim/dll-top-smoke/run.sh
```

Writes `results/<UTC stamp>/` (deck, request, envelope, `record.md`;
append-only). One `klt sim` request with three units, so it goes to the batch
fleet (`--wait-for-capacity 600`); there is no local fallback and nothing here
launches ngspice.

Exit 0 every gate passed at every corner; 3 missing prerequisite; 6 a gate
failed; 1 a harness fault (no envelope, an errored corner, an error diagnostic),
which `record.md` quotes. A simulator warning or notice, such as ngspice
recovering the operating point by source stepping, is quoted in `record.md`
and the gates are still graded.

A one-corner debug probe may run locally: `DT_BACKEND=local DT_CORNERS=mos_tt
DT_RESULTS_DIR=<scratch dir> sim/dll-top-smoke/run.sh`. Its result is not
recorded. `DT_CORNERS` takes any comma list of reduced-set sections; an empty
value is refused before submission, not read as all.

## Results

`results/20261206T214650Z/`: the committed `dll_top` (netlist `sha256:21b15ab7…`
in the record), batch job `klt-sim-b8ac75bcc19e`, ngspice 47, client klt 0.9.2.
**All three corners fail**, each at a different first stage. The reading of
each is in `design/NOTES.md`, "dll_top".

| corner | first failing stage | in one line |
|---|---|---|
| tt / 1.20 V / 27 °C | `supervisor.win_det` | RST never releases: OVER is asserted at power-up, with tap N 0.740 ns after REF |
| ss / 1.08 V / 125 °C | `delay_line` | RST releases, but the line's minimum delay, 1.152 ns, exceeds one period |
| ff / 1.32 V / −40 °C | `supervisor.win_det` | the loop acquires from 0.506 ns and the supervisor resets it at 0.769 ns |

`record.md` was rendered again from the committed envelope after two
formatting slips in the attribution text were fixed (a doubled "ns"); the
envelope, requests, deck and artifacts are as the fleet returned them.

A first submit from this worker's client (klt 0.10.1.dev698, job
`klt-sim-8c1322f627fc`) was refused by the fleet runner, which runs klt 0.9.0
and requires the client's major.minor to match (exit 87), before any
simulation. It produced no result and none is recorded; the recorded run was
submitted from a throwaway klt 0.9.2 client.

`results/20261209T234213Z/` (issue #357): the committed cell re-run unchanged as the baseline for `sim/delay-closure`. It reproduces `20261209T211914Z` (ss tap N 1.174 ns at cycle 5, 1.265 ns at cycle 297; tt 0.749 ns; ff 0.510 ns) and fails at the same stages.

## Near-lock acquisition at the reduced corners

Issue #321 and decision [0023](../../spec/decisions/0023-supervisor-near-lock-bound.md)
need the merged supervisor's acquisition trajectories with real T4 and T8 at
tt / 1.200 V / 27 °C and ff / 1.320 V / −40 °C. The earlier ss restart diagnostic
did not reach the near-lock band. The first tt/ff runs are recorded in
[results/20261222T000300Z-near-lock-ttff](results/20261222T000300Z-near-lock-ttff/record.md):
9 of 14 units returned waveforms, none locked, and 5 failed in the solver.

On a worker with the pinned SG13G2 PDK, compiled OSDI models and batch submission
profile, run from the repo root.

```bash
source sim/harness/env.sh
out=$(mktemp -d)/starts
python3 -I sim/dll-top-smoke/near_lock_starts.py "$out" "$SG13G2_OSDI_DIR" \
  --process mos_tt mos_ff
python3 -I sim/harness/dllbench.py check "$out"
for tag in f100 f100c200; do
  klt sim "$out/requests/$tag.request.json" --backend batch \
    --max-units-per-job 1 --max-concurrent-jobs 1 --wait-for-capacity 600 \
    -o "$out/artifacts/$tag" --report-out "$out/$tag.envelope.json"
done
```

The default without `--process` remains the ss replay in the
[restart record](results/20261210T201200Z-restart/record.md#replaying-the-independent-starts).
Each selected corner runs all nine named row-8 starts, collapsed to six
distinct ordinary-clock starts and one late-clock start per corner, with the
row bench's 2 µs run. The generated requests preserve the
same initial conditions, 141 measurements and the 16 saved waveform vectors.
For each unit follow each REF edge through T0–T8 in the raw waveform to obtain
the absolute delay, especially if a tap loses an edge. Record whether delay
approaches or crosses one period, the first OVER/RST assertions and their
relationship to VCTRL, timeout and LOCK. A trajectory interrupted before
reaching the band also needs to be recorded. The final locked predicate alone
cannot identify earlier resets. A reduced-set run is diagnostic only.

The slow-corner replay and the retry of the five tt/ff units that failed in the
solver are recorded in
[results/20261225T192024Z-near-lock-ss](results/20261225T192024Z-near-lock-ss/record.md)
and
[results/20261225T195129Z-near-lock-ttff-retry](results/20261225T195129Z-near-lock-ttff-retry/record.md).
A unit that aborts before its first time point with `Transient op failed,
timestep too small` has no operating point on the solver's default path. The
retry record explains the failure and the one setting it adds,
`options.ngspice_options: {"noopiter": true}`, and why that setting is not a
general remedy.

The fleet can stay over its shared vCPU budget for hours, as it did for both of
these submissions. `--wait-for-capacity` retries each launch only for its own
budget. To survive a busy hour, add `--submit-only` to the `klt sim` line and
re-run the same command until it reports every shard launched: it reuses the
shard map under `-o` and submits only the shards that have yet to launch.

For a sharded request, copy the submission directory to `$collect` and attach
to its map. Use the original request and the same shard size. This merges
finished shards and reports unfinished units as `lost_shard`.

```bash
klt sim "$request" --backend batch --max-units-per-job 1 \
  --attach "$collect/batch-shards.json" --collect-partial \
  -o "$collect" --report-out "$tag.envelope.json"
```

For a single job, take the ID from the receipt and attach with
`--attach <job_id>`. For the recorded ss late-clock job, run from the
[ss result directory](results/20261225T192024Z-near-lock-ss/record.md) with
a fresh output directory.

```bash
collect=$(mktemp -d)
job_id=$(jq -er '.job_id' artifacts/f100c200.batch-receipt.json)
klt sim requests/f100c200.request.json --backend batch --attach "$job_id" \
  -o "$collect/f100c200" --report-out "$collect/f100c200.envelope.json"
```

Keep the submit log with the map. A capacity error belongs to a launch
attempt. A pending shard with null `submitted_at` and `launch_started_at`
has no recorded submission, even when the map already assigns it a job ID.
A klt `pass` with `perr` absent needs the LOCK signal and the edge trace to
grade acquisition.

## Sampler probe at the asserting edge (issue #477)

The replay above saves REF, the taps, VCTRL, LOCK, RST, OVER and the timeout
pulse, not the three `win_det` samples that make OVER. Issue #477's probe
saves `b_up`, `a_up`, `a_dn_n` and the `b_up` master (`xbup.dn`, `ckb`, `qmb`,
`qm`, `ckd`) and stops each unit after its recorded OVER assertions, so it
is a few nanoseconds to a few hundred instead of 2 us. A probe request is
the generated replay request with one unit, a shorter transient, the
sampler nodes added to the saved vectors and the row's 141 measurements
replaced by optional OVER/RST edge and sampler-level cross-checks. Deck,
models, start state and step are the replay's. The first record is
[results/20261227T180000Z-near-lock-probe-ttff](results/20261227T180000Z-near-lock-probe-ttff/record.md).

On a worker with the pinned SG13G2 PDK, compiled OSDI models and batch
submission profile, run from the repo root. `--from` reuses a replay set
built by the commands above; without it the probe regenerates one. Each run
needs a new result directory.

```bash
(
  set -eu
  source sim/harness/env.sh
  res="sim/dll-top-smoke/results/$(date -u +%Y%m%dT%H%M%SZ)-near-lock-probe-ttff"
  probe=sim/dll-top-smoke/results/20261227T180000Z-near-lock-probe-ttff
  python3 -I sim/dll-top-smoke/near_lock_probe.py "$res" "$SG13G2_OSDI_DIR"
  mkdir "$res/artifacts"
  for tag in tt_s1 tt_s5b tt_s3 ff_s3 ff_s2; do
    klt sim "$res/requests/$tag.request.json" --backend batch --wait-for-capacity 600 \
      -o "$res/artifacts/$tag" --report-out "$res/$tag.envelope.json"
  done
  for tag in tt_s1 tt_s5b tt_s3 ff_s3 ff_s2; do
    python3 -I "$probe/probe_trace.py" "$res/artifacts/$tag" \
      --windows "$res/windows/$tag" > "$res/$tag.trace.json"
  done
  python3 -I "$probe/probe_merge.py" "$res"
  python3 -I "$probe/probe_table.py" "$res/probe_trace.json" > "$res/probe_table.md.tmp"
  mv "$res/probe_table.md.tmp" "$res/probe_table.md"
)
```

Each request is one unit, so there is no sharding; the five can be
submitted at once. When the fleet is over its vCPU budget, add
`--submit-only` and re-run the same command until every receipt carries a
`job_id`, then attach each with `--attach <job_id>`. `probe_trace.py`
writes, per unit, every REF rise with the T4 and T8 edges around it, the
three sample levels before the rise and their transitions after it, and
per OVER rise the master internals. `--windows` adds a CSV around each
asserting REF rise. `probe_merge.py` writes `probe_trace.json` only when all
five units in the manifest have a trace; the block stops at the first error.
`--from` must be a replay that contains the tt and ff units; the probe rejects
any other. The table reports the sampled and new launch delays
in separate columns. Simulated, never measured; a
reduced-set diagnostic that grades no row.

## Slow-corner rest points and supervisor recovery

The [rest-state experiment](results/20261229T224900Z-rest-ss/record.md)
uses the nominal ss row-8 DUT at 1 GHz. The disturbance bench starts at
midrange, briefly stops REF, and uses the row bench's preset switch to
exercise both rest points on the same device. The optional detector connects
to T2, T5 and T7 in the staged netlist. The six original supervisor smoke
checks use their original typical-corner stimuli and limits. Two additional
measurements report the timeout reset's peak and width.

Run the single-unit experiments from the repository root with the pinned
PDK and compiled OSDI models. Use a fresh output directory for each run.

```bash
set -e
source sim/harness/env.sh
out=$(mktemp -d)
bench=sim/dll-top-smoke
for variant in baseline candidate; do
  options=()
  if [[ $variant == candidate ]]; then options+=(--detector); fi
  for mode in disturbance release; do
    run="$out/$variant-$mode"
    python3 -I "$bench/rest_probe.py" "$mode" "$run" "$SG13G2_OSDI_DIR" "${options[@]}"
    for request in "$run"/requests/*.json; do
      klt sim "$request" --backend local -o "$run/artifacts" --report-out "$run/envelope.json"
    done
  done
  run="$out/$variant-disturbance"
  raw=("$run"/artifacts/*/waveform.raw)
  python3 -I "$bench/rest_trace.py" "${raw[0]}" "$run/cycles.csv" "$run/events.json" --stop-ns 435
done

run="$out/recovery"
python3 -I "$bench/rest_probe.py" recovery "$run" "$SG13G2_OSDI_DIR"
klt sim "$run/requests/f100.request.json" --backend local -o "$run/artifacts" --report-out "$run/envelope.json"
raw=("$run"/artifacts/*/waveform.raw)
python3 -I "$bench/rest_trace.py" "${raw[0]}" "$run/cycles.csv" "$run/events.json" --stop-ns 224

run="$out/intervention"
python3 -I "$bench/rest_probe.py" intervention "$run" "$SG13G2_OSDI_DIR"
klt sim "$run/requests/f100.request.json" --backend local -o "$run/artifacts" --report-out "$run/envelope.json"
raw=("$run"/artifacts/*/waveform.raw)
python3 -I "$bench/rest_trace.py" "${raw[0]}" "$run/cycles.csv" "$run/events.json" --stop-ns 1510
```

The archived pin captures can be used to replay the charge-pump comparisons
without running the DLL again. Each capture contains the actual UP, DN, four
bias voltages and VCTRL on the solver's time grid. The probe drives identical
pin waveforms into each copy of the exported pump. The pump holds internal
state for longer than a scored window, so the generator replays one continuous
record and never joins captures from different times. Follow the commands and
integration windows in the [record](results/20261229T224900Z-rest-ss/record.md).

For the **2 µs independent row-8 starts**, stage the baseline and candidate
on a batch-capable host. Each set has six ordinary-clock units and one
late-clock unit, including the two clipped preset aliases in the manifest.
The generator retains the row bench's start states, limits, transient step
and 141 measurements. Use a new directory for each set.

```bash
set -e
source sim/harness/env.sh
out=$(mktemp -d)
submit_status=0
for variant in baseline candidate; do
  options=()
  if [[ $variant == candidate ]]; then options+=(--detector); fi
  run="$out/$variant"
  python3 -I sim/dll-top-smoke/rest_probe.py replay "$run" "$SG13G2_OSDI_DIR" "${options[@]}"
  python3 -I sim/harness/dllbench.py check "$run"
  for tag in f100 f100c200; do
    klt sim "$run/requests/$tag.request.json" --backend batch --submit-only \
      --max-units-per-job 1 --wait-for-capacity 600 -o "$run/artifacts/$tag" || {
      submit_status=$?
      printf 'Submission incomplete for %s/%s. Retain the receipt and retry this request.\n' "$variant" "$tag" >&2
    }
  done
done
(exit "$submit_status")
```

Collect each set with the same request and
`--max-units-per-job 1 --attach` (the shard map for `f100`, the job ID for
`f100c200`), writing each report to `$run/<tag>.envelope.json` with
`-o $run/artifacts/<tag>`. Exit 3 means measurements out of limit. Then reduce
every collected unit, which calls `rest_trace.py` with a 2000 ns stop and adds
age-aligned windows, reset causes, release counts, timeout pulses and the
row-8 quantities:

```bash
python3 -I sim/dll-top-smoke/rest_summary.py "$run" "$run/summary" \
  f100="$run/f100.envelope.json" f100c200="$run/f100c200.envelope.json"
```

A unit can exceed the 3000 s engine limit (two candidate units did); resubmit
it alone with `options.timeout_s` raised, at most 3480 for the fleet's job
ceiling, and pass the retry report as a second `f100=` argument. The latest
report with a usable waveform wins. The unit must read back the start it was
staged with, including every start-state source and its first input edge. The
capture must span startup through 2000 ns at the staged maximum time step.
The candidate capture requires `fault_n`. The baseline capture omits it.
The first REF rise must agree with `tclk_edge`. The staged clock determines
how many raw REF rises occur before the stop time and when each should occur,
with 1 ps tolerance on rise times.
The 50 ps `v(icseen)` sample must agree with `ic_seen`. For a clamped start,
VCTRL/VDD at 50 ps must also agree with `ic_seen`. EN must start at the staged
level and its half-rail crossings must match the enable, disable and re-enable
schedule. A retry with
unusable evidence leaves an earlier usable capture in place, or leaves the
start ungraded if none is available. The reducer names unreadable reports on
stderr and skips them. Every decoded report must match the staged deck, DUT
and measurement set. The reducer publishes the summary and traces
together into an empty or absent directory. If two collectors target the same
directory, only the first to publish succeeds. The
[2 µs results](results/20261230T062000Z-rest-ss-starts/record.md) are archived.
The cycle CSV ties a physical FB launch to masked REF
only when both lane pulses share one observed PFD reset assertion. Empty
cells carry the reason in the `pair` column. Positive filter charge flows
from VCTRL into the loop capacitor. The event JSON counts raw REF rises
skipped between each RST release and the next uniquely attributed REFM
rise. The current-sense bench also reports trapezoidal pump charge by cycle.
Its 20 ps INTEG cards and the finer captured-pin comparisons are discussed
in the record. Evaluate RST recovery and the full
row predicate separately. The [row-8 collection instructions](#near-lock-acquisition-at-the-reduced-corners)
cover retries and incomplete units.

## Supervisor recovery on the exported DLL (#516)

The [matched s3 and rail controls](results/20261231T141000Z-supervisor-recovery/record.md)
use the archived #481 export and the changed schematic. The s3 control
initializes the supervisor released with VCTRL at half the rail. Its request
retains the row-8 measurements. To regrade a completed single-unit capture,
pass the raw waveform, its staged request, its report and a new output directory
to `python3 -I sim/dll-top-smoke/recovery_report.py`. The grade includes the
edge count and launch identity, the VCTRL at release and the row-8 predicate
when its full measurements are available.

For the physical delay sweep, use a batch-capable host with the installed PDK
and its four compiled OSDI models. Use a fleet-compatible `klt` that records the
per-job worker netlist closure. The #481 client
`0.10.17.dev266+gc979811b4f12` produced that evidence. From the repository root run

```bash
set -e
source sim/harness/env.sh
run=$(mktemp -d)/range
python3 -I sim/dll-top-smoke/recovery_range.py stage "$run" "$SG13G2_OSDI_DIR"
for request in "$run"/requests/*.json; do
  bank=$(basename "$request" .json)
  klt sim "$request" --backend batch --max-units-per-job 1 \
    --wait-for-capacity 600 -o "$run/artifacts/$bank" \
    --report-out "$run/$bank.envelope.json" --format json > "$run/$bank.log"
done
python3 -I sim/dll-top-smoke/recovery_range.py grade "$run" "$run"/*.envelope.json > "$run/grade.json"
```

Each bank runs the three PVT units from `sim/corners.json`. VCTRL steps down
across 20 ns plateaus at 1 GHz. The grader follows eight launches through
T0…T8 per plateau. It keeps losses and ambiguous paths ungraded. An identical
receiver on unity-gain tap probes is cleared independently on each plateau,
so a held supervisor reset cannot hide its response. The trace also retains
the wired request and both legacy requests. Report both sides of transitions,
false assertions below 1.5 ns, the samples spanning the observed ss rest band,
and the uncovered intervals before proposing a coverage disposition.
