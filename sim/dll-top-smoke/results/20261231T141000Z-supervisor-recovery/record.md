# Supervisor recovery on a loaded 1 GHz DLL

These are schematic simulations at MOS ss, 1.080 V and 125 °C, with typical
passives, ngspice 47 and IHP SG13G2 v0.3.0. The starting commit is
`685fb9f7c8f136e4c2f9e29fec884c36d419da2c`, which includes #481.
The staged baseline DLL plus wrapper has SHA-256
`68239540fbd9658fe6308ae306169c4dc1b5fe3d2cb5b2377208ea873daeabc3`.
The changed schematic export has SHA-256
`5a7d01fe9651ace91bc1d79c84d554daca43be97d07af95f79b883529a85bb90`
and its row-8 input including the wrapper has SHA-256
`f79258540648c7964eaf702e8323219a0929b1f3d929890595efa7bb86cb3b89`.
The full input decks, requests and simulator provenance accompany each trace.

## Matched midrange start

Both s3 decks run the row-8 waveform with 20 fF on each public output,
100 ps REF edges, 1 GHz, EN high and the half-rail VCTRL preset. They set the
same initial supervisor state through operating-point `.ic` constraints:
RST low, RSTB high and the legacy window samples cleared to their non-fault
pattern. The changed deck clears the new sampler history and initializes
the three mask latches enabled. The baseline mask naturally starts enabled.
These are initial conditions for a running, released supervisor. No transient
source forces RST, the fault request or VCTRL after preset release.
The 2 µs requests retain all 141 row-8 measurements.

The baseline starts at 0 V on RST. All 1,998 traced launches stay above
2 T (2.02061–2.17740 ns), with two end-of-run launches still in flight.
RST, OVER and timeout never cross half rail. The final measured delay is
2.17669 ns, the peak-to-peak VCTRL movement in the grading window is
1.605 mV and LOCK stays low.
[Baseline grade](baseline-s3/traces/grade.json) ·
[Baseline row-8 measurements](baseline-s3/envelope.json)

In the changed DLL, the first two physical launch delays are 2.17145 ns
and 2.11883 ns. The active-low added request crosses half rail at
3.07855 ns, followed by RST at 3.88303 ns. The last launch to arrive
before that reset took 2.11883 ns. In the 1 ns preceding the reset,
legacy OVER peaks at 3.27 mV and timeout at 2.37 mV. VCTRL is 0.55448 V
at assertion, reaches 1.06407 V by 5.050 ns and is 1.08445 V at release.

| Reset cause | RST rises (ns) | RST releases (ns) | First raw rise skipped (ns) | Second raw rise → first REFM (ns) |
| --- | ---: | ---: | ---: | --- |
| Added request | 3.88303 | 9.65539 | 10.050 | 11.050 → 11.08922 |
| Legacy OVER | 11.23518 | 12.92438 | 13.050 | 14.050 → 14.08716 |

The 10.050 ns launch following the first release took 1.43478 ns and
arrived during the legacy reset. After the second release the 13.050 ns
launch took 1.24308 ns. Of 2,000 raw rises, 1,997 have a unique physical
flight time. The 3.050 ns and 4.050 ns launches lose their one-to-one
path during recovery, and the last launch is still in flight at stop.
[Changed grade](changed-s3/traces/grade.json) ·
[Changed launch table](changed-s3/traces/cycles.csv.gz)

![Matched physical delays, VCTRL and reset inputs during the first 16 ns](midrange.png)

Points are indexed by the time of launch. A gap marks an untraced path.
The lower panel shows the changed requests and RST while active at the
0.540 V threshold.

| 2 µs end-window observation | Baseline | Changed |
| --- | ---: | ---: |
| Last complete physical REF-to-T8 flight | 2.17669 ns | 1.27434 ns |
| Existing row measurement `d8_64` | 2.17669 ns | 2.27434 ns |
| Existing row phase error `perr` (limit 2%) | 117.669% | 127.434% |
| VCTRL peak-to-peak (limit 5 mV) | 1.605 mV | 1.523 mV |
| One period and row-8 predicate | Fail | Fail |
| LOCK pin at end | Low | Low |
| LOCK agrees with predicate | Yes | Yes |

In the changed trace the existing `d8_64` measure pairs the 1,997th
raw REF (1996.050 ns) with the 1,997th T8 rise (1998.32434 ns). Following
the intervening tap edges identifies that T8 rise with the 1997.050 ns
launch. That accounts for the one-period difference between the measured
ordinal delay and physical flight time. The last 64 cycle rows give unique
PFD feedback pairings one launch back in the changed case, two back in the
baseline. Both circuits miss the one-period requirement. The changed
run reports a dynamic-gmin warning during initialization. Source stepping
then completed and ngspice reached the full 2 µs stop with engine exit 0.
[Changed row-8 measurements](changed-s3/envelope.json) ·
[Baseline launch table](baseline-s3/traces/cycles.csv.gz)

## Loaded release controls

| Control | Baseline raw rises skipped | Changed raw rises skipped | Changed RST release(s), ns |
| --- | --- | --- | --- |
| s2, VCTRL preset at the low rail, 65 ns | 0, 0 | 1, 1 | 6.417, 26.995 |
| High rail with 10 Ω hold to VDD, 50 ns | 0, 0 | 1, 1 | 18.997, 38.997 |
| Late REF at 200 ns, EN already high, 250 ns | 0 | No RST release | — |
| EN starts low, goes high at 10 ns, late REF at 200 ns, 250 ns | 1 | 1 | 201.272 |

