# sim/mc-spacing

Post-layout Monte Carlo of the adjacent-tap spacing (issue #173; precondition of decision 0017 for a statistical row 4 limit). Lock assessment from start state 1 (as in `sim/phase`), 1 GHz, corners ss/1.08 V/125 C, tt/1.20 V/27 C, ff/1.32 V/-40 C, `monte_carlo` n = 32 per corner, `vary: mismatch` on `mos_<c>_mismatch`, seed 20261210, `seed_scope: per_corner`; each corner has a negative control (`mos_<c>`, n = 2) whose sigma must be exactly 0. DUT: `dut.json`, the extracted `dll_top` of `layout/dll_top/extract/` behind the `sim/dut` wrapper. Measurements are `sim/phase`'s (`sp0`..`sp7`); limits are dropped, so this bench reports sigma and grades nothing. **Simulated, never measured. No limit value is proposed** (0017; separate record, #41).

```
sim/mc-spacing/run.sh            # 102 units (3 x 32 + 3 x 2): needs MCSPACING_CONFIRM_UNITS=102; MCSPACING_BUILD_ONLY=1 builds only
MCSPACING_MC_N=1 MCSPACING_MC_CORNERS=tt,ff MCSPACING_MC_NO_CONTROL=1 sim/mc-spacing/run.sh   # a one-draw probe of two corners: 2 units
MCSPACING_DELAY_RANGE=1 sim/mc-spacing/run.sh   # the open-loop delay range below: 2 requests x 21 units of about half a minute each
```

The corner set and the draw count are the runner's, within the fleet budget (`MCSPACING_MC_CORNERS`, `MCSPACING_MC_N`, `MCSPACING_MC_NO_CONTROL`; the `# Env:` lines of `run.sh`); the manifest records what was built.

`summarize.py` writes `results/<UTC stamp>/record.md`: one table of every draw with the figures the lock predicate reads (T8 after REF and its drift over the window, `perr`, the VCTRL window, LOCK, the eight spacings), and per request the draw count, how many locked (a draw that does not lock is counted and listed, never dropped) and, with at least two locked draws, sigma of each spacing and of the worst |sp - T/8| with the chi-square 95 % interval. The lock predicate is `sim/phase`'s. The record names the layout the netlist was extracted from (`extracted_from` in `dut.json`; a unit test holds that hash to the committed GDS) and states the scope next to every number: ports T0..T8 of the extracted `dll_top`, the T4 and T8 fan-out load read from the staged netlist, and no lateral coupling. It exits 1 when a request has no sigma or a control shows spread.

## Open-loop delay range

A draw that does not lock leaves a question the closed loop cannot answer in 2 us: does any control voltage make the line's REF-to-T8 delay one period? `delay_range.py` answers it the way `sim/delay-closure` does on the schematic, on this bench's DUT through the bench wrapper. One unit holds the DUT at one control voltage: VCTRL is an ideal source at 1.0 .. 0.4 of the corner's VDD, the loop's own control overridden and VBP generated inside the DUT; REF is the 1 GHz clock with the spec's 100 ps edges, EN is high from power-up and every tap drives 20 fF. REF-to-tap is read at VDD/2 on REF's 4th rising edge, with the 6th as a settling check, over a 12 ns run. The schematic DUT (`sim/dut/dll_top.json`) is built beside it as a control. `summarize` writes the delay law per corner and, for each, whether one period lies on the grid and where; it reports delay only and grades nothing. It exits 1 on a harness fault, a missing envelope, a T8 delay that moves more than 1 % between the two edges, or a control voltage without a T8 edge anywhere but the low end of the grid.

The seven voltages of a corner are seven units, not one deck with seven DUTs: side by side, the edges of seven instances multiply the simulator's small steps, and a first attempt with seven instances per corner did not finish 12 ns in the 600 s allowed per corner (it produced no result and is not kept). One unit of the extraction runs 26 to 62 s, so the whole probe is 7 jobs per request.

## Status: the extracted delay line cannot make one period at any reduced corner

Four closed-loop draws and one open-loop sweep of the committed extraction at 1 GHz. No draw met the lock predicate, and the sweep shows why: the shortest REF-to-T8 delay on this extraction is above one period at ss, at tt and at ff. There is no spacing sigma yet. **Simulated, post-layout extracted, never measured.**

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

- **No control voltage makes one period at any of the three corners**, so no start state and no run length locks this extraction to one period. At tt the delay barely depends on VCTRL above 0.7 of VDD (1635 to 1753 ps) and at ss it is flat (3561 to 3762 ps); at ff it rises from 1072 to 1535 ps over 1.0 to 0.5 of VDD, still short of two periods.
- The sweep settles what the tt and ff draws left open. At tt the closed loop was on its shortest delay: 1635 ps at 0.98 V, where the open loop reads 1642 to 1673 ps. At ff it had left its shortest delay, 1285 ps at 0.73 V against 1072 ps at VDD. At ss the line sat on its start preset at its shortest delay. What the closed loop would do with a longer run is not measured; it cannot reach one period.
- The schematic control reproduces the committed records: 749, 1174 and 510 ps at VDD are the closed-loop smoke's figures at cycle 5 (`sim/dll-top-smoke/results/20261209T234213Z/`), and ff's one-period voltage is the 0.597 V of `sim/delay-closure/results/20261209T233924Z/`.
- The extraction more than doubles every part of the path, at VCTRL = VDD. The step between neighbouring taps is 162 ps against 72 ps on the schematic at tt (260 against 113 at ss, 104 against 48 at ff); REF to T0 is 175 ps against 143 ps at tt. The T4 fan-out route adds about 101 ps to its tap buffer at tt against 7 ps before extraction (108 ps against 12 ps at ss), and T8's about 158 ps against 30 ps at tt (1197 ps against 43 ps at ss). T4 and T8 carry 96 fF and 153 fF of extracted capacitance to ground against 9 fF on the other taps (`record.md` of the sweep).
- At the lowest control voltages that gave an edge, T8 drifted by up to 8.5 ps (0.2 %) between REF's 4th and 6th edge, the bias generator still settling; at VDD the drift is 0.8 to 3.6 ps. Below 0.6 of VDD at tt, 0.7 at ss and 0.5 at ff, T8 gave no edge inside the 12 ns run.

The tt and ff draws were submitted with `klt sim --submit-only --wait-for-capacity 600` and collected with `--attach`, which writes the envelope the blocking form writes. Each ran about 43-45 minutes on one m7i.4xlarge Spot instance, and `klt sim --job-status` read `stale: true` from the 15th minute of both while they were still running (2AMLogic/klayout-tools#9712). The sweep was submitted the same way, in 7 jobs per request.

The corner grid (n = 32) waits for a DUT that locks. The sweep is the check to repeat first after any change to the schematic or the layout: about half a minute a unit, against 45 minutes for one closed-loop draw.

The first extraction failed to converge after its reordered pins miswired the bench wrapper. The current extraction uses the schematic pin order. [Extraction details](../../layout/dll_top/extract/README.md)
