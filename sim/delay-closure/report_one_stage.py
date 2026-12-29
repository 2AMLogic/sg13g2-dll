#!/usr/bin/env python3
"""Grade the option-d open-loop runs (coarse + fine) and write its record.

    report_one_stage.py OUT

Writes OUT/record.md, with the closed-loop S1-S9 gates appended when
OUT/dll.envelope.json exists. Reads OUT/open.envelope.json, OUT/fine.envelope.json and, if present, OUT/verify.envelope.json. Criteria are those of
issue #357: shortest REF-to-T8 delay < 0.833 ns, and a 1 ns crossing with VCTRL
at least 100 mV from each rail, at every corner. A crossing counts only when a
simulated sample lies within 2 % of 1 ns. Simulated, never measured.
"""
import hashlib
import json
import sys
from pathlib import Path

SIM = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(SIM / "harness"), str(SIM / "dll-top-smoke")]
import evidence  # noqa: E402
from summarize import grade as grade_smoke  # noqa: E402

T = 1e-9
TOL = 0.02 * T          # the Locked predicate's target-column tolerance
FAST = 0.833e-9         # decision 0004
MARGIN_MV = 100
I_PUMP, C_LOOP = 18.55e-6, 1e-12   # 0020's ff K4 current and nominal loop capacitor
K4_LIMIT = 0.1
HALF = T / 2               # REF high time: a branch fall this long after REF fall meets the next REF rise
CORNERS = ("mos_ss", "mos_tt", "mos_ff")


def load(out):
    """{process: {VCTRL mV: measurements}}, {process: VDD mV}."""
    data, rail = {}, {}
    for name in ("open", "fine", "verify"):
        if name == "verify" and not (out / "verify.envelope.json").exists():
            continue
        report = json.loads((out / f"{name}.envelope.json").read_text())
        for c in report["corners"]:
            if c["status"] != "pass":
                raise ValueError(f"unusable simulation: {c['corner_id']} ({c['status']})")
            key = c["process"]
            rail[key] = round(1000 * c["supply_v"]["Vdd"])
            vc = round(1000 * c["supply_v"]["Vc"])
            data.setdefault(key, {})[vc] = {m["name"]: m["value"] for m in c["measurements"]}
    return data, rail


def in_margin(points, rail):
    return sorted(v for v in points if MARGIN_MV <= v <= rail - MARGIN_MV)


def crossing(points, rail, signal):
    """(VCTRL mV, delay) of the in-margin sample nearest 1 ns if within TOL, else None."""
    have = [(abs(points[v][signal] - T), v) for v in in_margin(points, rail) if points[v][signal] is not None]
    if not have or min(have)[0] > TOL:
        return None
    v = min(have)[1]
    return v, points[v][signal]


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
    present = [(points[v]["rise_t8"], v) for v in points if points[v]["rise_t8"] is not None]
    fastest, at = min(present)
    slow = [points[v]["rise_t8"] for v in in_margin(points, rail) if points[v]["rise_t8"] is not None]
    cross = crossing(points, rail, "rise_t8")
    return {"fastest": fastest, "fastest_mv": at, "longest_in_margin": max(slow),
            "fast_ok": fastest < FAST, "cross": cross, "pfd": crossing(points, rail, "rise_t8_pfd"),
            "pass": fastest < FAST and cross is not None}


def ps(x):
    return "none" if x is None else f"{x * 1e12:.1f}"


