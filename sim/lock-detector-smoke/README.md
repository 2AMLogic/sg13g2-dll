# sim/lock-detector-smoke

Smoke bench for the lock detector (`design/lock_detector.sch`, issue #54). One
typical-corner transient (mos_tt + res_typ + cap_typ, 1.2 V, 27 °C, 1 GHz), **one
unit**. It runs through the shared single-unit runner
`sim/harness/smoke-run.sh`, which is where the backend policy for one unit --
why it runs locally and why it is never widened into a corner or Monte Carlo
grid here -- is defined.

The stimulus is ideal (`decks/ld_body.spice`): TAPN is REF delayed by T plus an
error e, VCTRL an ideal source, LOCK loaded with 20 fF. REF and TAPN swing
between 0 and the live rail: `Vck` / `Vt0` / `Vt1` are unit-amplitude and
`Bref` / `Btapn` scale them by `v(vdd)` (the `sim/supervisor-smoke` mechanism,
issue #336), so a corner deck's `alter Vdd=` sets the clock high level.
VCTRL's 0.6 V common mode is not scaled. Timeline:

| ns | e | VCTRL | expected |
|---|---|---|---|
| 0-60 | +240 ps | quiet | LOCK stays 0 |
| 60-220 | 0 | ±15 mV, 50 MHz | LOCK stays 0 |
| 220-520 | 0 | quiet | LOCK rises within 192 cycles of 220 ns (64-cycle predicate + 128 lag) |
| 520-580 | +240 ps (60 cycles) | quiet | LOCK falls within 128 cycles |
| 580-800 | 0 | quiet | LOCK rises again |

```
design/netlist.sh && sim/lock-detector-smoke/run.sh
```

Writes `results/<UTC stamp>/` (decks, request, envelope, `record.md`; append-only).
Exit 0 pass, 3 missing prerequisite, 6 a gate failed or the run is NOT-RUN (the
record then quotes the backend/engine error verbatim). Takes several minutes.

Limits are smoke gates derived from row 12, not spec numbers; the `td=` values in
`requests/ld.request.json` follow the timeline above. In the committed record the
`lock_max_before_220n` row is in volts although the column header says seconds
(the shared summariser has one unit column). Results are simulated, never
measured.

What it does **not** show: the width of the delay window (e = 0 accepted and
e = +240 ps rejected only; see `design/NOTES.md` "Not met / not established"),
rejection of a harmonic lock, the 5 mV threshold, or any other corner or frequency.
No negative control (e.g. window forced open) was run.

## Evidence currency and the ss probe (issue #145)

`results/20261205T083806Z/` is the record on the **current bench body**, the
**three-stage device-level `edgedet`** (`XMPD1..XMND3`, 0.16 µm devices, PR
#141) with the clocks scaled to the rail (issue #336, below), and passes all
five gates with its predecessor's values; its provenance section states the
commit and the chain. That predecessor, `results/20261115T184954Z/`, is the same
design on the body with hard-coded 1.20 V clocks, which at tt is the same
stimulus, and is superseded for the bench source. The two earlier records
(`20261105T091102Z`, `20261114T091558Z`) pre-date the three-stage chain and are
superseded for it.

The ss corner is covered by a **probe, not a graded result**:
`results/20261115T185846Z-probe/` runs the same stimulus at ss / 1.080 V / 125 °C
plus a tt control unit, graded on crossing counts (corner-portable; no `td=`
re-derivation), and **measures a failure**: `vmov_cmp` never asserts `still` at
ss, so `bad` holds, the counter stays cleared, and LOCK never rises. That probe
drove REF and TAPN at a hard-coded 1.20 V, 120 mV above the ss rail; the
corner-scaled rerun below leaves its finding unchanged. See that directory's
`record.md` for method and attribution, and `design/NOTES.md`
"Not met / not established" for the summary.

`results/20261121T004307Z-dcprobe/` (issue #189) is the follow-up **DC probe**
of that failure: a settled `.dc` sweep of VCTRL through the standalone
`vmov_cmp` at the reduced-set corners. Simulated: the `STILL=1` quiet window is
[0, 0.477) V at ss (the smoke's 0.585–0.615 V band is outside it — the failure
is static common-mode bias, not ripple or settling), [0, 0.6125) V at tt
(12.5 mV above the nominal 0.600 V) and [0, 0.8523) V at ff. See that
directory's `record.md`. The isolated one-shot/latch set path the ss probe
left unexercised is covered by `sim/edgedet-srlatch-ss/` (it works at ss).

## Corner-scaled clocks (issue #336)

Until #336 the body drove REF and TAPN with `PULSE(0 1.2 ...)`, so an ss run of
this bench overdrove its clock inputs by 120 mV, and an ff run would have
under-driven them. `results/20261205T080832Z-probe/` runs the corrected body at
the reduced-set corners (tt / ss / ff) with a clock-level gate, the high level
of REF and of TAPN minus the live rail (0 V ± 1 mV), and, as negative control,
the archived #145 deck (`results/20261115T185846Z-probe/decks/probe.spice`)
under the same gate. The control fails at ss (+0.120 V) and ff (−0.120 V) and
passes at tt; the corrected deck passes 3 / 3. A probe, not a graded result;
simulated, never measured. See that directory's `record.md`.

- **tt is unchanged**: all 2,267 crossing times equal the #145 probe's tt unit,
  and `results/20261205T083806Z/` passes the five smoke gates.
- **ss**: the overdrive had made the input chain about 10 ps faster and nothing
  else. With the clocks at 1.08 V `still` still never asserts and LOCK never
  rises, so no ss `LOCK` timing was ever optimistic: none exists.
- **ff**, the first transient of this bench there: `still` never drops through
  the ±15 mV ripple, so LOCK rises at 189.550 ns, inside the 60-220 ns window
  where the bench expects it to stay 0. A threshold question for #276 / #320 /
  #323; recorded, not fixed.
