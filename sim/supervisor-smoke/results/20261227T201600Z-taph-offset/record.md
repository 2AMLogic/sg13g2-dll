# TAPH-offset sweep, chronological stimulus: corrected replay (issue #477)

In the corrected tt and ff runs, all 32 plateaus have the same settled H/L classifications as the [historical run](../20261227T181000Z-taph-offset/record.md). The 0 ps block settles RST high at 0.95 T and the 72 ps block first settles RST high at 0.80 T. Both blocks show RST low at 1.00 T and high at the 1.8 T control. The rendered table, including the RST minima and maxima to five decimals, is identical to the historical one.

The historical decks stepped backward in PWL time at the offset-block boundary. These decks skip one tap launch there, so the pulses are chronological. The stimulus, supervisor and corners are otherwise those of the historical record: ideal 30 ps taps, TAPN at d and TAPH at d/2 + offset, ten cycles per delay, at tt / 1.200 V / 27 °C and ff / 1.320 V / −40 °C. Schematic simulation, never measured; a reduced-set diagnostic that grades no row.

## Settled results

H means the minimum over the two-cycle window exceeds half the supply; L means the maximum is below it. [tt envelope](sweep-tt.envelope.json) · [ff envelope](sweep-ff.envelope.json)

| Corner | TAPH offset (ps) | d/T | b_up | a_up | a_dn_n | OVER | set | RST | RST min (V) | RST max (V) |
|---|---:|---:|:---:|:---:|:---:|:---:|:---:|:---:|---:|---:|
| ff / 1.32 V / -40 °C | 0 | 0.700 | L | H | H | L | L | L | -0.00063 | 0.00051 |
| ff / 1.32 V / -40 °C | 0 | 0.750 | L | H | H | L | L | L | -0.00064 | 0.00050 |
| ff / 1.32 V / -40 °C | 0 | 0.800 | L | H | H | L | L | L | -0.00064 | 0.00050 |
| ff / 1.32 V / -40 °C | 0 | 0.850 | L | H | H | L | L | L | -0.00064 | 0.00050 |
| ff / 1.32 V / -40 °C | 0 | 0.900 | L | H | H | L | L | L | -0.00064 | 0.00050 |
| ff / 1.32 V / -40 °C | 0 | 0.950 | H | H | H | H | H | H | 1.31976 | 1.32022 |
| ff / 1.32 V / -40 °C | 0 | 1.000 | H | L | L | L | L | L | -0.00063 | 0.00051 |
| ff / 1.32 V / -40 °C | 0 | 1.800 | H | H | H | H | H | H | 1.31976 | 1.32022 |
| ff / 1.32 V / -40 °C | 72 | 0.700 | L | H | H | L | L | L | -0.00063 | 0.00051 |
| ff / 1.32 V / -40 °C | 72 | 0.750 | L | H | H | L | L | L | -0.00064 | 0.00050 |
| ff / 1.32 V / -40 °C | 72 | 0.800 | H | H | H | H | H | H | 1.31976 | 1.32022 |
| ff / 1.32 V / -40 °C | 72 | 0.850 | H | H | H | H | H | H | 1.31976 | 1.32022 |
| ff / 1.32 V / -40 °C | 72 | 0.900 | H | H | H | H | H | H | 1.31976 | 1.32022 |
| ff / 1.32 V / -40 °C | 72 | 0.950 | H | H | H | H | H | H | 1.31976 | 1.32022 |
| ff / 1.32 V / -40 °C | 72 | 1.000 | H | L | L | L | L | L | -0.00063 | 0.00051 |
| ff / 1.32 V / -40 °C | 72 | 1.800 | H | H | H | H | H | H | 1.31976 | 1.32022 |
| tt / 1.2 V / 27 °C | 0 | 0.700 | L | H | H | L | L | L | -0.00051 | 0.00042 |
| tt / 1.2 V / 27 °C | 0 | 0.750 | L | H | H | L | L | L | -0.00052 | 0.00041 |
| tt / 1.2 V / 27 °C | 0 | 0.800 | L | H | H | L | L | L | -0.00052 | 0.00041 |
| tt / 1.2 V / 27 °C | 0 | 0.850 | L | H | H | L | L | L | -0.00052 | 0.00041 |
| tt / 1.2 V / 27 °C | 0 | 0.900 | L | H | H | L | L | L | -0.00052 | 0.00041 |
| tt / 1.2 V / 27 °C | 0 | 0.950 | H | H | H | H | H | H | 1.19979 | 1.20019 |
| tt / 1.2 V / 27 °C | 0 | 1.000 | H | L | L | L | L | L | -0.00051 | 0.00041 |
| tt / 1.2 V / 27 °C | 0 | 1.800 | H | H | H | H | H | H | 1.19979 | 1.20019 |
| tt / 1.2 V / 27 °C | 72 | 0.700 | L | H | H | L | L | L | -0.00051 | 0.00041 |
| tt / 1.2 V / 27 °C | 72 | 0.750 | L | H | H | L | L | L | -0.00052 | 0.00041 |
| tt / 1.2 V / 27 °C | 72 | 0.800 | H | H | H | H | H | H | 1.19979 | 1.20019 |
| tt / 1.2 V / 27 °C | 72 | 0.850 | H | H | H | H | H | H | 1.19979 | 1.20019 |
| tt / 1.2 V / 27 °C | 72 | 0.900 | H | H | H | H | H | H | 1.19979 | 1.20019 |
| tt / 1.2 V / 27 °C | 72 | 0.950 | H | H | H | H | H | H | 1.19979 | 1.20019 |
| tt / 1.2 V / 27 °C | 72 | 1.000 | H | L | L | L | L | L | -0.00051 | 0.00041 |
| tt / 1.2 V / 27 °C | 72 | 1.800 | H | H | H | H | H | H | 1.19979 | 1.20019 |

## Provenance

Staged by [taph_offset.py](../../taph_offset.py) at PR head `7e7bd08`: [decks](decks/), [requests](requests/), [manifest](manifest.json). Deck SHA-256 prefixes: tt `100385d5da9ea706`, ff `a688b5ced3070a38`. Submitted 2026-12-27 20:13 UTC through the klt batch backend (client klt 0.10.14.dev1239) with `--wait-for-capacity 600`: tt job `klt-sim-db740c4a170b`, ff job `klt-sim-491f5bab9d94`. Both envelopes report `pass`, one DC homotopy recovery (source stepping) and one `nonconvergence` warning each, and a `batch_ngspice_init_unverified` warning. The waveforms are not committed; their SHA-256 sums are in [waveform.sha256](artifacts/waveform.sha256).
