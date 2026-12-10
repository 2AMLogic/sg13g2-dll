# sim/power

Spec row 10: average supply power over the 64 locked cycles at f0, over all 45 corners; the limit (5 mW target) applies to the worst corner.

Simulated, never measured.

One request, 45 units, `pavg` in mW from `-i(Vdd)*v(vdd)`, on the item-1 netlist (`supply_current: true` in its descriptor, so the limit is attached). The tt / 1.20 V / 27 C value is in the same table. The wrapper drives no bias source, so the supply current of `vbp_gen` is in the figure. `BENCH_PMAX_MW` sets the column's limit.

The harness enforces that: the limit is attached to `pavg` only when the DUT descriptor declares `supply_current: true`. The stand-in draws no supply current (`sim/standin/dut.json` declares `false`): there the value is recorded with no limit and `record.md` reports row 10 **NOT GRADED on this DUT** rather than claiming a pass against a 0 mW reading.

## Cold start

From a fresh clone with the PDK installed (`sim/pdk.json`: IHP-Open-PDK v0.3.0; `PDK_ROOT`, OSDI built by `sim/harness/common/build-osdi.sh`), with `design/netlist/dll_top.spice` present as committed:

```
sim/power/run.sh
```

It builds the grid requests through `sim/harness/gridspec.py` (via `sim/harness/dllbench.py`), submits each with `klt sim` (multi-unit requests go to the batch fleet; there is no local fallback and a failed submit fails the run), grades the envelopes, and writes `sim/power/results/<UTC stamp>/` (decks, requests, envelopes, `record.md`; append-only). `BENCH_BUILD_ONLY=1` builds and stops. Environment knobs are listed in `sim/harness/bench-run.sh`; `BENCH_F0_HZ` picks the spec column (1e9 target, 5e8 fallback, 2e9 stretch) and `BENCH_TOL` its phase tolerance (0.02 / 0.05 / 0.01).
Exit codes: 0 pass; 2 a grid over `BENCH_MAX_UNITS` (60) without `BENCH_CONFIRM_UNITS=<units>`, nothing submitted (this grid on `dll_top` is one fleet job per unit); 1 harness fault (an error-severity diagnostic, a missing envelope, an axis that did not apply, or a corner the simulator errored on; a warning or info diagnostic, such as ngspice recovering an operating point, is quoted in `record.md` and the rows are still graded), 3 missing prerequisite, 6 harness fine but no pass verdict -- a corner failed its limits, or the row is NOT GRADED on this DUT; `record.md` says which. **On the stand-in (`BENCH_DUT=sim/standin/dut.json`) this bench exits 6**, not 0: that descriptor declares `supply_current: false`, so row 10 is NOT GRADED and there is no pass to report.

**The DUT is the item-1 netlist**, `design/netlist/dll_top.spice` behind its bench wrapper (`sim/dut/dll_top.json`, `sim/dut/dll_top_bench.spice`): the wrapper gives the export the stand-in's port contract, ties VSS to 0 and drives no bias source: `VBP` is generated inside `dll_top` by `vbp_gen` (decision 0021). A result here is a result about the block, is "simulated", and `record.md` names the netlist it ran by sha256. `BENCH_DUT=sim/standin/dut.json` runs the same bench on the behavioural stand-in: a result about that model that does not satisfy T1 item 9. One 2 us unit of `dll_top` takes tens of minutes on the fleet, so a grid runs as one fleet job per unit (`sim/README.md`, "What a unit costs"); `BENCH_MAX_JOBS` caps the jobs in flight, and `BENCH_REDUCED_SET=1` runs the fast-iteration form (the three `reduced_set` corners at f0, from this bench's `reduced_states`: never a recorded spec result).

## Results

`results/20261207T145221Z/`: reduced set, start state 5b (enable at 200 ns while the clock runs), 2 us, three fleet jobs (klt 0.10.0, ngspice 47, c7i.4xlarge spot; each unit 1283 to 1721 s). **Simulated, never measured; not a spec result.** Harness PASS. Average supply power over the last 64 cycles 1.825 mW (tt / 1.20 V / 27 C), 1.724 mW (ss / 1.08 V / 125 C) and 3.200 mW (ff / 1.32 V / -40 C), each under the 5 mW limit. No corner was locked, so row 10 reads NOT all corners pass: the row grades the power of a locked loop, and these are an unlocked one (held in reset at tt, resetting repeatedly at ff). The full grid (45 units) has not been run. This record predates `vbp_gen` (it ran with an ideal `VBP` source), so its figures do not include the bias generator's supply current.