def no_crossing_text(points, rail, signal):
    """Why `crossing` returned None: no crossing exists, or the grid did not resolve it."""
    have = [points[v][signal] for v in in_margin(points, rail) if points[v][signal] is not None]
    if have and min(have) > T + TOL:
        return f"no crossing: every in-margin sample is above 1 ns (minimum {min(have) * 1e9:.4f} ns)"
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
    out = ["## Range (public T8, REF rise, edge 3)", "",
           "| corner | shortest (ns) | at VCTRL (V) | < 0.833 ns | 1 ns sample: VCTRL (V), delay (ns) | "
           "longest sampled in margin (ns) | verdict |", "|---|---:|---:|---|---|---:|---|"]
    for c in CORNERS:
        r = g[c]
        x = "none within 2 %" if r["cross"] is None else f"{r['cross'][0] / 1000:.3f}, {r['cross'][1] * 1e9:.4f}"
        out.append(f"| {c} | {r['fastest'] * 1e9:.4f} | {r['fastest_mv'] / 1000:.3f} | "
                   f"{'yes' if r['fast_ok'] else 'NO'} | {x} | {r['longest_in_margin'] * 1e9:.4f} | "
                   f"{'pass' if r['pass'] else 'FAIL'} |")

    out += ["", "## PFD branch `t8_pfd` timed against input REF", "",
            "This is not the loop's lock point. The PFD compares `t8_pfd` with `refm` (REF through "
            "`refmask`), and no run here records the REF to `refm` delay.", "",
            "| corner | VCTRL where REF to `t8_pfd` is 1 ns (V) | `t8_pfd` (ns) | public T8 there (ns) |",
            "|---|---:|---:|---:|"]
    for c in CORNERS:
        x = g[c]["pfd"]
        if x is None:
            out.append(f"| {c} | {no_crossing_text(data[c], rail[c], 'rise_t8_pfd')} | - | - |")
        else:
            public = data[c][x[0]]["rise_t8"]
            out.append(f"| {c} | {x[0] / 1000:.3f} | {x[1] * 1e9:.4f} | {public * 1e9:.4f} |")

    out += ["", "## T4 at the minimum delay (VCTRL = VDD)", "",
            "Lead of the T4 fall over the next REF rise, 500 ps minus the REF-fall to T4-fall delay. "
            "Negative means T4 is still high when the supervisor samples it.", "",
            "| corner | public T4 lead (ps) | `t4_sup` lead (ps) |", "|---|---:|---:|"]
    for c in CORNERS:
        m = data[c][rail[c]]
        out.append(f"| {c} | {ps(HALF - m['fall_t4'])} | {ps(HALF - m['fall_t4_sup'])} |")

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

    verdict = "PASS" if all(g[c]["pass"] for c in CORNERS) else "FAIL"
    out += ["", f"OPEN-LOOP RANGE: {verdict}"]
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
        text.append(f"| {c['process']} | {verdict} | {failed} | {m['lock_max_all']:.3f} | "
                    f"{m['d8_c5'] * 1e9:.3f} / {m['d8_c297'] * 1e9:.3f} | "
                    f"{m['vc_min_late']:.3f}-{m['vc_max_late']:.3f} |")
        if verdict == "INCONCLUSIVE":
            details.append(f"- {c['process']}: RST stays low and VCTRL is still moving when the run ends "
                           f"({m['vc_min_late']:.3f} to {m['vc_max_late']:.3f} V in the last 64 cycles, REF to "
                           f"T8 {m['d8_c297'] * 1e9:.3f} ns at cycle 297). This run does not show whether "
                           "the loop locks.")
        elif r["first_failure"]:
            details.append(f"- {c['process']}, `{r['first_failure']['stage']}`: {r['first_failure']['detail']}")
    return text + [""] + details


def main(out):
    data, rail = load(out)
    envs = [(str(p), json.loads(p.read_text())) for p in sorted(out.glob("*.envelope.json"))]
    jobs = [f"- {Path(p).name}: batch job `{e['environment']['remote']['job_id']}`" for p, e in envs]
    head = ["# Option d, one-stage candidate record", "",
            "Simulated, never measured. Reduced corner set: ss 1.08 V 125 C, tt 1.20 V 27 C, ff 1.32 V -40 C, "
            "so not a graded spec result. Written by `sim/delay-closure/report_one_stage.py`. Decision: "
            "`spec/decisions/0028-one-stage-candidate-not-selected.md`.", ""]
    head += evidence.provenance_lines(str(SIM.parent), envs) + jobs + [""]
    text = head + lines(data, rail)
    smoke = [e for p, e in envs if Path(p).name == "dll.envelope.json"]
    if smoke:
        text += [""] + closed_loop(out, smoke[0])
    text = "\n".join(text) + "\n"
    (out / "record.md").write_text(text)
    print(text)


if __name__ == "__main__":
    main(Path(sys.argv[1]))
