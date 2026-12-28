# sim/supervisor-smoke

Smoke bench for the false-lock supervisor (`design/supervisor.sch`, issue #53).
One typical-corner transient (mos_tt + res_typ, 1.2 V, 27 °C, 1 GHz), **one unit**.
It runs through the shared single-unit runner `sim/harness/smoke-run.sh`, which
is where the backend policy for one unit -- why it runs locally and why it is
never widened into a corner or Monte Carlo grid here -- is defined.

It checks three behaviours of `design/NOTES.md` § "False-lock supervisor", with
ideal delayed copies of REF standing in for the delay line and an RC stand-in for
the loop (`decks/sup_body.spice`):

1. power-up: `RST` releases after `EN` rises and VCTRL reaches the high rail;
2. `RST` asserts for a delay of 1.8 T (inside (1.5 T, 2 T)) and releases when the
   delay is back to 0.8 T;
3. with the loop model pulling VCTRL to the low rail, the 16-cycle time-out asserts
   `RST`; and after the power-up and time-out releases the first REF edge is masked (`d_mask0`, `d_mask_timeout`).

```
design/netlist.sh && sim/supervisor-smoke/run.sh
```

Writes `results/<UTC stamp>/` (decks, request, envelope, `record.md`; append-only).
Exit 0 pass, 3 missing prerequisite, 6 a gate failed or the run is NOT-RUN (the
record then quotes the backend/engine error verbatim).

The `td=` values in `requests/sup.request.json` come from the first committed run
(a file-scope `.meas` cannot read another `.meas`); re-derive them if the design
or stimulus changes. Limits are smoke gates, not spec numbers. Results are
simulated, never measured. No negative control (mask removed) was run.

## Evidence currency and the ss probe (issue #145)

`results/20261115T184803Z/` is the record on the **three-stage device-level
`edgedet`** (`XMPD1..XMND3`, 0.16 µm devices, PR #141) and passes all six gates;
its provenance section states the commit and the chain. The two earlier records
(`20261105T052155Z`, `20261114T092421Z`) pre-date that chain and are superseded
for it.

The ss corner is covered by a **probe, not a graded result**:
`results/20261115T185844Z-probe/` runs the same stimulus at ss / 1.080 V / 125 °C
plus a tt control unit, graded on crossing counts (corner-portable; no `td=`
re-derivation), and **measures a failure**: RST never releases at ss (the
`win_det` TAPH sample mis-latches, `over_n` holds, the counter stays disabled,
the one-shot never fires). See that directory's `record.md` for method and
attribution, and `design/NOTES.md` § "Evidence status" for the summary.

`results/20261121T004400Z-setup/` (issue #189) is the follow-up **setup-margin
probe** of that mis-latch: the committed `win_det` with its supervisor-internal
loads, the no-fault phase's own 30 ps slew, the TAPH-fall-to-REF-rise lead
swept through `corners.supply_v` (an alter, not `corners.params`). Simulated
bracket: ss captures low only for leads ≥ 110 ps and latches the stale high
through 100 ps — the no-fault phase's own lead — while the tt control needs
only (60, 80] ps: a cell-speed failure of the sampler at ss, not a
sampling-edge construction artefact. See that directory's `record.md`.

The [ordered near-lock sweep](results/20261210T201000Z-near-lock/record.md) moves both taps together on the merged sampler. Simulated at ss / 1.080 V / 125 °C, reset stays high at every tested phase from 0.845 T through 0.950 T. The record traces the first incorrect capture and compares 0.9 T with #211. [Operating bound and real-line acquisition](../../spec/decisions/0023-supervisor-near-lock-bound.md)

## Near lock across row 2's lock range (issues #478, #496)

Two arguments, `near_lock.py OUT OSDI`, stage the 1 GHz ss sweep of 0023
at `OUT/requests/sweep.json` for a single-corner run.

`near_lock.py OUT OSDI --f0-ghz F` stages the same ordered sweep at one
frequency over the three reduced-set corners, one `klt sim` request with three
units, for the batch fleet; `near_lock_report.py OUT` reads the collected
`OUT/sweep-f<MHz>.envelope.json` into [bands](results/20261227T161521Z-near-lock-f0/bands.json)
and per-phase tables. A bounded band requires a passing corner, a high 1.8 T
control, and a single interval of settled high RST samples with settled low
samples on both sides. A missing or mixed RST sample makes the band
indeterminate. An errored corner is ungraded.
The reader uses the Vdd recorded in each envelope for the half-rail threshold
and table heading.

`checks.py stage OUT --f0-ghz F OSDI` restates the #195
bench with every time in units of T over the same three corners, and
`checks.py report OUT --f0-ghz F` derives its six gates from the half-rail
crossing series; the 1 GHz tt bench above (`run.sh`, `decks/sup_body.spice`,
`requests/sup.request.json`) is unchanged. Both refuse to overwrite a deck or
request with other content.

Both frequency-specific commands read the reduced set from `sim/corners.json`.
The six checks require a passing corner and valid, complete crossing series.
A missing required edge on a completed trace fails its gate. An errored
corner or an unusable series leaves all six gates ungraded. In either case
`checks.py facts` includes `gate_status` to explain the missing times.
The time-out gates read the RST pulse that answers the one TO rise after 50 T,
and the REFM rise that follows its release. A missing edge in that sequence
fails; an ambiguous one (several TO rises or RST rises, or RST not low at TO)
is reported `ambiguous` and not graded.

The [row-2 sweep](results/20261227T161521Z-near-lock-f0/record.md) ran 0.8, 1.0
and 1.2 GHz at ss, tt and ff: the false reset is present at all nine, and its
share of T widens with frequency at every corner. Five of the six #195 checks
pass at every corner off 1 GHz; the time-out first-edge mask fails its gate at
tt 0.8 GHz and at ss and ff 1.2 GHz and is reported, not relaxed.
[Bound across row 2](../../spec/decisions/0027-supervisor-near-lock-across-row-2.md)
