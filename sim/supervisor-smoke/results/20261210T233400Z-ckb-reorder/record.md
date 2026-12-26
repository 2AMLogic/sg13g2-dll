# Issue #389 step 1: reorder `ckb` off `ckd1` in `dffr_fast` -- verdict: reject (no-op)

No simulation was run for this step, and none can show anything new. The
reorder the issue asks for is already the cell.

**Evidence (committed sources, `origin/main` @ 0b344bd).**

- `design/tools/cells.py` (`dffr_fast`): `XIC inv_lv A=CK Y=ckb` and
  `XD1 inv_lv A=CK Y=ckd1`, `XD2 inv_lv A=ckd1 Y=ckd`.
- `design/netlist/supervisor.spice` (`.subckt dffr_fast`): `XIC CK ckb`, `XD1 CK ckd1`,
  `XD2 ckd1 ckd`.

`ckb` is driven by its own inverter from `CK`. `ckd1` is a second inverter from
`CK` that only feeds `XD2`. `ckb` is therefore not driven by `ckd1`, and
`ckb` and `ckd1` are the same function of `CK` (both `!CK`, one `inv_lv` each).
Re-driving `ckb` from `ckd1` would only load `XD1` and slow `ckb`. It cannot
remove the REF-fall overlap, which is `t(ckd fall) - t(ckb rise)` with
`ckd` two inverters from `CK`. The refall record
(`../20261208T034312Z-refall/record.md`, "What this does not show") already withdraws the
decision-0018 wording that moving `ckb` off `ckd1` would remove the overlap.

**Verdict: reject.** The cell stays as is and steps 2-5 run on the current cell.

Overlap, before and after, per corner, from `../20261208T034312Z-refall`
(the netlist is unchanged, so before = after): ss about 41 ps, tt about 24 ps, ff
about 16 ps (`t(ckd fall) - t(ckb rise)`, `ckb` first at every one of the 13 offsets).
`b_up` peak at most 14.9 mV (ff), OVER peak at most 0.17 mV. The six tt smoke
gates and the 100 ps capture-low lead were not re-run: with no netlist change
their records (`../20261123T103022Z-smoke`, `../20261123T101910Z-setup`) are the current
evidence, and the 100 ps lead at ss is re-bracketed on the real tap buffer in
step 2 (`../20261210T233500Z-tapbuf-setup`).

The structural alternative that does change the overlap is gating the slave
enable with `CK AND ckd` (named in 0018, listed out of scope by this issue).
It needs its own issue; this record does not make it.
