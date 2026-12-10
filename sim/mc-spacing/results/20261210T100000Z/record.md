# mc-spacing record

**Simulated, post-layout extracted.** Spacing statistics use locked draws. Decision 0017 reserves limit selection for a separate record.

- DUT: `dll_top_pex`; netlists: `layout/dll_top/extract/dll_top.pex.spice` sha256 `4e4a09b01517629e`, `sim/dut/dll_top_bench.spice` sha256 `1248b4fa7942de8d`
- f0 1e+09 Hz, run 2e-06 s, tmax 2e-11 s, start state s1_min_rail (lock assessment window = last 64 cycles)
- Estimator: sample standard deviation (n-1) of each adjacent spacing sp_k = s(k+1)-s(k) over the n draws, and of the per-draw worst |sp_k - T/8|; sigma uncertainty approximated by the chi-square 95 % interval (Wilson-Hilferty).
- Scope: spacing is for ports T0..T8 of the extracted `dll_top`, from the layout as committed (the unmatched stream: no per-tap load matching has been applied). Summed capacitance to substrate in this extraction is about 8.8-10.0 fF on T0..T3 and T5..T7, but 95.9 fF on T4 and 153.4 fF on T8, so those two taps see roughly 10x and 16x the load of the others (top-level route plus destination block). Decision 0023 (per-tap load matching) is proposed on PR #418, not on `main`; a matched layout needs a fresh extraction and hash. `klt extract` models no lateral coupling on the sg13g2 deck (2AMLogic/klayout-tools#9653).

## f100_ss_ctl (negative control, mos_<corner> without mismatch)
seed 20261210, n 2, vary mismatch, seed_scope per_corner, backend {'resolved': 'batch', 'source': 'env', 'requested': 'batch'}, remote job {'job_ids': ['klt-sim-ef1eea13b023', 'klt-sim-a950ebad95a2'], 'fleet': [{'provider': 'aws-batch-fleet', 'job_id': 'klt-sim-ef1eea13b023'}, {'provider': 'aws-batch-fleet', 'job_id': 'klt-sim-a950ebad95a2'}]}

draws: 2; locked (all spacings measured, perr <= tol, vcpp <= 5 mV): 0; not measured / not locked: 2 -- mos_ss/Vdd=1.080_vic=1.000_vtclk=-1.000_vtdis=100000.000_vton=-1.000_vtre=100000.000V/125C/mc0, mos_ss/Vdd=1.080_vic=1.000_vtclk=-1.000_vtdis=100000.000_vton=-1.000_vtre=100000.000V/125C/mc1

## Problems

- f100_ss: no envelope
- f100_ss_ctl: fewer than 2 locked draws
- f100_tt: no envelope
- f100_tt_ctl: no envelope
- f100_ff: no envelope
- f100_ff_ctl: no envelope

## Findings (increment 2, slow-corner negative control)

Both draws used `mos_ss` at 1 GHz, 1.08 V, and 125 °C. The three corner Monte Carlo requests and the tt and ff controls await runs. Spacing sigma for locked draws and the row 4 limit remain open under #173.

- The archived request and `environment.netlist_source` carry the original `schematic` label. The DUT was the pin-order-corrected `klt extract --parasitics` output from `layout/dll_top/dll_top.gds`, SHA-256 `8e55164aef4d275807f4b3a4f8d6f66fb0f35636252406cf8bf9f9c643aae244`. The archived testbench and staged DUT hashes match both entries in `environment.netlist_closure`. The DUT descriptor now labels new requests `extracted`. [Extraction command and version](../../../../layout/dll_top/extract/README.md)
- The aggregate was recomputed with the report rollup from klt revision `c368018503c3` using both draw records retained in `af5f9ace`. Each of the 679 raw measurements agrees across the two draws, giving exactly zero spread for this control.
- The builder ran `klt sim --backend batch --wait-for-capacity 600`, one draw per job. `environment.remote` carries only the two job IDs, `klt-sim-ef1eea13b023` (mc0) and `klt-sim-a950ebad95a2` (mc1). The builder's account (`af5f9ace`) also gave us-east-1, m7i.4xlarge and c7i.4xlarge Spot instances, and wall times of 2254 s and 2493 s. Those values are builder-reported only: the original fleet reports and status payloads were unavailable (`klt sim --job-status` fails with a missing `batch-runner-submit` profile), so they were removed from the envelope's fleet telemetry and independent wall-time verification is open. The archived draw records give ngspice runtimes of 2242.291 s and 2480.782 s, both under the 3600 s job ceiling.
- LOCK was low at the 1.997 µs sample in both draws (`lock_end` = −0.000190579). Both failed the final 64-cycle lock criteria (`perr` = 2.56775 against 0.02, `vcpp` = 11.0244 mV against 5 mV). The adjacent spacings were 270, 260, 260, 368, 155, 261, 260, and 1453 ps against T/8 = 125 ps. Acquisition before the final window remains undetermined.
- Both units completed with the warning `Dynamic gmin stepping failed`.
