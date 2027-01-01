# layout/dll_top/extract

`dll_top.pex.spice` is the lumped-RC extraction of `layout/dll_top/dll_top.gds`
with decisions 0031 and 0032 and the #545 start-up clear. The [#553 build](../../runs/20270101T084155Z/record.md)
reproduced GDS SHA-256 `01214816635e7a44a68c50929d5c8900ad40de2739cdd649042f185d83f3bb55`.
Two extractions on 2027-01-01 gave identical SPICE (SHA-256
`3d6495500605a1806f803a051d4b5e32229076351ec9d893ba542ad8173c4eb3`).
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
shapes match the pads of the 90 marked dummy MOS devices, as checked in
the [build record](../../runs/20270101T084155Z/record.md).
It also flags resistance spreads from the lumped star approximation and
keeps `vsubs` separate from VSS. Coupling includes only vertical overlap
(2AMLogic/klayout-tools#9653). No simulation of this extraction is recorded.

## Results for the earlier layout

The following simulations used the pre-0018 GDS at `56a7984` (sha256 `8e55164aef4d275807f4b3a4f8d6f66fb0f35636252406cf8bf9f9c643aae244`). All four 1 GHz closed-loop draws on that extraction failed the final-window lock predicate after 2 µs from start state 1. T8 followed REF by 3561 ps in the two ss controls, 1635 ps in the tt probe and 1285 ps in the ff probe. [ss control](../../../sim/mc-spacing/results/20261210T100000Z/record.md) · [tt and ff probes](../../../sim/mc-spacing/results/20261210T110242Z/record.md)

The nominal open-loop sweep sampled seven VCTRL settings at each corner. The minimum measured REF-to-T8 delays were 3561, 1635 and 1072 ps at ss, tt and ff, so the extracted samples gave no 1 ns bracket. The schematic minima on the same grid were 1174, 749 and 510 ps. [Delay range](../../../sim/mc-spacing/results/20261210T125800Z/record.md)
