# layout/dll_top/extract

`dll_top.pex.spice`: lumped-RC extraction of `layout/dll_top/dll_top.gds` (sha256 `8e55164aef4d275807f4b3a4f8d6f66fb0f35636252406cf8bf9f9c643aae244`, origin/main @ 56a7984), klt `klt 0.10.1.dev1554+g28e293d6a7a0`:

```
klt extract layout/dll_top/dll_top.gds --deck sg13g2 --top dll_top --parasitics --top-cell-pins \
    --pins VDD,REF,EN,T0,T1,T2,T3,T4,T5,T6,T7,T8,LOCK,VCTRL,VSS --pdk ihp-sg13g2 --pdk-root $PDK_ROOT -o layout/dll_top/extract/dll_top.pex.spice --backend local
```

Without `--pdk` the devices come out as bare `nfet`/`pfet` models ngspice cannot bind; with it they are `sg13_lv_nmos`/`sg13_lv_pmos`, as in the schematic export. Ports, in `--pins` order: `VDD REF EN T0..T8 LOCK VCTRL VSS`, the order of `design/netlist/dll_top.spice`, so `sim/dut/dll_top_bench.spice` wraps it unchanged. The wrap is positional and `klt lvs` pairs by connectivity, not pin position, so LVS cannot catch a reordered header: without `--pins` the header order is extractor-owned (it was `EN LOCK REF T0..T8 VCTRL VDD VSS`, which miswired the bench). Keep `--pins` on every re-extraction and check the `.SUBCKT dll_top` line against the schematic export. Vertical-overlap coupling only: no lateral coupling is modelled on the sg13g2 deck (2AMLogic/klayout-tools#9653). Re-extract, and re-cite the hash, if the GDS changes (#416): `sim/mc-spacing/dut.json` carries it as `extracted_from`, and `sim/harness/tests/test_dllbench_mc.py` holds that hash to the committed stream and to this record.

The loop does not lock on this extraction at any reduced corner (1 GHz, 2 us, start state 1): T8 sits 3561 ps after REF at ss with VCTRL on its start preset, 1635 ps at tt and 1285 ps at ff. [ss control](../../../sim/mc-spacing/results/20261210T100000Z/record.md) · [tt and ff probes](../../../sim/mc-spacing/results/20261210T110242Z/record.md) Open loop, the shortest REF-to-T8 delay on this extraction is 3561, 1635 and 1072 ps at ss, tt and ff, above one period at every corner; the schematic reads 1174, 749 and 510 ps. [delay range](../../../sim/mc-spacing/results/20261210T125800Z/record.md)
