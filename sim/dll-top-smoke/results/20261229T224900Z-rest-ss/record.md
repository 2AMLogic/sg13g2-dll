# Why the nominal slow-corner DLL holds two delays

At 1 GHz the same PFD produces a longer UP than DN pulse at both rest points.
At the slower rest point it pairs masked REF with feedback from **two**
launches earlier. At the faster rest point it pairs with feedback from **one**
launch earlier, as decision 0008 expects. In both cases the signed pump charge
depends on VCTRL and on the dump buffer. Near the supply even the PMOS steering
leg takes net charge *out* of VCTRL.

The sign of the replayed pump charge just above the upper rest point is
unresolved, as are the replays of the high-rail intervention. A bench
detector resets an already-running 2.13 T state at 201.437 ns. LOCK stays
low. The independent 2 µs start comparison remains open.

All numbers below are schematic simulations. The loaded DLL uses nominal
MOS ss, 1.080 V, 125 °C, typical passives, the 20 fF tap loads and a maximum
20 ps transient step. The six supervisor controls use their original typical
corner. Edge times use linear interpolation at half the local supply.
The short DLL benches record final VCTRL as a completion measurement.
These single-unit diagnostics grade no specification row.

## The two feedback paths

The 435 ns baseline uses the production DUT export. It starts with the s3
midrange preset, runs undisturbed to 80 ns, and then uses the bench's preset
switch to visit both basins. REF stops from 120 to 140 ns while VCTRL is
returned to midrange. The final two presets put VCTRL on either side of the
upper rest voltage. All reported charge windows are after preset release.

Each row averages four cycles. The delay follows the **new** launch through
REF and each of T0–T8. The feedback column identifies the launch actually
consumed by the PFD and gives its arrival relative to **masked** REF. Qfilter
is the signed integral into the physical loop capacitor between the listed
integer-ns endpoints. VCTRL is sampled at raw REF rises.

| Window (ns) | VCTRL (V) | New delay (ns) | FB launch | FB − REFM (ps) | UP / DN widths (ps) | Qfilter (fC) |
|---|---:|---:|---|---:|---:|---:|
| 68–72, s3 | 0.53590 | 2.17649 | k−2 | +62.1 | 291.9 / 189.6 | +0.003 |
| 211–215, midrange restart | 0.53640 | 2.18379 | k−2 | +73.6 | 302.9 / 189.7 | +0.192 |
| 284–288, descending from high rail | 0.93593 | 1.19010 | k−1 | +75.7 | 303.5 / 189.3 | −6.782 |
| 377–381, above upper rest | 0.72075 | 1.31056 | k−1 | +195.9 | 421.3 / 188.3 | −0.042 |
| 419–423, below upper rest | 0.70458 | 1.33463 | k−1 | +220.1 | 446.2 / 187.4 | +0.474 |

For example, REF at 70.050 ns reaches the PFD at 70.165 ns. T8 rises at
70.227 ns from the **68.050 ns** launch. UP and DN rise at 70.560 and
70.654 ns. Both are high at the same PFD reset rise at 70.673 ns. At
380.050 ns the pair instead contains the **379.050 ns** launch. The common
reset and the substantial DN overlap matter when integrating both steering
currents. A calculation from the raw delay modulo one period misses the
REF mask delay and the two lanes' propagation delays.

Of the 414 complete baseline REF intervals, 395 have a unique PFD and
physical feedback pairing. The [cycle table](traces/disturbance-baseline.cycles.csv.gz)
names the reason for every unresolved pairing. The [event record](traces/disturbance-baseline.events.json)
lists unmatched physical launches separately. The [raw excerpts](traces/disturbance-baseline.excerpt.csv.gz)
retain the original vector names, sample times and voltages.

## Charge at the pump pins

The exported pump is driven with the **same seven captured voltages** in three
copies. The first uses the observed VCTRL. The second shifts only VOUT down by
120 mV. The third keeps VOUT and holds the steering dump node at that voltage
with an ideal follower. All five windows come from one replay of the continuous
pin record from the start of the loaded transient to 423 ns, so each window has
the actual preceding trajectory, including the presets. Positive charge flows
into VCTRL. P and N are measured at the steering-leg outputs. The total also
sees the dump buffer's input current. Qfilter above is a different physical
branch on the loaded DLL.

