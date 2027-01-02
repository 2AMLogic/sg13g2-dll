#!/usr/bin/env python3
"""Grade the option-d open-loop runs (coarse + fine) and write its record.

    report_one_stage.py OUT

Writes OUT/record.md from the open envelope and the fine and verify envelopes
where those stages were needed, and appends the closed-loop S1-S9 gates when
OUT/dll.envelope.json exists. Stops without writing while a requested or still
needed refinement stage has not returned.
Each envelope must name its staged deck, hold exactly its request's units
and identify at least one batch job.
For issue #357, check for REF-to-T8 delay below 0.833 ns and, at each corner,
an in-margin sample within 2 % of 1 ns plus samples on both sides of 1 ns at
adjacent sampled biases (or one exactly at 1 ns). Grade decision 0004's slow endpoint
separately using the longest sampled delay at least 100 mV from each rail: a
shortfall next to an unsampled window where T8 pulses are lost is UNRESOLVED.
Simulated, never measured.
"""
import hashlib
import json
import sys
from pathlib import Path

SIM = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(SIM / "harness"), str(SIM / "dll-top-smoke"), str(SIM / "delay-closure")]
import evidence  # noqa: E402
from refine_one_stage import checked_report, fine_units, missing_units, verify_units  # noqa: E402
from summarize import grade as grade_smoke  # noqa: E402

T = 1e-9
TOL = 0.02 * T          # the Locked predicate's target-column tolerance
FAST = 0.833e-9         # decision 0004
SLOW = 1.25e-9         # decision 0004
MARGIN_MV = 100
I_PUMP, C_LOOP = 18.55e-6, 1e-12   # 0020's ff K4 current and nominal loop capacitor
K4_LIMIT = 0.1
HALF = T / 2               # REF high time: a branch fall this long after REF fall meets the next REF rise
CORNERS = ("mos_ss", "mos_tt", "mos_ff")


def load(out):
    """{process: {VCTRL mV: measurements}}, {process: VDD mV}, {stage: validated envelope}.

    The earlier samples fix the units each refinement stage must cover; a stage
    that was not requested, has not returned or covers less is rejected.
    """
    coarse, open_report = checked_report(out, "open", "open")
    envelopes = {"open": open_report}
    for name, needed in (("fine", fine_units), ("verify", verify_units)):
        units = needed(coarse, list(envelopes.values()))
        requested = (out / f"{name}.request.json").exists()
        returned = (out / f"{name}.envelope.json").exists()
        if requested and not returned:
            raise ValueError(f"{name} stage pending: {name}.request.json has no {name}.envelope.json")
        if not requested and not returned:
            if units:
                raise ValueError(f"{name} stage pending: {len(units)} units needed and no {name}.request.json")
            continue
        req, report = checked_report(out, name, name)
        if missing := missing_units(req, units):
            raise ValueError(f"{name} stage incomplete: {missing} of {len(units)} needed units not requested")
        envelopes[name] = report
    data, rail = {}, {}
    for report in envelopes.values():
        for c in report["corners"]:
            if c["status"] != "pass":
                raise ValueError(f"unusable simulation: {c['corner_id']} ({c['status']})")
            key = c["process"]
            rail[key] = round(1000 * c["supply_v"]["Vdd"])
            vc = round(1000 * c["supply_v"]["Vc"])
            data.setdefault(key, {})[vc] = {m["name"]: m["value"] for m in c["measurements"]}
    return data, rail, envelopes


def in_margin(points, rail):
    return sorted(v for v in points if MARGIN_MV <= v <= rail - MARGIN_MV)


def crossing(points, rail, signal):
    """(VCTRL mV, delay) of the in-margin sample nearest 1 ns if within TOL, else None."""
    have = [(abs(points[v][signal] - T), v) for v in in_margin(points, rail) if points[v][signal] is not None]
    if not have or min(have)[0] > TOL:
        return None
    v = min(have)[1]
    return v, points[v][signal]


def one_ns_bracket(points, rail, signal):
    """(VCTRL mV, VCTRL mV) proving an in-margin 1 ns crossing, else None.

    An exact sample gives (v, v). Otherwise both ends must be adjacent sampled
    biases with a delay, one on each side of 1 ns; a lost pulse is not a side.
    """
    inside = in_margin(points, rail)
    for v in inside:
        if points[v][signal] == T:
            return v, v
    for lo, hi in zip(inside, inside[1:]):
        a, b = points[lo][signal], points[hi][signal]
        if a is not None and b is not None and min(a, b) < T < max(a, b):
            return lo, hi
    return None


