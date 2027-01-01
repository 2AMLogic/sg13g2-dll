# Phase window of the lock detector with a 100 ps REF edge (#556)

With the spec's 100 ps input edge the committed detector's phase window sits late. In
schematic simulation at the three reduced corners it rejects a static error of −20 ps in
five of the six corner and TAPN-edge cases. With a 30 ps TAPN edge, ff rejects zero
error. At tt the early boundary lies between −1 ps (rejected) and 0 ps (accepted, with
`LOCK` rising at 67.957 ns). Every boundary is bracketed to 1 ps. The detector also
accepts errors far above +20 ps at every corner. All numbers are simulated, never
measured. The reduced set is for diagnosis only.

## Stimulus and definitions

- **DUT**: the committed `design/netlist/lock_detector.spice` (SHA-256
  `b9f7fd4234f479f854fdd256ba98db6c6d7cdfce45bfb17e7419896e145f0caa`), schematic level,
  standalone. One deck, [`decks/window.spice`](decks/window.spice) (SHA-256 `52cfb82e…`),
  serves every unit.
- **Corners**: the reduced set of `sim/corners.json` (tt / 1.20 V / 27 °C, ss / 1.08 V /
  125 °C, ff / 1.32 V / −40 °C) with `res_typ` and `cap_typ`.
- **Clocks**: 1 GHz, 50 % duty, swinging 0 to the corner's VDD. REF has 100 ps linear
  edges. TAPN has 30 ps or 100 ps linear edges (`tap_edge_ps`).
- **VCTRL**: an ideal 0.895 V source. **LOCK** drives 20 fF.
- **Error**: `e = t↑(TAPN) − t↑(REF) − 1 ns`, both crossings at the corner's VDD/2. The deck
  places the TAPN crossing `e_ps` after the next REF crossing. The simulated value is read
  back from the 128 paired crossings of the graded cycles and equals the set value to
  within 0.01 ps in every unit (the evaluator rejects the run otherwise).
- **Settling interval**: REF edges 0 to 63 (0 to 64.55 ns). No 64-cycle window exists
  before edge 64, and `active` rises inside it.
- **Graded cycles**: REF edge 64, the first at which the predicate can hold, to edge 192,
  the assertion deadline (64.55 to 192.55 ns). The run ends at 200 ns.
- **Thresholds**: a node is *high* if its minimum over the graded cycles is at least
  0.8 VDD, *low* if its maximum is at most 0.2 VDD, and *unsettled* otherwise. Crossings
  are counted at VDD/2.
- **Verdict**: *accept* means LOCK rises by the deadline, is high at the deadline and at
  199.9 ns, and does not fall after rising. *Reject* means LOCK has no VDD/2 crossing in the
  whole run and stays low. Anything else is *ambiguous*. A unit whose `active` or `STILL`
  is not high would be *invalid*.

## Result

319 units: 144 accept, 175 reject, none ambiguous, none invalid. `active` stays at or
above 0.979 VDD and `STILL` at or above 0.986 VDD over the graded cycles of every unit,
and VCTRL reads 0.895 V throughout. In each of the six cases the accepted offsets form one
run on the tested grid (1 ps steps inside each bracket, 10 ps steps elsewhere).

| corner | TAPN edge (ps) | units | tested e (ps) | accepted e (ps) | early bracket (ps) | late bracket (ps) | accepted span (ps) | midpoint (ps) |
|---|---:|---:|---|---|---|---|---:|---:|
| tt | 30 | 50 | -80 to +220 | +0 to +129 | (-1, +0) | (+129, +130) | 129 | +64.5 |
| tt | 100 | 50 | -80 to +220 | -17 to +113 | (-18, -17) | (+113, +114) | 130 | +48.0 |
| ss | 30 | 72 | -120 to +400 | -15 to +186 | (-16, -15) | (+186, +187) | 201 | +85.5 |
| ss | 100 | 67 | -120 to +400 | -34 to +171 | (-35, -34) | (+171, +172) | 205 | +68.5 |
| ff | 30 | 40 | -60 to +140 | +4 to +89 | (+3, +4) | (+89, +90) | 85 | +46.5 |
| ff | 100 | 40 | -60 to +140 | -15 to +75 | (-16, -15) | (+75, +76) | 90 | +30.0 |

