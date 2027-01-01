# Movement sensor step thresholds and quiet current

This schematic bench for #323 drives one `vmov_cmp` at a fixed VCTRL bias and observes the qualified detector receiver. Its [first tt run](results/20270101T034910Z-tt0600/record.md) covers a single operating point on the decision 0031 circuit.

## What the bench measures

The deck starts with the committed `design/netlist/lock_detector.spice`. It connects `STILL` to the third input of the detector's `XGN` NAND, ties the other two inputs to the corner VDD, and copies the exported receiver from `XGN` through the latch and output drivers. `bad` drives both `XGI` and the latch reset input. `good` sees all seven counter reset inputs. REF stays at zero and LOCK carries 20 fF. A falling `good` crossing at half the corner VDD defines a receiver trip. This bench grades individual steps. Row 12's loaded-LOCK timing requires the clocked detector.

Each outward 200 ps edge starts at the named bias. For each amplitude of 1, 2, 3, 4, 5, 6, 7, 8, 12 and 20 mV the bench applies a positive step and a negative step in that order. It holds the new level for 700 ns, returns to the bias in 200 ps, and waits 1100 ns before the next challenge. The simulation begins from the DC operating point and the first edge starts at 100 ns. The step resolution is 1 mV through 8 mV, with additional points at 12 and 20 mV. Every bias and step stays within the 1.08 V minimum supply.

The evaluator checks the window from 40 ns to 1 ns before each outward edge and the equivalent final window. The filter drop `v(xmov.vsb0)-v(xmov.vsb)` must be within 50 µV of its initial DC baseline. Each of `STILL`, `bad` and `good` must vary by at most 1% of VDD over the window. These bench tolerances resolve settling against the 1 mV input ladder. A held quiet receiver also requires `bad` below and `good` above half-supply throughout the window. The report records quiet failures, unsettled starts and failed returns separately.

The envelope retains half-rail crossings for all three nodes across the complete waveform. The per-step report includes outward extrema, crossings, GOOD low-pulse widths and recovery at centre. A low pulse still open at 700 ns has an observed duration and a null completed width. A boundary between 10% and 90% of rail on an extremum marks a partial swing. Missed steps are held outward challenges of at least 5 mV. Spurious trips occur below 5 mV. A constant high or low GOOD across the complete ladder is reported as stuck over the tested stimulus. One-sided bounds, reversals and unclassified rungs remain visible.

A zero-volt series source between VDD and the sensor supplies a positive current into the sensor. The bench averages this current from 50 to 99 ns and multiplies it by the corner VDD for quiet power. The receiver runs from the separate VDD connection. Row 10's proposed ≤5 mW applies to the complete DLL averaged over 64 locked cycles.

## Campaign and replay

Use a pinned IHP SG13G2 v0.3.0 install with its four OSDI models, set `PDK_ROOT` to its parent and put a runner-compatible `klt` on PATH. The local tt run used klt 0.10.9 and ngspice 47. Fetch `origin/main` before staging. The generator checks that the detector matches that revision and saves the main commit, DUT, grid, deck and request hashes. Start each phase in a fresh directory. The requests reference the staging host's OSDI paths, so regenerate them on replay.

```bash
bench=sim/vmov-pvt-mismatch
out="$bench/results/$(date -u +%Y%m%dT%H%M%SZ)"
"$bench/run.sh" smoke "$out-smoke"
```

From a batch-submit worker, the following run the full diagnostic. Every multi-unit phase uses `klt sim --backend batch --wait-for-capacity 600`. The runner keeps each request, envelope, stderr and artifacts, continues independent requests after a failure, and writes `evaluation.json` with the requested denominator. The passive and same-seed repeat phases consume the indicated earlier phase.

```bash
"$bench/run.sh" nominal "$out-nominal"
"$bench/run.sh" passive "$out-passive" "$out-nominal/limiting.json"
"$bench/run.sh" mismatch "$out-mismatch"
"$bench/run.sh" control "$out-control"
"$bench/run.sh" repeat "$out-repeat" "$out-mismatch"
```

| Phase | Simulation plan |
|---|---|
| Nominal | 45 points from `sim/corners.json` × 5 biases of 0.600, 0.783, 0.850, 0.895 and 1.000 V. Each of the 225 units uses `res_typ` and `cap_typ`. |
| Passive | All eight non-typical combinations of `res_{typ,bcs,wcs}` and `cap_{typ,bcs,wcs}` at the three reduced points × five biases (120 units), plus eight per additional selected limiting point. |
| Mismatch | 32 draws at each reduced corner × 0.600 and 0.895 V (192 units). `mos_{tt,ss,ff}_mismatch`, `res_typ_mismatch` and `cap_typ_mismatch` model the sensor and receiver together. |
| Control | Two draws with the same seeds at each of the six mismatch operating points, using the deterministic sections. The evaluator compares every scalar and crossing list at the envelope's reported precision. |
| Repeat | An independent request repeats draw indices 0 and 1 at each mismatch point. The comparison requires the same engine and staged inputs, per-draw seeds and reported observations. |

The passive phase takes the observed limiting points from the nominal report, including ties at either end of each polarity bound, extrema of sensor power and longest observed GOOD low duration, quiet or recovery failures and one-sided, non-monotonic or incomplete brackets. Missing nominal solves have no observed extrema. The reduced-set-only passive run also works with the third argument omitted. The finite test set cannot establish a global worst case across all combinations.

The pinned PDK's `resistors_mod_mismatch.lib` enables the `rppd` instance variations in sheet resistance, width and length. In `capacitors_mod_mismatch.lib` the `cap_cmim` instance applies an area-scaled `agauss` draw to capacitance. The MOS mismatch sections enable the subcircuit mismatch draws. The request seed is 20270101 with `seed_scope: shared`. Draws at different corners and biases share seed indices. Each draw traverses both polarities and every amplitude in one transient. Fractions retain counts of affected, classifiable and requested draws. These are observed frequencies in 32 draws per condition. They do not establish tail yield or separate offset sources.

To stage requests without submitting, run `python3 -I "$bench/probe.py" MODE NEW_DIRECTORY` and optionally pass `--limiting` for the passive phase. To check archived envelopes, run `python3 -I "$bench/evaluate.py" RESULT_DIRECTORY`, adding `--repeat-of ORIGINAL_MC_DIRECTORY` for a mismatch replay. An incomplete run exits nonzero and reports missing or invalid units. Simulation inputs and results describe the DUT hash in that archive. The older #346 thresholds and decision 0019 offset estimate use another circuit.
