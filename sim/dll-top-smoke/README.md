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

The five failed tt/ff units and seven independent ss
simulations remain owed. Record actual simulator results in new result
directories.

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