A bracket is written (lower e, higher e): the early one is (last rejected, first
accepted) and the late one (last accepted, first rejected). The resolution is 1 ps on all
twelve.

### The predicate's ±20 ps

| corner | TAPN edge (ps) | e = −20 ps | e = 0 | e = +20 ps | not accepted inside ±20 (ps) | accepted outside ±20 (ps) |
|---|---:|---|---|---|---|---|
| tt | 30 | reject | accept | accept | -20 to -1 | +30 to +129 |
| tt | 100 | reject | accept | accept | -20 to -18 | +30 to +113 |
| ss | 30 | reject | accept | accept | -20 to -16 | +30 to +186 |
| ss | 100 | accept | accept | accept | none | -34 to -30; +30 to +171 |
| ff | 30 | reject | reject | accept | -20 to +3 | +30 to +89 |
| ff | 100 | reject | accept | accept | -20 to -16 | +30 to +75 |

The last two columns join neighbouring tested offsets into spans. The grid is 1 ps inside
each bracket and 10 ps elsewhere, so a span such as −20 to −1 holds −20, −10 and −9 to −1.

| corner | TAPN edge (ps) | e (ps) | s1 min / max (mV) | s2_n min / max (mV) | s1, s2_n crossings | good min / max (mV) | LOCK max (mV) | LOCK rise (ns) | verdict |
|---|---:|---:|---|---|---|---|---:|---:|---|
| tt | 30 | -20 | 1167 / 1227 high | -55 / 993 unsettled | 0, 256 | -4 / 43 low | 0 | none | reject |
| tt | 30 | +0 | 1167 / 1225 high | 1160 / 1235 high | 0, 0 | 1188 / 1207 high | 1200 | 67.957 | accept |
| tt | 30 | +20 | 1169 / 1225 high | 1159 / 1235 high | 0, 0 | 1188 / 1207 high | 1200 | 67.957 | accept |
| tt | 100 | -20 | 1165 / 1237 high | -53 / 1146 unsettled | 0, 256 | -3 / 187 low | 0 | none | reject |
| tt | 100 | +0 | 1168 / 1225 high | 1160 / 1235 high | 0, 0 | 1188 / 1207 high | 1200 | 67.957 | accept |
| tt | 100 | +20 | 1170 / 1226 high | 1158 / 1233 high | 0, 0 | 1188 / 1207 high | 1200 | 67.956 | accept |
| ss | 30 | -20 | 1050 / 1109 high | -53 / 1032 unsettled | 0, 256 | 1 / 157 low | 0 | none | reject |
| ss | 30 | +0 | 1051 / 1102 high | 1044 / 1110 high | 0, 0 | 1069 / 1087 high | 1080 | 69.742 | accept |
| ss | 30 | +20 | 1051 / 1102 high | 1044 / 1110 high | 0, 0 | 1069 / 1087 high | 1080 | 69.742 | accept |
| ss | 100 | -20 | 1052 / 1102 high | 1045 / 1110 high | 0, 0 | 1069 / 1087 high | 1080 | 69.740 | accept |
| ss | 100 | +0 | 1051 / 1102 high | 1044 / 1110 high | 0, 0 | 1069 / 1087 high | 1080 | 69.742 | accept |
| ss | 100 | +20 | 1052 / 1102 high | 1045 / 1110 high | 0, 0 | 1069 / 1087 high | 1080 | 69.741 | accept |
| ff | 30 | -20 | 1285 / 1349 high | -50 / 857 unsettled | 0, 256 | -3 / 2 low | 0 | none | reject |
| ff | 30 | +0 | 1282 / 1363 high | -51 / 1261 unsettled | 0, 256 | -2 / 195 low | 0 | none | reject |
| ff | 30 | +20 | 1289 / 1348 high | 1280 / 1354 high | 0, 0 | 1307 / 1328 high | 1320 | 67.485 | accept |
| ff | 100 | -20 | 1284 / 1358 high | -52 / 1205 unsettled | 0, 256 | -3 / 146 low | 0 | none | reject |
| ff | 100 | +0 | 1287 / 1348 high | 1280 / 1357 high | 0, 0 | 1307 / 1328 high | 1320 | 67.486 | accept |
| ff | 100 | +20 | 1287 / 1346 high | 1275 / 1357 high | 0, 0 | 1307 / 1328 high | 1320 | 67.488 | accept |

