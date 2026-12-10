#!/usr/bin/env python3
"""Summarize a sim/mc-spacing run: sigma of the adjacent spacings sp0..sp7 and of
the worst spacing, per corner, from the `klt sim` Monte Carlo envelopes.

Reads <out>/manifest.json and <out>/<tag>.envelope.json; writes <out>/record.md.
Reports sigma only. It proposes and grades no limit (decision 0017; issue #173).
Stdlib only.
"""
import json
import math
import os
import statistics
import sys

TAPS = 8


def load(path):
    with open(path, encoding="utf-8") as fh:
        return json.load(fh)


def chi2_interval(s, n):
    """Approximate 95 % interval of sigma from n samples: s*sqrt((n-1)/chi2) with
    the Wilson-Hilferty chi-square quantile. Stated as an approximation."""
    k = n - 1
    if k < 2:
        return None

    def q(z):
        return k * (1 - 2 / (9 * k) + z * math.sqrt(2 / (9 * k))) ** 3

    return s * math.sqrt(k / q(1.959964)), s * math.sqrt(k / q(-1.959964))


def samples(env):
    """[(corner_id, {name: value})] of every sample in an envelope."""
    return [(c["corner_id"], {m["name"]: m.get("value") for m in c.get("measurements", [])})
            for c in env.get("corners", [])]


def main(out):
    manifest = load(os.path.join(out, "manifest.json"))
    period = manifest["period_s"] if "period_s" in manifest else manifest["requests"][0]["period_s"]
    tol = manifest["tol"]
    lines, problems = [], []
    lines += ["# mc-spacing record", "",
              "**Simulated, post-layout extracted.** Spacing statistics use locked draws. Decision 0017 reserves limit selection for a separate record.", "",
              f"- DUT: `{manifest['dut']}`; netlists: " + ", ".join(f"`{n['file']}` sha256 `{n['sha256'][:16]}`" for n in manifest["dut_netlists"]),
              f"- f0 {manifest['f0_hz']:.6g} Hz, run {manifest['run_s']:.6g} s, tmax {manifest['tmax_s']:.3g} s, start state s1_min_rail (lock assessment window = last 64 cycles)",
              "- Estimator: sample standard deviation (n-1) of each adjacent spacing sp_k = s(k+1)-s(k) over the n draws, and of the per-draw worst |sp_k - T/8|; "
              "sigma uncertainty approximated by the chi-square 95 % interval (Wilson-Hilferty).",
              "- Scope: spacing is for ports T0..T8 of the extracted `dll_top`, from the layout as committed (the unmatched stream: no per-tap load matching has been applied). "
              "Summed capacitance to substrate in this extraction is about 8.8-10.0 fF on T0..T3 and T5..T7, but 95.9 fF on T4 and 153.4 fF on T8, so those two taps see roughly 10x and 16x the load of the others (top-level route plus destination block). "
              "Decision 0023 (per-tap load matching) is proposed on PR #418, not on `main`; a matched layout needs a fresh extraction and hash. "
"`klt extract` models no lateral coupling on the sg13g2 deck (2AMLogic/klayout-tools#9653).", ""]
    for req in manifest["requests"]:
        path = os.path.join(out, f"{req['tag']}.envelope.json")
        if not os.path.isfile(path):
            problems.append(f"{req['tag']}: no envelope")
            continue
        env = load(path)
        mc = (env.get("environment") or {}).get("monte_carlo") or {}
        smp = samples(env)
        lines += [f"## {req['tag']}" + (" (negative control, mos_<corner> without mismatch)" if req["control"] else ""),
                  f"seed {mc.get('seed')}, n {mc.get('n')}, vary {mc.get('vary')}, seed_scope {mc.get('seed_scope')}, "
                  f"backend {(env.get('environment') or {}).get('backend')}, remote job {(env.get('environment') or {}).get('remote')}", ""]
        locked, unlocked = [], []
        for cid, v in smp:
            sp = [v.get(f"sp{k}") for k in range(TAPS)]
            # Lock predicate: the limits the other benches attach to these figures
            # (phase error of the last cycle <= 2 %, control-voltage ripple <= 5 mV).
            ok = (all(x is not None for x in sp) and v.get("perr") is not None and v["perr"] <= tol
                  and v.get("vcpp") is not None and v["vcpp"] <= 0.005)
            (locked if ok else unlocked).append((cid, sp))
        lines.append(f"draws: {len(smp)}; locked (all spacings measured, perr <= tol, vcpp <= 5 mV): {len(locked)}; "
                     f"not measured / not locked: {len(unlocked)}" + (" -- " + ", ".join(c for c, _ in unlocked) if unlocked else ""))
        lines.append("")
        if len(locked) < 2:
            problems.append(f"{req['tag']}: fewer than 2 locked draws")
            continue
        lines += ["| spacing | mean (ps) | sigma (ps) | sigma 95 % (ps) |", "|---|---|---|---|"]
        for k in range(TAPS):
            xs = [sp[k] for _, sp in locked]
            s = statistics.stdev(xs)
            ci = chi2_interval(s, len(xs))
            lines.append(f"| sp{k} | {statistics.mean(xs)*1e12:.2f} | {s*1e12:.3f} | " + (f"{ci[0]*1e12:.3f} .. {ci[1]*1e12:.3f}" if ci else "n/a") + " |")
        worst = [max(abs(x - period / 8) for x in sp) for _, sp in locked]
        s = statistics.stdev(worst)
        ci = chi2_interval(s, len(worst))
        lines.append(f"| worst abs error vs T/8 | {statistics.mean(worst)*1e12:.2f} | {s*1e12:.3f} | " + (f"{ci[0]*1e12:.3f} .. {ci[1]*1e12:.3f}" if ci else "n/a") + " |")
        lines.append("")
        if req["control"]:
            sig = [statistics.stdev([sp[k] for _, sp in locked]) for k in range(TAPS)]
            if any(x != 0 for x in sig):
                problems.append(f"{req['tag']}: negative control shows nonzero spread {max(sig):.3g} s")
    if problems:
        lines += ["## Problems", ""] + [f"- {p}" for p in problems]
    with open(os.path.join(out, "record.md"), "w", encoding="utf-8") as fh:
        fh.write("\n".join(lines) + "\n")
    print(f"summarize: {out}/record.md ({len(problems)} problems)", file=sys.stderr)
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1]))
