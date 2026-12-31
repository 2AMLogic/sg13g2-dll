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
   `RST`. The two mask timing gates (`d_mask0`, `d_mask_timeout`) check the delay
   from each release to the next REFM rise.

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

## TAPH-offset sweep (issue #477)

The ordered near-lock sweep puts TAPH at exactly d/2. On the real line T4
arrives about 69 ps after half the REF-to-T8 delay at tt, because T0 itself
arrives 144 ps after REF
([dll-top-smoke probe](../dll-top-smoke/results/20261227T180000Z-near-lock-probe-ttff/record.md)).
`taph_offset.py` repeats the sweep with only that offset changed: the same
ideal 30 ps taps and 10-period plateaus, TAPN at d and TAPH at d/2 + offset,
for offsets of 0 and 72 ps in one transient per corner at tt / 1.200 V /
27 °C and ff / 1.320 V / −40 °C, delays 0.70 T to 1.0 T in 50 ps steps and
the 1.8 T control. The generator skips one tap launch between offset blocks
while REF continues. This leaves time for the final pulses of the preceding
block to fall. The [corrected run](results/20261227T201600Z-taph-offset/record.md)
uses this stimulus; the [original run](results/20261227T181000Z-taph-offset/record.md)
used the earlier one. Stage each replay in a new result directory.

```bash
(
  set -eu
  source sim/harness/env.sh
  res="sim/supervisor-smoke/results/$(date -u +%Y%m%dT%H%M%SZ)-taph-offset"
  sweep=sim/supervisor-smoke/results/20261227T181000Z-taph-offset
  python3 -I sim/supervisor-smoke/taph_offset.py "$res" "$SG13G2_OSDI_DIR"
  mkdir "$res/artifacts"
  for tag in sweep-tt sweep-ff; do
    klt sim "$res/requests/$tag.json" --backend batch --wait-for-capacity 600 \
      -o "$res/artifacts/$tag" --report-out "$res/$tag.envelope.json"
  done
  python3 -I "$sweep/sweep_table.py" "$res/sweep-tt.envelope.json" \
    "$res/sweep-ff.envelope.json" > "$res/sweep_table.md.tmp"
  mv "$res/sweep_table.md.tmp" "$res/sweep_table.md"
)
```

`sweep_table.py` renders the settled H/L table from the envelopes. Ideal
edges only: the sweep separates the offset from the sampler load and edge
rate, which the closed-loop probe carries. Simulated, never measured; a
reduced-set diagnostic that grades no row.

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

The row-2 sweep ran at 0.8, 1.0 and 1.2 GHz at ss, tt and ff. The false
reset is present in all nine cases, and its share of T widens with frequency
at every corner. The #195 time-out latency falls below its gate in three
cases (0.8 GHz tt, 1.2 GHz ss and 1.2 GHz ff).
In all nine traces the first REF edge after time-out release passed through
to REFM, violating the masking requirement of decision 0008.
[Simulation record](results/20261227T161521Z-near-lock-f0/record.md) · [Bound across row 2](../../spec/decisions/0027-supervisor-near-lock-across-row-2.md)

## First raw REF after reset release (#516)

The [release controls](results/20261231T134800Z-recovery/record.md) include the
six historical timing gates and a separate rising-edge count. The latter
follows each release up to the next reset, identifies the raw edge that
produced the first REFM rise, and retains the FB crossing and raw samples.
The [loaded DLL control](../dll-top-smoke/results/20261231T141000Z-supervisor-recovery/record.md)
uses the same release grader on the row-8 pins.
