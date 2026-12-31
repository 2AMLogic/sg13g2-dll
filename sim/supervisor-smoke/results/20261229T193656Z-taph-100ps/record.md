# win_det TAPH setup at the 100 ps lead: nominal ss capture and ss MOS mismatch (issue #509)

**PROBE, not a graded spec result.** ss / 1.080 V / 125 C only, SG13G2 v0.3.0, ngspice 47,
batch fleet. Simulated, never measured. Deck, stimulus, loads and scoring are those of
[`../20261210T233500Z-tapbuf-setup`](../20261210T233500Z-tapbuf-setup/record.md) (deck copied
verbatim). Requests differ only in the source leads, `timeout_s`, the batch block and the
dropped `t_bup_r` measurement.

## Results

**Nominal (mismatch off, `mos_ss`): 100 ps fails.** At a 264.06 ps source lead the returned
pin lead is **100.01 ps** and `bup_end` is **1.07799 V** (stale high). A stale high at or
above 100 ps decides the point. Job `klt-sim-cec6ee7f97fe`.

**MOS mismatch at 100 ps (32 draws, seed 20261211, `vary: mismatch`, `seed_scope: shared`).**
The [draw table](mc_tab_509.txt) gives **14 fail, 9 pass, 9 unresolved**, bounding the
failure count at **14–23**. This is not a yield.

The reducer requires a failing pin lead above 100 ps or a passing pin lead below 100 ps.
For draws 14 and 22 the last failure, and for draws 18 and 21 the first pass, give the
same printed crossings (REF 1.515 ns, TAPH 1.415 ns). Their difference of 100.00 ps
leaves the true lead on either side of the limit.

## Still open

Draws **0, 1, 9, 14, 15, 18, 21, 22 and 31** still need a deciding point. The staged
`requests/setup_tapbuf_mm_e.request.json` targets draws 0, 1, 9, 15 and 31 with source
leads of 254, 257.5, 265.442 and 266.509 ps (128 units). It was refused for fleet
capacity and has no result. For draws 14, 18, 21 and 22, resolve the ties with
higher-precision crossings or additional source points. Recheck all nine draws
against the returned pin leads.

## Cross-build check

The original grid ran ngspice binary `e12148baf532`; every new report here ran
`8b94cdad49b3`. `mm_b` repeats the original grid's 265 ps source point on all 32 draws, and
`mc_tab.py` found identical pin lead and capture for every draw.

The #389 refinement reports (`ss_mc_ref1..3`, build `b53a1e335ff2`) share no source lead
with the original grid or with these runs. **They are not pooled here**, and the earlier
provisional 12 / 11 / 9 count is superseded.

## Reports

| report (`out/setup_tapbuf_<name>/report.json`) | source lead (ps) | batch job(s) |
|---|---|---|
| `ss_nom` | 264.06 | `klt-sim-cec6ee7f97fe` |
| `mm_a` (partial) | 260.354, 265.452, 265.654, 266.519, 267.935 complete | `klt-sim-4dc40d42a8bf`, `klt-sim-a0b83e25ecc7` |
| `mm_b` | 264.366, 265 | `klt-sim-4b6a3455f8d6` |
| `mm_d` | 262.47, 263.098, 263.854 | `klt-sim-171e9bc078f1` |
`mm_a`'s first shard (`klt-sim-56af3929742b`, 86 units) never launched for lack of fleet
capacity and was cancelled. `mc_tab_509.py` drops the three incomplete leads from `mm_a`;
`mm_d` reruns them in full. Also cancelled without a result: `klt-sim-c1cff7d2b083`,
`klt-sim-05a6c74a0e40` (both replaced) and `klt-sim-dd71dee15d5b` (`mm_c`, a rerun of the
refinement leads) and `klt-sim-6dd307dde133` (`mm_e`).

Reproduce from this directory: `python3 -I mc_tab_509.py`.

## What this does not show

MOS mismatch at one corner only; `mos_sf` not run; tt and ff not rerun; ideal 30 ps source
into `tap_buffer`, not the real delay-line tap.
