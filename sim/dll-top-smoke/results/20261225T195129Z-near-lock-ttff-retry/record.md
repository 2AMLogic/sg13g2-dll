# tt/ff retry of the five solver-failed units with `noopiter`

**One of the five units is graded.** tt s2, which aborted in the solver on 2026-12-22, completes with `noopiter` on the same worker binary and shows the tt hold of decision 0023 from a third start: OVER asserts below one period and RST stays latched. The other four units were refused launch for the whole submission window and remain ungraded.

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

One of the five ran: tt s2 ([trace.json](trace.json)). The other four were refused launch for the whole submission window and stay ungraded on the fleet. For them this record has only the local probes above.

| Unit | Outcome on the fleet |
|---|---|
| tt s2 max rail, `klt-sim-681ddc58ab24` | graded in 1750 s: OVER asserts three times, at 0.832, 0.7525 and 0.7529 ns; RST held from 50.59 ns |
| tt s5a power-up, `klt-sim-f52c468db765` | not run: launch refused |
| tt s5c re-enable, `klt-sim-a861cfddaf36` | not run: launch refused |
| tt s5d late clock | not run: launch refused; no job id, see the [submit log](artifacts/submit-attempts.txt) |
| ff s1 min rail, `klt-sim-635ea11e243b` | not run: launch refused |

**tt s2, and how it relates to VCTRL.** The worker's ngspice is the same binary as on 2026-12-22 (sha256 `b53a1e335ff2`), so the comparison with the first attempt is like for like: that binary aborts on the generated request and completes with `noopiter`. The first 20 ns reproduce the local probe: OVER first rises at 14.2818 ns, with the traced delay at 0.8320 ns and VCTRL at 1.1917 V. RST is high from t = 0, where VCTRL is 0.0321 V, and releases at 3.784 ns; by then XMRST has charged VCTRL to 1.2072 V. OVER asserts three times and RST follows each within 0.18 ns:

| OVER rise (ns) | Delay then (ns) | VCTRL then (V) | RST high (ns) |
|---|---|---|---|
| 14.282 | 0.8320 | 1.1917 | 14.453 to 21.963 |
| 31.541 | 0.7525 | 1.1355 | 31.712 to 45.030 |
| 50.418 | 0.7529 | 1.1688 | 50.587 to the end |

Between the releases the delay rises from 0.7440 toward 0.7529 ns while VCTRL falls from 1.205 V: the loop is moving toward one period, and OVER interrupts it each time. From 50.6 ns RST and OVER stay high, VCTRL sits at 1.1987 V and the delay at 0.7522 ns. The timeout pulse never fires (at or below 1.7 mV) and LOCK stays at 0. Eleven REF edges between 0.05 and 10.05 ns do not pass the first cell within a period while VCTRL is near 0 V, and are untraced. Two traced edges have a delay of one period or more (`edges_at_or_above_T: 2`): the first, 2.1905 ns at start-up, which is the largest, and one more before the first VCTRL discharge brings the line below T. The delay comes no closer to one period than 0.9281 ns, at 13.05 ns.


## Provenance

Submitted from `main` at `e87b910` through the klt batch backend (klt 0.10.12.dev16, ngspice 47 on the worker) with `--submit-only --max-units-per-job 1 --wait-for-capacity 240`, the same command re-run from 19:51 to 21:33 UTC on 2026-12-25 for `f100-noopiter` and at 21:19 and 21:23 UTC for `f100c200-noopiter`. The fleet stayed over its shared vCPU budget for the whole window, by 64 to 976 vCPU, and 17 attempts carry a `batch_no_capacity` receipt ([submit log](artifacts/submit-attempts.txt)). One launch was admitted: `klt-sim-681ddc58ab24`, tt s2, at 20:42 UTC on a c7i.4xlarge Spot instance, 1762 s. It was collected at 21:15 UTC with `--collect-partial` from a copy of the shard map. Envelope: [f100-noopiter](f100-noopiter.envelope.json). The three units of that request that never launched keep their job ids in its [shard map](artifacts/f100-noopiter.batch-shards.json). Inputs: [requests](requests/), [manifest](manifest.json) (the generated one; each retry request carries only its failed units), [deck and DUT export](decks/), byte-identical to the generated replay.

The waveform (about 54 MB) is not committed. Its SHA-256 is in [waveform.sha256](artifacts/waveform.sha256). To regenerate `trace.json` from a collected or replayed run: `python3 -I trace.py manifest.json <klt -o directory of f100-noopiter>`.