| Window (ns) | Mean VOUT / dump (V) | P (fC) | N (fC) | Total (fC) | Lower VOUT (fC) | Tracking dump (fC) |
|---|---:|---:|---:|---:|---:|---:|
| 68–72 | 0.5356 / 0.5249 | +4.614 | −4.597 | +0.020 | +0.495 | +0.457 |
| 211–215 | 0.5361 / 0.5251 | +4.868 | −4.581 | +0.255 | +0.735 | +0.731 |
| 284–288 | 0.9352 / 0.8917 | −4.307 | −4.233 | −8.204 | −1.844 | +0.666 |
| 377–381 | 0.7206 / 0.6977 | +4.173 | −4.178 | unresolved (−0.002) | +2.264 | +3.211 |
| 419–423 | 0.7050 / 0.6813 | +4.860 | −4.193 | +0.646 | +2.885 | +3.782 |

At 0.935 V, forcing dump tracking changes the **P-leg** integral from −4.307
to +4.458 fC while the N-leg changes from −4.233 to −4.168 fC.
This sign reversal at identical lane pulses and bias voltages isolates the
dump-dependent steering contribution. At 0.536 V the two actual steering
charges nearly cancel.

The replay does **not** show the net pump charge reversing across the recorded
0.7176 V rest point. Below it, at 419–423 ns, the charge is positive. Above it,
at 377–381 ns, the legs cancel to within the integration error and no sign is
claimed. The loaded filter displacement changes sign between these two windows
(−0.042 and +0.474 fC). That comes from one 20 ps run.

The pump's internal state depends on history well beyond a scored window.
An earlier version joined separate 16 ns captures into one replay. It gave
−9.620 fC at 284–288 and −0.117 fC at 377–381, and both values changed when the
captures were reordered. Those results are withdrawn. The generator now
refuses to join captures, and a unit test covers this. The DLL was re-simulated
locally to obtain the continuous record. Its pin samples in the five earlier
capture windows are identical to the previous ones. That run and this replay
used klt `0.10.16.dev562+g112e1aafc092` and the worker's ngspice 47p1, which
differ from the versions listed under Reproduction. The replay uses a 1 ps
maximum step. A half-step comparison has not been run on the continuous record,
so the integration error is not bounded for it.
[1 ps pump integrals](reports/pump-disturbance-history.json) ·
[Disturbance pin voltages](captures/disturbance-history.csv.gz)

### Switching dump tracking on and off in the loaded loop

This 1.510 µs experiment selects the s1 high-rail preset and clock. A
zero-volt current sensor at the pump output and a disabled test servo
are present from power-up. The simulator starts this circuit with RST
high and releases it at 1.247 ns. The archived production s1 starts
with RST low. By 1,399 ns the instrumented circuit reaches 1.3136 ns
with VCTRL at 0.7187 V on the REF rise. The PFD pairs k with k−1.

Only from 1,400 to 1,420 ns, the servo forces the steering dump close
to the instantaneous VCTRL. It senses VCTRL without drawing current from
it. At release VCTRL has risen to 0.7278 V and the launch delay has
shortened to 1.3036 ns. By the 1,500 ns launch VCTRL has fallen back to
0.7249 V. The filter gains charge during tracking and loses it again
during the return. The UP pulse stays longer than the DN pulse throughout
these windows.

| Window (ns) | Dump servo | Mean VCTRL / dump (V) | UP / DN (ps) | Qfilter (fC) | Pump, time-sample trapezoids (fC) | Pump, native INTEG card (fC) |
|---|---|---:|---:|---:|---:|---:|
| 100–104 | off | 0.87549 / 0.84729 | 317.6 / 189.6 | −4.106 | −4.915 | −5.646 |
| 1380–1384 | off | 0.71863 / 0.69583 | 424.5 / 187.6 | <0.001 in magnitude | +0.019 | +16.003 |
| 1402–1406 | on | 0.72050 / 0.72049 | 423.5 / 187.8 | +1.839 | +2.169 | +18.563 |
| 1414–1418 | on | 0.72581 / 0.72581 | 417.2 / 188.5 | +1.755 | +2.069 | +18.516 |
| 1422–1426 | off | 0.72823 / 0.71044 | 413.6 / 187.9 | +0.099 | +0.123 | +16.419 |
| 1500–1504 | off | 0.72471 / 0.70191 | 416.9 / 188.5 | −0.150 | −0.167 | +16.056 |

