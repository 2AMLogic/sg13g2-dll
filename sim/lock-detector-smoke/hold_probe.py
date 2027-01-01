#!/usr/bin/env python3
"""lock-detector in-span step probe (issue #539): make its decks and requests, evaluate envelopes.

    hold_probe.py make OUT_DIR [--osdi-dir DIR]
    hold_probe.py evaluate OUT_DIR

Six cases: VCTRL at 0.850, 0.895 or 1.000 V takes a 3 mV step at 30 ns, while the
detector is still qualifying, and the opposite step at 250 ns, after LOCK is
acquired. The ``up`` case steps up then down, the ``dn`` case down then up, so
each polarity is applied in both phases. TAPN is REF delayed by one period and
LOCK drives 20 fF. The rolling 64-cycle VCTRL span never exceeds 3 mV, so the
row-12 predicate holds at every edge with a full history.

``evaluate`` reads ``<case>.envelope.json`` and writes ``hold-timings.json``
(or ``--output NAME``). It first rejects the whole run, writing nothing, unless
every case has each reduced-set process / supply / temperature exactly once, the
envelope's simulated deck hash is that of the case's own archived deck, every
requested measurement ran and every crossing series is complete. The only
failed gate accepted into grading is ``t_lock_fall_any``, which is graded here.

Each unit then has three verdicts, and passes only with all of them:

- ``startup_pass``: LOCK is low before its first rise, so it is never high
  without a qualifying window behind it.
- ``acquisition_pass``: the first rise is no earlier than the first true window
  (REF edge 64) and no later than that plus 128 cycles.
- ``hold_pass``: the largest span is below 5 mV, the tap delay is within 2 % of
  a period on every cycle, and LOCK, once risen, never falls and ends high.
"""

import argparse
import hashlib
import json
import os
import sys

import ramp_probe as rp
from step_probe import finite_number, reduced_corners

STEP = 3e-3
T_QUAL = 30e-9
T_HELD = 250e-9
EDGE_S = 0.2e-9
TSTOP = 400e-9
EDGE_COUNT = 400
CASES = {
    f"{tag}_{int(bias * 1000):04d}": (bias, sign)
    for bias in (0.850, 0.895, 1.000)
    for tag, sign in (("up", 1), ("dn", -1))
}


def pwl(case):
    bias, sign = CASES[case]
    other = bias + sign * STEP
    return [
        (0.0, bias),
        (T_QUAL, bias),
        (T_QUAL + EDGE_S, other),
        (T_HELD, other),
        (T_HELD + EDGE_S, bias),
        (TSTOP, bias),
    ]


def body(case):
    return "\n".join(
        [
            "",
            "",
            f"* lock-detector in-span step probe body, case {case} (issue #539). Not a design.",
            "* 1 GHz, rail-level clocks, TAPN = REF delayed by one period, LOCK drives 20 fF.",
            f"* VCTRL: {CASES[case][0]:.3f} V, a {CASES[case][1] * 3:+d} mV step at 30 ns (during",
            "* qualification) and the opposite step at 250 ns (after acquisition).",
            "Vdd vdd 0 1.2",
            "Vck ck 0 PULSE(0 1 0.5n 30p 30p 0.47n 1n)",
            "Vt0 t0 0 PULSE(0 1 1.5n 30p 30p 0.47n 1n)",
            "Bref ref 0 V = v(vdd)*v(ck)",
            "Btapn tapn 0 V = v(vdd)*v(t0)",
            f"Vctrl vctrl 0 {rp.pwl_text(pwl(case))}",
            "XDUT ref tapn vctrl lock vdd 0 lock_detector",
            "Cl lock 0 20f",
            "",
        ]
    )


def request(case, osdi_dir):
    req = rp.request("flat", osdi_dir)
    meas = [
        rp._crossing(name, signal, direction, max=4000)
        for name, signal, direction in rp.SERIES
    ]
    meas.append(
        dict(
            rp._crossing("t_lock_fall_any", "v(lock)", "fall", max=10),
            limits={"max": 0},
        )
    )
    meas.append(
        {
            "name": "lock_at_end",
            "unit": "V",
            "spice": ".meas tran lock_at_end find v(lock) at=399.9n",
        }
    )
    req.update(
        _comment=[
            f"lock-detector in-span step probe, case {case} (issue #539): a diagnostic, NOT a",
            "graded spec result. Gates: LOCK has no falling crossing at all. Simulated, never measured.",
            "Regenerate: python3 sim/lock-detector-smoke/hold_probe.py make <new dir>",
        ],
        netlist=f"../decks/{case}.spice",
        analysis={"kind": "tran", "args": f"20p {rp.ns(TSTOP)}"},
        measurements=meas,
    )
    return req


