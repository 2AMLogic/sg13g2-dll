# sim

Simulation tree for the DLL canary. All results here are **simulated, never
measured**; `sim/*/results/` is append-only evidence.

## PDK pin and OSDI device models

- `sim/pdk.json` pins the IHP-Open-PDK release (v0.3.0) and records the
  `PDK_ROOT/ihp-sg13g2` layout and ngspice versions.
- SG13G2's MOS devices are PSP103.6 Verilog-A models; ngspice loads them only
  as OSDI binaries. `sim/harness/common/build-osdi.sh` builds them from the
  PDK's own Verilog-A. It is a **vendored** copy of `2AMLogic/sg13g2-bandgap`
  `sim/tools/build-osdi.sh` at the commit in `reuse.lock.json`
  (`sg13g2-bandgap` is the master; do not edit it here).
- No `.osdi` binary is committed (platform-specific).
- `sim/check-pins.sh` re-hashes the vendored script against `reuse.lock.json`
  and checks `sim/pdk.json` against the installed tree. `--lock-only` skips
  the PDK half (no PDK needed).

```
export PDK_ROOT=/path/containing/ihp-sg13g2   # see sim/harness/env.sh for the search path
sim/harness/common/build-osdi.sh --check      # models present and loadable?
sim/harness/common/build-osdi.sh              # build them if not
```

