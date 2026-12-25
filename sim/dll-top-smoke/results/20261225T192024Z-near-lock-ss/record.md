# ss acquisition from the row-8 starts with the real taps

**No graded start reached one period, and none entered the near-lock band.** Four of the seven slow-corner units ran on the fleet. Every traced REF-to-T8 delay in them is above one period, the smallest being 1.1596 ns, so the 0.845 T to 0.950 T band where the supervisor falsely resets with ideal taps (decision 0023) was never entered. The other three units were refused launch for the whole submission window and are recorded as not run.

All results are schematic simulations at 1 GHz with the committed `dll_top` (supervisor driven by the loaded line's T4 and T8), 2 µs run: MOS ss, typical resistors and capacitors, 1.080 V, 125 °C. No mismatch. Reduced-set diagnostics: they grade no row.

## Per start

"Delay" is the REF-rise to T8-rise time of the same edge, followed tap by tap ([trace.py](trace.py), output [trace.json](trace.json)). Waveforms were saved every 20 ps and crossings are linearly interpolated.

| Start | Delay: first / min / max (ns) | VCTRL (V) | RST and OVER | LOCK |
|---|---|---|---|---|
| s1 min rail | 1.1774 / 1.1755 / 1.3137 | 1.0799 falling to 0.7177 | neither ever asserts | low |
| s2 max rail | 2.7461 / 1.1596 / 2.7461 | 0.0175 rising to 1.0851, then 0.7177 | both high at t = 0; one rail-timeout reset at 23.69 ns | low |
| s3 mid | 2.1869 / 2.1563 / 2.2360 | 0.5399 to 0.5359 | neither ever asserts | low |
| s5a power-up | not run: launch refused | | | |
| s5b enable while running | not run: launch refused | | | |
| s5c re-enable | not run: launch refused | | | |
| s5d late clock | 1.1774 / 1.1749 / 1.3137 | 1.0789 falling to 0.7177 | both high until REF starts at 200 ns; neither asserts again | low |

## Events and their relation to VCTRL

**s1, minimum rail.** VCTRL is preset to the supply and EN is high from power-up. RST is low at t = 0 and never asserts: RST stays at or below 8.5 mV, OVER at or below 1.1 mV, and the timeout pulse at 0 V. VCTRL falls from 1.0799 V to 0.7177 V and the delay rises with it, from 1.1774 ns to 1.3137 ns. Both are steady from about 1.3 µs: the last 64 cycles all measure 1.31367 ns and VCTRL ripple is 1.4 mV. LOCK stays at or below 1 µV.

**s2, maximum rail.** VCTRL is preset to 0 V and reaches 0.0175 V at t = 0. OVER and RST are already high then, with the first traced delay at 2.7461 ns. OVER falls at 0.463 ns and RST at 6.396 ns. While RST is high, XMRST charges VCTRL, which peaks at 1.0851 V. The rail timeout then fires once, as designed: the timeout pulse is high from 23.407 to 23.596 ns and RST is latched again from 23.693 to 23.814 ns, 121 ps, at a traced delay of 1.1802 ns. RST releases and stays low to the end, and OVER never asserts again. Just after the release the line is at its minimum, 1.1596 ns at 29.05 ns, the smallest delay in this record. VCTRL then falls from the rail to 0.7177 V and the delay settles at 1.3137 ns as in s1. LOCK stays at or below 2 µV.

**s3, midrange.** VCTRL starts at 0.5399 V and stays within 0.5314 to 0.5400 V. The line is more than two periods late throughout, 2.1563 to 2.2360 ns, and settles at 2.1767 ns. RST stays at or below 0.5 mV, OVER at or below 0.3 mV, and the timeout pulse at 0 V. LOCK stays at or below 10 µV.

**s5d, late clock.** EN is high from power-up and REF starts at 200 ns. Until then RST and OVER are high and VCTRL sits at 1.0789 V, the supply rail. OVER falls at 200.463 ns and RST at 201.247 ns, and neither asserts again: no timeout pulse (at or below 0.7 mV) and LOCK at or below 2 µV. VCTRL then falls from 1.0789 V to 0.7177 V and the delay rises from 1.1749 ns to 1.3137 ns, the same path as s1.

**Traversal.** Of 7779 traced edges in the four units, none has a delay below one period. The nearest is 1.1596 ns in s2, 0.16 ns above one period. The ideal-tap reset band of decision 0023, 0.845 T to 0.950 T, is therefore not entered from any of these starts, and the false reset is not exercised.

**Untraced edges.** s1 has one, s3 two and s5d one: the last REF edges of each run, whose T8 edges would fall outside it. s2 has 17: sixteen REF edges between 0.05 and 15.05 ns do not pass the first cell within a period while VCTRL is near 0 V and RST is high, and the last REF edge would end outside the run.

**A `pass` that is not a lock.** klt reports `pass` for s2. That is the status of a complete run whose only failing card is absent: with sixteen T8 edges missing at start-up, the final-window delay cards pair each REF edge with a T8 edge sixteen cycles later (18.3 ns), so `perr` is absent and nothing fails. LOCK is at 1 µV and the harness reads `perr` absent as not locked. s1, s3 and s5d report `fail`, with `perr` at 0.3137 T, 1.1767 T and 0.3137 T.

## What this does not establish

Why VCTRL falls from the supply rail in s1, s2 and s5d, and why it stops at 0.7177 V with the delay 0.31 ns beyond one period, is not explained by these runs. Nor is the s3 state more than two periods late. These are loop behaviours on a line that cannot reach one period at this corner, the limit tracked in #357 and decision 0022. The line limit accounts for one period not being reached, not for these rest points. Decision 0008 expects a delay above T to give UP, raising VCTRL and shortening the delay; s1, s2 and s5d instead lower VCTRL from the high rail, and s3 shows no corrective movement. In s3 the delay is also above the nominal (1.5 T, 2 T) OVER window of decision 0018 and VCTRL is far from a rail, so the supervisor does not reset it, although decision 0005 part 3 counts on it above 1.5 T from a mid-range preset. #481 owns both rest states. They are not supervisor resets: no OVER assertion and no RST assertion occurred at any traced delay in s1, s3 or s5d after REF started, and the only RST pulse in s2 came from the rail timeout 17 ns after its release. The three starts that were not run are still owed.

## Provenance

Submitted from `main` at `e87b910` through the klt batch backend (klt 0.10.12.dev16, ngspice 47 on the worker, binary sha256 `b53a1e335ff2`) with `--submit-only --max-units-per-job 1`, one job per unit. The first attempt was at 19:20:24 UTC on 2026-12-25 with `--wait-for-capacity 600`; the same command was then re-run with `--wait-for-capacity 240` until 21:33 UTC. The fleet stayed over its shared vCPU budget for the whole window, by 16 to 1040 vCPU, and 22 attempts carry a `batch_no_capacity` receipt ([submit log](artifacts/submit-attempts.txt)). Four launches were admitted: `klt-sim-96a32b8c617a` (s1, 20:04 UTC, 1748 s), `klt-sim-7302ffe27135` (s2, 20:27 UTC, 1009 s), `klt-sim-daaa2d20e046` (s3, 20:37 UTC, 1674 s) and `klt-sim-5f41b26b7ba6` (s5d, 20:49 UTC, 1372 s), each on a c7i.4xlarge Spot instance. They were collected between 20:39 and 21:19 UTC with `--collect-partial` and `--attach` from copies of the shard map and receipt: [f100](f100.envelope.json), [f100c200](f100c200.envelope.json). The three units that never launched keep their job ids in the [f100 shard map](artifacts/f100.batch-shards.json): `klt-sim-562e9bb430fc` (s5a), `klt-sim-c68d5926f7f9` (s5b) and `klt-sim-ca69d0a7d313` (s5c). The [late-clock receipt](artifacts/f100c200.batch-receipt.json) is the single-job form. Inputs: [requests](requests/), [manifest](manifest.json), [deck and DUT export](decks/), byte-identical to the generated replay. In s1, s2 and s3 all three DC homotopies failed and the transient's own initial-point retry found the operating point; s5d found it by source stepping. See the envelope diagnostics.

The waveforms (about 54 MB each) are not committed. Their SHA-256 sums are in [waveform.sha256](artifacts/waveform.sha256). To regenerate `trace.json` from a collected or replayed run: `python3 -I trace.py manifest.json <klt -o directory of f100> <klt -o directory of f100c200>`. The requests are rebuilt by the [replay commands](../../README.md#near-lock-acquisition-at-the-reduced-corners).
