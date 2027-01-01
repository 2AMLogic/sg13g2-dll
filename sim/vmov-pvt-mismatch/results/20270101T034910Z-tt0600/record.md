# First receiver step bracket on the decision 0031 sensor

**One schematic simulation point.** At tt, VDD = 1.20 V, 27 °C and VCTRL = 0.600 V, the receiver held +5 mV and tripped at +6 mV. In the other direction it held −4 mV and tripped at −5 mV. Quiet sensor supply current was **193.207 µA**, giving **0.231848 mW**. This diagnostic covers the step receiver at a fixed bias.

## Simulated circuit and conditions

The detector export comes from main commit `695538d86e8bafb59192a24b4ed048d61fdc57db`, DUT SHA-256 `ee52940f94e8feb354e7eea1c3a0ed71774072d9d9c6d7b6c736e0016b792540`. The generated deck SHA-256 is `14a12e2bc4d7261d61e91f05ed42ac3f51a5fc82c618b2f778b36a044f264e00`. The sensor drives the detector's enabled NAND, inverter, counter reset fan-out and latch reset connection. REF is held low. LOCK has its 20 fF load. The internal receiver decision is a downward crossing of 0.600 V on GOOD.

The single-unit local request used klt 0.10.9, ngspice 47 and IHP SG13G2 v0.3.0 with `mos_tt`, `res_typ` and `cap_typ`. The upstream PDK tarball SHA-256 matched `sim/pdk.json`. The [envelope](tt0600.envelope.json) includes the model library and OSDI hashes. On this worker the ngspice launcher hash is `ac0358a190b4e7349223b0d49eb2e090a5a832275146ff7fa679e878e9ad39eb` and the underlying executable hash is `8b94cdad49b3cf0e3ff5ce20421ac44e9051e6aa4f1756d1d6144542ac3aaa3c`. Ngspice recovered the initial DC operating point by dynamic gmin stepping. Both single-point runs completed with one valid unit each.

Each challenge starts at 0.600 V, changes over 200 ps, holds for 700 ns, and returns to 0.600 V over 200 ps. The bench allows 1100 ns after the return edge. The simulation used a 0.5 ns maximum timestep. The first step starts at 100 ns. In the initial quiet window STILL and GOOD were 1.20 V and BAD was 0.328496 µV. All 20 steps started from a settled, held receiver and all 20 returns recovered. Across the 21 quiet windows, the largest filter residual relative to the initial baseline was 0.0066 µV. The [bench description](../../README.md) defines the quiet tests and current sign.

## Receiver decision by outward amplitude

Widths are the time GOOD spent below half-supply on the outward step. Every dropped outward step had one complete low pulse. Held and dropped steps were monotonic in each polarity throughout this ladder. The [evaluation](evaluation.json) retains minima, maxima, crossings, widths and per-step recovery.

| Magnitude (mV) | Positive step | GOOD low (ns) | Negative step | GOOD low (ns) |
|---:|---|---:|---|---:|
| 1 | held | — | held | — |
| 2 | held | — | held | — |
| 3 | held | — | held | — |
| 4 | held | — | held | — |
| 5 | held | — | dropped | 3.915 |
| 6 | dropped | 23.376 | dropped | 24.229 |
| 7 | dropped | 32.976 | dropped | 33.750 |
| 8 | dropped | 40.434 | dropped | 41.381 |
| 12 | dropped | 61.358 | dropped | 62.186 |
| 20 | dropped | 86.191 | dropped | 87.898 |

At +5 mV, STILL made a partial swing to 0.635271 V, BAD reached 0.047487 V and GOOD stayed above 1.19988 V. This was one missed boundary step among the 12 outward challenges at or above 5 mV. All eight tested challenges below 5 mV were held. The receiver crossed in both directions over the ladder and recovered at every centre. The positive threshold bracket is (5, 6] mV and the negative magnitude bracket is (4, 5] mV at 1 mV ladder resolution.

The current is positive from the common VDD rail into **one** sensor through the separate zero-volt sense source and is averaged from 50 to 99 ns. Receiver, latch and counter supply currents bypass the sense source. Row 10's proposed limit of 5 mW requires a complete DLL and 64 locked cycles. Loading, timing on LOCK and actual in-loop VCTRL require the integrated clocked bench.

## Reproduction and remaining coverage

The independent [same-request replay](tt0600.replay.envelope.json) reproduced all 233 observations. The comparison tolerance was zero at the envelope's reported precision for scalar readings and crossing series. This covers current, both brackets, pulse widths, quiet starts and recovery. From this directory:

```bash
sha256sum -c SHA256SUMS
python3 -I ../../evaluate.py . > /dev/null
diff <(jq -S '.corners[0].measurements' tt0600.envelope.json) \
     <(jq -S '.corners[0].measurements' tt0600.replay.envelope.json)
```

Halving the timestep to 0.25 ns gave the same decisions at every rung and the same quiet current. At +5 mV the minimum on STILL moved from 0.635271 to 0.660992 V. The largest change in outward GOOD low-pulse width was 0.237 ns or less. [Timestep check](../20270101T035440Z-tt0600-halfstep/record.md).

Use the [bench runner](../../README.md) with a fresh directory to replay on another SG13G2 installation. The scratch paths in the emitted ngspice decks and envelopes identify the original run.

The previous #340 sensor at the same tt reference bias first cleared GOOD at 4 mV in both polarities. That ladder used an earlier export, 100 ns inter-edge spacing and an unloaded GOOD. The #539 archive used this decision 0031 export and observed loaded LOCK on ramps. Each record retains its own circuit, stimulus and observable. [#346 ladder](../../../lock-detector-smoke/results/20261206T150748Z-biasstep-post340/record.md) · [#539 ramp run](../../../lock-detector-smoke/results/20261231T220452Z-rampfix/record.md).

The 45-point grid, other bias centres, passive extrema, seeded mismatch draws and deterministic controls still require a batch-submit worker. The local replay is deterministic and uses no mismatch section. It gives no mismatch fraction or yield inference. The +5 mV response misses the proposed boundary even at this nominal operating point. Selecting an offset or threshold remedy requires the remaining evidence.