The OSDI binaries `build-osdi.sh` produces target OSDI v0.4 and need
ngspice >= 44 (`sim/pdk.json`, `ngspice.needed_for_openvaf_reloaded_osdi`).
That is the requirement. The 47 the row benches quote is a recorded-run
version and a pin, not a requirement (see "Cold start" under "DLL row
benches"). A host with an older ngspice (the dispatch worker has 42) cannot
run them locally (`osdi_abi_mismatch`); the smoke runs on the batch fleet
instead.

## Device smoke (`sim/pdk-smoke/`)

One command, from a fresh clone with the PDK installed and OSDI built:

```
sim/pdk-smoke/run.sh
```

It runs a minimum-size `sg13_lv_*` (1.2 V) inverter transient at
`mos_tt`/`mos_ff`/`mos_ss` through `klt sim` (a multi-corner request goes to
the batch fleet; there is no local fallback). It writes
`sim/pdk-smoke/results/<UTC stamp>/` (requests, envelopes, `record.md`) and
exits non-zero if the OSDI models are missing (exit 3, before any simulation),
if the batch submit fails, or if any corner reports an error-severity (or
unlabelled) diagnostic or does not pass; warning and info diagnostics are
recorded in `record.md` without failing. Set `SMOKE_CAPACITY_WAIT_S` to bound
the wait for fleet capacity. The limits in the requests are sanity gates, not
spec numbers.

`klt sim` also writes a one-line `.spiceinit` (`set num_threads=1`) beside each
per-unit deck. It is scratch, not part of the results contract above, and
`.gitignore` excludes it (issue #107): new runs do not commit it, while earlier
results directories still carry the copies already committed (left in place;
`sim/*/results/` stays append-only). The same asymmetry already exists with the
`pdk-smoke` / `harness-example` runs that never had the file.

The smoke is LV-only since issue #96: decision 0007 put the block on 1.2 V
thin-oxide CMOS with no hv rail and no SiGe HBT, so the `sg13_hv_*` inverter
and `npn13G2` operating-point legs were removed. The earlier result
`sim/pdk-smoke/results/20261017T220308Z/` also holds the hv and npn runs made
before decision 0007, with their own staged decks and requests; it is
append-only evidence and stays as recorded.

`record.md` names the repo commit, PDK pin, OSDI binary hashes, ngspice
version and batch jobs of the run.

## Grid harness (`sim/harness/`, `sim/corners.json`)

Testbenches are graded over PVT corners, start states and Monte Carlo draws by
building **one `klt sim` request** per grid; nothing here launches `ngspice`
itself, so multi-unit grids go to the batch fleet and a failed submit is an
error, never a local fallback.

- `sim/harness/gridspec.py` builds a grid request from a base request (netlist,
  models, analysis, measurements; no `corners`/`monte_carlo`) plus:
  - **corners**: `sim/corners.json` (or `--corners`). It carries the target
    spec's 45-corner set (5 MOS x 3 supply x 3 temperature, issue #2;
    `spec/target-spec.md`), proposed until the ratification record it names is
    merged by a human. The runner refuses an empty set.
  - **reduced set**: `--reduced-corner mos_ss` (one corner) or `--reduced-set`
    (all three, as `corners.units`) read `reduced_set.corners` out of that same
    file, so a fast-iteration bench never restates the corner values in a file
    of its own. A section that is not in the reduced set is refused, not run.
    `--reduced-set-passives [SECTIONS]` is that list with the typical passive
    sections (`res_typ`, `cap_typ`) beside each MOS section -- only the
    comma-listed sections when `SECTIONS` is given, and a list naming none of
    the reduced set is refused; `gridspec.reduced_set_units` is the same
    reader for a bench that builds its request in Python.
    (`spec/decisions/0001`: the reduced set is fast iteration only, never a
    recorded result. A Monte Carlo model section such as `mos_ss_mismatch` is
    not a corner, so it still comes from a `--corners` file --
    `sim/delay-sizing/corners.ss_mismatch.json`.)
  - **start states**: `--ic SOURCE=v1,v2,...` (repeatable, equal lengths; one row
    per start state). `SOURCE` is a voltage source in the deck whose value is
    swept through `corners.supply_v`; the deck ties a node to it through a
    switch for the first picoseconds, then releases it (see
    `sim/harness-example/decks/inv_ic.spice`). The axis is crossed with the
    corner file's own `supply_v` rows. `corners.params` is not used because the
    fleet runner image can lag the client and refuses it
    (`params_unsupported_worker`), and `klt sim` has no `.ic`/`uic` axis (tool
    gaps, see `spec/decisions/0003-sim-harness-reuse.md`).
  - **Monte Carlo**: `--mc-n --mc-seed --mc-vary [--mc-seed-scope]`, crossed
    with the corners (`corner_count * n` runs). Seed and `n` are echoed in the
    envelope's `environment.monte_carlo`. `--control-process mos_tt` (repeatable)
    also writes the **negative control**: the same request, seed and `n` on
    the non-mismatch model sections, which must give sigma exactly 0 and
    repeat identically.
- `sim/harness/evidence.py` grades envelopes (diagnostics, recorded seed/`n`,
  start-state axis took effect, negative control, repeat identity) and writes
  `record.md`. Its shared envelope screen (`basic_problems` and
  `diagnostic_notices`) enforces option (b) across the harness CLI and bench
  graders: `error`-severity and unlabelled diagnostics fail grading, while
  `warning` and `info` (`NOTICE_SEVERITY`) diagnostics are printed in
  `record.md` without failing. A Monte Carlo envelope is read against its own
  `corners` array, graded one and control alike: `n` samples in every process
  corner, unique sample IDs and one row per measurement name. A control and
  its repeat are each checked this way on their own before the comparison.
- Unit tests (no simulator): `python3 -I -m unittest discover -s sim/harness/tests`

### Cold start: example bench (`sim/harness-example/`)

The `pdk-smoke` inverter through all three modes (corner sweep, start-state
sweep, Monte Carlo with negative control). Corner sets there are smoke-only,
not the DLL's. Same prerequisites as the device smoke (PDK, OSDI built):

```
sim/harness-example/run.sh
```

It writes `sim/harness-example/results/<UTC stamp>/` (requests, envelopes,
`record.md`) and exits non-zero on an error-severity (or unlabelled)
diagnostic, a missing seed/`n`, a start-state axis that did not take effect,
or a negative control with nonzero sigma; warning and info diagnostics are
recorded in `record.md` without failing. `EXAMPLE_MC_SEED` / `EXAMPLE_MC_N`
override the draw; the committed result uses the defaults. Results are
simulated, never measured.

The committed run is `sim/harness-example/results/20261018T022831Z/`: seed
`20261018`, `n=8` per process corner, negative control (`ctl.envelope.json`,
repeated in `ctl_repeat.envelope.json`) with sigma exactly 0 within every
corner. The pooled sigma over several corners is not zero (it contains the
corner-to-corner spread), so the checks read the per-corner block.

## DLL row benches (`phase/`, `lock-time/`, `false-lock/`, `power/`, `jitter/`)

One bench per measured quantity (issue #28, T1 item 9); `sim/bench-rows.json` maps every row of `spec/target-spec.md` to its bench or non-bench artifact. They share `sim/harness/dllbench.py` (request construction through `gridspec.py`, grading), the testbench template `sim/harness/dll_tb.spice.in` and `sim/harness/bench-run.sh`. Each bench has a README with its own cold start; the grids are large (the false-lock grid, which also serves rows 1 and 2, is 1575 units on the item-1 netlist) and go to the batch fleet.

**The default DUT is the item-1 netlist, `design/netlist/dll_top.spice`**, behind its bench wrapper `sim/dut/dll_top_bench.spice` and described by `sim/dut/dll_top.json` (the port contract of the behavioural stand-in in `sim/standin/`, VSS tied to 0, `VBP` generated inside `dll_top` by `vbp_gen`, decision 0021, so the wrapper drives no bias source). The descriptor is where a DUT differs: the files staged as the netlist, the model sections its resistors and capacitor need beside every MOS corner, its delay law and which control rail is the short-delay end (for `dll_top` VCTRL high is the fast end, the stand-in's opposite), the transient's maximum step and a per-unit simulator bound. The stand-in stays selectable with `BENCH_DUT=sim/standin/dut.json`; a result on it is a result about the model. `sim/jitter/` still has no DLL deck: `spec/decisions/0014-row-6-noise-method.md` (proposed) fixes the noise method and `sim/noise-method/` validates it on a known case, but the method derives its equivalent at the locked operating point and the loop does not lock at any reduced corner (`design/NOTES.md`), so the row 6 deck is not written.

**What a unit costs.** One 2 us unit of `dll_top` ran 1283 to 1894 s on the fleet at the 20 ps step the descriptor sets (the twelve reduced-set units under `sim/*/results/20261207T145221Z/`; ngspice 47, c7i.4xlarge spot). At the harness's own 10 ps the step bounds twice the timepoints, 2600 to 3800 s, at or past the fleet's 3600 s whole-job ceiling. `dllbench.py` attaches the per-unit bound with `batch.job_ceiling_check: "split"`, so a grid is one fleet job per unit: a 45-corner bench is 45 jobs, the false-lock grid 1575. `BENCH_MAX_JOBS` caps the jobs in flight, and above `BENCH_MAX_UNITS` (60) a run stops before the first submit until `BENCH_CONFIRM_UNITS` names the grid's unit count. The 500 MHz column's 10 us run is 6400 to 9500 s in one unit and cannot run on this fleet.

### Cold start

One bounded command from a fresh clone with the PDK installed (`sim/pdk.json`, IHP-Open-PDK v0.3.0). It checks the pins, runs the simulator-free unit tests, builds every bench's requests against the item-1 netlist and checks them; it submits nothing:

```
sim/harness/cold-start.sh
```

The full grids are run per bench (`sim/<bench>/run.sh`, see each README). `BENCH_REDUCED_SET=1` runs the fast-iteration form instead: the three `reduced_set` corners of `sim/corners.json` at f0, from the bench's `reduced_states`, never a recorded spec result (decision 0001). `sim/inventory.json` is the `klt signoff --attest 9 --inventory` file (schema read from klt 0.8.1.dev55); it lists the item-1 benches and no stand-in file, and still does not satisfy item 9 while row 6 has no deck.

Of the ngspice versions this README quotes, only `>= 44` is a requirement: what loading the OSDI v0.4 models takes ("PDK pin and OSDI device models" above). No later version is a requirement on record. The pin is `sim/inventory.json` `pins.tools`: ngspice 47, klt 0.10.0 and OpenVAF-Reloaded v24.0.1mob, the tool versions the row-bench inventory declares. That pin declares a version and does not enforce one: `klt signoff` checks a literal tool pin for shape only (since 0.10.0 it also compares `pins.tools.klt` with the running build), and nothing in this repository reads `pins.tools.ngspice`. The recorded-run version is the one a run's own envelope states in `environment.engine_version`: 47 for the four reduced-set runs dated 20261207T145221Z, with klt 0.10.0 on the fleet workers and the submitting client's version in `provenance.klt_version`. The benches invoke the `klt` on `PATH`; `scripts/klt.sh` pins the separate signoff grader (see `manifests/README.md`). For an older run, consult its own evidence. For example, `sim/pdk-smoke/results/20261017T220308Z/` records klt 0.7.1.dev1743, and the four delay-sizing submit runs record klt 0.9.2.dev247 in `tool-versions.txt`.

### Lock and phase coverage report

From a clean checkout, without a simulator or PDK install:

```
python3 -I sim/harness/coverage_report.py
```

Reads `sim/bench-rows.json` and derives the full 45-corner grid from `sim/corners.json`.
It reuses `sim/harness/dllbench.py` to grade the committed manifests and envelopes
in `sim/lock-time/results/` and `sim/phase/results/`. Pairing requires matching
frequency, corner, start state, and complete as-run DUT source and staged netlist
digests. Each attempt retains its source. For retries, only unique lock-time
and phase records with a shared run stamp are paired. An archived stimulus deck
or recorded input edges can expose a mislabeled frequency. The deck must match
the requested period. Edge timing may differ by up to 2% of the requested
period, independently of the provisional spacing tolerance. The report lists
contradictions under input problems and excludes those records at that frequency.
When an archived request is present, each sample must also match one of its
requested PVT points and the supply settings for that point. The process entry
must select its named MOS model section and the DUT's required model sections.

The table shows which named start states share each recorded stimulus. Each
physical attempt contributes one row. Post-layout row-4 coverage requires one
as-run extracted design to pass the provisional limit across the declared grid
at the intended frequency.
At each corner, every qualifying spacing measurement on that design must pass.
A row with a measured acquisition failure and a companion simulator fault
contributes to both summary counts. A whole-request error is counted once as a
request fault and contributes no corner records.

The report gives worst adjacent-tap spacing error as a fraction of the measured
input period from `te_*` for locked samples with all eight raw `sp0..sp7`
intervals. It shows the provisional row-7 deadline result separately from
acquisition and spacing. Missing measurements are named in the report, and
as-run digests are shown alongside checkout freshness. Use `--format json` for
structured output and `--out PATH` to write a file. Final T1 item 8 signoff waits
on the ratified spec and full passing measurements.

## PFD fit gate (`sim/pfd-fit/`)

Decision 0006's gate for `design/pfd.sch`: dead zone and reset-pulse width at
1 GHz and 500 MHz on the `reduced_set` corners, plus a control run with the
sibling's reset polarity. `sim/pfd-fit/run.sh` runs it (batch backend, no local
fallback) and writes `results/<UTC stamp>/fit-gate.md`; the criteria are in
`sim/pfd-fit/grade.py`, and `make_bench.py` regenerates the decks/requests.
Unit tests of the grader and of `make_bench.py`'s corner source (no simulator):
`python3 -I -m unittest discover -s sim/pfd-fit/tests`.
Result 2026-11-05 (`results/20261105T125120Z/fit-gate.md`): C1/C3 pass, C2 fails at 1 GHz (tt, ss); the sibling-polarity control fails C1; see `spec/decisions/0011-pfd-reset-path-too-slow-at-1ghz.md`.
Results 2026-11-15, issue #113 redraw (NAND + 1 inverter, PFD-local 2x/4x cells; `results/20261115T001809Z/fit-gate.md`): C1/C3 pass at all corners at both frequencies; C2 passes at tt, ff and all 500 MHz corners, still fails at ss/1 GHz (352..358 ps against 250). The same record set holds `results/20261115T003632Z/fit-gate.md`, a three-gate RN-latch variant that reached 229 ps at ss but fails C1 — the two criteria are jointly unsatisfiable at ss for this PFD family; see the 2026-11-15 section of decision 0011.
Probe 2026-11-15 (`results/20261115T081500Z/probe_ss.envelope.json`, not a gate run): single ss/1.08 V/125 C corner of the redraw deck through `klt sim` (single-unit local run, not `run.sh`), with the PFD-internal nodes `set_up`/`set_dn`/`reset` probed alongside the boundary signals. Anchors the set-release/reset-arrival numbers quoted in the 2026-11-15 section of decision 0011.

## Charge pump (`sim/cp-currents/`)

UP/DN current, leakage and dump-buffer tracking per reduced-set corner, one `klt sim` request on the batch fleet. See `sim/cp-currents/README.md` and `spec/decisions/0012-cp-bias-currents-below-bounded-step-assumption.md`.

## Delay-tap sizing (`sim/delay-sizing/`)

Decision 0010's two delay-tap candidates (A: one stage per tap, B: two stages with widened starving devices) on the `delay-sanity` bench method, ss/tt/ff at 1 GHz and 500 MHz, with Monte Carlo matching. See `sim/delay-sizing/README.md` and `results/20261107T231500Z-comparison/comparison.md` (issue #67). Simulated only.
Decision 0020 (operator ruling 2026-12-06) then selected B at 4x and rejected 0010; the
committed `delay_cell` is that cell, and `make_bench.py` pins its candidates to the 1x
drawing they were defined against.

## dll_top closed-loop smoke (`sim/dll-top-smoke/`)

The first bench that runs `design/netlist/dll_top.spice` as one loop (issue #58):
delay line, PFD, charge pump and bias, loop filter, supervisor and lock detector at
1 GHz, from the minimum-delay start, over the reduced corner set in one `klt sim`
request. Nine smoke gates grade the start-up and a failed gate names the first stage
that stopped the loop; the gates are fixed in `summarize.py` and tested in
`sim/harness/tests/`. `VBP` is generated inside `dll_top` by `vbp_gen`.
A diagnostic, not a graded result. See `sim/dll-top-smoke/README.md` and `design/NOTES.md`.

- All four post-layout draws in the adjacent-tap spacing bench (#173) failed the lock predicate after 2 µs from start state 1 at 1 GHz. The two ss controls and the tt and ff probes gave final-window REF-to-T8 delays of 3561, 1635 and 1285 ps at ss, tt and ff, respectively. [ss control](mc-spacing/results/20261210T100000Z/record.md) · [tt and ff probes](mc-spacing/results/20261210T110242Z/record.md)
- In the nominal open-loop sweep, seven VCTRL settings per corner yielded minimum measured REF-to-T8 delays of 3561, 1635 and 1072 ps at ss, tt and ff. The sampled extracted delays all exceeded 1 ns. The schematic minima were 1174, 749 and 510 ps, with samples bracketing 1 ns at tt and ff. [Delay range](mc-spacing/results/20261210T125800Z/record.md)

## `LOCK` assertion probe (`sim/lock-assert/`)

Does the committed lock detector raise the loaded `LOCK` pin within row 12's 128 cycles after VCTRL
has travelled from a rail to lock (issue #554)? A behavioural loop around the transistor-level
`lock_detector` (1 GHz, 2 µs, disable and re-enable) and `vmov_cmp` alone after a rail-to-lock slew,
both at the reduced corner set through `klt sim` on the batch fleet. `assert_probe.py` builds the
requests and grades the exact predicate from REF/T8 crossings and the per-cycle VCTRL span.
A diagnostic on a mixed model, not a graded result. See `sim/lock-assert/README.md`.

- In the mixed-model run with the pre-#545 detector, `LOCK` rose 4.4 ns (tt) and 16.2 ns (ss) after the exact deadline and never rose at ff, where a phase flag did not settle (#556). Row 8 passed on the completed launches at all three corners. The archive lacks VCTRL extrema for the final 950 ps. [Record](lock-assert/results/20270101T071638Z/record.md) · [decision 0033](../spec/decisions/0033-vmov-cmp-track-until-phase-flags-pass.md)
