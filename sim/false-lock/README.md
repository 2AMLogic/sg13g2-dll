# sim/false-lock (lock range / false lock)

Spec rows 1, 2, 8 and 12: the lock range (Locked predicate at 0.8-1.2 x f0, rows 1 and 2), false lock and the lock-status output, from every start state at every frequency of row 2 and every corner.

Simulated, never measured.

Start states (`sim/harness/dllbench.py`, `STATES`): 1 min-delay rail, 2 max-delay rail, 3 mid-range, 4 the two presets where nominal delay is 0.5 T and 1.5 T (from the DUT's `delay_law`), 5 enable cases (power-up with no preset, enable while the clock runs, re-enable after a disable with the control voltage left, clock absent at enable and started later). They are the `--ic` axis (`vic`, `vton`, `vtdis`, `vtre`, `vtclk`, swept through `corners.supply_v`); `dllbench.py grade` reads each source back (`*_seen`, `ic_seen`, `tclk_edge`) and the run fails if an axis did not take effect. The rail presets follow the DUT's control polarity (for `dll_top` VCTRL high is the short-delay end, so state 1 presets the high rail), and state 4 is interpolated on the DUT's delay law, clipped to the law's nearest end where the line cannot reach the boundary: on `dll_top` 0.5 T is under its minimum delay at every frequency of row 2 and 1.5 T is over its largest tabulated delay, so state 4a is state 1's preset and state 4b state 3's. A preset two states share runs once; the manifest's `state_aliases` and `record.md` say which.

## How the grader identifies lock

Rows 1, 2 and 8 use the same 64 input cycles at each frequency and start
state. For each rising REF edge the grader follows the rising crossings
through T1 to T8. T0 is a separate buffered copy of REF. Each stage must
have a unique downstream rise within one period and that rise must have
a unique predecessor. An extra or missing T8 pulse at startup can shift
the edge count for the entire run. The simulator's same-index delay and
`perr` cards remain in the envelope for diagnosis. The grader computes
the delay and maximum error in `record.md` from the traced launches.

The grader uses the last 64 REF launches whose entire arrival tolerance
window fits in the capture. Each delay must be within the column tolerance
of **one period**. A later launch still in flight at the stop is allowed.
If it has already reached T8, its delay must also pass. An ambiguous
launch cannot establish lock.

VCTRL must move by less than 5 mV peak to peak over those 64 input cycles
and over the final 64 periods up to the stop. This second check catches
movement after the last complete REF cycle. Row 8 also requires VCTRL to
stay more than 50 mV from both rails. The grader reads the final LOCK
level at the capture stop.

Row 12 checks the loaded `LOCK` pin at half the corner supply from the
first transient sample.

- In a failing row-8 run the whole-run maximum (`lock_peak`, normalized to
  VDD) must stay below 0.5. This catches a pin that starts high and pulses
  between REF edges.
- In a passing run each qualifying window needs 64 consecutive enabled
  cycles, including any VCTRL excursions between edges. Each high interval
  must lie entirely within the permitted history. Permission begins when
  the first window and its last arrival are complete and expires 128
  periods after the **last true window**. A persistent qualification requires
  `LOCK` high by its 128-cycle assertion deadline and through the end of
  the interval.
- If `LOCK` is high at the **first false window**, it must fall within
  128 periods of that window. Qualifying again before this deadline leaves
  the fall requirement in effect.
- The end-of-run comparison also applies. A missed condition or insufficient
  evidence prevents a passing verdict (exit 6). The record names the
  request, start state and corner for each history miss.

## Replay

Both the base and expanded requests enable waveform capture. Retain each
corner's envelope and `artifacts/<tag>/…/waveform.raw` or a gzip copy
named `waveform.raw.gz` in the same directory. The grader checks that the
raw, deck, log and waveform paths identify the same process, supply axes
and temperature. Split runs also need the matching job directory. The
checkout prefix can change. The original solver samples must span the run
without gaps exceeding the staged maximum step. The grader checks the REF
train, EN transitions, preset, supply and LOCK peak against the corner.

An archived envelope without a waveform can still prove a miss if two
consecutive T8 rises bracket an entire allowed arrival window for a launch
within the final 64. The first two delay cards can predate that window
and are excluded from this check. In a proven miss `lock_peak`
suffices to check the never-high rule. An envelope alone cannot prove a
passing row-8 run.

On the stand-in (`BENCH_DUT=sim/standin/dut.json`) the 0005 part-3 supervisor is not modelled, so start states 2-4 are expected to show lock at 2 T and LOCK asserted there: the bench is meant to show that, not hide it. On the item-1 netlist EN is high from power-up in states 1 to 4 and the supervisor's start then rests on its reset latch's operating-point solution, which `design/NOTES.md` says is defined only for EN low at power-up; the bench reports what it finds.

## Cold start

From a fresh clone with the PDK installed (`sim/pdk.json`: IHP-Open-PDK v0.3.0; `PDK_ROOT`, OSDI built by `sim/harness/common/build-osdi.sh`), with `design/netlist/dll_top.spice` present as committed:

```
sim/false-lock/run.sh
```

It builds the grid requests through `sim/harness/gridspec.py` (via `sim/harness/dllbench.py`), submits each with `klt sim` (multi-unit requests go to the batch fleet; there is no local fallback and a failed submit fails the run), grades the envelopes, and writes `sim/false-lock/results/<UTC stamp>/` (decks, requests, envelopes, `record.md`; append-only). `BENCH_BUILD_ONLY=1` builds and stops. Environment knobs are listed in `sim/harness/bench-run.sh`; `BENCH_F0_HZ` picks the spec column (1e9 target, 5e8 fallback, 2e9 stretch) and `BENCH_TOL` its phase tolerance (0.02 / 0.05 / 0.01).
Exit codes: 0 pass; 2 a grid over `BENCH_MAX_UNITS` (60) without `BENCH_CONFIRM_UNITS=<units>`, nothing submitted (this grid on `dll_top` is one fleet job per unit); 1 harness fault (an error-severity diagnostic, a missing envelope, an axis that did not apply, or a corner the simulator errored on; a warning or info diagnostic, such as ngspice recovering an operating point, is quoted in `record.md` and the rows are still graded), 3 missing prerequisite, 6 harness fine but no pass verdict -- a corner failed its limits, or the row is NOT GRADED on this DUT; `record.md` says which.

**The DUT is the item-1 netlist**, `design/netlist/dll_top.spice` behind its bench wrapper (`sim/dut/dll_top.json`, `sim/dut/dll_top_bench.spice`): the wrapper gives the export the stand-in's port contract, ties VSS to 0 and drives no bias source: `VBP` is generated inside `dll_top` by `vbp_gen` (decision 0021). A result here is a result about the block, is "simulated", and `record.md` names the netlist it ran by sha256. `BENCH_DUT=sim/standin/dut.json` runs the same bench on the behavioural stand-in: a result about that model that does not satisfy T1 item 9. One 2 us unit of `dll_top` takes tens of minutes on the fleet, so a grid runs as one fleet job per unit (`sim/README.md`, "What a unit costs"); `BENCH_MAX_JOBS` caps the jobs in flight, and `BENCH_REDUCED_SET=1` runs the fast-iteration form (the three `reduced_set` corners at f0, from this bench's `reduced_states`: never a recorded spec result).

