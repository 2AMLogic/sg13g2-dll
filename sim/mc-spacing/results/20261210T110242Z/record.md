# mc-spacing record

**Simulated, post-layout extracted.** Spacing statistics use locked draws. Decision 0017 reserves limit selection for a separate record.

- DUT: `dll_top_pex`; netlists: `layout/dll_top/extract/dll_top.pex.spice` sha256 `4e4a09b01517629e`, `sim/dut/dll_top_bench.spice` sha256 `1248b4fa7942de8d`
- Extraction: `layout/dll_top/dll_top.gds` sha256 `8e55164aef4d275807f4b3a4f8d6f66fb0f35636252406cf8bf9f9c643aae244`; klt extract --deck sg13g2 --top dll_top --parasitics, klt 0.10.1.dev1554+g28e293d6a7a0 (lumped RC); run record `layout/dll_top/extract/README.md`
- f0 1e+09 Hz, run 2e-06 s, tmax 2e-11 s, start state s1_min_rail (lock assessment window = the last 64 cycles; tap delays are its means)
- Locked: every spacing measured, worst |T8 delay - T| / T <= 0.02 and VCTRL span <= 5 mV over the window (the predicate sim/phase grades); any other draw is counted and listed, never dropped
- Estimator: sample standard deviation (n-1) of each adjacent spacing sp_k = s(k+1)-s(k) and of the per-draw worst |sp_k - T/8| over the locked draws. Sigma is available from two locked draws and its approximate chi-square 95 % interval (Wilson-Hilferty) from three.
- Scope: spacing is for ports T0..T8 of the extracted `dll_top`, from the layout as committed: the tap buffers, their top-level routes and whatever the netlist connects to them included, not the `delay_line` tap pins. Capacitance to AC ground (the substrate net and VSS) in the staged netlist is T0 8.8, T1 8.9, T2 9.1, T3 9.3, T4 96.0, T5 9.6, T6 9.8, T7 9.9, T8 153.5 fF: the fan-out taps T4 and T8 carry 10.4x and 16.6x the median of the other seven. `klt extract` models no lateral coupling on the sg13g2 deck (2AMLogic/klayout-tools#9653).

| request | corner | draws | locked | VCTRL over the windows (V) | T8 after REF (ps) |
|---|---|---|---|---|---|
| f100_tt | mos_tt_mismatch/1.2 V/27 C | 1 | 0 | 0.9759..0.9860 | 1635 |
| f100_ff | mos_ff_mismatch/1.32 V/-40 C | 1 | 0 | 0.7291..0.7353 | 1285 |

## f100_tt

- corner: mos_tt_mismatch/1.2 V/27 C
- seed 20261210, n 1, vary mismatch, seed_scope per_corner
- ngspice (as run): ngspice 47; engine host: worker
- backend: batch
- batch jobs: {"f100_tt": {"job_id": "klt-sim-80565342669e", "instance_type": "m7i.4xlarge", "ami_id": null, "lifecycle": "spot"}}
- draws: 1; locked: 0; not locked: 1 -- mc0 (perr 63.53 % > 2 %, vc pp 10.15 mV > 5 mV)

| draw | seed | T8 after REF (ps) | T8 / T | T8 drift over the window (ps) | perr (%) | vc min (V) | vc max (V) | vc pp (mV) | at the start preset | LOCK at end | sp0 .. sp7 (ps) | ngspice run (s) |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| mc0 | 1119341404 | 1635.3 | 1.64 | 0.0 | 63.53 | 0.9759 | 0.9860 | 10.15 | no | low | 170.9 / 153.8 / 145.8 / 265.8 / 72.8 / 169.1 / 176.0 / 295.2 | 2705 |

No draw sat at its start preset: VCTRL ended at 0.9759..0.9860 V against the 1.200 V preset, and T8 sits 1635 ps after REF, 1.64 periods, in the final window of the 2 us run.

No spacing sigma for this request: 0 locked draw(s), and a standard deviation needs two.

## f100_ff

- corner: mos_ff_mismatch/1.32 V/-40 C
- seed 20261210, n 1, vary mismatch, seed_scope per_corner
- ngspice (as run): ngspice 47; engine host: worker
- backend: batch
- batch jobs: {"f100_ff": {"job_id": "klt-sim-aa734f52f92f", "instance_type": "m7i.4xlarge", "ami_id": null, "lifecycle": "spot"}}
- draws: 1; locked: 0; not locked: 1 -- mc0 (perr 28.49 % > 2 %, vc pp 6.22 mV > 5 mV)

| draw | seed | T8 after REF (ps) | T8 / T | T8 drift over the window (ps) | perr (%) | vc min (V) | vc max (V) | vc pp (mV) | at the start preset | LOCK at end | sp0 .. sp7 (ps) | ngspice run (s) |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| mc0 | 1119341404 | 1284.9 | 1.28 | 0.0 | 28.49 | 0.7291 | 0.7353 | 6.22 | no | low | 136.9 / 126.4 / 119.1 / 205.3 / 62.5 / 132.5 / 137.3 / 235.6 | 2552 |

No draw sat at its start preset: VCTRL ended at 0.7291..0.7353 V against the 1.320 V preset, and T8 sits 1285 ps after REF, 1.28 periods, in the final window of the 2 us run.

No spacing sigma for this request: 0 locked draw(s), and a standard deviation needs two.

## Simulator notices

- f100_tt.envelope.json mos_tt_mismatch/Vdd=1.200_vic=1.000_vtclk=-1.000_vtdis=100000.000_vton=-1.000_vtre=100000.000V/27C/mc0: [dc_homotopy_recovery] DC operating point recovered via dynamic gmin stepping (recovered via dynamic_gmin_stepping)
- f100_ff.envelope.json mos_ff_mismatch/Vdd=1.320_vic=1.000_vtclk=-1.000_vtdis=100000.000_vton=-1.000_vtre=100000.000V/-40C/mc0: [dc_homotopy_recovery] DC operating point recovered via dynamic gmin stepping (recovered via dynamic_gmin_stepping)

## Problems

- f100_tt: 0 locked draw(s): no sigma
- f100_ff: 0 locked draw(s): no sigma
