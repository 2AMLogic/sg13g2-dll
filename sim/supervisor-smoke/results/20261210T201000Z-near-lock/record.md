# Where the slow-corner supervisor asserts reset near one period

**RST first settled high at 0.845 T and first settled low again at 0.955 T.** It held high at all 22 sampled delays from 0.845 T through 0.950 T inclusive. The lower transition lies between the observations at 0.840 and 0.845 T and the upper between 0.950 and 0.955 T, to the resolution of this increasing sweep. At the lower edge the TAPH sampler drives `b_up` high while both TAPN predicate inputs are high. At the upper edge `a_up` goes low while `b_up` and `a_dn_n` are still high. At T both TAPN terms mask the stale TAPH sample.

All values in this record are schematic simulations at MOS ss, typical resistors, 1.080 V and 125 °C. The full supervisor has a 4 fF REFM load. REF has a 1 ns period, 50% duty and 30 ps linear edges. The nominal delays from each launched edge are d for TAPN and d/2 for TAPH, with the same pulse shape. The timing qualification below gives the rounding errors in the archived TAPH stimulus. Ten cycles share each delay. The PWL sources schedule both edges of each launched pulse, so changing phase cannot insert a mux edge. The 0.6 V source drives VCTRL through 20 kΩ with 0.05 pF at the node, and EN rises at 3 ns, as in #211.

## Settled results

H means the minimum over the two-cycle window exceeds 0.54 V. L means the maximum is below 0.54 V. The envelope retains both extrema for each node. Windows begin seven periods into each plateau. The final 1.8 T plateau is the intended over-delay control. [Sweep envelope](sweep.envelope.json)

| d/T | Window (ns) | b_up | a_up | a_dn_n | OVER | set | RST min (V) | RST max (V) |
|---:|---:|:---:|:---:|:---:|:---:|:---:|---:|---:|
| 0.800 | 7–9 | L | H | H | L | L | -0.00043 | 0.00041 |
| 0.820 | 17–19 | L | H | H | L | L | -0.00045 | 0.00036 |
| 0.840 | 27–29 | L | H | H | L | L | -0.00045 | 0.00036 |
| 0.845 | 37–39 | H | H | H | H | H | 1.07983 | 1.08015 |
| 0.850 | 47–49 | H | H | H | H | H | 1.07984 | 1.08015 |
| 0.855 | 57–59 | H | H | H | H | H | 1.07984 | 1.08015 |
| 0.860 | 67–69 | H | H | H | H | H | 1.07984 | 1.08015 |
| 0.865 | 77–79 | H | H | H | H | H | 1.07984 | 1.08015 |
| 0.870 | 87–89 | H | H | H | H | H | 1.07984 | 1.08016 |
| 0.875 | 97–99 | H | H | H | H | H | 1.07984 | 1.08016 |
| 0.880 | 107–109 | H | H | H | H | H | 1.07984 | 1.08016 |
| 0.885 | 117–119 | H | H | H | H | H | 1.07984 | 1.08016 |
| 0.890 | 127–129 | H | H | H | H | H | 1.07984 | 1.08016 |
| 0.895 | 137–139 | H | H | H | H | H | 1.07984 | 1.08016 |
| 0.900 | 147–149 | H | H | H | H | H | 1.07984 | 1.08016 |
| 0.905 | 157–159 | H | H | H | H | H | 1.07984 | 1.08016 |
| 0.910 | 167–169 | H | H | H | H | H | 1.07984 | 1.08016 |
| 0.915 | 177–179 | H | H | H | H | H | 1.07984 | 1.08016 |
| 0.920 | 187–189 | H | H | H | H | H | 1.07984 | 1.08016 |
| 0.925 | 197–199 | H | H | H | H | H | 1.07984 | 1.08016 |
| 0.930 | 207–209 | H | H | H | H | H | 1.07984 | 1.08016 |
| 0.935 | 217–219 | H | H | H | H | H | 1.07984 | 1.08016 |
| 0.940 | 227–229 | H | H | H | H | H | 1.07984 | 1.08016 |
| 0.945 | 237–239 | H | H | H | H | H | 1.07984 | 1.08016 |
| 0.950 | 247–249 | H | H | H | H | H | 1.07984 | 1.08016 |
| 0.955 | 257–259 | H | L | H | L | L | -0.00044 | 0.00039 |
| 0.960 | 267–269 | H | L | H | L | L | -0.00045 | 0.00036 |
| 0.980 | 277–279 | H | L | H | L | L | -0.00045 | 0.00036 |
| 1.000 | 287–289 | H | L | L | L | L | -0.00045 | 0.00036 |
| 1.800 | 297–299 | H | H | H | H | H | 1.07982 | 1.08015 |

At 0.900 T the new 147–149 ns window gives 1.07984–1.08016 V on RST. In the archived 17–19 ns window the merged cell gave 1.07983–1.08015 V and the shared-cell control gave 1.07984–1.08015 V. All three are sustained high over two settled periods. Over the new sweep after 7 ns the maximum timeout pulse is 1.074 mV, far below half rail. [Archived 0.9 T comparison](../20261203T171313Z-near-lock/record.md)

