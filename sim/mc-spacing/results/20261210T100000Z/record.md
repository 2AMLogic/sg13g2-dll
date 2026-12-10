# mc-spacing record

**Simulated, post-layout extracted; never measured.** Reports sigma only; no limit is proposed or graded (decision 0017).

- DUT: `dll_top_pex`; netlists: `layout/dll_top/extract/dll_top.pex.spice` sha256 `4e4a09b01517629e`, `sim/dut/dll_top_bench.spice` sha256 `1248b4fa7942de8d`
- f0 1e+09 Hz, run 2e-06 s, tmax 2e-11 s, start state s1_min_rail (loop locked window = last 64 cycles)
- Estimator: sample standard deviation (n-1) of each adjacent spacing sp_k = s(k+1)-s(k) over the n draws, and of the per-draw worst |sp_k - T/8|; sigma uncertainty approximated by the chi-square 95 % interval (Wilson-Hilferty).
- Scope: spacing is for ports T0..T8 of the extracted `dll_top`, from the layout as committed (the unmatched stream: no per-tap load matching has been applied). Summed capacitance to substrate in this extraction is about 8.8-10.0 fF on T0..T3 and T5..T7, but 95.9 fF on T4 and 153.4 fF on T8, so those two taps see roughly 10x and 16x the load of the others (top-level route plus destination block). Decision 0023 (per-tap load matching) is proposed on PR #418, not on `main`; a matched layout needs a fresh extraction and hash. `klt extract` models no lateral coupling on the sg13g2 deck (2AMLogic/klayout-tools#9653).

## f100_ss_ctl (negative control, mos_<corner> without mismatch)
seed 20261210, n 2, vary mismatch, seed_scope per_corner, backend {'resolved': 'batch', 'source': 'env', 'requested': 'batch'}, remote job ['klt-sim-ef1eea13b023', 'klt-sim-a950ebad95a2']

draws: 2; locked (all spacings measured, perr <= tol, vcpp <= 5 mV): 0; not measured / not locked: 2 -- mos_ss/Vdd=1.080_vic=1.000_vtclk=-1.000_vtdis=100000.000_vton=-1.000_vtre=100000.000V/125C/mc0, mos_ss/Vdd=1.080_vic=1.000_vtclk=-1.000_vtdis=100000.000_vton=-1.000_vtre=100000.000V/125C/mc1

## Problems

- f100_ss: no envelope
- f100_ss_ctl: fewer than 2 measured draws
- f100_tt: no envelope
- f100_tt_ctl: no envelope
- f100_ff: no envelope
- f100_ff_ctl: no envelope

## Findings (builder, increment 2: ss negative control only)

Scope of this record: **only the `f100_ss_ctl` negative control (n = 2) ran.** The ss / tt / ff Monte Carlo requests did not run; no sigma is reported and none is proposed.

- Simulated, post-layout extracted (`klt pex` netlist, sha256 prefix above); never measured. Backend: `klt sim --backend batch --wait-for-capacity 600`, jobs `klt-sim-ef1eea13b023` (m7i.4xlarge spot, 2254 s) and `klt-sim-a950ebad95a2` (c7i.4xlarge spot, 2493 s), us-east-1, one unit each. The two single-unit envelopes were merged into `f100_ss_ctl.envelope.json` (`environment.merged_from`).
- **Per-unit cost: 2254 s and 2493 s**, under the 3600 s job ceiling but only by ~30 %. n = 32 per corner is feasible only as one-unit jobs.
- Negative control: the two draws are identical (zero spread), as `mos_ss` without mismatch should be.
- **The loop is not locked in this window.** Both draws: `lock_end` = -1.9e-4 (never reached), `perr` = 2.57 (limit 0.02), `vcpp` = 11.0 mV (limit 5 mV); adjacent spacings 270, 260, 260, 368, 155, 261, 260 and 1453 ps against T/8 = 125 ps (they sum to ~3.3 ns, not one 1 ns period). The summarizer therefore counts 0 of 2 draws as locked, which is the intended behaviour: unlocked draws are reported, not dropped.
- Both units logged `Dynamic gmin stepping failed` (warning, run passed).
- Not determined: whether the extracted `dll_top` genuinely fails to lock at ss/1.08 V/125 C from start state s1_min_rail, or the 2 us run is too short for the extracted loop (the pre-layout `delay_law` start-state preset is noted as stale in #173). Distinguishing them needs a longer run or a tt single draw at ~40 min per unit; it was not done here.
