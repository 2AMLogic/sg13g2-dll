# sim/phase

Spec rows 3, 4 and 5: output phases, adjacent-tap spacing and static phase error, locked, at f0, over all 45 corners (start state 1, since these rows grade the locked loop).

Simulated, never measured.

For taps 0..8 the delay from input edge j to tap edge j is measured on the 64-cycle window and averaged (`s0`..`s8`). Row 4: each of the 8 adjacent spacings `sp0`..`sp7` (tap7 to the reference tap8 included) within T/8 +- tol*T (`sperr*`). Row 5: `sterr` = |s8 - T|/T <= tol. Row 3 is structural: the DUT descriptor lists tap0..tap7 as outputs and tap8 as the reference, checked in `sim/harness/tests/test_dllbench.py`, and for the item-1 netlist also against its bench wrapper and the export's own port list in `sim/harness/tests/test_dllbench_item1_dut.py`. Every tap and LOCK drive 20 fF to VSS. This is the **schematic** result; the post-layout extracted result is the graded one for row 4 and is recorded separately (other T1 items). Monte Carlo is a separate recorded result and is not in this bench.

## Cold start

From a fresh clone with the PDK installed (`sim/pdk.json`: IHP-Open-PDK v0.3.0; `PDK_ROOT`, OSDI built by `sim/harness/common/build-osdi.sh`), with `design/netlist/dll_top.spice` present as committed:

```
sim/phase/run.sh
```

It builds the grid requests through `sim/harness/gridspec.py` (via `sim/harness/dllbench.py`), submits each with `klt sim` (multi-unit requests go to the batch fleet; there is no local fallback and a failed submit fails the run), grades the envelopes, and writes `sim/phase/results/<UTC stamp>/` (decks, requests, envelopes, `record.md`; append-only). `BENCH_BUILD_ONLY=1` builds and stops. Environment knobs are listed in `sim/harness/bench-run.sh`; `BENCH_F0_HZ` picks the spec column (1e9 target, 5e8 fallback, 2e9 stretch) and `BENCH_TOL` its phase tolerance (0.02 / 0.05 / 0.01).
Exit codes: 0 pass; 2 a grid over `BENCH_MAX_UNITS` (60) without `BENCH_CONFIRM_UNITS=<units>`, nothing submitted (this grid on `dll_top` is one fleet job per unit); 1 harness fault (an error-severity diagnostic, a missing envelope, an axis that did not apply, or a corner the simulator errored on; a warning or info diagnostic, such as ngspice recovering an operating point, is quoted in `record.md` and the rows are still graded), 3 missing prerequisite, 6 harness fine but no pass verdict -- a corner failed its limits, or the row is NOT GRADED on this DUT; `record.md` says which.

**The DUT is the item-1 netlist**, `design/netlist/dll_top.spice` behind its bench wrapper (`sim/dut/dll_top.json`, `sim/dut/dll_top_bench.spice`): the wrapper gives the export the stand-in's port contract, ties VSS to 0 and drives `VBP` at VDD - VCTRL from an ideal source, because no cell of the design generates it. A result here is a result about the block, is "simulated", and `record.md` names the netlist it ran by sha256. `BENCH_DUT=sim/standin/dut.json` runs the same bench on the behavioural stand-in: a result about that model that does not satisfy T1 item 9. One 2 us unit of `dll_top` takes tens of minutes on the fleet, so a grid runs as one fleet job per unit (`sim/README.md`, "What a unit costs"); `BENCH_MAX_JOBS` caps the jobs in flight, and `BENCH_REDUCED_SET=1` runs the fast-iteration form (the three `reduced_set` corners at f0, from this bench's `reduced_states`: never a recorded spec result).

## Results

`results/20261207T145221Z/`: reduced set, start state 5b (enable at 200 ns while the clock runs), 2 us, three fleet jobs (klt 0.10.0, ngspice 47, c7i.4xlarge spot; each unit 1412 to 1894 s). **Simulated, never measured; not a spec result.** Harness PASS; no corner locked. Over the last 64 cycles tap N sat 743.4 ps (tt), 1312.8 ps (ss) and 510.3 ps (ff) after the input edge against a 1000 ps period: worst adjacent spacing error 6.14 %, 4.81 % and 7.11 % of T, static phase error 25.66 %, 31.28 % and 40.56 %. These are the delays of a line held at its minimum delay (tt, ss) or cycling through supervisor resets (ff); rows 3, 4 and 5 read NOT all corners pass, and no figure here is a row 4 or row 5 one. The full grid (45 units) has not been run.
