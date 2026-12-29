# Slow-corner acquisition and restart with the real taps

**The line was already slower than one period when reset released.** Across 99 successive rising edges the simulated REF-to-T8 delay was 1.16985–1.18216 ns. Neither start traversed 0.9 T. The line's minimum delay explains the missed one-period target on this trajectory. The open-loop 0.9 T reset was never exercised here.

All results below are schematic simulations at MOS ss, typical resistors and capacitors, 1.080 V, 125 °C and 1 GHz. The committed `dll_top` connects T4 and T8 of the loaded delay line directly to the supervisor, with the merged `dffr_fast` at XBUP, internal VBP generator, PFD, charge pump and loop capacitor active. The input has 100 ps edges and 50% duty. Every tap and LOCK drives 20 fF. EN is initially low, goes high at 5 ns, goes low at 45 ns, then goes high again at 55 ns (100 ps ramps). The bench lets the supervisor charge VCTRL during disable and applies no external VCTRL preset. This exercises the minimum-delay start and restart argument of decision 0008 in a 101 ns diagnostic.

| Simulated at ss | Initial enable | Re-enable |
|---|---:|---:|
| RST falls through 0.54 V (ns) | 5.81879 | 55.8136 |
| First complete enabled observation window (ns) | 7–45 | 57–100 |
| Highest OVER (mV) in that window | 0.1721 | 0.1723 |
| Highest RST (mV) in that window | 13.94 | 14.03 |
| Lowest VCTRL (V) in that window | 0.96080 | 0.95038 |
| Highest LOCK (µV) in that window | 0.839 | 0.829 |

The 99 delays pair the *n*th REF rise with the *n*th T8 rise at half rail. The first edge can be followed through every tap. REF crosses at 1.050 ns, T0 through T4 at 1.270, 1.389, 1.502, 1.615 and 1.743 ns, then T5 through T8 at 1.840, 1.953, 2.066 and 2.222 ns. Its end-to-end delay is 1.172 ns even though the next REF rise precedes the T8 edge. The smallest paired delay occurs at cycle 6 and the largest at cycle 99. Around restart, cycles 45, 55 and 57 give 1.180, 1.173 and 1.172 ns. Reset is high during disable and releases again with VCTRL near its high rail. The shared-sampler #58 run found 1.152 ns at the slow-corner minimum-delay start. The later shared-sampler run with the on-chip VBP generator found 1.174 ns at cycle 5, compared with 1.170 ns here. These diagnostics use different time steps. [#58 record](../20261206T214650Z/record.md) · [On-chip VBP baseline](../20261209T234213Z/record.md)

## Reproduction and extent

The staged deck begins with the unmodified `design/netlist/dll_top.spice` from `5ffe219` (SHA-256 `e6f56cf78b3f3996b5454a9e15bf3756b213050c6fdb2a05653d58cf1543b799`). The [request](requests/restart.json) specifies a 5 ps output step and 10 ps maximum internal step. To replay, copy this directory, point its four OSDI paths at the installed SG13G2 v0.3.0 models, set `PDK_ROOT`, and run `klt sim requests/restart.json --backend local --report-out replay.json` in the copy. The original used ngspice 47 and klt 0.9.2.dev111+g978f7464fae1. Dynamic gmin stepping failed at initialization, the resistor models reported over-voltage warnings during stepping, then source stepping completed and all 151 measurements returned. [Envelope](restart.envelope.json) · [Generated corner deck](artifacts/corner.cir)

The two short enable intervals exercise two histories on one device. The row-8 run uses independent presets, its prescribed enable and clock timing, and a 2 µs observation. Its seven distinct slow-corner units cover nine named starts after the two clipped presets are counted. The fleet submission for the six ordinary-clock units failed before upload because the `batch-runner-submit` AWS profile was unavailable. The late-clock request was validated without execution. Acquisition from those row-8 starts remains open on #321.

### Replaying the independent starts

On a configured batch worker, run the following from the repository root. Each request uses the row bench's exact initial conditions and late-clock alignment. The waveform includes REF, T0–T8, EN, RST, OVER, the timeout pulse, VCTRL and LOCK so a reviewer can attribute resets to the appropriate sample. Use the full-resolution raw waveform to follow edges through adjacent taps if the line loses a pulse at start-up. The row bench's final 64-cycle predicate alone cannot identify an earlier 0.9 T traversal.

```bash
source sim/harness/env.sh
out=$(mktemp -d)/starts
python3 -I sim/dll-top-smoke/near_lock_starts.py "$out" "$SG13G2_OSDI_DIR"
for tag in f100 f100c200; do
  klt sim "$out/requests/$tag.request.json" --backend batch \
    --max-units-per-job 1 --max-concurrent-jobs 1 --wait-for-capacity 600 \
    -o "$out/artifacts/$tag" --report-out "$out/$tag.envelope.json"
done
```

The batch dry-run validated six ordinary-clock units and one late-clock unit. States 4a and 4b alias the minimum-rail and midrange presets respectively because the nominal delay table clips their requested boundary. State aliases and the applied source values are recorded in the generated manifest.
