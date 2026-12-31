# Counting the first raw rise after reset release

Single-unit transistor simulations at tt, 1.20 V, 27 °C and 1 GHz. The
baseline is the DLL used in #481. The changed control takes the front receiver
and enable gates from the #516 schematic export. Both use the #195 timing
limits. The DLL's loaded ss experiments are in the [matched control record](../../../dll-top-smoke/results/20261231T141000Z-supervisor-recovery/record.md).

| #195 gate | Limits (ns) | Baseline, instrumented (ns) | Changed, instrumented (ns) | Changed, standard run (ns) |
| --- | ---: | ---: | ---: | ---: |
| t_release0 | 3.1–6 | 3.549 | 3.636 | 3.532 |
| t_over | 25–28.5 | 25.926 | 26.191 | 26.156 |
| t_release_over | 50–55 | 51.326 | 51.348 | 51.314 |
| t_timeout | 66–90 | 78.552 | 78.752 | 78.716 |
| d_mask0 | 0.3–2 | 1.026 | 1.893 | 1.99809 |
| d_mask_timeout | 0.3–2 | 0.951 | 1.462 | 1.493 |

All six gates passed in each column. The standard run leaves the standalone
supervisor on the original stimulus. Its smallest margin was 1.91 ps on
`d_mask0`. The instrumented runs also capture raw REF, REFM, FB, RST, VCTRL
and requests. In the changed case T2, T5 and T7 receive ideal delayed taps
along the #195 trajectory. The separate loaded DLL runs use its actual taps.
[Standard smoke](../20261231T141421Z/record.md) ·
[Baseline report](baseline/envelope.json) · [Changed report](changed/envelope.json)

| Release case | Baseline raw rises skipped | Changed raw rises skipped | Changed release (ns) | Second raw rise → first REFM (ns) |
| --- | ---: | ---: | ---: | --- |
| #195 power-up | 0 | 1 | 3.636 | 5.515 → 5.530 |
| #195 legacy OVER | 1 | 1 | 51.348 | 52.515 → 52.530 |
| #195 timeout | 0 | 1 | 82.067 | 83.515 → 83.530 |
| EN goes high with clock quiet | 1 | 1 | 3.257 | 7.515 → 7.530 |
| Re-enable, REF high | 0 | 1 | 18.631 | 20.515 → 20.530 |
| Re-enable, REF low | 0 | 1 | 29.132 | 30.515 → 30.530 |
| Added request, first release | — | 1 | 41.768 | 43.515 → 43.530 |
| Added request, second release | — | 1 | 46.691 | 48.515 → 48.530 |
| Added request, third release | — | 1 | 51.685 | 53.515 → 53.530 |

The second stimulus holds REF quiet until 6.515 ns, disables and re-enables
twice, then changes the ideal end-to-end delay from 0.8 ns to 2.2 ns. It
returns to 0.8 ns in 0.35 ns steps. The first two re-enables release on
opposite sides of a REF falling edge. The new request also crosses half rail
during the return ramp at 54.858 ns without a subsequent RST assertion.
That changing-delay event has no steady physical flight-time grade.
[Baseline edges](baseline-late-enable/traces/grade.json) ·
[Changed edges](changed-late-enable/traces/grade.json)

Each trace directory contains native samples around releases, all half-rail
crossings in seconds, the first FB, and the raw launch assigned to the first
REFM. A new reset ends the observation. A missing unique association leaves
the count ungraded. Each envelope identifies the simulated deck and models.
The extracted traces and raw waveform digest can be regenerated with
`recovery_report.py` as described in the [DLL bench instructions](../../../dll-top-smoke/README.md#supervisor-recovery-on-the-exported-dll-516).
