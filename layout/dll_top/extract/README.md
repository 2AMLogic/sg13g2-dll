# layout/dll_top/extract

`dll_top.pex.spice` is the lumped-RC extraction of `layout/dll_top/dll_top.gds`
with decisions 0031 and 0032, the #545 start-up clear and the corrected
gate and implant margins in `inv_lv` and `edgedet`. The
[rebuild](../../runs/20270101T091243Z/record.md) reproduced GDS SHA-256
`74339f50b69f84b13866d67bf505b1bf7045895d1eb66bd1dd6ad720666a8cc4`.
Two extractions on 2027-01-01 gave identical SPICE (SHA-256
`e19df7cb88780414cfc437cd2cd08c7b3caf05347622f0c1a4bb6a601500c317`).
Run from the repository root with klt `0.10.18.dev82+g1b0201aafd35`
([source commit](https://github.com/2AMLogic/klayout-tools/commit/1b0201aafd353215a59c3a2a264dd5ff9ef78ad9)),
KLayout `0.30.14` and IHP SG13G2 v0.3.0 under `PDK_ROOT`.

```
klt extract layout/dll_top/dll_top.gds --deck sg13g2 --top dll_top --parasitics --top-cell-pins \
    --pins VDD,REF,EN,T0,T1,T2,T3,T4,T5,T6,T7,T8,LOCK,VCTRL,VSS --pdk ihp-sg13g2 \
    --pdk-root "$PDK_ROOT" -o layout/dll_top/extract/dll_top.pex.spice --backend local
```

Keep `--pdk` for the `sg13_lv_nmos` and `sg13_lv_pmos` models that ngspice
can bind. Keep `--pins` because `sim/dut/dll_top_bench.spice` connects
positionally and LVS cannot catch a reordered header. All 15 ports match
`design/netlist/dll_top.spice` in order. After any GDS change, re-extract
and update `extracted_from` in `sim/mc-spacing/dut.json`.
`sim/harness/tests/test_dllbench_mc.py` checks the port order and the GDS
hash against the stream and this record.

The extractor found 1,280 devices and 679 nets. Its 270 unconnected Metal1
shapes match the pads of the 90 marked dummy MOS devices.
It also flags resistance spreads from the lumped star approximation and
keeps `vsubs` separate from VSS. Coupling includes only vertical overlap
(2AMLogic/klayout-tools#9653). No simulation of this extraction is recorded.

With the corrected masks, T8 has 159.623250 fF to AC ground
(`CT8` to `vsubs` contributes 159.538547 fF and `Ccc_T8_VSS` adds
0.084703 fF). The [first start-up extraction](../../runs/20270101T084155Z/record.md)
had 159.439008 fF. T0 through T7 are unchanged. The
[spacing summary](../../../sim/mc-spacing/summarize.py) reports T4 at
98.9 fF and T8 at 159.6 fF, or 10.7 and 17.2 times the median of the
other seven taps.

The extraction draws the lock detector's movement sensor as it was before the
#542 changes (decision 0035), so it does not represent the current schematic.

## Results for the earlier layout

The following simulations used the pre-0018 GDS at `56a7984` (sha256 `8e55164aef4d275807f4b3a4f8d6f66fb0f35636252406cf8bf9f9c643aae244`). All four 1 GHz closed-loop draws on that extraction failed the final-window lock predicate after 2 µs from start state 1. T8 followed REF by 3561 ps in the two ss controls, 1635 ps in the tt probe and 1285 ps in the ff probe. [ss control](../../../sim/mc-spacing/results/20261210T100000Z/record.md) · [tt and ff probes](../../../sim/mc-spacing/results/20261210T110242Z/record.md)

The nominal open-loop sweep sampled seven VCTRL settings at each corner. The minimum measured REF-to-T8 delays were 3561, 1635 and 1072 ps at ss, tt and ff, so the extracted samples gave no 1 ns bracket. The schematic minima on the same grid were 1174, 749 and 510 ps. [Delay range](../../../sim/mc-spacing/results/20261210T125800Z/record.md)
