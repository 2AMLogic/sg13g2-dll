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

``evaluate`` reads ``<case>.envelope.json`` and writes ``hold-timings.json``. A
unit passes when the largest span is below 5 mV, the tap delay is within 2 % of
a period on every cycle, LOCK rises by the first true window (REF edge 64) plus
128 cycles, never falls afterwards, and is high at the end. A fall in the first
10 ns, before LOCK has risen, is the latch clearing its power-up state; the
request's own ``t_lock_fall_any`` gate counts it and reports ``fail``.
"""

import argparse
import json
import os
import sys

import ramp_probe as rp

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
    rise = next((t for t, e in lock if e == "rise"), None)
    # A fall before the first rise is the latch leaving its DC operating point,
    # not a release; it is recorded separately.
    falls = [t for t, e in lock if e == "fall" and rise is not None and t > rise]
    early = [t for t, e in lock if e == "fall" and (rise is None or t < rise)]
    deadline = t_ref[rp.WINDOW + rp.LAG]
    end = (meas.get("lock_at_end") or {}).get("value")
    supply = corner.get("supply_v")
    supply = supply.get("Vdd") if isinstance(supply, dict) else supply
    high = end is not None and supply is not None and end > 0.5 * supply
    return {
        "span_max_v": span,
        "phase_err_max_s": err,
        "first_true_s": t_ref[rp.WINDOW],
        "lock_rise_s": rise,
        "rise_deadline_s": deadline,
        "lock_falls_s": falls,
        "lock_falls_before_rise_s": early,
        "lock_at_end_v": end,
        "good_events_s": [[t, e] for t, e in crossings("t_good")],
        "still_events_s": [[t, e] for t, e in crossings("t_still")],
        "pass": bool(
            span < rp.SPAN_LIMIT
            and phase_ok
            and rise is not None
            and rise <= deadline
            and not falls
            and all(t < 10e-9 for t in early)
            and high
        ),
    }


def evaluate(out_dir):
    units = []
    for case in CASES:
        with open(os.path.join(out_dir, f"{case}.envelope.json"), encoding="utf-8") as fh:
            env = json.load(fh)
        job = ((env.get("environment") or {}).get("remote") or {}).get("job_id")
        for corner in env.get("corners", []):
            units.append(
                {
                    "case": case,
                    "corner_id": corner.get("corner_id"),
                    "job_id": job,
                    **evaluate_unit(case, corner),
                }
            )
    with open(os.path.join(out_dir, "hold-timings.json"), "x", encoding="utf-8") as fh:
        json.dump({"issue": 539, "units": units}, fh, indent=1, sort_keys=True)
        fh.write("\n")
    for u in units:
        rise = u.get("lock_rise_s")
        print(
            f"| {u['case']} | {u['corner_id']} | {u.get('span_max_v', 0) * 1e3:.3f} mV | "
            f"{'none' if rise is None else f'{rise * 1e9:.3f} ns'} | "
            f"{u.get('rise_deadline_s', 0) * 1e9:.3f} ns | {len(u.get('lock_falls_s', []))} | "
            f"{'pass' if u['pass'] else 'FAIL'} |"
        )
    complete = len(units) == 3 * len(CASES)
    return 0 if complete and all(u["pass"] for u in units) else 1


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("cmd", choices=("make", "evaluate"))
    ap.add_argument("out_dir")
    ap.add_argument("--osdi-dir", default=os.environ.get("SG13G2_OSDI_DIR"))
    args = ap.parse_args(argv)
    if args.cmd == "evaluate":
        return evaluate(args.out_dir)
    if not args.osdi_dir:
        ap.error("no OSDI directory (--osdi-dir or SG13G2_OSDI_DIR)")
    return make(args.out_dir, args.osdi_dir)


if __name__ == "__main__":
    sys.exit(main())
