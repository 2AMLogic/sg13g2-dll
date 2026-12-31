# sim/mc-spacing

Post-layout Monte Carlo of the adjacent-tap spacing (issue #173; precondition of decision 0017 for a statistical row 4 limit). Lock assessment from start state 1 (as in `sim/phase`), 1 GHz, corners ss/1.08 V/125 C, tt/1.20 V/27 C, ff/1.32 V/-40 C, `monte_carlo` n = 32 per corner, `vary: mismatch` on `mos_<c>_mismatch`, seed 20261210, `seed_scope: per_corner`; each corner has a negative control (`mos_<c>`, n = 2) whose sigma must be exactly 0. DUT: `dut.json`, the extracted `dll_top` of `layout/dll_top/extract/` behind the `sim/dut` wrapper. Measurements are `sim/phase`'s (`sp0`..`sp7`); limits are dropped, so this bench reports sigma and grades nothing. **Simulated, never measured. No limit value is proposed** (0017; separate record, #41).

```
sim/mc-spacing/run.sh            # 102 units (3 x 32 + 3 x 2): needs MCSPACING_CONFIRM_UNITS=102; MCSPACING_BUILD_ONLY=1 builds only
MCSPACING_MC_N=1 MCSPACING_MC_CORNERS=tt,ff MCSPACING_MC_NO_CONTROL=1 sim/mc-spacing/run.sh   # a one-draw probe of two corners: 2 units
MCSPACING_DELAY_RANGE=1 sim/mc-spacing/run.sh   # the open-loop delay range below: 2 requests x 21 units of about half a minute each
```

The corner set and the draw count are the runner's, within the fleet budget (`MCSPACING_MC_CORNERS`, `MCSPACING_MC_N`, `MCSPACING_MC_NO_CONTROL`; the `# Env:` lines of `run.sh`); the manifest records what was built.

`summarize.py` checks each returned corner and draw index against the saved request and lists every returned draw in `results/<UTC stamp>/record.md`. The table includes the final-window T8 delay and drift, `perr`, the VCTRL window, LOCK, and all eight spacings. The lock predicate comes from `sim/phase`. With complete request coverage, two locked draws give a sample sigma for each spacing and for the worst |sp − T/8|. The approximate chi-square 95 % interval requires three locked draws. The report returns an incomplete status if coverage, sigma, or the interval is missing, or if a negative control fails its lock or zero-spread check. The record cites the GDS hash from `dut.json` and reports tap capacitance to AC ground from the staged deck and the deck's lateral-coupling limit. For a known extraction, it describes the tap routes after verifying the full PEX digest from the run manifest against the staged PEX bytes. The current decision 0024 deck has about 127.1–127.3 fF to AC ground on the seven ordinary taps, 145.4 fF on T4 and 166.1 fF on T8 before the 20 fF external loads.

## Open-loop delay range

`delay_range.py` tests whether the sampled nominal REF-to-T8 delays bracket one period. Each unit holds VCTRL at one of seven voltages from 1.0 to 0.4 of VDD with an ideal source. The DUT generates VBP internally. REF is a 1 GHz clock with 100 ps edges, EN is high from power-up, and each tap drives 20 fF. The deck measures the delay between the fourth REF and tap rises at VDD/2, then repeats the measurement at the sixth rise to check settling. Each run lasts 12 ns. The schematic DUT (`sim/dut/dll_top.json`) runs on the same grid as a control.

The report checks every returned unit against the saved request. It reports the measured delays at each corner and interpolates between adjacent samples that bracket one period. A missing or duplicate unit makes the request incomplete. A missing settling check, a T8 delay that changes by more than 1 % between rises, or a missing fourth-rise T8 delay above a measured voltage leaves that corner's range undetermined. The table preserves the individual tap readings, including those at low voltages where neither requested T8 delay was available.

The seven voltages of a corner are seven units, not one deck with seven DUTs: side by side, the edges of seven instances multiply the simulator's small steps, and a first attempt with seven instances per corner did not finish 12 ns in the 600 s allowed per corner (it produced no result and is not kept). One unit of the extraction runs 26 to 62 s, so the whole probe is 7 jobs per request.

## Four unlocked draws and no one-period bracket in the sampled sweep

At 1 GHz, all four closed-loop draws failed the lock predicate in the final 64 cycles. In a separate nominal open-loop sweep, every measured REF-to-T8 delay exceeded 1 ns across the seven sampled VCTRL settings per corner. There is no spacing sigma yet. **Simulated, post-layout extracted, never measured.**

Closed loop, over the spec's 2 us run from start state 1:

| corner | draws | VCTRL in the final 64 cycles | T8 after REF | LOCK |
|---|---|---|---|---|
| ss / 1.08 V / 125 C | 2 (control, `results/20261210T100000Z/`) | 1.074-1.085 V, the start preset | 3561 ps, 3.56 periods | low |
| tt / 1.20 V / 27 C | 1 (`results/20261210T110242Z/`) | 0.976-0.986 V | 1635 ps, 1.64 periods | low |
| ff / 1.32 V / -40 C | 1 (`results/20261210T110242Z/`) | 0.729-0.735 V | 1285 ps, 1.28 periods | low |

Open loop (`results/20261210T125800Z/`): the shortest REF-to-T8 delay measured on the grid, against the schematic DUT swept the same way.

| corner | extracted: shortest T8 | T8 / T | at VCTRL | schematic: shortest T8 | one period on the schematic |
|---|---|---|---|---|---|
| ss / 1.08 V / 125 C | 3561 ps | 3.56 | 0.972 V | 1174 ps | none: 1.17 T at the shortest |
| tt / 1.20 V / 27 C | 1635 ps | 1.64 | 1.20 V | 749 ps | at about 0.68 V |
| ff / 1.32 V / -40 C | 1072 ps | 1.07 | 1.32 V | 510 ps | at about 0.60 V |

- At tt the closed-loop T8 delay was 1635 ps at about 0.98 V. The neighbouring open-loop settings of 0.96 and 1.08 V gave 1673 and 1642 ps. At ff the closed-loop value was 1285 ps at about 0.73 V, compared with 1072 ps at VDD. The two ss controls ended near the start preset. These four runs cover start state 1 for 2 µs.
- The schematic control agrees with earlier simulations. At VDD, tt, ss and ff give 749, 1174 and 510 ps, respectively, matching cycle 5 of the closed-loop smoke run. At ff the sweep brackets 1 ns near the previously recorded 0.597 V. [Closed-loop smoke](../dll-top-smoke/results/20261209T234213Z/) · [Delay closure](../delay-closure/results/20261209T233924Z/)
- At tt and VCTRL = VDD, REF→T0 takes 175.41 ps on the extraction and 143.07 ps on the schematic (1.23×). T3→T4 spacing is 262.82 versus 78.64 ps, and T7→T8 spacing is 319.17 versus 101.26 ps. These port measurements include the buffers, routing and loads together. T4 and T8 carry 96 and 153 fF to ground in the extracted netlist, compared with about 9 fF on the other taps. [Sweep record](results/20261210T125800Z/record.md)
- At the lowest voltages with both T8 measurements, the fourth- and sixth-rise delays differed by up to 8.5 ps (0.2 %). At the sampled voltages below 0.6 of VDD at tt, 0.7 at ss and 0.5 at ff, neither requested T8 rise produced a delay measurement within 12 ns.

The tt and ff draws were submitted with `klt sim --backend batch --submit-only --wait-for-capacity 600` and collected with `--attach`, which writes the envelope the blocking form writes. Each ran about 43-45 minutes on one m7i.4xlarge Spot instance, and `klt sim --job-status` read `stale: true` from the 15th minute of both while they were still running (2AMLogic/klayout-tools#9712). The sweep was submitted the same way, in 7 jobs per request.

The corner grid (n = 32) waits for a DUT that locks. The sweep is the check to repeat first after any change to the schematic or the layout: about half a minute a unit, against 45 minutes for one closed-loop draw.

The first extraction failed to converge after its reordered pins miswired the bench wrapper. The current extraction uses the schematic pin order. [Extraction details](../../layout/dll_top/extract/README.md)