def steps(m, launch):
    """Eight tap-to-tap steps of one REF edge; None if any tap has no edge."""
    d = [m[f"{launch}_t{k}"] for k in range(9)]
    if any(x is None for x in d):
        return None
    return [b - a for a, b in zip(d, d[1:])]


def k4(points, rail, spacing_mv):
    """0020's secant on rise T0->T8: the adjacent pair whose mean delay is nearest 1 ns."""
    grid = [v for v in in_margin(points, rail) if v % spacing_mv == 0]
    pairs = []
    for lo, hi in zip(grid, grid[1:]):
        if hi - lo != spacing_mv:
            continue
        ends = [points[v] for v in (lo, hi)]
        if any(e["rise_t8"] is None or e["rise_t0"] is None for e in ends):
            continue
        a, b = (e["rise_t8"] - e["rise_t0"] for e in ends)
        pairs.append((abs((a + b) / 2 - T), lo, hi, abs(b - a) / ((hi - lo) / 1000)))
    if not pairs:
        return None
    _, lo, hi, kdl = min(pairs)
    return lo, hi, kdl, kdl * I_PUMP / C_LOOP


def grade(points, rail):
    measured = {v: m["rise_t8"] for v, m in points.items() if m["rise_t8"] is not None}
    fastest = min(measured, key=lambda v: (measured[v], v), default=None)
    inside = in_margin(points, rail)
    valid = [v for v in inside if v in measured]
    slowest = max(valid, key=measured.get, default=None)
    lower_edge_bracket = None
    if valid:
        first = inside.index(valid[0])
        if first > 0:
            lower_edge_bracket = (inside[first - 1], inside[first])

    slow_ok = slowest is not None and measured[slowest] > SLOW
    # Delay grows as VCTRL falls, so a longer delay can hide between the last
    # sample with a T8 rise and the next lower one without.
    unsampled = lower_edge_bracket is not None and lower_edge_bracket[1] - lower_edge_bracket[0] > 1

    cross = crossing(points, rail, "rise_t8")
    bracket = one_ns_bracket(points, rail, "rise_t8")
    fast_ok = fastest is not None and measured[fastest] < FAST
    return {
        "fastest": measured.get(fastest),
        "fastest_mv": fastest,
        "fast_ok": fast_ok,
        "cross": cross,
        "cross_bracket": bracket,
        "issue_357_ok": fast_ok and cross is not None and bracket is not None,
        "slowest_in_margin": measured.get(slowest),
        "slowest_mv": slowest,
        "slow_ok": slow_ok,
        "slow_verdict": "pass" if slow_ok else "UNRESOLVED" if unsampled else "FAIL",
        "lower_edge_bracket": lower_edge_bracket,
        "pfd": crossing(points, rail, "rise_t8_pfd"),
    }


def ps(x):
    return "none" if x is None else f"{x * 1e12:.1f}"


def scaled(x, factor=1e9, digits=3):
    return "none" if x is None else f"{x * factor:.{digits}f}"


def t4_lead(fall):
    """Lead of a T4 fall over the next REF rise; None if the node has no measured fall."""
    return None if fall is None else HALF - fall


def no_crossing_text(points, rail, signal):
    """Describe the sampled delays when `crossing` finds no qualifying point."""
    have = [points[v][signal] for v in in_margin(points, rail) if points[v][signal] is not None]
    if have and min(have) > T + TOL:
        return f"no in-margin crossing observed (minimum valid sample {min(have) * 1e9:.4f} ns)"
    return "no in-margin sample within 2 % of 1 ns"


def closed_verdict(result):
    """A run shorter than rows 7 and 8 allow cannot fail a loop whose VCTRL is still moving.

    Only the gates that depend on having finished acquiring (S5, S7, S9) may be
    open, and S7 (VCTRL moving) must be one of them.
    """
    failed = {x["id"] for x in result["gates"] if not x["passed"]}
    if "S7" in failed and failed <= {"S5", "S7", "S9"}:
        return "INCONCLUSIVE"
    return result["verdict"]