Node columns give the minimum and maximum over the graded cycles, and the crossing column
counts VDD/2 crossings of `s1` and `s2_n` inside them.

### Both sides of each boundary

| corner | TAPN edge (ps) | side | e (ps) | s1 min / max (mV) | s2_n min / max (mV) | s1, s2_n crossings | good min / max (mV) | LOCK max (mV) | LOCK rise (ns) | verdict |
|---|---:|---|---:|---|---|---|---|---:|---:|---|
| tt | 30 | early | -1 | 1166 / 1237 high | -54 / 1170 unsettled | 0, 256 | -3 / 236 low | 0 | none | reject |
| tt | 30 | early | +0 | 1167 / 1225 high | 1160 / 1235 high | 0, 0 | 1188 / 1207 high | 1200 | 67.957 | accept |
| tt | 30 | late | +129 | 1166 / 1241 high | 1157 / 1234 high | 0, 0 | 1188 / 1207 high | 1200 | 73.955 | accept |
| tt | 30 | late | +130 | -40 / 370 unsettled | 1157 / 1234 high | 0, 0 | -2 / 2 low | 0 | none | reject |
| tt | 100 | early | -18 | 1165 / 1237 high | -56 / 1159 unsettled | 0, 256 | -3 / 211 low | 0 | none | reject |
| tt | 100 | early | -17 | 1167 / 1226 high | 1158 / 1235 high | 0, 0 | 1188 / 1207 high | 1200 | 67.955 | accept |
| tt | 100 | late | +113 | 1169 / 1241 high | 1158 / 1234 high | 0, 0 | 1188 / 1207 high | 1200 | 67.956 | accept |
| tt | 100 | late | +114 | -38 / 611 unsettled | 1159 / 1234 high | 256, 0 | -3 / 2 low | 0 | none | reject |
| ss | 30 | early | -16 | 1050 / 1109 high | -53 / 1050 unsettled | 0, 256 | 5 / 192 low | 0 | none | reject |
| ss | 30 | early | -15 | 1051 / 1102 high | 1043 / 1109 high | 0, 0 | 1069 / 1087 high | 1080 | 69.742 | accept |
| ss | 30 | late | +186 | 1051 / 1116 high | 1044 / 1110 high | 0, 0 | 1069 / 1087 high | 1080 | 75.741 | accept |
| ss | 30 | late | +187 | -37 / 428 unsettled | 1044 / 1110 high | 0, 0 | -2 / 2 low | 0 | none | reject |
| ss | 100 | early | -35 | 1050 / 1109 high | -53 / 1049 unsettled | 0, 256 | 6 / 197 low | 0 | none | reject |
| ss | 100 | early | -34 | 1051 / 1102 high | 1043 / 1107 high | 0, 0 | 1069 / 1087 high | 1080 | 69.741 | accept |
| ss | 100 | late | +171 | 1051 / 1115 high | 1045 / 1110 high | 0, 0 | 1069 / 1087 high | 1080 | 74.740 | accept |
| ss | 100 | late | +172 | -36 / 282 unsettled | 1044 / 1110 high | 0, 0 | -2 / 2 low | 0 | none | reject |
| ff | 30 | early | +3 | 1282 / 1364 high | -51 / 1267 unsettled | 0, 256 | -2 / 253 low | 0 | none | reject |
| ff | 30 | early | +4 | 1285 / 1348 high | 1279 / 1357 high | 0, 0 | 1307 / 1328 high | 1320 | 67.484 | accept |
| ff | 30 | late | +89 | 1289 / 1353 high | 1274 / 1358 high | 0, 0 | 1307 / 1328 high | 1320 | 67.487 | accept |
| ff | 30 | late | +90 | -34 / 358 unsettled | 1274 / 1358 high | 0, 0 | -2 / 2 low | 0 | none | reject |
| ff | 100 | early | -16 | 1282 / 1364 high | -59 / 1279 unsettled | 0, 256 | -3 / 214 low | 0 | none | reject |
| ff | 100 | early | -15 | 1288 / 1348 high | 1280 / 1342 high | 0, 0 | 1307 / 1328 high | 1320 | 67.484 | accept |
| ff | 100 | late | +75 | 1282 / 1360 high | 1275 / 1358 high | 0, 0 | 1307 / 1328 high | 1320 | 67.487 | accept |
| ff | 100 | late | +76 | -39 / 692 unsettled | 1275 / 1358 high | 256, 0 | -2 / 2 low | 0 | none | reject |

