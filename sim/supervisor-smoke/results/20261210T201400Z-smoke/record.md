# supervisor-smoke record

Run conditions, as the envelope recorded them: corner tt, Vdd 1.2 V, 27 C; engine ngspice 47; backend local.
Simulated, never measured. Limits are smoke gates, not spec numbers.

| measurement | value | unit | status |
|---|---|---|---|
| t_release0 | 3.549e-09 | s | pass |
| t_over | 2.593e-08 | s | pass |
| t_release_over | 5.133e-08 | s | pass |
| t_timeout | 7.855e-08 | s | pass |
| d_mask0 | 1.026e-09 | s | pass |
| d_mask_timeout | 9.508e-10 | s | pass |

RESULT: PASS

The staged deck is byte-identical to the #195 tt smoke deck, including the merged supervisor export. The request retains the six original limits. Dynamic gmin stepping warned at initialization and source stepping completed. This replay used the committed SPICE export. The schematic generator check passed, but a fresh xschem export on this host stopped when xschem tried to create its user configuration in a read-only home directory. [#195 tt smoke](../20261123T103022Z-smoke/record.md) · [Replay envelope](sup.envelope.json)
