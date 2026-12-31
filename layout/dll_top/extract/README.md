# layout/dll_top/extract

`dll_top.pex.spice` is the lumped-RC extraction of the decision 0024 `layout/dll_top/dll_top.gds` with the decision 0018 supervisor (sha256 `f0d125c36d4273545928418cb58f09d6032cbf4e37d1643174ae9dec17249d05`). The PEX SHA-256 is `b8dcba8b183531db0e06ea7eb7734d3909f312b81a61339a3b440c21a305a73b`. It was generated with klt 0.10.0, KLayout 0.30.14 and the pinned IHP Open PDK v0.3.0.

```
uvx --from klayout-tools==0.10.0 klt extract layout/dll_top/dll_top.gds --deck sg13g2 --top dll_top --parasitics --top-cell-pins \
    --pins VDD,REF,EN,T0,T1,T2,T3,T4,T5,T6,T7,T8,LOCK,VCTRL,VSS --pdk ihp-sg13g2 --pdk-root $PDK_ROOT -o layout/dll_top/extract/dll_top.pex.spice --backend local
```

Without `--pdk` the devices come out as bare `nfet`/`pfet` models ngspice cannot bind; with it they are `sg13_lv_nmos`/`sg13_lv_pmos`, as in the schematic export. Ports, in `--pins` order: `VDD REF EN T0..T8 LOCK VCTRL VSS`, the order of `design/netlist/dll_top.spice`, so `sim/dut/dll_top_bench.spice` wraps it unchanged. The wrap is positional and `klt lvs` pairs by connectivity, not pin position, so LVS cannot catch a reordered header: without `--pins` the header order is extractor-owned (it was `EN LOCK REF T0..T8 VCTRL VDD VSS`, which miswired the bench). Keep `--pins` on every re-extraction and check the `.SUBCKT dll_top` line against the schematic export. Vertical-overlap coupling only: no lateral coupling is modelled on the sg13g2 deck (2AMLogic/klayout-tools#9653). Re-extract, and re-cite the hash, if the GDS changes (#416): `sim/mc-spacing/dut.json` carries it as `extracted_from`, and `sim/harness/tests/test_dllbench_mc.py` holds that hash to the committed stream and to this record.

## Results for the earlier layout

The following simulations used the pre-0018 GDS at `56a7984` (sha256 `8e55164aef4d275807f4b3a4f8d6f66fb0f35636252406cf8bf9f9c643aae244`). All four 1 GHz closed-loop draws on that extraction failed the final-window lock predicate after 2 µs from start state 1. T8 followed REF by 3561 ps in the two ss controls, 1635 ps in the tt probe and 1285 ps in the ff probe. [ss control](../../../sim/mc-spacing/results/20261210T100000Z/record.md) · [tt and ff probes](../../../sim/mc-spacing/results/20261210T110242Z/record.md)

The nominal open-loop sweep sampled seven VCTRL settings at each corner. The minimum measured REF-to-T8 delays were 3561, 1635 and 1072 ps at ss, tt and ff, so the extracted samples gave no 1 ns bracket. The schematic minima on the same grid were 1174, 749 and 510 ps. [Delay range](../../../sim/mc-spacing/results/20261210T125800Z/record.md)
