# ss acquisition from the row-8 starts with the real taps

**LOCK stayed low in all four completed slow-corner simulations.** The old trace could reuse a tap crossing. All 7775 uniquely traced REF-to-T8 delays are above one period (minimum 1.1596 ns), so none enters the 0.845–0.950 T ideal-tap reset band. 25 launches could not be traced, 20 of them during the s2 start-up, and nothing is claimed about their delay. Capacity blocked the s5a launch. The s5b and s5c shards were still pending with no recorded submission. All three remain ungraded.

All results are schematic simulations at 1 GHz with the committed `dll_top` (supervisor driven by the loaded line's T4 and T8), 2 µs run: MOS ss, typical resistors and capacitors, 1.080 V, 125 °C. No mismatch. Reduced-set diagnostics: they grade no row.

## Per start

[trace.py](trace.py) follows 50% rises from REF through T0–T8 on the 20 ps waveforms. A tap rise is paired with the next tap only when exactly one rise there is less than a period later and that rise has no other such predecessor. A launch with a missing or disputed pairing has no delay. Event and trajectory delays use the most recent REF launch at or before the sample, including when T8 arrives later. A sample before REF starts or on an untraceable launch has no delay. Full results, with every untraced launch and its reason, are in [trace.json](trace.json).

| Start | Launches traced / untraced | Delay (ns) | VCTRL (V) | RST and OVER | LOCK |
|---|---|---|---|---|---|
| s1 min rail | 1999 / 1 | 1.1755–1.3137 | 1.0799 falling to 0.7176 | neither ever asserts | low |
| s2 max rail | 1979 / 21 | 1.1596–1.3137 | 0.0175 rising to 1.0851, then 0.7176 | both high at t = 0; one rail-timeout reset at 23.69 ns | low |
| s3 mid | 1998 / 2 | 2.1563–2.2360 | 0.5399 to 0.5359 | neither ever asserts | low |
| s5a power-up | not run: launch refused | | | | |
| s5b enable while running | pending, no recorded submission | | | | |
| s5c re-enable | pending, no recorded submission | | | | |
| s5d late clock | 1799 / 1 | 1.1749–1.3137 | 1.0789 falling to 0.7176 | both high until REF starts at 200 ns; neither asserts again | low |

In each of the four runs the launch at 1999.05 ns (1998.05 and 1999.05 ns in s3) is untraced because a tap rise is missing before the 2 µs run ends. The other 20 untraced launches are the first 20 of s2, 0.05 to 19.05 ns: 16 have no T1 rise within a period and 4 are disputed at T5 or T7.

## Events and their relation to VCTRL

**s1, minimum rail.** VCTRL is preset to the supply and EN is high from power-up. RST is low at t = 0 and never asserts: RST stays at or below 8.5 mV, OVER at or below 1.1 mV, and the timeout pulse at 0 V. VCTRL falls from 1.0799 V to 0.7176 V. The envelope’s 64 final-window delay measurements each give 1.31367 ns and VCTRL ripple is 1.4 mV. LOCK stays at or below 1 µV.

**s2, maximum rail.** VCTRL is preset to 0 V and reaches 0.0175 V at t = 0. OVER and RST are already high then. The first REF rise is at 0.05 ns, so both assertion delays at time zero are null. OVER falls at 0.463 ns and RST at 6.396 ns. While RST is high, XMRST charges VCTRL, which peaks at 1.0851 V. The rail timeout then fires once, as designed: the timeout pulse is high from 23.407 to 23.596 ns and RST is latched again from 23.693 to 23.814 ns (121 ps). The delay at that assertion is 1.1802 ns. RST releases and stays low to the end, and OVER never asserts again. The first traced launch is at 20.05 ns (1.2530 ns). The minimum, 1.1596 ns, is the 29.05 ns launch. VCTRL falls from the rail to 0.7176 V. LOCK stays at or below 2 µV.

**s3, midrange.** VCTRL starts at 0.5399 V and stays within 0.5314 to 0.5400 V. All traced delays exceed two periods. The envelope’s final-window delay is 2.1767 ns. RST stays at or below 0.5 mV, OVER at or below 0.3 mV, and the timeout pulse at 0 V. LOCK stays at or below 10 µV.

**s5d, late clock.** EN is high from power-up. RST and OVER are high at time zero with VCTRL at 1.0789 V. The envelope measures the first REF rise at 200.05 ns, so both assertions and the trajectory samples through 199.9856 ns have null delay. OVER falls at 200.463 ns and RST at 201.247 ns, and neither asserts again: no timeout pulse (at or below 0.7 mV) and LOCK at or below 2 µV. VCTRL then falls from 1.0789 V to 0.7176 V as in s1.

**Acquisition.** klt reports `pass` for s2. Its final-window ordinal delay cards read 18.3137 ns and then become absent, leaving `perr` absent. LOCK is at 1 µV and the harness grades this as no lock. s1, s3 and s5d report `fail`, with `perr` at 0.3137 T, 1.1767 T and 0.3137 T.

## What this does not establish

Why VCTRL falls from the supply rail in s1, s2 and s5d, and why it stops at 0.7176 V with the delay 0.31 ns beyond one period, is not explained by these runs. Nor is the s3 state more than two periods late. These are loop behaviours on a line that cannot reach one period at this corner, the limit tracked in #357 and decision 0022. The line limit accounts for one period not being reached, not for these rest points. Decision 0008 expects a delay above T to give UP, raising VCTRL and shortening the delay; s1, s2 and s5d instead lower VCTRL from the high rail, and s3 shows no corrective movement. In s3 the delay is also above the nominal (1.5 T, 2 T) OVER window of decision 0018 and VCTRL is far from a rail, so the supervisor does not reset it, although decision 0005 part 3 counts on it above 1.5 T from a mid-range preset. #481 owns both rest states. They are not supervisor resets: no OVER assertion and no RST assertion occurred at any traced delay in s1, s3 or s5d after REF started, and the only RST pulse in s2 came from the rail timeout 17 ns after its release. The three starts that were not run are still owed.

## Provenance

Submitted from `main` at `e87b910` through the klt batch backend (klt 0.10.12.dev16, ngspice 47 on the worker, binary sha256 `b53a1e335ff2`) with `--submit-only --max-units-per-job 1`, one job per unit. The first attempt was at 19:20:24 UTC on 2026-12-25 with `--wait-for-capacity 600`; the same command was then re-run with `--wait-for-capacity 240` until 21:33 UTC. The fleet stayed over its shared vCPU budget for the whole window, by 16 to 1040 vCPU, and 22 attempts carry a `batch_no_capacity` receipt ([submit log](artifacts/submit-attempts.txt)). Four launches were admitted: `klt-sim-96a32b8c617a` (s1, 20:04 UTC, 1748 s), `klt-sim-7302ffe27135` (s2, 20:27 UTC, 1009 s), `klt-sim-daaa2d20e046` (s3, 20:37 UTC, 1674 s) and `klt-sim-5f41b26b7ba6` (s5d, 20:49 UTC, 1372 s), each on a c7i.4xlarge Spot instance. Between 20:39 and 21:19 UTC, the ordinary-clock runs were collected by attaching to a copy of the shard map with `--collect-partial`, and the late-clock run by attaching to its job ID: [f100](f100.envelope.json), [f100c200](f100c200.envelope.json). In the [f100 shard map](artifacts/f100.batch-shards.json), s5a (`klt-sim-562e9bb430fc`) has submission and launch-start times but no completed launch. The next two shards, s5b (`klt-sim-c68d5926f7f9`) and s5c (`klt-sim-ca69d0a7d313`), have assigned IDs and state `pending`. Both timestamps are null. The [late-clock receipt](artifacts/f100c200.batch-receipt.json) is the single-job form. Inputs: [requests](requests/), [manifest](manifest.json), [deck and DUT export](decks/), byte-identical to the generated replay. In s1, s2 and s3 all three DC homotopies failed and the transient's own initial-point retry found the operating point; s5d found it by source stepping. See the envelope diagnostics.

The waveforms (about 54 MB each) are not committed. Their SHA-256 sums are in [waveform.sha256](artifacts/waveform.sha256). [trace.json](trace.json) was produced on 2026-12-26 from the fleet files, collected again by attaching to the finished jobs ([collection instructions](../../README.md#near-lock-acquisition-at-the-reduced-corners)); nothing was re-simulated. To reproduce it, set `collection` to the parent of the collected tag directories. The tracer reads only the listed files and checks each hash.

```bash
python3 -I trace.py manifest.json artifacts/waveform.sha256 "$collection" > trace.replay.json &&
  mv trace.replay.json trace.json
```

The requests are rebuilt by the [replay commands](../../README.md#near-lock-acquisition-at-the-reduced-corners).
