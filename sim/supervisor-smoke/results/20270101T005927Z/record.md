# supervisor-smoke record

Run conditions, as the envelope recorded them: corner tt, Vdd 1.2 V, 27 C; engine ngspice 47; backend local.
Simulated, never measured. Limits are smoke gates, not spec numbers.

| measurement | value | unit | status |
|---|---|---|---|
| t_release0 | 3.549e-09 | s | pass |
| t_over | 2.599e-08 | s | pass |
| t_release_over | 5.139e-08 | s | pass |
| t_timeout | 7.855e-08 | s | pass |
| d_mask0 | 1.026e-09 | s | pass |
| d_mask_timeout | 9.508e-10 | s | pass |

## Simulator notices

- sup tt/1.200V/27C: [nonconvergence] Warning: Dynamic gmin stepping failed
- sup tt/1.200V/27C: [dc_homotopy_recovery] DC operating point recovered via source stepping after dynamic gmin stepping failed, true gmin stepping failed (recovered via source_stepping)

RESULT: PASS