The s2 run starts with RST high and VCTRL near 0.0175 V. In the changed run
the receiver request briefly crosses half rail at 18.939 ns while the delay
line is still filling. No complete launch-to-T8 path identifies that event.
It does not assert RST or preempt the timeout. This observation leaves its
delay ungraded. With EN already high and late clock, the changed run starts
with RST low and has no release to grade. In the directed late-clock run both
circuits start in reset. The changed circuit skips the 202.050 ns raw rise
and passes the 203.050 ns rise at 203.087 ns. The baseline releases while
the clock is quiet and skips its first rise at 200.050 ns.
[Rail start](changed-rail-start/traces/grade.json) ·
[Late clock](changed-late-clock/traces/grade.json) ·
[Enable before clock](changed-enable-before-clock/traces/grade.json)

The separate high-rail control keeps the counter running at the high rail.
The baseline first timeout produces an RST peak of 1.0570 V and a width
of 120.54 ps above 0.540 V. In the changed DLL the two timeout requests
cross at 16.266 ns and 36.266 ns. RST asserts at 17.082 ns and 37.082 ns.
The peaks are 1.08989 V and 1.08989 V, and the half-rail widths are
1.91481 ns and 1.91481 ns. Over the 49 traced, steady launches the physical delay was 1.1750–1.1773 ns.
Legacy OVER and the added receiver stay inactive.
In the natural low-rail start the timeout RST peak is 1.08992 V and its
half-rail width is 1.91524 ns. The new latch feedback also clears the mask
on these resets. [Baseline timeout](baseline-timeout/traces/grade.json) ·
[Changed timeout](changed-timeout/traces/grade.json)

Across these controls, matched s3 and the tt controls, 16 changed releases
have a uniquely identified first REFM. Every one comes from the second raw
rise. The quiet-clock run that starts released has no reset episode to score.

The [tt release controls](../../../supervisor-smoke/results/20261231T134800Z-recovery/record.md)
cover both REF levels at release, power-up, legacy OVER, enable/re-enable,
quiet clock and the new request. In the loaded runs,
`traces/crossings.json.gz` records crossing times in seconds for raw REF,
REFM, FB/T8, T0–T7, RST, EN, LOCK and the requests. Tap, raw REF, EN and LOCK
are normalized at their bench probes. The receiver and reset threshold is
0.540 V. `cycles.csv.gz` retains launch identities, flight times and PFD
pairing. The raw-REF to REFM grade can be resolved independently of an
ambiguous PFD pairing. The latter carries its reason and no attributed FB
launch. `samples.csv.gz` preserves native waveform samples at launch,
assertion, release and the end of the run. A lost or ambiguous path has no
delay or pairing grade.

## Three-corner coverage awaiting the batch fleet

At 1 GHz each of the eleven request banks steps VCTRL across part of the
supply range. Together they cover 121 bias fractions per corner at ss,
tt and ff. Spacing is 0.025 VDD across the rail, 0.005 VDD between 0.350
and 0.700 VDD, and 0.001 VDD from 0.480 through 0.510 VDD. Bias spacing
is the stimulus resolution. Delay resolution comes from the physical
neighboring launch-to-T8 measurements in the collected traces.

Each plateau lasts 20 ns. Eight launches starting 8 ns into the plateau
are followed through all nine physical taps. A second copy of the exported
receiver samples ideal, unity-gain replicas of the loaded T2, T5 and T7
voltages, with an independent clear for each plateau. This allows receiver
characterization even when the closed-loop supervisor holds RST. The bench
also saves the actual wired request, both legacy inputs and RST.

All 33 bank/corner units passed request validation. Uploading the first
bank failed before execution because this worker lacks the fleet's
`batch-runner-submit` profile. Both the installed client and the client
that collected #481 encountered the credential failure. The simulated delay
range, 1.5 T and 2 T transition brackets, sub-1.5 T assertion count, coverage
of the full observed 2.1563–2.2360 ns ss band, and any gaps remain ungraded.
No coverage limit has been accepted.
[Range inputs](range/manifest.json) · [Dry-run evidence](range/dry-run.json) ·
[Fleet submission error](range/submit-report.json) ·
[Batch replay commands](../../README.md#supervisor-recovery-on-the-exported-dll-516)

To replay a single-unit control, copy its directory to a writable location.
Set the staged request's four `options.osdi_preload` paths to the same model
files under the local `SG13G2_OSDI_DIR`. Run `klt sim` on that request with
`--backend local`, an artifact output directory and `--report-out`.
Pass the collected `waveform.raw`, request and report to `recovery_report.py`.
The report's deck closure and waveform digest identify the inputs to each grade.

## Layout identity

The candidate layout reproduced byte-for-byte in an independent build.
The top GDS SHA-256 is
`347268a43118358599776e41a7787222756935509dffcb390f7aa288c09228eb`.
Curated DRC reports zero violations and flattened LVS matches 740 nets,
1,417 devices and 15 pins. Supply ERC reports zero findings. The GDS was
re-extracted with the schematic pin order. T2, T5 and T7 now have 94.1,
73.6 and 70.7 fF to AC ground in the extracted deck. The transient
results above use the schematic. Post-layout timing on this candidate remains unverified. [Layout build](../../../../layout/runs/20261231T143043Z/record.md) ·
[Extraction](../../../../layout/dll_top/extract/README.md)
