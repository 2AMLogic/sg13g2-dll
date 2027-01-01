# LOCK before the first qualifying window (#545)

At ff, the original detector drove a 20 fF load to 1.32 V before the first REF
edge. The revised detector kept the same load below 30 µV throughout the
first 64 cycles and asserted at 67.440 ns in all four reported stimuli.
These are schematic-level ngspice 47 simulations with IHP SG13G2 v0.3.0
and klt `0.9.2.dev111+g978f7464fae1`. Each request runs one directed corner.

## Why LOCK started high

The `before` deck uses the integrated #539 detector and the original positive
step stimulus. At the initial operating point, `s1`, `s2_n` and `still` were
all high. The resulting GOOD was 1.31999 V and BAD was 0.526 µV. The latch's
set input `pt` was 0.109 µV, its reset input BAD was low, and its stored
`lockq` and the output pin were already at 1.32 V. The counter output `to`
was only 0.361 µV. This state required no counted timeout. The pin first
crossed half supply **falling** at 0.915 ns. The measured initial values and
crossing directions are in the [baseline envelope](before.envelope.json).

On the revised detector, static REF holds `idle` at 1.31999 V and `active`
at 0.262 µV. This clears the first phase sampler. With `s1` at 0.307 µV,
BAD is 1.32 V, which resets the count and the output latch. `lockq` starts at
0.300 µV and the loaded pin at 0.057 µV. Once the clock runs, GOOD rises at
2.961 ns, the first timeout occurs at 67.261 ns and the pin rises at
67.440 ns. The reset uses no initial condition on a detector node.

## Replay of the four ff units

The stimuli use mos_ff / 1.32 V / −40 °C, res_typ and cap_typ, with VCTRL
initially at 0.895 V. REF has a 1 ns period and 30 ps edges. TAPN has the
same edges delayed by one period. The first complete window ends at
64.515 ns, and its assertion deadline is 192.515 ns. The peak below includes
the first sample and every solver step through 64.515 ns. Each new trace
has exactly one half-supply crossing over the indicated duration.

| Stimulus | Original first two LOCK crossings (ns) | Revised initial LOCK (µV) | Revised first-window peak (µV) | Revised first rise (ns) | Duration (ns) |
|---|---|---:|---:|---:|---:|
| [Positive 3 mV step](up_0895.envelope.json) | ↓ 0.915, ↑ 66.440 | 0.057 | 29.82 | 67.440 | 400 |
| [Negative 3 mV step](dn_0895.envelope.json) | ↓ 0.915, ↑ 66.440 | 0.057 | 29.82 | 67.440 | 400 |
| [Positive 6 mV / 64-cycle ramp](up6.envelope.json) | ↓ 0.915, ↑ 66.440 | 0.057 | 29.82 | 67.440 | 800 |
| [Negative 6 mV / 64-cycle ramp](dn6.envelope.json) | ↓ 0.915, ↑ 66.440 | 0.057 | 29.82 | 67.440 | 800 |

The original step and ramp records supply the before columns. The new decks
preserve their respective stimulus bodies byte for byte. The `before` replay
also measures the original pin's 1.34985 V peak during the first window.
[Original steps](../20261231T220452Z-rampfix/record.md) · [Original ramps](../20261231T220452Z-ramp0895/record.md)

The later release deadline in both ramps is 481.515 ns. The pin stayed high
through 800 ns in both, reproducing the separate #542 release miss.

## Static-high clock and restart

With REF and TAPN initially high, mos_ss / 1.08 V / 125 °C, a 0.8 GHz clock,
100 ps edges, the same VCTRL baseline and 20 fF load, the initial pin voltage
was 0.821 µV. The first full window ended at 100.675 ns and its peak was
18.53 µV. LOCK rose at 105.369 ns, before the 260.675 ns deadline. Holding
REF high from 320 to 360 ns cleared LOCK at 327.840 ns. It stayed below
18.29 µV from 340 ns through the first complete post-restart window at
440.675 ns, then rose at 446.618 ns, before the 600.675 ns deadline.
[Clock-pause envelope](clock_pause.envelope.json)

The startup argument assumes a settled supply and static clock before the
first edge. Supply-ramp sequencing, device mismatch and extracted parasitics
remain unverified. The detector layout redraw is tracked in #553.

## Assembled DLL

The 1 GHz ff row-8 power-up case left VCTRL free. Its final T8 delay was
514.3 ps. With row 8 failing, row 12 required the loaded pin to stay low
for the entire 2 µs. It did, with a maximum of 0.354 µV over 100,679 solver
samples. [Row-8 run and row-12 verdict](../../../false-lock/results/20270101T033715Z-ff-startup/record.md)

## Reproduction

The `decks/` directory contains the complete detector and stimulus for each
case. The `requests/` directory gives the model sections, supply, temperature,
crossing thresholds, transient duration and measurements. To rerun all six in
a fresh directory, set `PDK_ROOT` to the install containing `ihp-sg13g2`
and build the four OSDI modules with `sim/harness/common/build-osdi.sh`.
From this record's directory, run

```sh
run_dir="$(mktemp -d)"
cp -R decks requests "$run_dir/"
osdi="$PDK_ROOT/ihp-sg13g2/libs.tech/ngspice/osdi"
for req in requests/*.request.json; do
    case_name="$(basename "$req" .request.json)"
    jq --arg osdi "$osdi" '.options.osdi_preload |= map($osdi + "/" + (split("/") | last))' \
        "$req" > "$run_dir/$req"
    klt sim "$run_dir/$req" --pdk-root "$PDK_ROOT" --format json \
        -o "$run_dir/artifacts/$case_name" > "$run_dir/$case_name.envelope.json"
done
```

Expect the `before` maximum to fail its limit. For the four ff retests,
compare the single `t_lock` rise with entries 64 and 192 (zero-based)
of `t_ref.crossings.times`. For the ss restart, compare the second rise
with entries 304 and 432. The envelopes preserve the complete crossing
lists and the model and netlist identities.