- **Early side: `s2_n` limits in all six cases.** At the last rejected offset `s1` is high
  and `s2_n` is unsettled. From the first accepted offset both flags are high.
- **Late side: `s1` limits in all six cases.** `s2_n` stays high. `s1` is unsettled at the
  first one or two rejected picoseconds and low beyond them.
- Both flags are high at every accepted offset (144 of 144) and at no rejected one.

### Unsettled flags, `good` and `LOCK`

| corner | TAPN edge (ps) | REF → refd (ps) | TAPN → tapd (ps) | s2_n unsettled at tested e (ps) | s1 unsettled at tested e (ps) |
|---|---:|---|---|---|---|
| tt | 30 | 112.7 to 115.1 | 113.5 to 117.9 | -50 to -1 (15 offsets) | +130 |
| tt | 100 | 112.5 to 115.5 | 133.2 to 135.1 | -70 to -18 (9 offsets) | +114, +115 |
| ss | 30 | 160.6 to 163.8 | 175.5 to 180.8 | -90 to -16 (13 offsets) | +187, +188 |
| ss | 100 | 160.5 to 163.8 | 195.7 to 198.9 | -110 to -35 (9 offsets) | +172 |
| ff | 30 | 81.9 to 85.1 | 79.3 to 83.7 | -35 to +3 (8 offsets) | +90 |
| ff | 100 | 81.4 to 85.4 | 95.3 to 99.4 | -50 to -16 (9 offsets) | +76 |

An unsettled `s2_n` is a pulse on every cycle: its minimum stays within 60 mV of ground
and its maximum grows as e approaches the boundary (tt, 30 ps edge: 993 mV at −20 ps,
1170 mV at −1 ps). Where the pulse passes VDD/2 it crosses twice per cycle, 256 crossings
in the 128 graded cycles. Further from the boundary `s2_n` is low.

`good` does not follow these swings to a logic level. In all 175 rejected units it has no
VDD/2 crossing in the graded cycles and its maximum is at most 0.197 VDD (253 mV at ff,
30 ps edge, +3 ps). The loaded `LOCK` pin has no VDD/2 crossing in the 200 ns run and
stays below 0.1 mV through the 192.55 ns deadline. No unit shows an intermittent or
late assertion.

In accepted units `LOCK` rises at 67.484 to 67.488 ns (ff), 67.955 to 67.957 ns (tt) and
69.740 to 69.742 ns (ss). The exceptions are the last one or two accepted picoseconds
before a late boundary, where it rises one to six cycles later: 73.955 ns at tt (+129 ps,
30 ps edge), and at ss 70.740 and 75.741 ns (+185 and +186 ps, 30 ps edge) and 70.740 and
74.740 ns (+170 and +171 ps, 100 ps edge). All are before the deadline.

