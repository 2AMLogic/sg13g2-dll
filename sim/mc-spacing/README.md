# sim/mc-spacing

Post-layout Monte Carlo of the adjacent-tap spacing (issue #173; precondition of decision 0017 for a statistical row 4 limit). Lock assessment from start state 1 (as in `sim/phase`), 1 GHz, corners ss/1.08 V/125 C, tt/1.20 V/27 C, ff/1.32 V/-40 C, `monte_carlo` n = 32 per corner, `vary: mismatch` on `mos_<c>_mismatch`, seed 20261210, `seed_scope: per_corner`; each corner has a negative control (`mos_<c>`, n = 2) whose sigma must be exactly 0. DUT: `dut.json`, the extracted `dll_top` of `layout/dll_top/extract/` behind the `sim/dut` wrapper. Measurements are `sim/phase`'s (`sp0`..`sp7`); limits are dropped, so this bench reports sigma and grades nothing. **Simulated, never measured. No limit value is proposed** (0017; separate record, #41).

```
sim/mc-spacing/run.sh            # 102 units (3 x 32 + 3 x 2): needs MCSPACING_CONFIRM_UNITS=102; MCSPACING_BUILD_ONLY=1 builds only
```

`summarize.py` writes `results/<UTC stamp>/record.md`: per corner the draw count, how many locked (a draw that does not lock is counted and listed, never dropped), sigma of each spacing and of the worst |sp - T/8| with the chi-square 95 % interval, and the scope caveats (ports T0..T8 of the extracted `dll_top`; the unmatched stream, where T4 and T8 carry about 96 fF and 153 fF of substrate capacitance against 9-10 fF on the others; no lateral coupling; decision 0023's matching is proposed on PR #418, not on `main`).

## Status: slow-corner control complete

The two ss control draws completed on the corrected extraction at 1 GHz, 1.08 V, and 125 °C. The draws were identical, and both failed the final 64-cycle lock criteria. The builder reported job wall times of 2254 s and 2493 s; independent verification of those wall times is open, because the fleet reports were unavailable. The archived draw ngspice runtimes (2242.291 s and 2480.782 s) are under the 3600 s job ceiling. [2026-12-10 result](results/20261210T100000Z/record.md)

The first extraction failed to converge after its reordered pins miswired the bench wrapper. The current extraction uses the schematic pin order. [Extraction details](../../layout/dll_top/extract/README.md)

Acquisition on the corrected netlist remains open under #173 and precedes the corner grid.