## Results

The #545 power-up diagnostic selected one `s5a_power_up` unit at 1 GHz,
mos_ff / 1.32 V / −40 °C, without a VCTRL preset. The archived DLL netlist
(`9d8997b6…`) predates the delayed TAPH sampling clock in decision 0032.
The first sample had VCTRL at 1.31994 V and the loaded LOCK pin at 57 nV. The
pin peaked at 0.354 µV in 2 µs (0.000000268022 of VDD) and never crossed
half supply. The archived envelope's `d8_03` and `d8_04` put consecutive
T8 rises at 513.8 ps and 1514.3 ps relative to the REF of `d8_03`. No rise
fell in the allowed 980–1020 ps interval. Row 8 failed and the whole-run
row-12 check passed. The startup CSV contains the original samples through
4 ns, including the maximum. [Row verdicts](results/20270101T033715Z-ff-startup/record.md) ·
[Startup samples](results/20270101T033715Z-ff-startup/startup.csv)

`results/20261207T145221Z/`: reduced set, start state 5b (enable at 200 ns while the clock runs), 2 us, three fleet jobs (klt 0.10.0, ngspice 47, c7i.4xlarge spot; each unit 1459 to 1848 s). **Simulated, never measured; not a spec result.** Harness PASS. No corner locked at f0 (rows 1, 2 and 8 NOT all corners pass): the control voltage sat on the high rail at tt and cycled across most of the range at ff, and the delay never reached one period at ss. LOCK read low at the end of every run, consistent with row 8 failing (row 12 end-of-run pass). That run covered state 5b at f0 on three corners. The full grid spans 1,575 units.