def lines(data, rail):
    g = {c: grade(data[c], rail[c]) for c in CORNERS}
    out = ["## Open-loop #357 checks (public T8, REF rise, edge 3)", "",
           "The 1 ns check requires a simulated sample within 2 % of 1 ns at least 100 mV from each rail, and "
           "adjacent sampled biases there with delays on both sides of 1 ns (or a sample exactly at 1 ns).", "",
           "| corner | shortest (ns) | at VCTRL (V) | < 0.833 ns | 1 ns sample: VCTRL (V), delay (ns) | "
           "1 ns bracket (V) | #357 verdict |", "|---|---:|---:|---|---|---|---|"]
    for c in CORNERS:
        r = g[c]
        fastest = "– | –" if r["fastest"] is None else f"{r['fastest'] * 1e9:.4f} | {r['fastest_mv'] / 1000:.3f}"
        x = "none within 2 %" if r["cross"] is None else f"{r['cross'][0] / 1000:.3f}, {r['cross'][1] * 1e9:.4f}"
        ends = r["cross_bracket"]
        ends = "none" if ends is None else f"{ends[0] / 1000:.3f}, {ends[1] / 1000:.3f}"
        out.append(f"| {c} | {fastest} | {'yes' if r['fast_ok'] else 'NO'} | {x} | {ends} | "
                   f"{'pass' if r['issue_357_ok'] else 'FAIL'} |")
    verdict = "PASS" if all(r["issue_357_ok"] for r in g.values()) else "FAIL"
    out += ["", f"OPEN-LOOP #357 CHECKS: {verdict}", "",
            "## Decision 0004 slow endpoint (public T8, REF rise, edge 3)", "",
            "The slow endpoint requires more than 1.25 ns with VCTRL at least 100 mV from each rail. "
            "The bracket lists adjacent sampled biases without and with a third T8 rise, in that order. "
            "UNRESOLVED: no sample exceeds 1.25 ns, but the bias window inside that bracket was not sampled, "
            "so the endpoint is neither met nor shown to be missed.", "",
            "| corner | longest in-margin (ns) | at VCTRL (V) | lower VCTRL bracket (V) | > 1.25 ns in margin |",
            "|---|---:|---:|---:|---|"]
    for c in CORNERS:
        r = g[c]
        longest = ("– | –" if r["slowest_in_margin"] is None
                   else f"{r['slowest_in_margin'] * 1e9:.4f} | {r['slowest_mv'] / 1000:.3f}")
        bracket = "–"
        if r["lower_edge_bracket"] is not None:
            lo, hi = r["lower_edge_bracket"]
            bracket = f"{lo / 1000:.3f} → {hi / 1000:.3f}"
        out.append(f"| {c} | {longest} | {bracket} | {r['slow_verdict']} |")

    out += ["", "## PFD branch `t8_pfd` timed against input REF", "",
            "This is not the loop's lock point. The PFD compares `t8_pfd` with `refm` (REF through "
            "`refmask`), and no run here records the REF to `refm` delay.", "",
            "| corner | in-margin VCTRL near 1 ns (V) | REF to `t8_pfd` (ns) | REF to public T8 there (ns) |",
            "|---|---:|---:|---:|"]
    for c in CORNERS:
        x = g[c]["pfd"]
        if x is None:
            out.append(f"| {c} | {no_crossing_text(data[c], rail[c], 'rise_t8_pfd')} | - | - |")
        else:
            public = data[c][x[0]]["rise_t8"]
            public_text = "no T8 rise" if public is None else f"{public * 1e9:.4f}"
            out.append(f"| {c} | {x[0] / 1000:.3f} | {x[1] * 1e9:.4f} | {public_text} |")

    out += ["", "## Open-loop T4 at the minimum delay (VCTRL = VDD)", "",
            "Lead of the T4 fall over the next REF rise, 500 ps minus the REF-fall to T4-fall delay. "
            "Negative means the node is still high at that REF edge in the open-loop deck.", "",
            "| corner | public T4 lead (ps) | `t4_sup` lead (ps) |", "|---|---:|---:|"]
    for c in CORNERS:
        m = data[c][rail[c]]
        out.append(f"| {c} | {ps(t4_lead(m['fall_t4']))} | {ps(t4_lead(m['fall_t4_sup']))} |")

    out += ["", "## Tap steps at the public 1 ns bias (ps)", "",
            "Odd taps invert, so each step pairs a launch with the opposite edge there.", "",
            "| corner | REF edge | T0>T1 | T1>T2 | T2>T3 | T3>T4 | T4>T5 | T5>T6 | T6>T7 | T7>T8 | max-min | T8-T0 |",
            "|---|---|" + "---:|" * 10]
    diffs = []
    for c in CORNERS:
        if g[c]["cross"] is None:
            out.append(f"| {c} | not graded: no verified 1 ns bias |" + " - |" * 10)
            continue
        m, total = data[c][g[c]["cross"][0]], {}
        for launch in ("rise", "fall"):
            s = steps(m, launch)
            if s is None:
                out.append(f"| {c} | {launch}: a tap has no edge |" + " - |" * 10)
                continue
            total[launch] = sum(s)
            out.append(f"| {c} | {launch} | " + " | ".join(ps(x) for x in s)
                       + f" | {ps(max(s) - min(s))} | {ps(total[launch])} |")
        if len(total) == 2:
            diffs.append(f"- {c}: rise minus fall T8-T0 delay {ps(total['rise'] - total['fall'])} ps")
    out += [""] + diffs

    out += ["", "## Bounded step K4 at FF (limit 0.1)", "",
            "| grid | VCTRL pair (V) | K_dl (ns/V) | K_dl x 18.55 uA / 1 pF | verdict |", "|---|---|---:|---:|---|"]
    for spacing in (50, 5):
        r = k4(data["mos_ff"], rail["mos_ff"], spacing)
        if r is None:
            out.append(f"| {spacing} mV | no adjacent pair | - | - | not graded |")
        else:
            lo, hi, kdl, val = r
            out.append(f"| {spacing} mV | {lo / 1000:.3f}-{hi / 1000:.3f} | {kdl * 1e9:.3f} | {val:.4f} | "
                       f"{'pass' if val <= K4_LIMIT else 'FAIL'} |")

    return out


