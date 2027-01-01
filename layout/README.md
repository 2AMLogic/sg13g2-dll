# layout — cell GDS with per-cell klt drc / klt lvs

The [#562 build](runs/20270101T131528Z/record.md) reproduced all 26 streams.
`vmov_cmp` draws the
[decision 0035](../spec/decisions/0035-vmov-cmp-bias-flat-threshold.md) sensor
([redraw](#movement-sensor-redraw-562)), and `lock_detector` and `dll_top` are
rebuilt from it. The lock detector and its `XLOCK` instance keep the #545
start-up clear. All three cells pass curated DRC and match the current
schematic exports. The native IHP deck still reports
[violations](#lock-detector-coverage) in the detector and the DLL, none of
them in the sensor.

Three landings share this directory and one flow. Issue #190's deliverable,
the repo's first physical layouts: `cp`, `cp_bias` and `loop_filter`, the
three cells whose schematics the pending delay-tap ruling (#58) cannot
change. Issue #366 (T1 item 2, slice 2 of #25): the thirteen logic leaves of
the PFD, supervisor and lock detector and the PFD block itself. Issue #365
(T1 item 2, slice 1 of #25): `delay_cell`, `tap_buffer` and the `delay_line`
array. Each cell directory holds a re-runnable generator and the GDS it
writes; every result below is machine-checked, not asserted.

```
layout/
  common.py                 shared flow: klt gen part runner, placement,
                            interconnect primitives, body ties, collision
                            self-check; the standard-cell Leaf, the gate
                            plans and the Block assembler (issue #366); the
                            narrow-unit footprint and the regular-array rule
                            (issue #365)
  flatref.py                flat per-cell LVS references for composite leaves
  matched.py                the matched-pair and regular-array rules (pure
                            Python, unit-tested)
  build.sh                  rebuild every cell in dependency order, verify
                            each committed stream reproduces byte-for-byte,
                            refresh the committed envelopes, append a
                            layout/runs/ record
  loop_filter/
    generate.py             one cap_array unit + the two pin labels
    loop_filter.gds         committed, deterministic stream
    drc_report.json         committed klt drc envelope (status: clean)
    lvs_request.json        committed klt lvs request
    lvs_report.json         committed klt lvs envelope (status: match)
  cp_bias/                  same shape, 6 devices in 3 matched blocks
  cp/                       same shape, 24 devices in 14 matched blocks
  inv_lv/ ... win_det/      same shape per logic leaf (issue #366); the
                            composite leaves also carry lvs_reference.spice
  pfd/                      the PFD block, same shape
  rail_cmp/                 the supervisor's rail comparator (issue #376): 24 rppd
                            ladder + two OTAs + inverter chains + NAND, same
                            shape plus lvs_reference.spice; see below
  supervisor/               the supervisor block (issue #379): rail_cmp, win_det,
                            the logic leaves and the XMRST pull-up assembled
                            with common.Block, same shape; see below
  vmov_cmp/                 the VCTRL-ripple sensor (issue #377), same shape plus
                            lvs_reference.spice; see the results table
  lock_detector/            the lock detector block (issue #378), same shape
  tap_buffer/               the delay line's two leaves and its array (issue
  delay_cell/               #365), same shape; see below
  delay_line/
  vbp_gen/                  the delay-line bias cell (issue #411): MNB, 5 `rppd`, 2 OTAs
                            with their RZ/CC; same shape plus lvs_reference.spice
  tests/                    stdlib unit tests (build.sh, flatref, matched,
                            the committed rail_cmp, supervisor and delay_line
                            streams)
  dll_top/                  the top-level assembly (issue #367): the eight committed
                            streams placed in a row and wired from the netlist;
                            generate.py, dll_top.gds, lvs_request.json; see below
  runs/<timestamp>/record.md  append-only run records from build.sh
```

The [lumped-RC extraction](dll_top/extract/README.md) covers the assembled
stream. Lock and phase performance on this extraction remain unverified.

## Flow

Two ingredients per cell, both committed and re-runnable:

1. **Device footprints: `klt gen`** (PDK `ihp-sg13g2` per `sim/pdk.json`).
   Generators use `klt 0.8.0` via `scripts/klt.sh`. The movement sensor and
   `XRIDLE` use `res_array` from `klayout-tools==0.10.9`, which includes the SG13G2
   resistor mask and contact-spacing fix (klayout-tools#9799).
   Every `sg13_lv_*` MOS is a `mos_array` block (matched units and dummy
   columns at each end where the cell
   has an in-cell match, `gate_contact` so gates land on Metal1 pads), but
   for the one unit below the generator's width floor, drawn by hand in the
   same frame (`NarrowPart`, under Delay line); the
   loop filter's `cap_cmim` is one `cap_array` unit
   (`num=1, plate_w_um=26, plate_h_um=26`). Requests are in each
   `generate.py`; each run also drops the generator report under
   `parts/` (gitignored, regenerated).
2. **Interconnect, body ties, pin labels: `klayout.db`** (pinned
   `klayout==0.30.13`), drawn by `layout/common.py` under each
   `generate.py`'s net-by-net plan. Routing model: every horizontal run is
   a Metal2 track at a net-unique y; every vertical connection is a Metal1
   pad stub or channel run; the two layers cross freely and join only at
   drawn Via1s, so two routed nets can never short by construction, and a
   collision self-check plus `klt drc` verify it anyway. The self-check
   compares different nets in the `m1_v` ledger (vertical overlap > 0.30 µm)
   and the Metal2 track ledger; the directly drawn body-tie pads are outside
   the ledger, so DRC is their check.
   Body ties: one p+ substrate island ties every nfet body to VSS, and each
   pfet block's NWell gets an n+ island tied to VDD (the curated deck
   derives taps from the nSD/pSD implant markers), so LVS reports
   `body_verification: verified`, not just "unchecked", on all three cells.
   That `verified` rests on the **klt deck's** nSD/pSD convention, not the
   PDK's: in the pinned PDK `nSD.drawing` (7/0) is `valid=false` and IHP's
   own runset treats n+ as the default (`nactiv_con = activ - gatpoly -
   (psd | nsd_block)`), so IHP's reference cells draw no 7/0. The 7/0 on the
   n-well ties is drawn for the deck; under IHP's derivation those ties
   resolve as n+ only because pSD does not cover them.
3. **pSD enclosure for pfets and substrate ties.** The pinned
   `klt gen mos_array` omits the sg13g2 pfet implant. The PDK derives P+
   source/drain as `(activ - gatpoly) & psd`. In `common.py`, each pfet
   block occupies its own NWell. `_draw_psd` encloses all its Activ,
   including dummies, by at least 0.18 µm (`pSD.c`). It grows and shrinks the
   implant by 0.155 µm to fill gaps below the 0.31 µm spacing limit
   (`pSD.b`). This produces one continuous implant per well. The NWell
   extends at least 0.40 µm beyond the pfet Activ, and the p+ substrate
   tie has its own 0.03 µm implant enclosure (`pSD.c1`).

   The movement sensor enables `mos_endcaps` for its shared bias, matched
   halves and digital output. The detector enables it for `XMACT`.
   Since `Block.child` copies the finished leaf masks, `inv_lv` and
   `edgedet` enable it in their own generators for every placement,
   including `XACT` and `XEDGE`. On import of the pinned `mos_array` parts,
   `Cell.place` extends the full gate stripe 0.18 µm past each end of Activ
   (`Gat.c`) and gives the PFET implant a 0.30 µm margin (`pSD.i`). The
   gate length and the channel width stay fixed. These rules are tracked
   upstream in [klayout-tools#12127](https://github.com/2AMLogic/klayout-tools/issues/12127)
   and [#12126](https://github.com/2AMLogic/klayout-tools/issues/12126).

   `build.sh` runs `layout/check_psd.py` on each written GDS. It checks
   both enclosures and the pSD clearance to nfet Activ (0.18 µm) and n+
   well ties (0.03 µm). All four checks found zero area in violation in
   both MOS cells. The implant encloses 206.920 µm² of pfet Activ across
   seven wells in `cp` and 42.808 µm² across two wells in `cp_bias`.

Rebuild everything and append a run record:

```bash
layout/build.sh --record
```

The `win_det` generator draws the decision 0018 `dffr_fast` at `XBUP`, the
decision 0032 `inv_lv` pair on its clock and the two `dffr_lv` samplers at
`XAUP` and `XADN`. It also derives the flat
LVS reference from the committed `supervisor.spice`.

## Logic leaves and the PFD (issue #366)

The logic cells use the same two ingredients with a different floorplan,
`common.Leaf`, drawn by each leaf's `generate.py` from a device list read
off `design/netlist/*.spice`:

- **Device footprints** are `klt gen mos_array` blocks without dummies: a
  logic gate has no in-cell match to protect. One block per gate per
  flavor, its units in the same order in both rows, so the pull-down and
  the pull-up of one input share a column. `common.inv` / `nand2` / `nand3`
  / `dffr` are the placement recipes; a composite leaf (`edgedet`,
  `srlatch`, `srlatch_buf`, `dffr_lv`, `timeout_cnt`, `refmask`, `win_det`)
  is drawn flat as its list of gates, the way `cp` is drawn flat.
- **Floorplan**: the nfet row sits at y = 0 with its gate tabs up; the pfet
  row is the same block mirrored (gate tabs down) above a channel of Metal2
  tracks; one full-width track per signal net, then the VSS rail under the
  nfet stack nodes, and the VDD rail over the n+ well ties. Every
  connection is one straight vertical Metal1 stub from a pad to its net's
  track, with one Via1 where they meet: sources leave on the side away from
  the gate tab (nfet down, pfet up) and are 0.30 µm wide; drains leaving on
  the tab side run beside the 0.42 µm gate pad with a foot over their own
  pad (right of the tab; a source that must leave on the tab side, the
  delay cell's, runs on its left — issue #365 below); series-stack nodes
  join below the row. The channel order is chosen
  so an nfet-side stub and a pfet-side stub of different nets in one
  column never overlap (the pfet-side net's track lies above), and
  `Cell.check` verifies every Metal1 pair. The body ties are `cp`'s: one
  p+ island per leaf for the nfets, one n+ island above each pfet block
  (under `check_psd.py` as for every cell). A gate tied to a rail (a DFF
  with `CLRB=VDD`) reaches the rail through a channel track linked to it in
  the leaf's margin.
- **Leaf margins**: every track and rail spans the full leaf width and the
  `MARGIN` bands hold no Metal1 except the leaf's own rail-link columns.
  That is the pin interface a block uses.

`common.Block` assembles a block from built leaf streams (the PFD). The
leaves are placed in one row with their VDD rails on one line — each leaf's
VDD rail is a full-width track, so the block's rail runs through all of
them — and every signal net is one Metal2 track above the row, reached
from each leaf pin by one Metal1 stub in a leaf access column (`ACCESS_X`
from either edge), with a Via1 on the pin's own track and on the net's.
The block's VSS rail runs under the row with one drop per leaf. A leaf's
labels name nets *inside* the leaf, so the block copies each leaf without
its labels and labels only its own pins (klayout-tools#9298 below). A flat
cell that is not a Leaf (`rail_cmp`) joins a Block through explicit riser
columns instead of the access columns (the supervisor, below).

**The PFD's matched pairs.** `pfd/generate.py` places `XED_UP`, `XLU`, the
reset NAND and inverter, then `XLD` and `XED_DN` as `mirror_child` of `XLU`
and `XED_UP` about the block's axis: the same child cell (the leaf's own
committed stream) under the mirrored transform, so the UP and DN paths see
the same geometry. `check_mirror_pair` asserts it twice — on the placement
(transforms mirrored to the dbu) and on the drawn stream (every layer's
shapes in the UP active area equal the DN area's after mirroring) — and
`layout/tests/test_matched.py` exercises the failing case: an `XED_DN`
one dbu off, unmirrored, shifted, redrawn as another cell, or mirrored
about the wrong axis each raise.

**Flat LVS references.** klt lvs extracts every layout flat, so a leaf
whose subckt instantiates other subckts can only be compared against a
flattened reference; and in klt 0.8.0 `flatten_reference` runs before
`reference.top` is resolved, which removes any non-root subcircuit
(klayout-tools#9297). A leaf whose subckt is a root of its committed
netlist is compared directly (`pfd.spice` for the PFD-local cells,
`supervisor.spice` for `nand3_lv`, `reference.top` selecting the subckt;
`pfd` itself flattens like `cp`). A composite leaf compares against
`lvs_reference.spice` beside its GDS: `layout/flatref.py` inlines that
subckt of the committed netlist into one flat `.subckt`, the generator
rewrites it on every run, and `build.sh` checks it reproduces HEAD like
the stream. `layout/tests/test_matched.py` pins the flattener's output on
a small hierarchy, and `test_build.py` covers the drift gate.

A clean-clone rebuild reproduces each committed stream's sha256
byte-for-byte (GDS timestamps are disabled at write; the per-cell sha256
values are in `runs/<latest>/record.md` and in each run record). If a
rebuild ever disagrees with the committed stream, `build.sh` exits non-zero
rather than committing drift silently.

## rail_cmp (issue #376)

`design/netlist/supervisor.spice` `rail_cmp`, drawn flat by
`rail_cmp/generate.py` from the same two ingredients:

- **Ladder**: one `klt gen res_array` row (`flavor rppd`, 24 units 0.5 x 8 um,
  `series=true`, 9.34 um pitch, about 224 um): the 23 joints are `refh`,
  `lad1..lad21`, `refl`, each dropped by its own Metal1 stub to its own
  Metal2 track and labelled; the two ends drop to VDD / VSS tracks.
  `layout/tests/test_rail_cmp.py` checks the 23 taps sit on 23 distinct tracks.
- **OTAs**: every matched pair (followers, current sources, input pair,
  mirror load, switches, mirror) is one `mos_array` row with a dummy column
  at each end; each tail device sits between its pair's sources. One row,
  one orientation: gate tracks above, source/drain tracks below, channel
  columns in the gaps link a net's two tracks.
- **Digital**: the six inverters and the NAND are one `common.Leaf`
  (`rail_cmp/parts/rail_dig.gds`, regenerated, gitignored), placed as a child
  cell with its rails joined to this cell's.
- **LVS**: the subckt instantiates `inv_lv`/`nand2_lv`, so it compares against
  `rail_cmp/lvs_reference.spice` (`layout/flatref.py`). The `rppd` parameters
  (R, L, W) are not compared by klt 0.8.0 (`device.geometry_not_compared`,
  `device.placeholder_value` warnings in the envelope); this is a DRC/LVS verdict
  on a drawn stream, not extraction or post-layout grading.

## supervisor (issue #379)

`design/netlist/supervisor.spice` `supervisor`, assembled by
`supervisor/generate.py` with `common.Block` from the committed streams of
its leaves, as the PFD is: `rail_cmp`, `win_det`, `timeout_cnt`, `refmask`,
`edgedet`, `srlatch`, `nand3_lv`, two `nand2_lv` and five `inv_lv`, in one
VDD-aligned row about 774 x 102 um (the leaves hang from the VDD line to
their own depths; the counter is the deepest at 86 um). The 21 signal nets
are Metal2 tracks above the row. The block has no matched pairs, so the
PFD's mirror and equal-wiring rules do not apply to it.

- **rail_cmp under the row**: a flat cell, not a Leaf, so `Block.child`
  takes an explicit `dy` and `risers` for it. It sits at the left end with
  its ladder's top track 0.30 um under the block's VDD rail. Its connected
  pins (VCTRL, NHI, NEAR) rise from their own tracks through Metal1-free
  columns of the cell to the block's tracks; its own VDD spine and bottom
  VSS track are extended to the block's rails the same way. `Block.child`
  checks each riser column against the cell's Metal1 and the via onto the
  pin's track when the cell is placed. NLO is a single-pin net in the
  schematic and is left unconnected, as the PFD's `up_qb`/`dn_qb` are.
- **XMRST**, the VCTRL reset pull-up (20 x 0.13 um pfet), is one `klt gen
  mos_array` block drawn in the block, mirrored like a Leaf's pfet row:
  the source rises to the VDD rail, the drain to the VCTRL track, the gate
  down to a jog track and up a riser column to the RSTB track
  (`Block.track_reach` makes both tracks reach it). Its n+ well tie rises
  to the VDD rail, so LVS reports its body `verified` like every other
  pfet's. `layout/tests/test_supervisor.py` checks the committed stream
  labels exactly the subckt's pins and that the tie's Metal1 pad carries a
  Via1 onto the VDD rail.
- **LVS after decision 0032.** The supervisor matches the flattened
  `supervisor.spice` with 529 devices, 283 nets and nine pins. Its report
  and the `nand3_lv` report both pin that export (`346bd0f3…`).
- **Disclosures**: DRC `coverage.layers_in_stream_without_rules` is
  `10/25` (pin labels), `28/0`, `111/0`, `128/0` (the ladder resistor's
  SalBlock / EXTBlock / PolyRes, as in `rail_cmp`'s stream) and `99/50`
  (dummy columns); `rules_skipped` is the `cp` list above, same deck hash. LVS
  warnings, none affecting the verdict: `topology.flattened` (15 circuits
  collapsed into 1) and `rail_cmp`'s two `rppd` notes
  (`device.geometry_not_compared`, `device.placeholder_value`).

## Delay line (issue #365)

`design/netlist/delay_line.spice`: the `delay_cell`, the `tap_buffer` and
the `delay_line` that places them, drawn against the committed decision-0020
widths (open #357 may change them; the generators are the source of truth,
re-run `layout/build.sh`). Phase accuracy is a layout property, so the
array's regularity is asserted, not described.

- **`tap_buffer`**: two inverters (0.5/0.25 um, then 3/1.5 um) as one
  `common.Leaf`. Its 0.25 um nfet is below `klt gen mos_array`'s width floor
  (klt 0.8.0 refuses `w_um < 0.42`, a generator-side limit: contact 0.16 +
  2 x 0.13 margin, not a deck rule — `Act.a` is 0.15 and `Cnt.c` 0.07). It
  is drawn by hand as a `common.NarrowPart` in the generator's own unit
  frame, with the documented dog-bone recipe (klayout-tools#1574's fallback,
  `examples/dogbone-terminal`): only the S/D diffusion and pads widen to
  0.32 um, hanging below the channel line, so each contact keeps a 0.08 um
  Activ enclosure, the gate's landing pad keeps the generator's 0.10 um
  clearance and 0.11 um of unwidened shoulder separates each head from the
  gate. The channel under the gate is 0.25 um, which is the `W` klt lvs
  compares (`klt extract`: `w_um 0.25, l_um 0.13`). `layout/tests/
  test_delay_line.py` pins that geometry on the committed stream. `Leaf.mos`
  takes this path for any single unit below the floor; nothing else in the
  repo needs it.
- **`delay_cell`**: the two current-starved stages as one `Leaf` with four
  blocks — the two 0.5 um inverters over their two 1 um pfets, the two 3 um
  tails and the two 6 um heads as 2-unit blocks. A starved pfet's source
  hangs on its head's drain (`nh1`/`nh2`), not on VDD, so it leaves toward
  the channel beside its gate tab: `Leaf._narrow_x` now runs a *source* on
  the left of the tab as it always ran a drain on the right. In a 2-unit
  block that left run would sit 0.10 um from the neighbour's drain run, so
  XMP1 and XMP2 are two instances of one 1-unit block a BLOCK_GAP apart.
  The tails' nodes (`nt1`/`nt2`) join below the nfet row; the heads' nodes
  cross the channel to the starved pfets' sources.
- **`delay_line`**: one period repeated — `[delay cell][gap][tap buffer]
  [gap]`, 23.94 um — assembled with `common.Block`. XC1..XC8 and XDUM are
  the same child cell at the same orientation, each one period right of the
  last, XBk sits at the same place in every period, and XB0 one period left
  of XC1, so the array is periodic from the reference buffer to the dummy
  and no delay cell is an edge cell (decision 0004 item 1). Every class of
  per-tap net shares one Metal2 track (`Block.share_track`, now taking any
  number of nets): the stage-to-stage nets `IN`, `n1..n8` on one, the tap
  outputs `T0..T8` on one, `VBP` and `VBN` one each, running the width of
  the block. A delay cell takes VBP in its first access column, IN in its
  second, OUT in its third and VBN in its last, so two stage-to-stage nets
  on the shared track end 11.3 um apart.
- **The regular-array rule** (`Block.check_regular_array`): the eight
  placements are one cell at one orientation one period apart
  (`matched.check_regular_array`, stdlib, on the `(cell, (mirror, dx, dy))`
  tuples), and every layer's shapes in each period's window equal period
  1's once carried back by its offset (`check_translated_windows`). The
  window starts half a gap before the cell and is one period wide, so it
  holds XCk, XBk and the wiring between them and is cut where only the buses
  and the stage-to-stage track run on to XC(k+1); it spans the block's
  height, so the VSS drops are compared too. Pin labels are not compared (a
  regular array's members carry different names). `layout/tests/
  test_delay_line.py` exercises the failing cases: a mirrored member, one
  off its line, one dbu off, an uneven pitch, a redrawn copy and a wrong
  pitch each raise, and on the committed stream a member moved one dbu
  fails both halves, a rotated member fails the placement half, and a
  redrawn Metal1 shape in period 8 fails the stream half. XDUM's `dumout`
  is a single-pin net in the schematic and is left unconnected, as the
  supervisor's NLO and the PFD's `up_qb`/`dn_qb` are.
- **LVS**: `delay_cell` and `tap_buffer` are non-root subcircuits of
  `delay_line.spice` that instantiate no other subckt, so the committed
  netlist is read directly with `reference.top` selecting them (as
  `nand3_lv` reads `supervisor.spice`); `delay_line` is that netlist's root
  and instantiates the two, so it reads with `options.flatten_reference:
  true` (as `pfd` and `supervisor` do). Every row: `body_verification:
  verified`.
- **Disclosures**: DRC `coverage.layers_in_stream_without_rules` is `10/25`
  only (pin labels; no dummies), `coverage.rules_skipped` is the `cp` list
  above, same deck hash. The seven `mos_array` part reports carry the
  usual `sd_implant_present: false` note (the pfet pSD is drawn by
  `common.py`, under `check_psd.py` as for every cell); the narrow unit
  has no klt report, only the hand-drawn note in its place. LVS
  `power_connectivity.status` is `unchecked` for the usual reason;
  `delay_line` carries `topology.flattened` (3 circuits collapsed into 1),
  none affecting a verdict.

## Lock detector start-up clear (#553)

`lock_detector/generate.py` places the clear between the sampler logic and
the seven-stage counter. `XEDGE` taps REF on its way to `XC1` and drives
the gate of `XMACT` (8 × 0.13 µm NMOS). The drain pulls `idle` down to VSS.
`XRIDLE` (0.5 × 64 µm `rppd`) and `XCIDLE` (12 × 12 µm MiM) both connect
`idle` to VDD. `XACT` inverts `idle` to `active`, which drives `XS1.CLRB`.
`XS2.CLRB` stays on VDD.

The new nets use disjoint spans of the three tap-delay tracks. The
detector grew from 873.13 to 920.45 µm wide and remains 44.52 µm high.
The [detector tests](tests/test_lock_detector.py) trace both clears and
the start-up connections through the GDS metal and vias. They also check
the gate extensions on all 15 start-up transistors and the implant margin
on all seven PFETs. That build left the movement sensor stream unchanged.

## Movement sensor redraw (#562)

`vmov_cmp/generate.py` draws the sensor of
[decision 0035](../spec/decisions/0035-vmov-cmp-bias-flat-threshold.md).
The matched half (`vm_half`, placed twice as mirror images) gains the sink's
cascode (`MCA`/`MCB`, 8 × 0.5 µm) after the sink and the reader's replica
stage (`MXPA`/`MXNA`, `MXPB`/`MXNB`) as a third unit of the reader's PMOS
and NMOS arrays. The shared bias gains `MBC` (8 × 0.5 µm) beside `MBD` and
`RC` (0.5 × 15 µm `rppd`) between the cascode and mirror gate lines. `RS`
is 6 × 10.2 µm. The two flag inverters are gone and the NOR takes `sa_n`
and `sb_n` from the halves.

- **Height budget.** The detector places this cell on its VDD rail, which
  leaves 0.44 µm between the sensor's lowest Metal2 track and the block's
  VSS rail, where the flow keeps 0.24 µm: there is no room for another
  0.8 µm row. The half therefore keeps ten bottom rows and eight top rows.
  `mid`, `x` (sink to cascode) and `tl` share one bottom row, and the
  `VCTRL`, `nbias` and `nc` gate pads share one top row. Each shared row
  holds its nets in different device blocks, and the generator asserts at
  least 1 µm between their Metal2 spans. The sensor is 346.49 × 38.52 µm
  (313.35 wide before), the detector 953.59 × 44.44 µm (920.45 × 44.52) and
  the DLL 2,529.30 × 163.24 µm (2,496.16 wide).
- **Substrate taps.** The first redraw had 9 `LU.b` markers in the native
  IHP deck: the cascode row of each half and `vm_bias_c` lay more than
  20 µm from a p+ tap. Each of those rows now has its own tap and the
  native deck reports zero markers on the sensor in flat and deep mode.
- **Tests.** `tests/test_vmov_cmp_resistors.py` holds the 22 resistor bodies
  (6 × 10.2 µm `RS`, one 15 µm `RC`). `tests/test_vmov_cmp_mos.py` holds the
  76 gate stripes, the 14 functional channels of the half by size, the six
  functional bias channels and the 20 µm tap reach of every n+ island.
  `tests/test_vmov_cmp_mirror.py` checks on the committed stream that the two
  halves are one cell mirrored about one axis and that every layer in the
  two windows mirrors.
- **Not claimed.** The redraw is LVS- and DRC-level. No post-layout
  simulation of the sensor's threshold, matching or noise is recorded, and
  decision 0035's window (about 0.2 mV at the reduced set) has not been
  checked against extracted parasitics or mismatch.

## dll_top assembly (issue #367)

`layout/dll_top/generate.py` places the eight instances of
`design/netlist/dll_top.spice` (`XDL XPFD XCP XBIAS XLF XVBP XSUP XLOCK`) as the
committed `<cell>/<cell>.gds` streams (pin labels stripped; the top labels only
its own ports) in one row, 20 um apart, and reads instances, pin order and nets
from that netlist. Each connected pin takes a Via2 on its own Metal2 track (the
slice at the label's y: a label may sit off its track) and rises on one Metal3
vertical to a Metal4 track per net in a channel above the row (Via3 joins them;
supply tracks are wider). `loop_filter` is a bare MiM capacitor: VCTRL is on
TopMetal1 (TopVia1 / Metal5 / Via4 stack) and VSS on its Metal5 plate. The script
refuses a vertical that would touch a child's Metal3 or another vertical.
`layout/build.sh` runs it last, checks the stream reproduces HEAD and puts its
hash in the `--record` run record. Wiring is **Metal3/Metal4 over the cells, one
via per pin, not sized for current or matched**: this is connectivity, not the
phase-accuracy layout of the delay line, and the supply drops are single narrow
verticals.

`manifests/evidence/item-2-layout.json` is the T1 item-2 attestation of
`dll_top.gds` (readable, non-empty top cell, dbu on grid; it states nothing about
DRC/LVS). It was generated with released klt 0.10.0 (`uvx --from
klayout-tools==0.10.0 klt signoff --attest 2 ...`); the pinned `scripts/klt.sh`
(0.8.0) grades it but cannot generate it.

**LVS (T1 item 4, #27).** The assembled `dll_top.gds` matches
`design/netlist/dll_top.spice` on 683/683 nets, 1284/1284 devices and 15/15
pins, including VDD and VSS by name. The request uses the `sg13g2` deck
with `flatten_reference` and
`anchor_top_level_pins` enabled (klt 0.8.0, KLayout 0.30.14). The report
pins the GDS (`27399862…`) and schematic (`8293deb3…`). The detector report
pins its GDS (`05f66a08…`) and schematic (`c1ad68d5…`), and the sensor
report its GDS (`ce454d86…`) and flat reference (`a8a529e7…`). Run
`../../scripts/klt.sh lvs --check lvs_report.json` in each cell directory
to verify both hashes and the deck. Eleven single edits to the sensor's
reference (a resistor dimension, a cascode or replica-stage gate, a device
size) each turn all three comparisons into a mismatch
([run record](runs/20270101T131528Z/record.md#lvs)).

For `vmov_cmp`, `lock_detector` and `dll_top`, `power_connectivity.status`
is `unchecked`. The `subckt-call` references carry their own supply pins,
which participate in the ordinary comparison. The separate power check
does not apply. All three reports give `body_verification.status` as
`verified` with `device_count: 0`, so that check examined no devices.

**LVS warnings.** All three KLayout comparisons check
`rppd` length and width and `cap_cmim` area and perimeter. Each reports
five passive warnings. One `device.geometry_not_compared` covers the
resistor's derived area and perimeter. R and C are placeholders in the
converted reference, so each gets one `device.placeholder_value` and one
`device.parameter_excluded` warning. LVS does not verify their values.

| LVS report | Pins anchored by name | Passive warnings | `topology.flattened` warnings | Total warnings |
| --- | ---: | ---: | ---: | ---: |
| [`vmov_cmp`](vmov_cmp/lvs_report.json) | 4 | 5 | 0 | 6 |
| [`lock_detector`](lock_detector/lvs_report.json) | 6 | 5 | 1 | 7 |
| [`dll_top`](dll_top/lvs_report.json) | 15 | 5 | 1 | 7 |

Each total includes one `topology.top_level_pins_anchored` warning for
all the pins in that row. KLayout flattens the `lock_detector` and
`dll_top` references before comparison. The `vmov_cmp` reference is
already flat when KLayout reads it from `vmov_cmp/lvs_reference.spice`.

**DRC (T1 item 3, #26).** `dll_top/drc_report.json` is the committed flat
`klt drc --deck sg13g2` envelope of `dll_top.gds` (default `curated` engine;
klt 0.8.0 via `scripts/klt.sh`): **`status: clean`**, 0 violations,
`provenance.input.content_hash`
`sha256:27399862ed87933d7f7718a395005c464486f51c3ee0c12b46c1d11e2ca1dda8`
(the committed GDS), deck content hash
`sha256:1c95db40596afc5412e216009bcf0b775d1d74895b32738447eccbc76336dd15`.
`klt drc --check` accepts it (run from the repo root or `layout/dll_top/`),
and `layout/build.sh` refreshes it and requires `clean`. It is a checked
verdict of a curated rule subset, not a foundry signoff and not measured. No
waivers were used and the deck was not edited. The 25 per-cell envelopes
(`layout/<cell>/drc_report.json`, all `clean`) are the sub-cell evidence;
`build.sh` regenerates each against its committed GDS. The following
coverage fields come from the [`dll_top` report](dll_top/drc_report.json).

- `layers_in_stream_without_rules`: `28/0`, `50/25`, `99/50`, `111/0`,
  `128/0`, `129/0`. These are drawn in the stream and no curated rule reads
  them. The resistors use `28/0`, `111/0` and `128/0`. Metal4 pin labels
  use `50/25` and the dummy-device marker uses `99/50`.
  Nothing drawn on any of them is DRC-checked.
- `rules_skipped`: `topmetal1.enclosing.topvia2.1`,
  `topmetal2.enclosing.topvia2.1`, `topmetal2.space.1`, `topmetal2.width.1`,
  `topvia2.space.1`, `topvia2.width.1` (the stream draws no TopMetal2 or
  TopVia2).
- `deck_scope`: `Act, Cnt, Gat, M1, M2, M3, M4, M5, MIM, NW, TM1, TM2, TV1,
  TV2, V1, V2, V3, V4, pSD`. Everything outside these DRM chapters (for
  example the envelope's `unmodeled_rules`: latch-up `LU.a`, `LU.c`, `LU.c1`,
  `LU.d`, `LU.d1` and pad `Pad.*`) is not checked, and `unchecked_rules`
  records the net-aware `NW.b1`, so "clean" holds only inside this scope.
  `LU.b` (n+ Activ within 20 µm of a substrate tie) is not checked either
  and the envelope does not list it
  ([klayout-tools#12495](https://github.com/2AMLogic/klayout-tools/issues/12495));
  the native runs below cover it.
- All three reports record `provenance.klayout_version_mismatch: true`.
  The pinned klt resolved KLayout 0.30.14 and reports 0.30.12 as its tested
  version. The separate wiring pass uses 0.30.13.

`klt signoff --manifest manifests/sg13g2-dll.json` (klt 0.8.0, no 0.10.0 split
needed for this item) grades item 3 `met`; the manifest cites the envelope
under `evidence."3"` and `manifests/sg13g2-dll.signoff.json` is regenerated.

**ERC supply spec (T1 item 11, #29).** `erc-supply-spec.json` declares the one
1.2 V rail (spec row 9, decision 0007) as `VDD` / `VSS` (`kind: supply`), the
SG13G2 stack (GatPoly, Metal1-5, TopMetal1 and their cuts) and two ties: n+
`Activ` taps inside `NWell` to `VDD`, and p+ `Activ` taps outside `NWell` to
`VSS`. `erc/dll_top_erc_report.json` is the committed
`klt erc --findings-only --omit-antenna-tables` envelope of `dll_top.gds`
(klt 0.8.0 via `scripts/klt.sh`; `klt erc --check` exits 0):
- **Island census**: `VDD` 1 island (expected 1), `VSS` 1 island (expected 1).
  `erc_status: clean`, 0 findings (no `erc.unconnected_net`,
  `erc.supply_short` or `erc.missing_tie`); both ties are in
  `erc_coverage.checked`, nothing skipped.
- **Item 11** grades `met` from the clean supply ERC report and the
  top-level LVS report's named `VDD` and `VSS` pin correspondence. Both
  reports pin the same GDS as items 2 and 3.
- **Negative control**: with the substrate tie's `tap_requires` pointed at the
  n+ implant, no p+ tap qualifies and the run reports `erc.missing_tie`
  (`erc_status: violations`), so the clean result is not vacuous.
- **Limits**: the run is `--findings-only`; no antenna verdict is claimed (the
  report's `status` is `not_checked`, exit 4 by design). `erc.supply_short` *is*
  graded for the declared rails (its coverage identity is
  `erc.net_connectivity:["VDD"]` / `["VSS"]`) and is clean, but it only sees the
  declared conductor stack: substrate-path isolation between VDD and VSS is not
  modelled at all, because the dedicated `erc.supply_short.substrate` rule does
  not exist in the pinned klt 0.8.0. This is not disclosed in the envelope; it
  is stated here. The substrate tie's well side rests on
  `well_complement_of: "31/0"` (a caller assertion, reported as
  `ties_checked_by_well_assertion` in the signoff manifest), not on drawn
  geometry. Layers `28/0`, `36/0`, `99/50`, `111/0`, `128/0`, `129/0` appear in
  `erc_coverage.layers_in_stream_without_declaration` and are left undeclared
  on purpose. `36/0` (`MIM.drawing`) and `129/0` (Vmim) mark capacitor plates
  and plate vias, including `XCIDLE`. The rest are resistor or extraction
  markers (SalBlock, EXTBlock, PolyRes and the dummy marker). The check
  does not size the supply drops.
- **Separate [`rail_cmp` follow-up](https://github.com/2AMLogic/sg13g2-dll/pull/548#issuecomment-8274451023).**
  Counting labelled islands does not prove that every substrate tap reaches VSS.
  In [`rail_cmp`](rail_cmp/generate.py) the first tap's Via1 at (−1.90, −1.00) µm
  lacks Metal2 coverage (`M2.c1`). This also occurs on the merge base
  (`03d0cc89`). The repair needs to extend the VSS track to that tap and
  verify that all three taps reach VSS.

**Per-cell pin anchoring (#422).** All 26 `layout/<cell>/lvs_request.json`
set `options.anchor_top_level_pins: true`. Each report records
`status: match` and a `topology.top_level_pins_anchored` warning listing the
boundary pins paired by name before comparing. For `delay_line` this is what
makes the evidence say *which* tap reaches *which* pin: unanchored, a netlist
with `T3`/`T5` swapped compared `match` (14/14 pins, topology only); anchored,
that permutation is a mismatch. The warning is a disclosure, not a failure.
`layout/tests/test_lvs_requests.py` (stdlib, no klayout) fails if any request
drops the option or any report stops echoing it and listing every reference pin.

## Reuse check (issue #190 "Before drawing")

Per the workspace reuse rule, checked before drawing, outcome recorded
here (not in `reuse.lock.json`, whose entries track *topology* reuse from
`2AMLogic/sg13g2-pll` and are unchanged by this issue — no block changes
`adopting`/`kept` status here):

- `2AMLogic/sg13g2-pll` `layout/bin/` (flow, pinned at the `reuse.lock.json`
  commit `83e59fe`): **taken** — the device-footprint half of its flow
  (`klt gen mos_array`/`cap_array` per device group, exactly its
  `pll_layout.py` grouping) is what this repo runs. **Not taken**: its
  `klt gen-compose` composition is placement-only, and the router cannot
  bus multi-pin nets across same-row blocks — cross-confirmed with a
  minimal two-device sg13g2 repro on
  [klayout-tools#1962](https://github.com/2AMLogic/klayout-tools/issues/1962#issuecomment-7055580984)
  (the #199 same-facing-port limitation also applies). Interconnect is
  therefore hand-drawn, as below.
- **Issue #366 (the PFD and the logic leaves), checked before drawing:**
  `2AMLogic/sg13g2-pll` at the `reuse.lock.json` commit `83e59fe` holds a
  placement-only `compose.pfd` over its own PFD's footprints (`pfd_nfet
  w2/w4 l0.5`, `pfd_pfet w5/w10 l0.5`: a different device set, since the
  topology adopted here was redrawn on this design's cells, decision 0006),
  no routed or verified cell — nothing to take beyond the footprint flow
  above. The layout follows `design/pfd.sch` (decision 0006: adopted and
  redrawn, no second PFD sized), and its device set is the netlist's.
- **Issue #379 (the supervisor block), checked before drawing:**
  `2AMLogic/sg13g2-pll` at the same commit holds no supervisor at all (a
  PLL needs no false-lock supervisor; nothing under `design/` or `layout/`
  names one), so there is nothing to take: the block is this design's own
  (decisions 0005 and 0008), assembled from its committed leaf streams with
  `common.Block` as the PFD is.
- **Issue #365 (the delay line), checked before drawing:**
  `2AMLogic/sg13g2-pll` at the same commit holds a `vco` block in the
  placement-only flow above (`BLOCK_ORDER` in `layout/bin/pll_layout.py`):
  `compose.vco` over its own `vco_nfet_*`/`vco_pfet_*` footprints, the
  sg13_hv `vco_stage` set that decision 0004 adopted as a family and
  redrew on this design's sg13_lv devices and lengths. Nothing of it is
  routed or verified on sg13g2, so there is nothing to take beyond the
  footprint flow; the delay line is drawn on `design/delay_line.sch` with
  the Leaf and Block machinery of #366.
- `2AMLogic/sg13g2-bandgap` `layout/` (per-cell directory shape): **taken**
  — this directory mirrors its `layout/<cell>/{generate.py,<cell>.gds,
  drc_report.json,lvs_request.json,lvs_report.json}` convention, and its
  klayout.db construction pattern (hand-drawn interconnect + implant-marker
  body-tie islands over the curated sg13g2 deck) is the pattern
  `layout/common.py` implements. No code is copied: the bandgap draws its
  own device footprints (its issue pre-dates sg13g2 `klt gen` support);
  here the footprints come from `klt gen` and only interconnect is
  hand-drawn.

## Results (committed envelopes, re-runnable)

| cell | devices | klt drc (`--deck sg13g2`) | klt lvs reference and result |
| --- | --- | --- | --- |
| `loop_filter` | 1 `cap_cmim` | **clean** (0 violations) | `loop_filter.spice` — **match**, nets 2/2, devices 1/1, pins 2/2 |
| `cp_bias` | 6 (3 nfet, 3 pfet) | **clean** (0 violations) | `cp_bias.spice` — **match**, nets 6/6, devices 6/6, pins 6/6 |
| `cp` | 24 (12 nfet, 12 pfet) | **clean** (0 violations) | `cp.spice` (flattened) — **match**, nets 20/20, devices 24/24, pins 9/9 |
| `inv_lv` | 2 | **clean** | `pfd.spice` `INV_LV` — **match**, 4/4 nets, 2/2 devices, 4/4 pins |
| `vmov_cmp` | 61 (38 MOS, 22 `rppd`, 1 `cap_cmim`) | [**clean**](#lock-detector-coverage) | `lock_detector.spice` `vmov_cmp`, flattened by `layout/flatref.py` (`lvs_reference.spice`) — **match**, 46/46 nets, 61/61 devices, 4/4 pins. Halves A and B are mirrored instances of one cell (`matched.check_mirror_pair`). The MiM plates connect down to Metal2. VCTRL/STILL/VDD/VSS use full-width Metal2 tracks with a Metal1-free left margin (issue #377). |
| `inv2x_lv` | 2 | **clean** | `pfd.spice` `INV2X_LV` — **match**, 4/4, 2/2, 4/4 |
| `inv4x_lv` | 2 | **clean** | `pfd.spice` `INV4X_LV` — **match**, 4/4, 2/2, 4/4 |
| `nand2_lv` | 4 | **clean** | `pfd.spice` `NAND2_LV` — **match**, 6/6, 4/4, 5/5 |
| `nand2x_lv` | 4 | **clean** | `pfd.spice` `NAND2X_LV` — **match**, 6/6, 4/4, 5/5 |
| `nand3_lv` | 6 | **clean** | `supervisor.spice`, `NAND3_LV` **match**, 8/8 nets, 6/6 devices, 6/6 pins |
| `edgedet` | 12 | **clean** | `lvs_reference.spice` — **match**, 9/9, 12/12, 4/4 |
| `srlatch` | 12 | **clean** | `lvs_reference.spice` — **match**, 10/10, 12/12, 6/6 |
| `srlatch_buf` | 14 | **clean** | `lvs_reference.spice` — **match**, 11/11, 14/14, 7/7 |
| `dffr_lv` | 44 | **clean** | `lvs_reference.spice` — **match**, 27/27, 44/44, 7/7 |
| `timeout_cnt` | 220 | **clean** | `lvs_reference.spice` — **match**, 114/114, 220/220, 5/5 |
| `refmask` | 52 | **clean** | `lvs_reference.spice` — **match**, 30/30, 52/52, 5/5 |
| `win_det` | 150 | **clean** | `lvs_reference.spice` **match**, 80/80 nets, 150/150 devices, 6/6 pins, with `dffr_fast` at `XBUP` clocked through an `inv_lv` pair. [Decision 0032](../spec/decisions/0032-win-det-taph-delayed-sampling-clock.md) |
| `pfd` | 58 (2 × `edgedet`, 2 × `srlatch_buf`, `nand2x_lv`, `inv4x_lv`) | **clean** | `pfd.spice` (flattened) — **match**, 33/33, 58/58, 6/6 |
| `supervisor` | 529 (`rail_cmp` with 24 `rppd`, `win_det` 150, `timeout_cnt` 220, `refmask` 52, `edgedet`, `srlatch`, `nand3_lv`, 2 × `nand2_lv`, 5 × `inv_lv`, `XMRST`) | **clean** | Flattened `supervisor.spice` **match**, 283/283 nets, 529/529 devices, 9/9 pins |
| `lock_detector` | 522 (`vmov_cmp` 61, 9 × `dffr_lv` 44, 9 × `inv_lv` 2, `nand3_lv` 6, 2 × `edgedet` 12, `srlatch` 12, `inv2x_lv` 2, `XMACT`, `XRIDLE`, `XCIDLE`) | [**clean**](#lock-detector-coverage) | `lock_detector.spice` (flattened) — **match**, 278/278 nets, 522/522 devices, 6/6 pins |
| `tap_buffer` | 4 (2 nfet, 2 pfet; one nfet the hand-drawn 0.25 um unit) | **clean** | `delay_line.spice` `TAP_BUFFER` — **match**, 5/5, 4/4, 4/4 |
| `delay_cell` | 8 (4 nfet, 4 pfet) | **clean** | `delay_line.spice` `DELAY_CELL` — **match**, 11/11, 8/8, 6/6 |
| `delay_line` | 108 (9 × `delay_cell` 8, 9 × `tap_buffer` 4) | **clean** | `delay_line.spice` (flattened) — **match**, 77/77, 108/108, 14/14 |
| `vbp_gen` | 36 (`MNB`, 5 × `rppd` 190/95 um, 2 × `vbp_ota` of 13 MOS, 1 `rppd`, 1 `cap_cmim`) | **clean** | `vbp_gen.spice` (flattened, `lvs_reference.spice`) — **match**, 16/16, 36/36, 4/4; the MiM plates are stacked to Metal2 (issue #411) |

### Lock detector coverage

The curated DRC reports for [`vmov_cmp`](vmov_cmp/drc_report.json) and
[`lock_detector`](lock_detector/drc_report.json) both list
`10/25`, `28/0`, `99/50`, `111/0`, `128/0`, `129/0` under
`coverage.layers_in_stream_without_rules`. Both subcells label pins on
Metal2 (`10/25`). The assembly labels them on Metal4 (`50/25`). No curated
rule checks the resistors' SalBlock (`28/0`) or PolyRes (`128/0`) masks.

Both reports share the deck hash, six `coverage.rules_skipped` entries
and full `coverage.deck_scope` listed in the
[`dll_top` DRC disclosure](#dll_top-assembly-issue-367). The same section
lists the LVS warnings for each cell.

The IHP v0.3.0 DRC runner with `--no_density` reports zero markers on
the assembled `vmov_cmp` in flat and deep mode, including the three bias
rows. The layout tests check all 76 gate stripes including dummies, the PFET
implants, the six functional bias channels, the 14 functional channels of
the matched half, the substrate-tap reach and the dimensions, masks and
contacts of all 22 resistors. The [sensor run](runs/20270101T053038Z/record.md)
records the counts before and after the mask corrections, and the
[redraw](runs/20270101T131528Z/record.md#native-ihp-drc) the `LU.b`
markers its first build had.

The [first start-up run](runs/20270101T084155Z/record.md) used deep mode,
which counts a shared leaf's local errors once. Flat mode checks every
placement and exposed 42 additional markers in `XACT` and `XEDGE`.
Both corrected leaves pass the native deck with density disabled. The
[repeat run](runs/20270101T091243Z/record.md#native-ihp-drc) found only
pre-existing markers in the detector and DLL. The
[sensor redraw](runs/20270101T131528Z/record.md#native-ihp-drc) left all
four counts below unchanged. Both cells still fail the native
deck. The cell table above gives the curated results.

| Native IHP v0.3.0 with `--no_density` | Flat markers | Deep markers |
| --- | ---: | ---: |
| `lock_detector` | 1,284 | 196 |
| `dll_top` | 4,298 | 2,758 |

### LVS references

LVS counts are matching nets / devices / pins from each envelope's original
run. LVS references are schematic netlists read directly
(`reference.form: "subckt-call"`, `reference.deck: "sg13g2"`, the PDK
device calls converted by klt) or, for the composite leaves, the flat
reference derived from them; a hierarchical root (`cp`, `pfd`) sets
`options.flatten_reference: true`, disclosed by the report as
`topology.flattened`. Netlist commits the layouts were checked against:
`loop_filter.spice` at `fcb2d9b` (2026-10-27), `cp_bias.spice` and
`cp.spice` at `1c48a42` (2026-11-06), `pfd.spice` at `886bdc5` (2026-11-23),
`supervisor.spice` at `2bd7d91` (2026-11-23), `delay_line.spice` at `daddb47`
(2026-12-06, decision 0020's widths). `cp` itself is still **`adopting`**
in `reuse.lock.json` (its remaining gate is charge-per-pulse grading, per `reuse.lock.json`):
if a later ruling changes a CP device size, re-run `layout/build.sh` — the
generators, not the streams, are the source of truth.

**`cp`'s stream changed once in #366.** `Part.pad_d` derived a drain pad's
x from the gate length; for `l < 0.28 µm` the generator pads the S/D metal
clear of the gate, which puts the pad 0.12 µm further right. `cp`'s four
`l = 0.13` blocks (`cp_in`, `cp_ip`, `cp_lns`, `cp_lps`) drew their drain
stubs on the derived position — still on the pad, so the old stream was
clean and matched — and now centre them on the real pad. The stream was
regenerated with `LAYOUT_REGEN=1 layout/build.sh` and re-verified; `cp_bias`
and `loop_filter` (no such block) are byte-identical to #190.

### Disclosures required by issue #190

Each cell's committed `drc_report.json` / `lvs_report.json` carry these
fields verbatim; quoted here as required. The deck is identical across all
runs: `sg13g2`, deck content hash
`sha256:1c95db40596afc5412e216009bcf0b775d1d74895b32738447eccbc76336dd15` (the
curated deck shipped in the pinned klt 0.8.0), run with the default
`curated` engine.

**DRC `coverage.layers_in_stream_without_rules`** — layers present in each
stream that no curated rule reads:

- `loop_filter`: `67/25` (Metal5 pin/label purpose), `126/25` (TopMetal1
  pin/label purpose), `129/0` (Vmim — the cap's plate via; the deck reads
  it for extraction/device recognition, and enforces its enclosure rules
  only in MIM contexts this stream's shapes satisfy)
- `cp_bias`, `cp`: `10/25` (Metal2 pin/label purpose — the pin labels),
  `99/50` (the deck's own extraction-only dummy-device marker that
  `mos_array` dummy columns carry; deliberately rule-free by design, see
  the deck's `dummy=(99,50)` comment)

**DRC `coverage.deck_scope`** (same for all three cells — section groups
the curated sg13g2 deck transcribes from IHP-Open-PDK v0.3.0):
`Act, Cnt, Gat, M1, M2, M3, M4, M5, MIM, NW, TM1, TM2, TV1, TV2, V1, V2,
V3, V4, pSD`.

**pSD rule coverage.** In klt 0.8.0, the `pSD` group checks
`psd.width.1`, `psd.space.1` and `psd.area.1`. The deck source lists
the omitted rules in two groups.

> `pSD.c`/`c1`/`d`/`d1` (enclosure/separation vs Activ/NWell/PWell) and
> `pSD.e`/`f`/`g`/`h` (abutted-tie rules).

These rules are absent from `coverage.rules_skipped` even when the stream
contains pSD. The enclosure and clearance measurements above come from the
stream check. The abutted-tie rules remain outside its scope. [Pinned deck source](https://github.com/2AMLogic/klayout-tools/blob/v0.8.0/src/klayout_tools/decks/sg13g2.py#L972-L983)

**DRC `coverage.rules_skipped`** — rules the deck did not evaluate because
their subject layers are absent from that stream:

- `cp_bias`, `cp` (identical lists; the streams draw no Metal3+ / MIM /
  TopMetal): `metal2.enclosing.via2.1`, `metal3.enclosing.via3.1`, `metal3.space.1`, `metal3.width.1`, `metal4.enclosing.via4.1`, `metal4.space.1`, `metal4.width.1`, `metal5.enclosing.mim.1`, `metal5.enclosing.topvia1.1`, `metal5.space.1`, `metal5.width.1`, `mim.enclosing.topvia1.1`, `topmetal1.enclosing.topvia1.1`, `topmetal1.enclosing.topvia2.1`, `topmetal1.space.1`, `topmetal1.width.1`, `topmetal2.enclosing.topvia2.1`, `topmetal2.space.1`, `topmetal2.width.1`, `topvia1.space.1`, `topvia1.width.1`, `topvia2.space.1`, `topvia2.width.1`, `via2.space.1`, `via2.width.1`, `via3.space.1`, `via3.width.1`, `via4.space.1`, `via4.width.1`
- `loop_filter` (a MIM-only stream: the cp list above — minus
  `metal5.enclosing.mim.1`, which its MIM stack *does* trigger — plus
  every FEOL/low-metal rule its stream lacks): additionally
  `activ.enclosing.cont.1`, `activ.space.1`, `activ.width.1`, `cont.space.1`, `cont.width.1`, `gatpoly.enclosing.cont.1`, `gatpoly.separation.activ.1`, `gatpoly.space.1`, `gatpoly.width.1`, `metal1.enclosing.via1.1`, `metal1.space.1`, `metal1.width.1`, `metal2.space.1`, `metal2.width.1`, `nwell.enclosing.nactiv.1`, `nwell.enclosing.nactiv.dig.1`, `nwell.enclosing.nactiv.hv.1`, `nwell.enclosing.pactiv.1`, `nwell.enclosing.pactiv.dig.1`, `nwell.enclosing.pactiv.hv.1`, `nwell.space.1`, `nwell.space.nactiv.1`, `nwell.space.nactiv.dig.1`, `nwell.space.nactiv.hv.1`, `nwell.space.pactiv.1`, `nwell.space.pactiv.dig.1`, `nwell.space.pactiv.hv.1`, `nwell.width.1`, `psd.area.1`, `psd.space.1`, `psd.width.1`, `via1.space.1`, `via1.width.1`

**Generator `drc_hints` (all 17 MOS part reports)**: `sd_implant_present:
false`, note "family 'sg13g2' declares no S/D implant role ('pplus') for
flavor 'pfet' -- no implant mask was drawn". The nfets are unaffected
(n+ is the default); the pfet pSD is drawn by `common.py` as described
above, not by the generator.

**LVS `power_connectivity.status`**: `unchecked` on all three cells — the
documented, expected value for a `subckt-call` reference, whose netlist
carries its own power/ground pins and nets that take part in the ordinary
compare ("this check exists to cover the signal-only `gate-level-verilog`
form").

**LVS `body_verification.status`** reads `verified` with `device_count: 0`
on every cell. This field gives no independent evidence of body ties.

**Disclosures of the #366 cells** (identical in all fourteen reports): DRC
`coverage.layers_in_stream_without_rules` is `10/25` only (the pin labels;
no dummies, so no `99/50`), `coverage.rules_skipped` is the `cp` list above
(the streams draw no Metal3+ / MIM / TopMetal), same deck hash. The
`mos_array` `drc_hints` carry the `sd_implant_present: false` note; the
pfet pSD is drawn by `common.py` and checked by `check_psd.py` as for
`cp`. LVS `power_connectivity.status` is `unchecked` for the same reason
as above. Further LVS warnings, none affecting a verdict: `nand3_lv` — the
deck's routine "device class has no counterpart and no devices" note for
`RPPD`, because `supervisor.spice` also carries `rail_cmp`'s resistor
cards; `pfd` — `topology.flattened` (8 circuits collapsed into 1).

Further LVS disclosures the reports carry (all `severity: warning`, none
affect the verdict): `loop_filter` — `device.geometry_not_compared` (the
capacitor class's `A`/`P` are KLayout-secondary, so the match is topology
pairing; the drawn plate is 26×26 µm by construction) and
`device.placeholder_value` (the converted reference's `C` is the literal `0`
placeholder, excluded on both sides); `cp` — `topology.flattened`
(`flatten_reference`), plus the deck's routine "device class has no
counterpart and no devices" notes for classes the layout does not use.

### Matching structure and dead metal

`cp`'s UP/DN leg matching (the schematic-level rule issue #190 names): each
leg's mirror pair (`cp_leg_p` M1/M2, `cp_leg_n` M1/M2) is one matched
`mos_array` with a dummy column at each end, and the switch pairs
(`XXSWO`/`XXSWD`) likewise; the two legs are separate but identical blocks.
`cp_bias`'s mirror stack (MN0/MN3/MN4, MP0/MP3) is matched the same way;
`MR` (the Iref device) and the single-device buffer blocks (`MNT`, `MPT`,
`MCN`, `MCP`) have no in-cell match partner and draw no dummies. The
`mos_array` dummy columns are covered by the deck's `99/50` dummy marker,
so `klt extract` drops them as devices (`dummy_devices_dropped` in each
LVS report's underlying extraction); their unconnected S/D pads remain as
**dead metal**, which `klt extract` discloses in its `dead_metal[]` list —
known, deliberate, and invisible to both verdicts.

## Friction filed

Gaps hit while standing this flow up, filed per the friction protocol
(generic tool description, cross-confirmed on the existing open tracker
issue rather than duplicating):
[klayout-tools#1962 (comment)](https://github.com/2AMLogic/klayout-tools/issues/1962#issuecomment-7055580984)
— `klt gen-compose` cannot bus multi-pin nets across same-row blocks even
with per-net routing planes and waypoints, which is why interconnect is
hand-drawn here rather than composed.

Two more from #366, both reproduced on a two-inverter chain (klt 0.8.0):

- [klayout-tools#9297](https://github.com/2AMLogic/klayout-tools/issues/9297)
  — `klt lvs` applies `flatten_reference` before resolving `reference.top`,
  so a non-root subcircuit of a library netlist can be compared neither
  with flattening (its top is gone) nor without it (the layout extracts
  flat). Worked around here with `flatref.py`.
- [klayout-tools#9298](https://github.com/2AMLogic/klayout-tools/issues/9298)
  — pin labels inside child cells are gathered into the top circuit and
  promote an internal net to a top-level pin, and a hierarchical layout
  extracts flat regardless. Worked around here with label-free leaf copies
  in `Block`.

Second gap, found in review of the first version of this PR: the generator
draws no pfet S/D implant and the curated deck passes its implant-derived
rules vacuously when none is drawn, so a PMOS-less layout was DRC `clean`
and LVS `match` —
[klayout-tools#7531](https://github.com/2AMLogic/klayout-tools/issues/7531).
`layout/check_psd.py` is the interim derived-region check.

A separate deck gap allows coincident pSD and Activ edges inside NWell to
pass curated DRC with zero enclosure. A three-rectangle reproducer and an
enclosed control are documented upstream. [klayout-tools#7640](https://github.com/2AMLogic/klayout-tools/issues/7640)

From #379, hit while tying XMRST's well: on the pinned klt 0.8.0 a Via1
that lands on no Metal1 at all passes `klt drc` **clean** (the stub had
stopped short of its via; only LVS caught the open, as an unverified body
and a split net). Known and fixed upstream after the 0.8.0 cut
(klayout-tools#6065, in v0.10.0); cross-confirmed on the tracker with a
three-shape reproduction rather than duplicated:
[klayout-tools#5916 (comment)](https://github.com/2AMLogic/klayout-tools/issues/5916#issuecomment-7520872021).
Until the pin moves, LVS — not DRC — is the check for an orphan via here.

From #365, the tap buffer's 0.25 um nfet: `klt gen mos_array` refuses
`w_um` below 0.42 on every family (klayout-tools#322, #1574, #3283, #4851,
all closed as wording or as the documented hand-drawn recipe). The pin
(0.8.0) carries no dog-bone option, so the unit is `common.NarrowPart`, the
documented fallback (`examples/dogbone-terminal`), checked by `klt drc`,
`klt lvs` and `layout/tests/test_delay_line.py`; cross-confirmed on the
existing tracker rather than duplicated. If #357 or a pin bump changes a
width below 0.42 again, `Leaf.mos` takes the same path.

From #27, the `dll_top` LVS evidence (klt 0.8.0). All four were already
tracked, so each is cross-confirmed on the existing issue rather than
duplicated:

- [klayout-tools#2595 (comment)](https://github.com/2AMLogic/klayout-tools/issues/2595#issuecomment-7573698509)
  — `klt lvs --check` resolves a report's relative input paths against the
  cwd. Run the `dll_top` check from `layout/dll_top/` to verify the
  committed GDS and schematic hashes.
- [klayout-tools#9505 (comment)](https://github.com/2AMLogic/klayout-tools/issues/9505#issuecomment-7573699029)
  — `body_verification: verified` with `device_count: 0`.
- [klayout-tools#2461 (comment)](https://github.com/2AMLogic/klayout-tools/issues/2461#issuecomment-7573699352)
  — the default comparison omits passive geometry. The #543 requests opt
  into `rppd` L/W and `cap_cmim` A/P. Changing the reference length of
  XRTA from 1 to 5 µm or restoring XCL to 20 × 20 µm independently produces
  a `device.property` mismatch in the `vmov_cmp` comparison.
- [klayout-tools#5757 (comment)](https://github.com/2AMLogic/klayout-tools/issues/5757#issuecomment-7573699661)
  — `power_connectivity` is `unchecked` for `subckt-call` references, with
  no machine-readable reason.

From #562, the sensor redraw (klt 0.8.0 and 0.10.19.dev53):

- [klayout-tools#12495](https://github.com/2AMLogic/klayout-tools/issues/12495)
  — the curated `sg13g2` deck neither checks `LU.b` (n+ Activ to substrate
  tie, 20 µm) nor lists it in `unmodeled_rules`, where the other `LU.*`
  rules are. The first redraw was curated-clean with 9 native `LU.b`
  markers. Until the deck covers or discloses it, the native run and
  `tests/test_vmov_cmp_mos.py` are the checks for tap reach here.

## What #366 leaves open

Of the #366 follow-ups, `rail_cmp` landed with #376, `supervisor` with
#379, `vmov_cmp` with #377 and `lock_detector` with #378 (sections above).
The `rppd` check in this paragraph predates those cells and is kept for the record: one
`klt gen res_array` unit with `flavor: rppd` (`length_um: 8`, `width_um: 0.5`)
draws DRC `clean` and LVS-matches its `X.. n1 n2 VSS rppd w=0.5u l=8u m=1 b=0`
card (3/3 nets, 1/1 device, 3/3 pins, body `verified`; only the resistor
class's routine "secondary parameters not compared" and "placeholder value"
warnings). The cells needed their own placement style (mirrors, followers, a
tapped ladder), not the standard-cell `Leaf`. #367 (`dll_top` assembly) is
what remains.
