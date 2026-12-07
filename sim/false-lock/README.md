# sim/false-lock (lock range / false lock)

Spec rows 1, 2, 8 and 12: the lock range (Locked predicate at 0.8-1.2 x f0, rows 1 and 2), false lock and the lock-status output, from every start state at every frequency of row 2 and every corner.

Simulated, never measured.

Start states (`sim/harness/dllbench.py`, `STATES`): 1 min-delay rail, 2 max-delay rail, 3 mid-range, 4 the two presets where nominal delay is 0.5 T and 1.5 T (from the DUT's `delay_law`), 5 enable cases (power-up with no preset, enable while the clock runs, re-enable after a disable with the control voltage left, clock absent at enable and started later). They are the `--ic` axis (`vic`, `vton`, `vtdis`, `vtre`, `vtclk`, swept through `corners.supply_v`); `dllbench.py grade` reads each source back (`*_seen`, `ic_seen`, `tclk_edge`) and the run fails if an axis did not take effect. The rail presets follow the DUT's control polarity (for `dll_top` VCTRL high is the short-delay end, so state 1 presets the high rail), and state 4 is interpolated on the DUT's delay law, clipped to the law's nearest end where the line cannot reach the boundary: on `dll_top` 0.5 T is under its minimum delay at every frequency of row 2 and 1.5 T is over its largest tabulated delay, so state 4a is state 1's preset and state 4b state 3's. A preset two states share runs once; the manifest's `state_aliases` and `record.md` say which.

Rows 1 and 2 read the Locked predicate (last 64 input cycles each within tol*T of one period, control voltage moving < 5 mV; `perr`, `vcpp`) from the same units; `record.md` tabulates locked corners per frequency and start state. The spec grades row 2 from these start states, so one grid serves both (the former `sim/lock-range` bench was this grid run twice).

A run passes row 8 only if the last-64-cycle predicate holds at a delay of **exactly one period** (`round(d/T) == 1`) and the control voltage stays > 50 mV from both rails. LOCK (row 12) is sampled at the end of the run and must equal that verdict; a corner where it does not makes the row-12 end-of-run verdict fail (exit 6). This bench takes no `ls_*` samples, so its record says the 128-cycle latency is "NOT GRADED" here; `sim/lock-time` grades it (16-cycle resolution). `record.md` counts, per request and start state, locked, exactly-one-period, row-8-pass, LOCK-consistent and multi-period corners.

On the stand-in (`BENCH_DUT=sim/standin/dut.json`) the 0005 part-3 supervisor is not modelled, so start states 2-4 are expected to show lock at 2 T and LOCK asserted there: the bench is meant to show that, not hide it. On the item-1 netlist EN is high from power-up in states 1 to 4 and the supervisor's start then rests on its reset latch's operating-point solution, which `design/NOTES.md` says is defined only for EN low at power-up; the bench reports what it finds.

## Cold start

From a fresh clone with the PDK installed (`sim/pdk.json`: IHP-Open-PDK v0.3.0; `PDK_ROOT`, OSDI built by `sim/harness/common/build-osdi.sh`), with `design/netlist/dll_top.spice` present as committed:

```
sim/false-lock/run.sh
```

It builds the grid requests through `sim/harness/gridspec.py` (via `sim/harness/dllbench.py`), submits each with `klt sim` (multi-unit requests go to the batch fleet; there is no local fallback and a failed submit fails the run), grades the envelopes, and writes `sim/false-lock/results/<UTC stamp>/` (decks, requests, envelopes, `record.md`; append-only). `BENCH_BUILD_ONLY=1` builds and stops. Environment knobs are listed in `sim/harness/bench-run.sh`; `BENCH_F0_HZ` picks the spec column (1e9 target, 5e8 fallback, 2e9 stretch) and `BENCH_TOL` its phase tolerance (0.02 / 0.05 / 0.01).
Exit codes: 0 pass; 2 a grid over `BENCH_MAX_UNITS` (60) without `BENCH_CONFIRM_UNITS=<units>`, nothing submitted (this grid on `dll_top` is one fleet job per unit); 1 harness fault (an error-severity diagnostic, a missing envelope, an axis that did not apply, or a corner the simulator errored on; a warning or info diagnostic, such as ngspice recovering an operating point, is quoted in `record.md` and the rows are still graded), 3 missing prerequisite, 6 harness fine but no pass verdict -- a corner failed its limits, or the row is NOT GRADED on this DUT; `record.md` says which.

**The DUT is the item-1 netlist**, `design/netlist/dll_top.spice` behind its bench wrapper (`sim/dut/dll_top.json`, `sim/dut/dll_top_bench.spice`): the wrapper gives the export the stand-in's port contract, ties VSS to 0 and drives `VBP` at VDD - VCTRL from an ideal source, because no cell of the design generates it. A result here is a result about the block, is "simulated", and `record.md` names the netlist it ran by sha256. `BENCH_DUT=sim/standin/dut.json` runs the same bench on the behavioural stand-in: a result about that model that does not satisfy T1 item 9. One 2 us unit of `dll_top` takes tens of minutes on the fleet, so a grid runs as one fleet job per unit (`sim/README.md`, "What a unit costs"); `BENCH_MAX_JOBS` caps the jobs in flight, and `BENCH_REDUCED_SET=1` runs the fast-iteration form (the three `reduced_set` corners at f0, from this bench's `reduced_states`: never a recorded spec result).

## Results

`results/20261207T145221Z/`: reduced set, start state 5b (enable at 200 ns while the clock runs), 2 us, three fleet jobs (klt 0.10.0, ngspice 47, c7i.4xlarge spot; each unit 1459 to 1848 s). **Simulated, never measured; not a spec result.** Harness PASS. No corner locked at f0 (rows 1, 2 and 8 NOT all corners pass): the control voltage sat on the high rail at tt and cycled across most of the range at ff, and the delay never reached one period at ss. LOCK read low at the end of every run, consistent with row 8 failing (row 12 end-of-run pass). The other start states, the other four frequencies and the 45-corner set have not been run; the full grid is 1575 units.
