# sim/mc-spacing

Post-layout Monte Carlo of the adjacent-tap spacing (issue #173; precondition of decision 0017 for a statistical row 4 limit). Lock assessment from start state 1 (as in `sim/phase`), 1 GHz, corners ss/1.08 V/125 C, tt/1.20 V/27 C, ff/1.32 V/-40 C, `monte_carlo` n = 32 per corner, `vary: mismatch` on `mos_<c>_mismatch`, seed 20261210, `seed_scope: per_corner`; each corner has a negative control (`mos_<c>`, n = 2) whose sigma must be exactly 0. DUT: `dut.json`, the extracted `dll_top` of `layout/dll_top/extract/` behind the `sim/dut` wrapper. Measurements are `sim/phase`'s (`sp0`..`sp7`); limits are dropped, so this bench reports sigma and grades nothing. **Simulated, never measured. No limit value is proposed** (0017; separate record, #41).

```
sim/mc-spacing/run.sh            # 102 units (3 x 32 + 3 x 2): needs MCSPACING_CONFIRM_UNITS=102; MCSPACING_BUILD_ONLY=1 builds only
MCSPACING_MC_N=1 MCSPACING_MC_CORNERS=tt,ff MCSPACING_MC_NO_CONTROL=1 sim/mc-spacing/run.sh   # a one-draw probe of two corners: 2 units
```

The corner set and the draw count are the runner's, within the fleet budget (`MCSPACING_MC_CORNERS`, `MCSPACING_MC_N`, `MCSPACING_MC_NO_CONTROL`; the `# Env:` lines of `run.sh`); the manifest records what was built.

`summarize.py` writes `results/<UTC stamp>/record.md`: one table of every draw with the figures the lock predicate reads (T8 after REF and its drift over the window, `perr`, the VCTRL window, LOCK, the eight spacings), and per request the draw count, how many locked (a draw that does not lock is counted and listed, never dropped) and, with at least two locked draws, sigma of each spacing and of the worst |sp - T/8| with the chi-square 95 % interval. The lock predicate is `sim/phase`'s. The record names the layout the netlist was extracted from (`extracted_from` in `dut.json`; a unit test holds that hash to the committed GDS) and states the scope next to every number: ports T0..T8 of the extracted `dll_top`, the T4 and T8 fan-out load read from the staged netlist, and no lateral coupling. It exits 1 when a request has no sigma or a control shows spread.

## Status: the extracted loop locks at no reduced corner

Three probes of the committed extraction at 1 GHz over the spec's 2 us run, start state 1. None met the lock predicate, so there is no spacing sigma yet. **Simulated, post-layout extracted, never measured.**

| corner | draws | VCTRL in the final 64 cycles | T8 after REF | LOCK |
|---|---|---|---|---|
| ss / 1.08 V / 125 C | 2 (control, `results/20261210T100000Z/`) | 1.074-1.085 V, the start preset | 3561 ps, 3.56 periods | low |
| tt / 1.20 V / 27 C | 1 (`results/20261210T110242Z/`) | 0.976-0.986 V | 1635 ps, 1.64 periods | low |
| ff / 1.32 V / -40 C | 1 (`results/20261210T110242Z/`) | 0.729-0.735 V | 1285 ps, 1.28 periods | low |

- At ss the line never left its minimum-delay preset: its shortest REF-to-T8 delay on this extraction is 3.56 ns.
- At tt and ff the loop left the preset and T8 held 1.64 and 1.28 periods, unchanged to 0.1 ps across the window. The schematic's open-loop control law puts tt's 0.98 V within 3 % of that corner's shortest delay (0.739 ns at 0.96 V against 0.718 ns at 1.20 V, `sim/delay-closure/results/20261209T233924Z/`), so the shortest delay on this extraction is about 1.6 ns at tt: above one period.
- Before extraction the same netlist and start read 1.174 ns (ss), 0.749 ns (tt) and 0.510 ns (ff) at cycle 5 (`sim/dll-top-smoke/results/20261209T234213Z/`). The extraction more than doubles the step of an unloaded tap: 260 ps against 114 ps at ss, about 160 ps against 72 ps at tt (open loop, `sim/delay-closure/results/20261209T233924Z/`), and the T4 and T8 tap buffers add 108 ps and 1193 ps at ss.
- Not shown by these final-window figures: whether tt and ff were still moving toward a multiple of the period, and which stage kept ss on its preset. Both need the sampled delay profile of `sim/lock-time` on this DUT.

The tt and ff draws were submitted with `klt sim --submit-only --wait-for-capacity 600` and collected with `--attach`, which writes the envelope the blocking form writes. Each ran about 43-45 minutes on one m7i.4xlarge Spot instance, and `klt sim --job-status` read `stale: true` from the 15th minute of both while they were still running.

The corner grid (n = 32) waits for a DUT that locks; the one-draw probe above is the check to repeat first after any change to the schematic or the layout.

The first extraction failed to converge after its reordered pins miswired the bench wrapper. The current extraction uses the schematic pin order. [Extraction details](../../layout/dll_top/extract/README.md)