def make(out_dir, osdi_dir):
    """Write into OUT_DIR's decks/ and requests/; refuses to overwrite a file."""
    with open(rp.NETLIST, encoding="utf-8") as fh:
        netlist = fh.read()
    for case in CASES:
        for sub, name, text in (
            ("decks", f"{case}.spice", netlist + body(case)),
            (
                "requests",
                f"{case}.request.json",
                json.dumps(request(case, osdi_dir), indent=2) + "\n",
            ),
        ):
            os.makedirs(os.path.join(out_dir, sub), exist_ok=True)
            with open(os.path.join(out_dir, sub, name), "x", encoding="utf-8") as fh:
                fh.write(text)
    return 0


def evaluate_unit(case, corner):
    meas = {m["name"]: m for m in corner.get("measurements", [])}

    def crossings(name):
        c = (meas.get(name) or {}).get("crossings", {})
        return list(zip(c.get("times", []), c.get("edges", [])))

    t_ref = [t for t, _ in crossings("t_ref")]
    t_tapn = [t for t, _ in crossings("t_tapn")]
    if len(t_ref) != EDGE_COUNT:
        return {"pass": False, "error": f"{len(t_ref)} of {EDGE_COUNT} REF edges"}
    points = pwl(case)
    span = max(
        rp.pwl_span(points, t_ref[k - rp.WINDOW], t_ref[k])
        for k in range(rp.WINDOW, EDGE_COUNT)
    )
    err = max(abs(t - r - rp.PERIOD) for t, r in zip(t_tapn, t_ref))
    phase_ok = len(t_tapn) >= EDGE_COUNT - 1 and err <= rp.PHASE_TOL * rp.PERIOD
    lock = crossings("t_lock")
    end = (meas.get("lock_at_end") or {}).get("value")
    supply = corner.get("supply_v")
    supply = supply.get("Vdd") if isinstance(supply, dict) else supply
    high = end is not None and supply is not None and end > 0.5 * supply
    # With no crossing at all LOCK has sat at its end level throughout; otherwise
    # a first crossing that falls means it started high.
    initially_high = lock[0][1] == "fall" if lock else high
    rise = next((t for t, e in lock if e == "rise"), None)
    falls = [t for t, e in lock if e == "fall" and rise is not None and t > rise]
    early = [t for t, e in lock if e == "fall" and (rise is None or t < rise)]
    first_true = t_ref[rp.WINDOW]
    deadline = t_ref[rp.WINDOW + rp.LAG]
    startup_ok = not initially_high
    acquired = rise is not None and first_true <= rise <= deadline
    held = bool(
        span < rp.SPAN_LIMIT
        and phase_ok
        and rise is not None
        and not falls
        and high
    )
    return {
        "span_max_v": span,
        "phase_err_max_s": err,
        "first_true_s": first_true,
        "lock_initially_high": initially_high,
        "lock_rise_s": rise,
        "rise_deadline_s": deadline,
        "lock_falls_s": falls,
        "lock_falls_before_rise_s": early,
        "lock_at_end_v": end,
        "good_events_s": [[t, e] for t, e in crossings("t_good")],
        "still_events_s": [[t, e] for t, e in crossings("t_still")],
        "startup_pass": startup_ok,
        "acquisition_pass": acquired,
        "hold_pass": held,
        "pass": startup_ok and acquired and held,
    }


def check_series(label, reading):
    """A crossing series must be complete and agree with its own count."""
    crossings = reading.get("crossings")
    if not isinstance(crossings, dict) or crossings.get("truncated") is not False:
        raise ValueError(f"{label}: missing or truncated crossing data")
    times, edges = crossings.get("times"), crossings.get("edges")
    if (
        not isinstance(times, list)
        or not isinstance(edges, list)
        or not len(times) == len(edges) == reading.get("value")
        or not all(finite_number(t) for t in times)
        or times != sorted(times)
        or not set(edges) <= {"rise", "fall"}
    ):
        raise ValueError(f"{label}: invalid crossing times, directions or count")


