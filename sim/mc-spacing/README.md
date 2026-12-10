# sim/mc-spacing

Post-layout Monte Carlo of the adjacent-tap spacing (issue #173; precondition of decision 0017 for a statistical row 4 limit). Locked (start state 1, as `sim/phase`), 1 GHz, corners ss/1.08 V/125 C, tt/1.20 V/27 C, ff/1.32 V/-40 C, `monte_carlo` n = 32 per corner, `vary: mismatch` on `mos_<c>_mismatch`, seed 20261210, `seed_scope: per_corner`; each corner has a negative control (`mos_<c>`, n = 2) whose sigma must be exactly 0. DUT: `dut.json`, the extracted `dll_top` of `layout/dll_top/extract/` behind the `sim/dut` wrapper. Measurements are `sim/phase`'s (`sp0`..`sp7`); limits are dropped, so this bench reports sigma and grades nothing. **Simulated, never measured. No limit value is proposed** (0017; separate record, #41).

```
sim/mc-spacing/run.sh            # 102 units (3 x 32 + 3 x 2): needs MCSPACING_CONFIRM_UNITS=102; MCSPACING_BUILD_ONLY=1 builds only
```

`summarize.py` writes `results/<UTC stamp>/record.md`: per corner the draw count, how many locked (a draw that does not lock is counted and listed, never dropped), sigma of each spacing and of the worst |sp - T/8| with the chi-square 95 % interval, and the scope caveats (ports T0..T8 of the extracted `dll_top`; which extraction ran, bound to the PEX hash in the manifest: the committed matched-tap extraction reports 126.7-126.9 fF to substrate on T0..T3, T5..T7, 144.0 fF on T4 and 164.1 fF on T8, the first unmatched one 8.8-10.0 fF, 95.9 fF and 153.4 fF; an extraction the script does not know is not described; no lateral coupling).

## Status: NOT RUN; blocked on the extracted netlist not simulating

On 2026-12-10 the ss negative control (n = 2, fleet, ngspice 47) and a local tt single draw ran the extracted netlist and both ended `status: error`: `nonconvergence` ("Dynamic gmin stepping failed") then `timestep_too_small` within 75 to 95 s, so no measurement exists. Tying the substrate net (`--substrate-tie-ohms 1`) did not change it. The schematic `dll_top` runs on the same deck. Cause found, fix applied, not re-run: the first extraction's `.SUBCKT dll_top` header order (`EN LOCK REF T0..T8 VCTRL VDD VSS`) differed from the schematic export's (`VDD REF EN T0..T8 LOCK VCTRL VSS`) that `sim/dut/dll_top_bench.spice` instantiates positionally, so supply, clock, enable, lock and control voltage landed on the wrong pins. `klt lvs` pairs by connectivity and stayed green. The netlist is re-extracted with `--pins` in the schematic order. Next step: re-run the ss negative control (n = 2) on the fixed netlist before any grid.

Also open: one extracted unit's cost is unmeasured; the schematic unit is 1283 to 1894 s and the fleet job ceiling 3600 s, so n = 32 x 3 corners may not fit.