## First false assertion in the sweep

At 0.845 T, the first post-startup rising half-rail crossings were `xdut.xwin.b_up` at 33.9052 ns, `xdut.over` at 34.0287 ns, `xdut.set` at 34.1643 ns and `rst` at 34.2943 ns. These four times come from the whole transient, counting from 7 ns when the 0.8 T reset had already released. The preceding rising REF crossed at 33.515 ns. A 35 ns replay of the same deck measured the preceding TAPN rise at 33.3600 ns and TAPH fall at 33.4375 ns, 77.5 ps before sampling. At that REF edge TAPH was 0 V, `b_up` was 0.105 mV, `a_up` was 1.08688 V, `a_dn_n` was 1.08036 V and `pt` was 0.68 µV. The replay reproduced all four 0.54 V crossing times. At 34.8 ns the four nodes were 1.07426, 1.07996, 1.07999 and 1.07741 V respectively. [First-failure trace](trace-0845.envelope.json)

## First incorrect capture at the archived 0.9 T transition

A 13 ns transient uses the exact #211 deck. It switches from 0.8 T to 0.9 T at 10 ns with reset already released. At the first REF rising crossing, TAPH was 0 V, the previous `b_up` was −0.147 mV, `a_up` was 1.08759 V and `a_dn_n` was 1.08028 V. EN was 1.080 V, the timeout pulse `pt` was 0.72 µV, and RST was 10.41 µV. The two TAPN terms already enabled OVER. The TAPH sampler then delivered a high for that low input. [Trace request](requests/trace-090.json) · [Trace envelope](trace-090.envelope.json)

| Simulated event, ss at 1.080 V and 125 °C | Time (ns) | Voltage at crossing (V) | Voltage at 11.9 ns (V) |
|---|---:|---:|---:|
| TAPN rises | 10.4150 | 0.54 | |
| TAPH falls | 10.4650 | 0.54 | |
| REF rises, sampling TAPH 50 ps after its fall | 10.5150 | 0.54 | |
| `xdut.xwin.b_up` rises | 10.7769 | 0.54 | 1.07992 |
| `xdut.over` rises | 10.8981 | 0.54 | 1.07998 |
| `xdut.set` rises | 11.0336 | 0.54 | 1.08000 |
| `rst` rises | 11.1638 | 0.54 | 1.07904 |

## Reproduction and limits

The sweep and threshold trace use the committed supervisor export from `5ffe219` (SHA-256 `567be887ad74152b5b9991f6b93573106e341e03bed6110ba552b5f68613a884`). The 0.9 T trace reads the archived deck verbatim. All runs used ngspice 47, klt 0.9.2.dev111+g978f7464fae1 and the pinned SG13G2 v0.3.0 models. The sweep used a 2 ps step for 300 ns. Source stepping recovered the sweep's initial operating point after gmin warnings. All 365 requested values returned. Each envelope identifies the model binaries and staged deck by hash.

**Stimulus timing qualification.** The archived generator used the default `:g` precision of six significant digits for absolute timestamps in picoseconds. All TAPN breakpoints were exact. At eight phases, all four TAPH breakpoints on every pulse shifted by the same amount relative to their intended times. They were 0.5 ps early at 0.885, 0.905, 0.925 and 0.945 T, and 0.5 ps late at 0.895, 0.915, 0.935 and 0.955 T. At 0.875 T all ten rising edges were exact. Only the two breakpoints of its final falling edge were 0.5 ps late, outside all 30 plateau measurement windows.

At the upper bracket, the 0.955 T release sample used a 478 ps TAPH delay where 477.5 ps was specified. Reported states and times are for the archived deck as simulated. The upper bracket (0.950, 0.955] T is therefore qualified to that deck. Its sensitivity to the half-picosecond rounding has not been simulated, and no result here claims the exact half-delay stimulus. The generator now writes fixed one-decimal picoseconds, so a regeneration differs from the archived deck at those breakpoints and is a new run, not a replay. The archived request, deck and envelopes are unchanged.

From the repository root, run the following to regenerate the sweep with the installed models. To repeat either short trace, use its archived request with its four OSDI paths updated in a copy, preserving its relative deck path. [Sweep request](requests/sweep.json) · [Elaborated corner deck](artifacts/sweep/corner.cir)

```bash
source sim/harness/env.sh
out=$(mktemp -d)/sweep
python3 -I sim/supervisor-smoke/near_lock.py "$out" "$SG13G2_OSDI_DIR"
klt sim "$out/requests/sweep.json" --backend local --report-out "$out/replay.json"
```

These are discrete tests with nominal devices and ideal tap drive. They give no bound between samples for a nonmonotonic response, on a decreasing sweep, with mismatch, at other PVTs or on loaded-line tap phase. The closed-loop result reports the actual REF-to-T8 delays on two enable histories. [Real-tap acquisition record](../../../dll-top-smoke/results/20261210T201200Z-restart/record.md)