### Why the window sits late

`REF → refd` is the delay from a REF rise to the next `refd` rise, and `TAPN → tapd` the
same through the four-inverter copy, both at VDD/2 and read near 100 ns in every unit. The
ranges above are over the offsets of each case.

The two REF inverters, driven by the 100 ps edge and loaded by both samplers' clock pins,
take about as long as the four TAPN inverters driven by a 30 ps edge: 112.5 to 115.5 ps
against 113.5 to 117.9 ps at tt. So at zero error `tapd` and `refd` rise together, and
the sampler that must read `tapd` low reads it during its transition. The early boundary
lies within 3 ps of (`REF → refd`) − (`TAPN → tapd`), taking the midpoint of each range, in
all six cases. A 100 ps TAPN edge lengthens the TAPN path by 16 to 19 ps (midpoints) and
moves the early boundary 17 to 19 ps and the late boundary 14 to 16 ps earlier.

## What this shows about row 12

- **Assertion.** Row 12 requires `LOCK` to rise within 128 cycles after the predicate
  first holds. A static error of −20 ps satisfies the phase clause, with VCTRL still, and
  `LOCK` stays low through the deadline at tt and ff with either TAPN edge and at ss with
  the 30 ps edge. With the 30 ps edge, ff does not accept −20 to +3 ps, which includes
  zero.
- **Only when locked.** `LOCK` asserts at static errors up to +129 ps (tt), +186 ps (ss)
  and +89 ps (ff), and at ss with the 100 ps edge down to −34 ps. The predicate does not
  hold at any of them.
- The accepted span is 85 to 90 ps at ff, 129 to 130 ps at tt and 201 to 205 ps at ss,
  against the predicate's 40 ps.

[Decision 0034](../../../../spec/decisions/0034-lock-detector-phase-window-centre.md)
proposes the change. Row 12 is unchanged.

## Not established

- **The real T8 edge.** TAPN is an ideal linear ramp at 30 and 100 ps. The committed tap
  buffer, its load and its slew were not simulated.
- **A moving error.** Every unit holds one static offset with no jitter. The closed loop
  approaches its boundary with a changing delay.
- **VCTRL level.** One value, 0.895 V. The movement sensor's bias dependence (#323, #542)
  is outside this sweep.
- **Corners.** Three reduced-set corners with `res_typ` and `cap_typ`, at 1 GHz. The other
  42 corners, the skewed `mos_sf` and `mos_fs` sections and the other four row-2
  frequencies were not run.
- **Mismatch and layout.** No Monte Carlo and no extracted parasitics.
- **Interior of each window.** Between the brackets the grid is 10 ps. A rejected region
  narrower than that inside an accepted run would not be seen.
- **Release.** `LOCK` falling after an error appears was not exercised here.
- Full row-12 compliance. This is a reduced sweep of one cause of a missing `LOCK`.

## Batch runs

Client `klt` 0.10.19.dev32+g2d77ee8b4f8d, fleet runner `klt` 0.10.9, ngspice 47, IHP
SG13G2 v0.3.0 (`sim/pdk.json`), Spot `c7i.4xlarge` and `m6i.4xlarge` class instances.
Every request went to the batch fleet with `--wait-for-capacity 600`.

| request | units | content | submitted as | jobs |
|---|---:|---|---|---|
| `coarse` | 216 | 10 ps grid and −35 ps: tt −80 to +220, ss −120 to +400, ff −60 to +140, both TAPN edges | `--hosts 6` | 6 |
| `fine30a` | 36 | 1 ps inside the tt and ff brackets, 30 ps edge | `--hosts 2` | 2 |
| `fine100a` | 27 | 1 ps inside the ff brackets and the ss late bracket, 100 ps edge | `--hosts 2` | 2 |
| `fine100b` | 22 | 1 ps inside the tt brackets and the ss early bracket, 100 ps edge | `--hosts 2` | 2 |
| `fine30b` | 18 | 1 ps inside the ss brackets, 30 ps edge | `--hosts 2` | 2 |

