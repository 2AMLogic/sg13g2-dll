# layout/dll_top/extract

`dll_top.pex.spice` is the lumped-RC extraction of `layout/dll_top/dll_top.gds`
with decisions 0031, 0032 and 0035, the #545 start-up clear and the corrected
gate and implant margins in `inv_lv` and `edgedet`. The lock detector's
movement sensor is the decision 0035 circuit, redrawn in #562. The
[rebuild](../../runs/20270101T131528Z/record.md) reproduced GDS SHA-256
`27399862ed87933d7f7718a395005c464486f51c3ee0c12b46c1d11e2ca1dda8`.
Three extractions on 2027-01-01 gave identical SPICE (SHA-256
`256cc3f94200a75e58f9d77b2cc1be1cfe6700a01085ea2eb528457d089eea70`).
Run from the repository root with klt `0.10.19.dev53+gd9d4b096a466`
([source commit](https://github.com/2AMLogic/klayout-tools/commit/d9d4b096a46689e18f4155ac2294f5007646a304)),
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

The extractor found 1,284 devices and 683 nets and dropped 96 marked dummy
MOS devices. Its 288 unconnected Metal1 shapes (412.5744 µm²) match the pads
of those dummies: the XOR of the two sets is empty.
It also flags resistance spreads from the lumped star approximation and
keeps `vsubs` separate from VSS. Coupling includes only vertical overlap
(2AMLogic/klayout-tools#9653). No simulation of this extraction is recorded.

T8 has 159.628554 fF to AC ground (`CT8` to `vsubs` contributes
159.543851 fF and `Ccc_T8_VSS` adds 0.084703 fF). The
[previous extraction](../../runs/20270101T091243Z/record.md), of the layout
with the decision 0031 sensor, had 159.623250 fF. `CT0` through `CT7` are
unchanged. The
[spacing summary](../../../sim/mc-spacing/summarize.py) reports T4 at
98.9 fF and T8 at 159.6 fF, or 10.7 and 17.2 times the median of the
other seven taps.

## Results for the earlier layout

The following simulations used the pre-0018 GDS at `56a7984` (sha256 `8e55164aef4d275807f4b3a4f8d6f66fb0f35636252406cf8bf9f9c643aae244`). All four 1 GHz closed-loop draws on that extraction failed the final-window lock predicate after 2 µs from start state 1. T8 followed REF by 3561 ps in the two ss controls, 1635 ps in the tt probe and 1285 ps in the ff probe. [ss control](../../../sim/mc-spacing/results/20261210T100000Z/record.md) · [tt and ff probes](../../../sim/mc-spacing/results/20261210T110242Z/record.md)

The nominal open-loop sweep sampled seven VCTRL settings at each corner. The minimum measured REF-to-T8 delays were 3561, 1635 and 1072 ps at ss, tt and ff, so the extracted samples gave no 1 ns bracket. The schematic minima on the same grid were 1174, 749 and 510 ps. [Delay range](../../../sim/mc-spacing/results/20261210T125800Z/record.md)