The coarse current-sense waveform alternates between roughly −1.47 and
+1.48 mA on adjacent 20 ps samples near the rest point. Its absolute
INTEG card differs from the trapezoidal integral on the saved samples
by 16 fC over four cycles. The loaded loop therefore has no resolved
pump-current integral near rest. A captured-pin replay of these windows
has only 12 ns of history before each window. The disturbance replay shows
that this is too little to fix the pump's internal state, so no replayed
charge or sign is quoted for this experiment. Its full trace would need
another 45-minute local run. The filter displacement is measured on the
loaded circuit and does not depend on a replay. The change in VCTRL and
delay when the servo is switched is also visible directly in that circuit.

[Current-sense measurements](reports/intervention.json) · [Pulse and charge by cycle](traces/intervention.cycles.csv.gz) ·
[Current and voltage samples](traces/intervention.excerpt.csv.gz) · [Reset events](traces/intervention.events.json) ·
[Pin captures](captures/intervention.csv.gz)

## Supervisor observations

From 50 to 75 ns, with a continuously clocked delay above 2 T, the three
inputs to the existing OVER gate stay low. The maxima of `a_up`, `a_dn_n`
and `b_up` are 10.3, 4.7 and 8.7 mV. The rail-comparator output stays below
16 µV. The timeout pulse stays below 2 µV and RST below 0.36 mV. The
baseline reproduces the midrange state after the quiet-clock preset. Its
only two RST rises, at 86.738 and 231.738 ns, follow **forced high-rail
excursions** and legacy OVER rises at 86.471 and 231.471 ns. No timeout
fires in the disturbance bench.

### Resetting a running line above two periods

The bench circuit clocks two existing `dffr_lv` cells from T2. A NAND of
captured T5 and complemented captured T7 requests a reset when the preceding
front lies between those taps. RST clears the samples. The extra request
qualifies the enable input of the existing three-input set gate
(`EN_OK = EN AND FAULT_N`). The original OVER and timeout inputs to that
gate retain their native paths.
The experiment checks this tap pattern at the observed slow-corner rest.
Its continuous delay coverage and its behavior at other corners remain open.

An added detector changes the DC operating point. Its initial high RST
therefore cannot establish that it detected a fault. In the 224 ns recovery
control, a bench source holds only the new samplers clear until 200 ns.
An initial attempt with EN high and a midrange DC preset failed to find
an operating point. The completed control starts from an explicit power-up
reset, with no initial VCTRL clamp and EN low for 5 ns. RST first releases
at 5.892 ns. [Unscored initial-point attempt](reports/recovery-initial-op-error.json)

The physical line runs freely after the midrange restart at 140 ns.
All 19 launches from 180 to 199 ns take 2.093–2.217 ns. The
199.050 ns launch reaches T8 at 201.177 ns (2.127 ns). This arrival
precedes RST, so the whole path is observed before the line is reset.

1. On the first T2 rise after arming (200.798 ns), T5 is high and T7 is
   low (1.009 and −0.004 as fractions of VDD). The captured T5 output
   rises at 200.982 ns with complemented T7 already high.
2. The active-low fault request falls at 201.057 ns. RST rises at
   201.437 ns with VCTRL at 0.5373 V. Through this assertion, OVER, near
   and the timeout pulse are all below 3.0 mV in the 193–201.437 ns window.
3. VCTRL reaches 1.085 V as RST releases at 207.550 ns. The next T8 rise
   is at 207.697 ns. Raw REF at 208.050 ns reaches REFM at 208.165 ns.
   FB arrives first and the post-release skipped-rise count is zero.
   A separate legacy OVER at 208.457 ns precedes a second RST at 208.724 ns.
   The new request next falls at 208.878 ns, after this reset has started.
   After that release (210.900 ns), raw REF at 211.050 ns is skipped and
   the 212.050 ns rise is admitted. Resolved launch delays from 210 to
   215 ns are 1.183–1.287 ns. LOCK remains below one millionth of VDD throughout.

