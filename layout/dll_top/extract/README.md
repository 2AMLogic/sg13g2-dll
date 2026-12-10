# layout/dll_top/extract

`dll_top.pex.spice`: lumped-RC extraction of `layout/dll_top/dll_top.gds` (sha256 `8e55164aef4d275807f4b3a4f8d6f66fb0f35636252406cf8bf9f9c643aae244`, origin/main @ 56a7984), klt `klt 0.10.1.dev1554+g28e293d6a7a0`:

```
klt extract layout/dll_top/dll_top.gds --deck sg13g2 --top dll_top --parasitics --top-cell-pins \
    --pdk ihp-sg13g2 --pdk-root $PDK_ROOT -o layout/dll_top/extract/dll_top.pex.spice --backend local
```

Without `--pdk` the devices come out as bare `nfet`/`pfet` models ngspice cannot bind; with it they are `sg13_lv_nmos`/`sg13_lv_pmos`, as in the schematic export. Ports: `EN LOCK REF T0..T8 VCTRL VDD VSS`, so `sim/dut/dll_top_bench.spice` wraps it unchanged. Vertical-overlap coupling only: no lateral coupling is modelled on the sg13g2 deck (2AMLogic/klayout-tools#9653). Re-extract, and re-cite the hash, if the GDS changes (#416).

**Status: this netlist does not yet simulate.** See `sim/mc-spacing/README.md`. This is extraction output, not post-layout grading.
