# lock-detector-smoke record (tt smoke gates on the #539 detector)

Same deck and request as `run.sh` (DUT sha256 `ee52940f94e8feb354e7eea1c3a0ed71774072d9d9c6d7b6c736e0016b792540`), submitted to the batch fleet with
`timeout_s` 2400. The local `run.sh` attempt on a loaded shared host hit its 900 s timeout and produced
no measurement. Job klt-sim-cc1f8d8c19f26f967cf040ed5159. Simulated, never measured.

| gate | value | status |
|---|---|---|
| `lock_max_before_220n` | 4.28261e-05 | pass |
| `t_rise1` | 2.89904e-07 | pass |
| `t_fall1` | 5.21102e-07 | pass |
| `t_rise2` | 6.45905e-07 | pass |
| `t_edge_lock` | 8.68883e-11 | pass |