- Four of the six `coarse` shards were refused for fleet capacity (`batch_no_capacity`,
  shared vCPU budget) after the 600 s wait. `klt` relaunched them in two capacity-retry
  passes and all 216 units returned ([stderr](coarse.stderr)).
- `fine30a` and `fine100a` were first submitted together as an unsharded `--batch-set`.
  Both jobs launched and failed on the runner with `corners.units[0] has unknown key(s)
  params`. Nothing was simulated. The same request files ran when resubmitted sharded.
  The refused attempt is kept as [`fine-a.set-report.json`](fine-a.set-report.json) and
  [`fine-a.stderr`](fine-a.stderr); the tool gap is 2AMLogic/klayout-tools#12441.
- Job ids are in [`window.json`](window.json) under `batch_jobs` and in each envelope.

## Files

- [`decks/window.spice`](decks/window.spice): detector plus stimulus, parameters `e_ps`
  and `tap_edge_ps`.
- `requests/*.request.json`, `*.envelope.json`, `*.stderr`: one set per request.
- [`window.json`](window.json): definitions, the six windows and all 319 per-offset
  results. [`per-offset.md`](per-offset.md): the same as tables.
- `artifacts/<request>/`: run history, each job's receipt and each unit's
  generated `corner.cir`. `klt`'s `batch-complete.json` collection cache, which repeats the
  envelope, is not kept.

## Reproduction

From the repository root, with `PDK_ROOT` at the pinned PDK, the four OSDI models built
(`sim/harness/common/build-osdi.sh`) and a fleet-enabled `klt`:

```sh
source sim/harness/env.sh
export PDK_ROOT
probe=sim/lock-detector-smoke/window_probe.py
out="sim/lock-detector-smoke/results/$(date -u +%Y%m%dT%H%M%SZ)-phasewindow"
python3 -I "$probe" make "$out" --name coarse \
    --corner mos_tt=-80:220:10,-35 --corner mos_ss=-120:400:10,-35 --corner mos_ff=-60:140:10,-35
python3 -I "$probe" make "$out" --name fine30a --tap-edges 30 \
    --corner mos_tt=-9:-1:1,121:129:1 --corner mos_ff=1:9:1,81:89:1 --corner mos_ss=
python3 -I "$probe" make "$out" --name fine100a --tap-edges 100 \
    --corner mos_ff=-19:-11:1,71:79:1 --corner mos_ss=171:179:1 --corner mos_tt=
python3 -I "$probe" make "$out" --name fine100b --tap-edges 100 \
    --corner mos_tt=-19:-11:1,111:119:1 --corner mos_ss=-34:-31:1 --corner mos_ff=
python3 -I "$probe" make "$out" --name fine30b --tap-edges 30 \
    --corner mos_ss=-19:-11:1,181:189:1 --corner mos_tt= --corner mos_ff=
(
    cd "$out"
    for name in coarse fine30a fine100a fine100b fine30b; do
        klt sim "requests/$name.request.json" --backend batch --wait-for-capacity 600 \
            --hosts 2 --format json -o "artifacts/$name" \
            --report-out "$name.envelope.json" > /dev/null 2> "$name.stderr"
    done
)
python3 -I "$probe" evaluate "$out" > "$out/per-offset.md"
```

Keep `--hosts` at 2 or more: the fleet runner refuses these requests unsharded. The
refinement offsets are this run's brackets; a changed netlist needs its own, read from the
`coarse` result.

To regrade this archive without simulating, evaluate it into a second file and compare:

```sh
python3 -I sim/lock-detector-smoke/window_probe.py evaluate \
    sim/lock-detector-smoke/results/20270101T082402Z-phasewindow --output regrade.json
```
