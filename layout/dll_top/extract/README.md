# layout/dll_top/extract

`dll_top.pex.spice`: lumped-RC extraction of `layout/dll_top/dll_top.gds` (sha256 `d33cdfc3ede7957f5c7f75eae247ba16b9fa34fd4fd4bcc557d7f88e137baebf`, the matched-tap stream of #416 / 0024), released klt 0.10.0 (`uvx --from klayout-tools==0.10.0 klt`, `PDK_ROOT=/home/ubuntu/share/pdk`):

```
klt extract layout/dll_top/dll_top.gds --deck sg13g2 --top dll_top --parasitics --top-cell-pins \
    --pins VDD,REF,EN,T0,T1,T2,T3,T4,T5,T6,T7,T8,LOCK,VCTRL,VSS --pdk ihp-sg13g2 --pdk-root $PDK_ROOT -o layout/dll_top/extract/dll_top.pex.spice --backend local
```

Without `--pdk` the devices come out as bare `nfet`/`pfet` models ngspice cannot bind; with it they are `sg13_lv_nmos`/`sg13_lv_pmos`, as in the schematic export. Ports, in `--pins` order: `VDD REF EN T0..T8 LOCK VCTRL VSS`, the order of `design/netlist/dll_top.spice`, so `sim/dut/dll_top_bench.spice` wraps it unchanged. The wrap is positional and `klt lvs` pairs by connectivity, not pin position, so LVS cannot catch a reordered header: without `--pins` the header order is extractor-owned (it was `EN LOCK REF T0..T8 VCTRL VDD VSS`, which miswired the bench). Keep `--pins` on every re-extraction and check the `.SUBCKT dll_top` line against the schematic export. Vertical-overlap coupling only: no lateral coupling is modelled on the sg13g2 deck (2AMLogic/klayout-tools#9653). Re-extract, and re-cite the hash, if the GDS changes (#416).

**Status: not yet re-simulated after the pin-order fix (the first extraction did not converge, miswired).** See `sim/mc-spacing/README.md`. This is extraction output, not post-layout grading.
