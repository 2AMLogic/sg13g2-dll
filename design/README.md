# design

Schematic sources (xschem) and the SPICE netlists derived from them. All
devices are `sg13_lv_*` (1.2 V thin oxide, `spec/decisions/0007`). What has been
simulated for each block, and what the run showed, is recorded once: in
[`NOTES.md`](NOTES.md) (each block's "Evidence status") and in the append-only
`sim/<bench>/results/`; the adoption state of the PFD and charge pump is in
`reuse.lock.json`. This file keeps no second copy of it.

| Block | Schematic | Netlist | Notes |
|---|---|---|---|
| PFD | `pfd.sch` (+ `edgedet`, `srlatch_buf`, `nand2_lv`, `inv_lv`, `inv2x_lv`, `nand2x_lv`, `inv4x_lv`) | `netlist/pfd.spice` | topology of `sg13g2-pll@83e59fe`, redrawn; reset path NAND + 1 inverter on PFD-local 2x/4x cells (`spec/decisions/0008`, `0011`); `edgedet` inline `sg13_lv` devices and latch core per #136; lane outputs buffered and reset NAND on the `QN` storage nodes per `spec/decisions/0015` (#151) |
| Charge pump | `cp.sch` (+ `cp_leg_p`, `cp_leg_n`, `cp_dumpbuf`) | `netlist/cp.spice` | cascoded current-steering; bias pins `IBP ICP IBN ICN` are external |
| CP bias | `cp_bias.sch` | `netlist/cp_bias.spice` | one long-channel PMOS sets Iref; diode stacks give mirror and cascode gates |
| Loop filter | `loop_filter.sch` | `netlist/loop_filter.spice` | first-order: one MIM capacitor, `VCTRL` to `VSS` |
| Delay cell | `delay_cell.sch` | `netlist/delay_cell.spice` | two current-starved inverters, non-inverting (issue #23); starving devices widened 4x (decision 0020, issue #58) |
| Tap buffer | `tap_buffer.sch` | `netlist/tap_buffer.spice` | two-inverter buffer isolating each tap |
| Delay line | `delay_line.sch` | `netlist/delay_line.spice` | 8 delay cells, `T0..T8` tap buffers, dummy last-tap load |
| False-lock supervisor | `supervisor.sch` (+ `win_det`, `rail_cmp`, `timeout_cnt`, `refmask`, `dffr_lv`, `dffr_fast`, `nand3_lv`, `nand3x_lv`) | `netlist/supervisor.spice` | `0005` parts 1 and 3, `0008` start-up mask (issue #53); the TAPH sampler remedy `dffr_fast` is `0018` (issue #195); sizing and design choices in [`NOTES.md`](NOTES.md) |
| Lock detector | `lock_detector.sch` (+ `vmov_cmp`, `dffr_lv`, `edgedet`, `srlatch`, `nand3_lv`) | `netlist/lock_detector.spice` | spec row 12 (issue #54); window sampling, VCTRL-movement sensor and 128-cycle filter; built against the draft spec; sizing and design choices in [`NOTES.md`](NOTES.md) |
| DLL top level | `dll_top.sch` (+ every block above) | `netlist/dll_top.spice` | the seven blocks in one loop (issue #58), generated from `design/tools/cells.py`; `VBP` is generated inside by `vbp_gen` (issue #356, decision 0021); wiring and what the closed loop does in [`NOTES.md`](NOTES.md) |

Sizing rationale and evidence status for the delay line: [`NOTES.md`](NOTES.md).

`dll_top.sch` (#58) instantiates every block above. It is a complete netlist and
a block with no bias port: the delay line's PMOS-head bias `VBP` is generated
inside by `vbp_gen` (`spec/decisions/0021-delay-line-pmos-head-bias.md`;
[`NOTES.md`](NOTES.md), "dll_top").

## Regenerate and check

```
export PDK_ROOT=...                # sim/harness/env.sh finds it
design/netlist.sh                  # re-export design/netlist/*.spice (via `klt netlist`)
design/netlist.sh --check          # exit 3 if a schematic or netlist is stale
python3 -I design/tools/mksch.py   # redraw .sch/.sym from design/tools/cells.py
python3 -I design/tools/mksch.py --check
```

`design/tools/cells.py` + `mksch.py` generate 25 of the 28 `.sch`/`.sym` pairs
under `design/` — exactly the cells in `CELLS` in that file (the logic leaves,
the PFD, the charge pump and its bias, the loop filter, the supervisor and
lock-detector parts, and `dll_top`). For those the workflow is one-way: edit the cell
definition in `cells.py`, redraw with `python3 -I design/tools/mksch.py`, then
re-export. Do not edit a generated `.sch` in xschem and then try to update the
definition to match: that desynchronizes the drawing from `cells.py`, and
`netlist.sh --check` (which runs `mksch.py --check`) fails the tree until the
two agree again. The three delay-line cells — `delay_cell`, `tap_buffer`,
`delay_line` — are hand-written and were kept so by #58: their regular array
(cell k at x = 500k, buffer k below it) is the drawing the layout of #25
follows, and `mksch.py` places instances on a grid, not an array. Those are
the `.sch`/`.sym` you edit directly. `dll_top` took the other path: it is
seven instances with label-driven connectivity, which is what the generator
draws, so `mksch.py --check` guards it against drift like the other 24. For
that `mksch.py` reads the pin positions of a symbol outside `CELLS`
(`delay_line.sym`) from the symbol file.
`netlist.sh` is the one exporter for the design:
every top is in its `BLOCKS` list, `dll_top` last, with the subcircuits its
export must contain.
xschem is only run through `klt netlist`.

## Interface assumptions the delay line must meet or change

- VCTRL high = **shorter** delay (NMOS-starved tail). Minimum-delay start is
  VCTRL at the high rail. See `spec/decisions/0008`.
- PFD inputs: `REF` = input clock, `FB` = tap N. DN raises delay, UP lowers it.
- `VBP` = VDD − VCTRL, the PMOS-head bias: the relation every sizing record
  drove it with (`VBN` = VCTRL is wired inside `dll_top`). `vbp_gen` produces
  it inside `dll_top` (decision 0021); `dll_top` has no `VBP` pin.

## Sizing

Logic: `inv_lv` P 1 µm / N 0.5 µm, L 0.13 µm (minimum); `nand2_lv` 1 µm all
devices. Edge detector: 3 inverters, 0.16 µm channels (issue #136). Reset: NAND +
1 inverter on PFD-local cells (`nand2x_lv`, `inv4x_lv`), the NAND tapped on the
latch's `QN` storage nodes; the latch is `srlatch_buf` — the `srlatch` topology
drawn as inline 4 µm `sg13_lv` NAND devices with a 2x S-inverter and 4x R-input
inverter (issue #113; resized in issue #136) behind an `inv4x_lv` lane driver
(spec/decisions/0015, issue #151). Delay cell, per stage (decision
0020): head PMOS 6 µm, inverter P 1 µm / N 0.5 µm, tail NMOS 3 µm, all
L = 0.13 µm. Charge-pump legs
L 0.5 µm; loop capacitor 26 µm × 26 µm MIM. These are the values in
`design/tools/cells.py` that `mksch.py` draws the schematics from; what each has
been graded against is in [`NOTES.md`](NOTES.md) and `sim/<bench>/results/`.