[Recovery samples](traces/recovery.excerpt.csv.gz) · [All launch pairings](traces/recovery.cycles.csv.gz) ·
[Reset and mask timings](traces/recovery.events.json) · [Simulator report](reports/recovery.json)

With the detector enabled throughout the full 435 ns disturbance, its
only fault request falls at 148.035 ns after the midrange clock restart.
The 146.050 ns launch reaches T8 at 148.178 ns. RST rises at 148.427 ns
and releases at 154.518 ns. At this release, REFM at 155.165 ns precedes
the first subsequent FB at 155.366 ns. The 155.050 ns raw edge is admitted.
The mask's behavior depends on release phase and remains relevant to PFD
acquisition. LOCK stays low. There are no further fault requests or RST
rises, including the 15 traced delays of 1.254–1.409 ns after the 0.7177 V
preset (295–310 ns) and the 20 of 1.328–1.347 ns after the 0.70 V preset
(390–410 ns). [Detector cycles](traces/disturbance-detector.cycles.csv.gz) ·
[Raw excerpts](traces/disturbance-detector.excerpt.csv.gz) ·
[All events](traces/disturbance-detector.events.json) ·
[Simulator report](reports/disturbance-detector.json)

### Release and first-edge mask controls

All six controls pass with the original ideal-delay stimulus, 27 °C, 1.2 V
and typical MOS. Both circuits have exactly two RST rises after power-up in
the entire smoke run. The extra request asserts at 26.117 ns during the
existing 1.8 T reset and releases at 26.298 ns.

| Existing measurement (ns) | Allowed | Baseline | Detector |
|---|---:|---:|---:|
| Initial release | 3.1–6 | 3.549 | 3.631 |
| Over-delay assertion | 25–28.5 | 25.926 | 25.934 |
| Release after over-delay | 50–55 | 51.326 | 51.340 |
| Rail timeout assertion | 66–90 | 78.552 | 78.559 |
| Release to masked REF, initial | 0.3–2 | 1.026 | 0.944 |
| Release to masked REF, after timeout | 0.3–2 | 0.951 | 0.954 |

The [baseline envelope](reports/release-baseline.json) and
[detector envelope](reports/release-detector.json) retain every gate and margin.

Two additional observations measure the amplitude and half-rail width of
the actual timeout reset. A rejected connection put the new gates in the
timeout path. It passed all six smoke gates with a 0.611 V peak and a
6.5 ps width. Moving the qualification to EN produces a 0.930 V peak
and 61.6 ps width, against 1.112 V and 72.7 ps in the baseline. These
are diagnostic pulse measurements. In both circuits VCTRL stays below 23 mV
while the timeout pulse holds RST above 0.3 V, so this stimulus does not check
recovery from the high rail. [Rejected timeout-path waveform](traces/timeout-series-rejected.csv.gz)

Counting actual REF rises exposes a limitation of the elapsed-time mask
checks. In both circuits, the first rising REF **after** initial RST release
is at 4.515 ns and produces REFM at 4.575 ns. After timeout the corresponding
times are 79.515 and 79.575 ns. After over-delay release the first raw rise
at 51.515 ns is skipped and 52.515 ns produces REFM at 52.575 ns. Thus
the six smoke limits pass while the literal first-edge requirement in
[decision 0008](../../../../spec/decisions/0008-false-lock-argument.md)
remains open. [Baseline raw edges](traces/release-baseline.excerpt.csv.gz) ·
[Detector raw edges](traces/release-detector.excerpt.csv.gz)

## Independent row-8 starts

The [previous fleet run](../20261225T192024Z-near-lock-ss/record.md)
supplies the following 2 µs baseline. Its saved vectors cover the physical
launches, VCTRL, OVER, timeout, RST and LOCK. The added internal PFD and pump
pins still need to be collected on the independent starts.

