# tt/ff acquisition from the row-8 starts with the real taps

**No graded start reached lock.** Of 14 units, 9 returned waveforms and 5 failed in the solver. At ff, five of the six graded starts are reset over and over while the line delay is still below one period, so the delay does not stay there long enough to approach T. At tt, all three graded starts end with RST and OVER held high and the line at its minimum delay.

All results are schematic simulations at 1 GHz with the committed `dll_top` (supervisor driven by the loaded line's T4 and T8), 2 µs run: tt / 1.200 V / 27 °C and ff / 1.320 V / −40 °C, typical resistors and capacitors. No mismatch. These are reduced-set diagnostics and grade no row.

## Per start

"Delay" is the REF-rise to T8-rise time of the same edge, followed tap by tap ([trace.py](trace.py), output [trace.json](trace.json)). Waveforms were saved every 20 ps and crossings are linearly interpolated.

| Corner, start | Delay: first / min / max (ns) | RST and OVER | LOCK |
|---|---|---|---|
| tt, s1 min rail | 0.752 / 0.752 / 0.752 | OVER rises at 1.42 ns, RST at 1.59 ns; both stay high | low |
| tt, s2 max rail | not graded | solver failure | |
| tt, s3 mid | 0.962 / 0.745 / 0.962 | OVER rises three times; RST latched from 40.6 ns at 0.753 ns delay | low |
| tt, s5a power-up | not graded | solver failure | |
| tt, s5b enable while running | 0.752 / 0.752 / 0.752 | RST high from t = 0, OVER from 1.42 ns; both stay high | low |
| tt, s5c re-enable | not graded | solver failure | |
| tt, s5d late clock | not graded | solver failure | |
| ff, s1 min rail | not graded | solver failure | |
| ff, s2 max rail | 0.927 / 0.509 / 0.927 | 21 OVER assertions at 0.794–0.797 ns delay, about every 93 ns | low |
| ff, s3 mid | 0.702 / 0.509 / 0.809 | 22 OVER assertions at 0.795–0.797 ns | low |
| ff, s5a power-up | 0.512 / 0.511 / 0.514 | neither asserts; VCTRL stays within 1.197–1.321 V | low |
| ff, s5b enable while running | 0.512 / 0.509 / 0.817 | 19 OVER assertions at 0.794–0.797 ns | low |
| ff, s5c re-enable | 0.512 / 0.509 / 0.818 | 11 OVER assertions at 0.795–0.797 ns | low |
| ff, s5d late clock | 2.689 / 0.509 / 2.880 | 20 OVER assertions, from 1.024 ns down to 0.654 ns, then about 0.795 ns | low |

The timeout pulse never fired in any graded run, so the recorded resets did not come from the timeout.

**Traversal.** In ff s2, s3, s5b and s5c the delay never reaches one period: the largest values are the first edge of s2 (0.927 ns) and otherwise about 0.81–0.82 ns, after which reset drives VCTRL back up. The late-clock start begins above one period and passes through it while VCTRL charges; it is first reset at 1.024 ns and then repeats the same cycle. The tt line stays below one period throughout, and s3's only near-T edges are the initial ones (0.962 ns, from the preset).

**Untraced edges.** ff s2 has 8 and ff s5d has 36 REF edges that could not be followed to T8 within one period per stage. They are excluded from the delay figures.

**What this does not establish.** The traces show when OVER asserts. They do not isolate which sampler or pulse shape makes it assert at these delays, in particular the tt hold at 0.752 ns. The five solver failures say nothing about whether those starts lock. ss is not covered here.

## Provenance

Submitted 2026-12-22 00:03–00:09 UTC from PR head `978972d` through the klt batch backend (ngspice 47 on the worker) and collected 2026-12-25 with `klt sim --attach`. Job ids are in the [f100](artifacts/f100.batch-shards.json) and [f100c200](artifacts/f100c200.batch-shards.json) shard maps. Envelopes: [f100](f100.envelope.json), [f100c200](f100c200.envelope.json). Inputs: [requests](requests/), [manifest](manifest.json), [deck and DUT export](decks/). Several units needed DC homotopy recovery; see the envelope diagnostics.

The waveforms (about 490 MB) are not committed. Their SHA-256 sums are in [waveform.sha256](artifacts/waveform.sha256). To regenerate `trace.json` from a collected or replayed run: `python3 -I trace.py <klt -o directory>`. The requests are rebuilt by the [replay commands](../../README.md#near-lock-acquisition-at-the-reduced-corners).