def closed_loop(out, env):
    """The smoke gates of dll-top-smoke applied to the staged candidate, not to design/."""
    faults = evidence.basic_problems("dll", env, result_status=("pass", "fail"))
    if faults:
        raise ValueError("; ".join(faults))
    text = ["## Closed loop (staged candidate, real `vbp_gen`, 1 GHz, from the minimum-delay start)", ""]
    for name in ("dll_top.spice", "smoke.spice"):
        text.append(f"- `{name}`: `sha256:{hashlib.sha256((out / name).read_bytes()).hexdigest()}`")
    text += ["- Gates S1-S9: `sim/dll-top-smoke/summarize.py`. `design/` is not the DUT of this run.",
             "- The run is 300 ns; rows 7 and 8 allow 1 us to lock over a 2 us run. A corner whose VCTRL "
             "is still moving with RST low is INCONCLUSIVE.",
             "- A LOCK failure alone does not separate this candidate from `design/`, which also fails "
             "its 1 GHz smoke (decisions 0020, 0026).", "",
             "| corner | verdict | failed gates | `lock_max_all` | REF to T8 at cycle 5 / 297 (ns) | "
             "VCTRL, last 64 cycles (V) |", "|---|---|---|---:|---|---|"]
    details = []
    for c in env["corners"]:
        m = evidence.mvals(c)
        r = grade_smoke(m)
        failed = ", ".join(x["id"] for x in r["gates"] if not x["passed"]) or "none"
        verdict = closed_verdict(r)
        text.append(f"| {c['process']} | {verdict} | {failed} | {scaled(m.get('lock_max_all'), 1)} | "
                    f"{scaled(m.get('d8_c5'))} / {scaled(m.get('d8_c297'))} | "
                    f"{scaled(m.get('vc_min_late'), 1)}-{scaled(m.get('vc_max_late'), 1)} |")
        if verdict == "INCONCLUSIVE":
            details.append(f"- {c['process']}: RST stays low and VCTRL is still moving when the run ends "
                           f"({m['vc_min_late']:.3f} to {m['vc_max_late']:.3f} V in the last 64 cycles, REF to "
                           f"T8 {m['d8_c297'] * 1e9:.3f} ns at cycle 297). This run does not show whether "
                           "the loop locks.")
        elif r["first_failure"]:
            details.append(f"- {c['process']}, `{r['first_failure']['stage']}`: {r['first_failure']['detail']}")
    return text + [""] + details


def main(out):
    data, rail, envelopes = load(out)
    if (out / "dll.envelope.json").exists():
        envelopes["dll"] = checked_report(out, "dll", "smoke", "smoke.spice")[1]
    envs = []
    for name, env in sorted(envelopes.items()):
        facts = evidence.remote_facts(env["environment"].get("remote"))
        if not facts.get("job_id") and not any(facts.get("job_ids", ())):
            raise ValueError(f"{name} stage has no recorded batch job ID")
        envs.append((str(out / f"{name}.envelope.json"), env))
    head = ["# Option d, one-stage candidate record", "",
            "Simulated, never measured. Reduced corner set: ss 1.08 V 125 C, tt 1.20 V 27 C, ff 1.32 V -40 C, "
            "so not a graded spec result. Written by `sim/delay-closure/report_one_stage.py`. Decision: "
            "`spec/decisions/0028-one-stage-candidate-not-selected.md`.", ""]
    head += evidence.provenance_lines(str(SIM.parent), envs) + [""]
    text = head + lines(data, rail)
    if "dll" in envelopes:
        text += [""] + closed_loop(out, envelopes["dll"])
    text = "\n".join(text) + "\n"
    (out / "record.md").write_text(text)
    print(text)


if __name__ == "__main__":
    main(Path(sys.argv[1]))