| Start | Previous 2 µs run | Coverage here |
|---|---|---|
| s1, also s4a | RST low, VCTRL falls to 0.7176 V, 1.3137 ns, LOCK low | High-rail pump intervention |
| s2 | Starts in reset, timeout resets again at 23.69 ns, then reaches the s1 rest and LOCK stays low | Common endpoint from the archive. PFD and CP history still open |
| s3, also s4b | 2.1563–2.2360 ns on every resolved launch, VCTRL ends at 0.5359 V, LOCK low | First 80 ns of the disturbance uses this preset and unchanged production circuit |
| s5a, s5b, s5c | No completed runs | Ungraded |
| s5d | RST releases after REF starts at 200 ns, then reaches the s1 rest and LOCK stays low | Late-clock history still open |

Align the three high-rail trajectories by **clock age**, including the
200 ns offset for s5d. At 50 ns their VCTRL samples are 0.9395, 0.9552 and
0.9438 V (s1, s2, s5d). The loaded-pump comparison at 0.935 V samples this
part of the descent. At 500 ns they are within 0.6 mV of one another
(0.7277–0.7283 V). At 1,600 ns all three read 0.7178 V and 1.3137 ns
at the precision of the [archived trajectories](../20261225T192024Z-near-lock-ss/trace.json).

Both instrumented 2 µs sets pass the harness checker and klt's batch dry
run at six ordinary-clock units and one late-clock unit per variant. Each
has the original 141 measurements. The [baseline submission attempt](reports/batch-attempt.txt)
stopped before the first netlist upload because the AWS client is absent.
No fleet job launched. This seat also lacks the batch submission profile.
The proposed
detector remains a bench circuit pending that comparison. Row 8 still
requires one-period acquisition from every start. The ss minimum-delay
limit is tracked separately in [decision 0022](../../../../spec/decisions/0022-no-delay-cell-candidate-closes-the-ss-range.md).

## Reproduction

Run the [bench commands](../../README.md#slow-corner-rest-points-and-supervisor-recovery)
from the repository root. The same generator also stages the independent
2 µs row-8 starts for the batch backend. This block reproduces the pump
comparisons from the committed pin captures.

```bash
source sim/harness/env.sh
bench=sim/dll-top-smoke
record=$bench/results/20261229T224900Z-rest-ss
out=$(mktemp -d)
run="$out/disturbance"
python3 -I "$bench/rest_charge.py" build "$record/captures/disturbance-history.csv.gz" \
  "$run" "$SG13G2_OSDI_DIR" --score-ns 72 215 288 381 423
klt sim "$run/request.json" --backend local -o "$run/artifacts" --report-out "$run/envelope.json"
```

The disturbance capture is regenerated with `rest_charge.py capture RAW
OUT.csv.gz 423 --warm-ns 419`, one continuous record from the start of the
transient. Its full event and cycle reductions use
`rest_trace.py` with `--stop-ns 435`. The excerpt windows in ns are
49–75, 136–151, 209–215, 283–288, 376–381 and 418–423.
For the high-rail intervention use capture ends 104, 1384 and 1504 ns,
and a 1510 ns trace. Those three segments have 12 ns of history each and are
replayed one at a time with `rest_charge.py build ... --segment-ns END`, for
sensitivity studies only. The CSV excerpts retain
every saved sample in their windows. To produce one, add `--excerpt
FILE.csv.gz` and one or more `--window-ns START END` pairs to the trace
command.

The production export and bench wrapper come from repository commit
`387a125`. Schematic re-export reproduces all eleven committed netlists.
The local runs use IHP-Open-PDK v0.3.0, klt `0.9.2.dev111+g978f7464fae1`
and ngspice 47 (binary SHA-256 starts `ac0358a190b4`). The earlier
fleet engine's binary starts `b53a1e335ff2`. Each [klt envelope](reports/)
records the simulated netlist closure, model and OSDI hashes, runtime,
measurements and convergence diagnostics. The baseline disturbance and
high-rail current-sense runs found their initial point on the transient
retry after DC stepping failed. The initial RST level is recorded separately
from every later RST edge.

Regenerating the successful experiments at the same PDK path reproduced
their requests and input deck bytes. The [waveform hashes](waveform.sha256)
identify the original full traces, with paths relative to the README's
output directory. The record retains the selected raw samples and complete
cycle reductions for the loaded DLL runs.