def check_envelope(case, env, deck):
    """Raise ValueError unless ENV is a complete reduced-set run of CASE on DECK."""
    if not deck.decode().endswith(body(case)):
        raise ValueError(f"{case}: archived deck does not carry this case's stimulus")
    sim = env.get("environment") or {}
    if sim.get("netlist_sha256") != hashlib.sha256(deck).hexdigest():
        raise ValueError(f"{case}: envelope did not simulate the case's archived deck")
    if env.get("status") not in ("pass", "fail") or env.get("errored") != 0 or env.get("inconclusive") != 0:
        raise ValueError(f"{case}: engine execution was not successful")
    cards = {m["name"]: m for m in request(case, "")["measurements"]}
    for corner in reduced_corners(env):
        label = f"{case} {corner.get('corner_id')}"
        if corner.get("status") not in ("pass", "fail"):
            raise ValueError(f"{label}: corner status is {corner.get('status')!r}")
        readings = corner.get("measurements") or []
        if sorted(m.get("name", "") for m in readings) != sorted(cards):
            raise ValueError(f"{label}: missing, repeated or unexpected measurements")
        for m in readings:
            name = m["name"]
            allowed = ("pass", "fail") if name == "t_lock_fall_any" else ("pass",)
            if m.get("status") not in allowed or not finite_number(m.get("value")):
                raise ValueError(f"{label}: {name} did not produce a usable reading")
            if "crossings" in cards[name]:
                check_series(f"{label}: {name}", m)
        by_name = {m["name"]: m for m in readings}
        edges = by_name["t_lock"]["crossings"]["edges"]
        supply = corner["supply_v"]["Vdd"]
        high = by_name["lock_at_end"]["value"] > 0.5 * supply
        if edges and (edges[-1] == "rise") != high:
            raise ValueError(f"{label}: LOCK series disagrees with its end level")


def evaluate(out_dir, output="hold-timings.json"):
    units = []
    for case in CASES:
        with open(os.path.join(out_dir, f"{case}.envelope.json"), encoding="utf-8") as fh:
            env = json.load(fh)
        with open(os.path.join(out_dir, "decks", f"{case}.spice"), "rb") as fh:
            check_envelope(case, env, fh.read())
        job = ((env.get("environment") or {}).get("remote") or {}).get("job_id")
        for corner in env["corners"]:
            units.append(
                {
                    "case": case,
                    "corner_id": corner.get("corner_id"),
                    "job_id": job,
                    **evaluate_unit(case, corner),
                }
            )
    with open(os.path.join(out_dir, output), "x", encoding="utf-8") as fh:
        json.dump({"issue": 539, "units": units}, fh, indent=1, sort_keys=True)
        fh.write("\n")

    def word(ok):
        return "pass" if ok else "FAIL"

    for u in units:
        rise = u.get("lock_rise_s")
        print(
            f"| {u['case']} | {u['corner_id']} | {u.get('span_max_v', 0) * 1e3:.3f} mV | "
            f"{'none' if rise is None else f'{rise * 1e9:.3f} ns'} | "
            f"{u.get('rise_deadline_s', 0) * 1e9:.3f} ns | {len(u.get('lock_falls_s', []))} | "
            f"{word(u.get('startup_pass'))} | {word(u.get('acquisition_pass'))} | "
            f"{word(u.get('hold_pass'))} | {word(u['pass'])} |"
        )
    return 0 if all(u["pass"] for u in units) else 1


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("cmd", choices=("make", "evaluate"))
    ap.add_argument("out_dir")
    ap.add_argument("--osdi-dir", default=os.environ.get("SG13G2_OSDI_DIR"))
    ap.add_argument("--output", default="hold-timings.json", help="evaluate: result file name")
    args = ap.parse_args(argv)
    if args.cmd == "evaluate":
        try:
            return evaluate(args.out_dir, args.output)
        except (KeyError, TypeError, ValueError) as err:
            print(f"hold_probe: evidence rejected: {err}", file=sys.stderr)
            return 2
    if not args.osdi_dir:
        ap.error("no OSDI directory (--osdi-dir or SG13G2_OSDI_DIR)")
    return make(args.out_dir, args.osdi_dir)


if __name__ == "__main__":
    sys.exit(main())
