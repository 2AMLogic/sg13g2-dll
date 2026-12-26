# tt/ff retry of the five solver-failed units with `noopiter`

**The tt s2 retry completed 2 µs with LOCK low.** tt s2, which aborted in the solver on 2026-12-22, completes with `noopiter` on the same worker binary and reproduces the final RST hold seen in the earlier tt starts. OVER asserts three times and RST stays latched after the third assertion. All 1985 uniquely traced delays are below one period; the first 15 launches cannot be traced, so neither can the delay at the first assertion. Capacity blocked launch attempts for tt s5a and tt s5d. The tt s5c and ff s1 shards were still pending with no recorded submission. All four remain ungraded.

All results are schematic simulations at 1 GHz with the committed `dll_top` (supervisor driven by the loaded line's T4 and T8), 2 µs run: MOS tt, typical resistors and capacitors, 1.200 V, 27 °C, and MOS ff, 1.320 V, −40 °C. No mismatch. These are reduced-set diagnostics and grade no row.

## What failed in the first attempt

Five units of [the 2026-12-22 run](../20261222T000300Z-near-lock-ttff/record.md) aborted 23 to 26 s after starting, before the first time point: tt s2, s5a, s5c and s5d, and ff s1. Each ended with `Transient op failed, timestep too small` after `Dynamic gmin stepping failed`.

The failure reproduces locally with the generated deck and no changed setting (ngspice 47, a different build from the fleet worker's: binary sha256 `39ca1adb8266` against `b53a1e335ff2`), so it is a property of the deck and the corner, not a fleet fault. For tt s2 the transient's initial operating point is not found. After the plain Newton iteration fails, dynamic gmin stepping, true gmin stepping and source stepping each fail in turn, and the transient's own retry stops at its first point with `trouble with node "xdut.xdut.xdl.xc1.nh1"`, the source of the first delay cell's starving PMOS. With VCTRL preset to 0 V every tail device of the line is off, so the operating point of the starved cells is ill-conditioned. Raising the iteration limits, the homotopy step counts or `gmin` did not help (table below).

## What changed

The only change from the generated request is `options.ngspice_options: {"noopiter": true}` in [f100-noopiter](requests/f100-noopiter.request.json) and [f100c200-noopiter](requests/f100c200-noopiter.request.json), each restricted to the failed units. `noopiter` makes ngspice skip the plain Newton iteration for the operating point and go directly to gmin stepping. It changes no tolerance, no integration method and no iteration limit. The deck, models, corners, start-state sources, 2 µs analysis, 141 measurements, 16 saved vectors and 3000 s per-unit budget are those of the generated request, which the 2026-12-22 record commits unchanged; the regenerated tt/ff requests were byte-identical to it, so the first attempt was not repeated.

## Local probes (not graded results)

One unit at a time, 20 ns, two threads, `klt sim --backend local`, requests built by [local_probe.py](local_probe.py). These choose a retry setting; they are not results.

| Unit | `options.ngspice_options` | Operating point found | How |
|---|---|---|---|
| tt s1 | none | yes | dynamic gmin stepping, after the plain iteration failed |
| tt s1 | `noopiter` | **no** | all three homotopies fail; `Transient op failed, timestep too small` |
| tt s2 | none | no | all three fail |
| tt s2 | `itl4=100 itl1=400` | no | all three fail |
| tt s2 | `itl4=100 itl1=400 gmin=1e-10` | no | all three fail |
| tt s2 | `gminsteps=100 srcsteps=100 itl1=400` | no | spice3 gmin and source stepping fail |
| tt s2 | `noopiter` | yes | dynamic gmin stepping |
| tt s2 | `itl4=100 itl1=400 pivtol=1e-11` | yes | dynamic gmin stepping |
| tt s5a, s5c, s5d and ff s1 | `noopiter` | yes, each | dynamic gmin stepping |

Two findings for whoever meets this failure next:

- The outcome follows the path, not the unit. tt s1 converges by default and fails with `noopiter`; tt s2 is the reverse. `noopiter` is not a general remedy, only one more starting point.
- Two convergent paths reach the same solution. For tt s2 over 20 ns, `noopiter` and `pivtol=1e-11` give the same t = 0 values (VCTRL 0.03206 V in both) and saved waveforms that differ by at most 68 µV on any vector, with every 0.5 and 0.6 crossing within 0.005 ps. That comparison covers only the first 20 ns: the 2 µs run below exists on the `noopiter` path alone, so the RST hold from 50.59 ns has no second solver path behind it.

The seven slow-corner units were probed the same way with no changed setting. All seven get past the operating point: three by the transient's own retry after all DC homotopies fail, four by source stepping. The generated ss request was therefore submitted unchanged; see the [ss record](../20261225T192024Z-near-lock-ss/record.md).

## Fleet retry

One of the five ran: tt s2 ([trace.json](trace.json)). The other four have only the local probes above. The shard map records a launch attempt for tt s5a, followed by two pending shards with null submission and launch-start times. The submit log records a capacity refusal for the separate, single-unit tt s5d request.

| Unit | Outcome on the fleet |
|---|---|
| tt s2 max rail, `klt-sim-681ddc58ab24` | completed in 1750 s, three OVER rises, RST held from 50.59 ns, LOCK low |
| tt s5a power-up, `klt-sim-f52c468db765` | not run: launch refused |
| tt s5c re-enable, `klt-sim-a861cfddaf36` | pending, no recorded submission |
| tt s5d late clock | not run: launch refused; no job id, see the [submit log](artifacts/submit-attempts.txt) |
| ff s1 min rail, `klt-sim-635ea11e243b` | pending, no recorded submission |

**tt s2, and how it relates to VCTRL.** The worker's ngspice is the same binary as on 2026-12-22 (sha256 `b53a1e335ff2`), so the comparison with the first attempt is like for like: that binary aborts on the generated request and completes with `noopiter`. The first 20 ns reproduce the local probe: OVER first rises at 14.2818 ns, with VCTRL at 1.1917 V. RST is high from t = 0, where VCTRL is 0.0321 V and REF has yet to rise (first rise 0.05 ns). The delay at this assertion is null. RST releases at 3.784 ns; by then XMRST has charged VCTRL to 1.2072 V. OVER asserts three times and RST follows each within 0.18 ns:

| OVER rise (ns) | VCTRL then (V) | RST high (ns) |
|---|---|---|
| 14.282 | 1.1917 | 14.453 to 21.963 |
| 31.541 | 1.1355 | 31.712 to 45.030 |
| 50.418 | 1.1688 | 50.587 to the end |

From 50.6 ns RST and OVER stay high and VCTRL sits at 1.1987 V. The timeout pulse stays at or below 1.7 mV and LOCK stays at 0.

[trace.py](trace.py) follows REF through T0–T8. A tap rise is paired with the next tap only when exactly one rise there is less than a period later and that rise has no other such predecessor. A launch with a missing or disputed pairing has no delay. For an assertion or trajectory sample it reports the delay of the latest REF launch at or before that time, even when its T8 arrival follows the sample. Assertions before the first REF rise also have no delay.

Of 2000 launches, 1985 are traced and 15 are not. The untraced ones are the first 15, 0.05 to 14.05 ns: 11 have no T1 rise within a period, and 4 are disputed at T2, T3 or T7. The first traced launch is at 15.05 ns, with a delay of 0.7921 ns, which is also the largest traced delay. The smallest is 0.7440 ns and the last 0.7522 ns. What the delay did before 15.05 ns, including whether it passed through one period, is not established by this trace.

| OVER rise (ns) | Delay (ns) |
|---|---|
| 14.282 | none: the 14.05 ns launch is disputed |
| 31.541 | 0.7525 |
| 50.418 | 0.7529 |

## Provenance

Submitted from `main` at `e87b910` through the klt batch backend (klt 0.10.12.dev16, ngspice 47 on the worker) with `--submit-only --max-units-per-job 1 --wait-for-capacity 240`, the same command re-run from 19:51 to 21:33 UTC on 2026-12-25 for `f100-noopiter` and at 21:19 and 21:23 UTC for `f100c200-noopiter`. The fleet stayed over its shared vCPU budget for the whole window, by 64 to 976 vCPU, and 17 attempts carry a `batch_no_capacity` receipt ([submit log](artifacts/submit-attempts.txt)). One launch was admitted: `klt-sim-681ddc58ab24`, tt s2, at 20:42 UTC on a c7i.4xlarge Spot instance, 1762 s. It was collected at 21:15 UTC with `--collect-partial` from a copy of the shard map. Envelope: [f100-noopiter](f100-noopiter.envelope.json). The [shard map](artifacts/f100-noopiter.batch-shards.json) identifies the submitted tt s5a shard and the two pending shards listed above. Inputs: [requests](requests/), [manifest](manifest.json) (the generated one; each retry request carries only its failed units), [deck and DUT export](decks/), byte-identical to the generated replay.

The waveform (about 54 MB each) is not committed. Its SHA-256 is in [waveform.sha256](artifacts/waveform.sha256). [trace.json](trace.json) was produced on 2026-12-26 from the fleet file, collected again by attaching to the finished job ([collection instructions](../../README.md#near-lock-acquisition-at-the-reduced-corners)); nothing was re-simulated. To reproduce it, set `collection` to the parent of the collected tag directories. The tracer reads only the listed files and checks each hash.

```bash
python3 -I trace.py manifest.json artifacts/waveform.sha256 "$collection" > trace.replay.json &&
  mv trace.replay.json trace.json
```
