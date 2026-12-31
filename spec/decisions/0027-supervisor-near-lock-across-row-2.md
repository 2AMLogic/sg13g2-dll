# 0027 — Supervisor near-lock false reset across row 2's lock range

**Status** — Proposed, issue #478. At 0.8, 1.0 and 1.2 GHz the simulated supervisor resets a legal ideal-tap delay near one period at ss, tt and ff. These nine sweeps replace the arithmetic-scaled phases in 0023 and retain its limit on the supervisor selected in 0018. [Operating bound in 0023](0023-supervisor-near-lock-bound.md) · [Supervisor in 0018](0018-win-det-taph-sampler-dffr-fast.md)

## Decision

Record the simulated ideal-tap false-reset intervals below as the operating bound of the merged supervisor at these three frequencies. These are nominal-device brackets from one increasing sweep per corner and frequency, ideal 30 ps taps, no mismatch. They bound nothing on the loaded line.

| Corner | 0.8 GHz | 1 GHz | 1.2 GHz |
|---|---|---|---|
| ss / 1.080 V / 125 °C | (0.872, 0.876] T to (0.960, 0.964] T | (0.844, 0.848] T to (0.952, 0.956] T | (0.828, 0.832] T to (0.944, 0.948] T |
| tt / 1.200 V / 27 °C | (0.920, 0.924] T to (0.976, 0.980] T | (0.900, 0.904] T to (0.968, 0.972] T | (0.880, 0.884] T to (0.964, 0.968] T |
| ff / 1.320 V / −40 °C | (0.948, 0.952] T to (0.984, 0.988] T | (0.932, 0.936] T to (0.980, 0.984] T | (0.920, 0.924] T to (0.976, 0.980] T |

Entry is where RST first settles high as the tap delay rises; release where it settles low again. RST was low at every sampled phase from 0.752 T to entry and from release to 1.000 T, on a 0.004 T step, and the 1.8 T over-delay control asserted RST in every sweep. All values are simulated, never measured. [Phase sweeps and #195 checks](../../sim/supervisor-smoke/results/20261227T161521Z-near-lock-f0/record.md)

The two ss sweeps at 1 GHz are consistent at their grid resolutions. Their brackets overlap at (0.844, 0.845] T for entry and (0.952, 0.955] T for release. The archived release bracket applies to the deck as simulated. Its 0.955 T sample used a TAPH delay of 478 ps against the specified 477.5 ps. At 0.900 T the new sweep gives the same node states and RST range (1.07984–1.08016 V) as the archived 147–149 ns window. The new sweep provides the ss reference for the frequency comparison.

**Trend.** The unmasked band widens with frequency as a fraction of T at all three corners: ss 0.088, 0.108, 0.116 T; tt 0.056, 0.068, 0.084 T; ff 0.036, 0.048, 0.056 T at 0.8, 1.0 and 1.2 GHz. Each corner has its own 1 GHz sweep, so each trend rests on three points. The TAPH-fall lead at entry and the TAPN-rise lead at release are close to fixed in picoseconds (ss 80 → 77.5 and 50 → 45 ps at 0.8 GHz, 71.7 → 70 and 46.7 → 43.3 ps at 1.2 GHz; tt 50 → 47.5 and 30 → 25 ps; ff 32.5 → 30 and 20 → 15 ps), so the band keeps a picosecond width of 97–110 ps at ss, 68–70 ps at tt and 45–48 ps at ff while its share of T grows as 1/T. The fixed-aperture model of 0023 therefore holds to first order. It is approximate at ss, where the entry aperture narrows by about 8 ps from 0.8 to 1.2 GHz, and its arithmetic that scaled only the ss apertures gave an entry 0.02 T too low at 1.2 GHz and said nothing about tt and ff.

**Consequence.** The gap from ideal-tap release to one period is smallest at ff at each simulated frequency. Subtracting the release bracket from one period reverses its endpoints. The width ratios use the sampled band widths above.

| REF (GHz) | ss gap (T) | tt gap (T) | ff gap (T) | ss/tt width | ss/ff width |
|---:|---|---|---|---:|---:|
| 0.8 | [0.036, 0.040) | [0.020, 0.024) | [0.012, 0.016) | 1.57 | 2.44 |
| 1.0 | [0.044, 0.048) | [0.028, 0.032) | [0.016, 0.020) | 1.59 | 2.25 |
| 1.2 | [0.052, 0.056) | [0.032, 0.036) | [0.020, 0.024) | 1.38 | 2.07 |

On the loaded line at 1 GHz, the 0.800 T point is not clear of reset at tt: [0026](0026-real-tap-reset-region-ttff.md) finds a stale sample at a sampled delay of about 0.752 T. At ff, [0023](0023-supervisor-near-lock-bound.md#real-tap-bound) reports last passing samples at 0.786–0.790 T and first assertions at 0.807–0.809 T, so whether 0.800 T itself resets is unresolved. Real-tap acquisition at the endpoints still requires the runs in #496.

## The #195 checks off 1 GHz

At 0.8 and 1.2 GHz, five of the six smoke checks pass at every reduced-set corner. They cover the 0.8 T release, the intended 1.8 T fault, the return to 0.8 T, the rail time-out and the power-up release-to-REFM latency. The sixth, `d_mask_timeout`, measures the delay from time-out RST release to the next REFM rise at half rail. Three cases fall below the 0.3 T lower limit. At tt and 0.8 GHz the delay is 0.200 ns against a gate of 0.375–2.5 ns. At 1.2 GHz the ss and ff delays are 0.020 and 0.140 ns against a gate of 0.25–1.667 ns.

**The first REF edge passed after the time-out reset.** Decision 0008 requires the supervisor to suppress that edge after every reset. In the simulated tt trace at 0.8 GHz, RST fell at 95.50028 ns. The first subsequent REF half-rail rise was at 95.640 ns, REFM rose at 95.70008 ns, and the second REF rise was at 96.890 ns. The output therefore passed the first edge, violating 0008. All nine time-out traces show a REFM rise between the first and second REF rises, including the six that passed the latency gate. The internal cause remains open; the mask defect is tracked in #516. [Mask requirement in 0008](0008-false-lock-argument.md#start-up-requirement-on-the-not-yet-drawn-supervisor) · [Simulated crossing times](../../sim/supervisor-smoke/results/20261227T161521Z-near-lock-f0/record.md#first-ref-edge-after-the-time-out-reset)

## Ownership

Real-tap acquisition at 0.8 f0 and 1.2 f0 is #496. The real-tap tt/ff false reset at 1 GHz is #477, and the ss remedy #321. This record is not to be ratified as a real-tap bound until #496's evidence, or a replacement, is committed.
