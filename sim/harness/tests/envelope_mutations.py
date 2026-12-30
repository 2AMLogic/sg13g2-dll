"""Envelope corruptions shared by the evidence-grading tests.

The ways a committed `klt sim` envelope can be damaged, as edits on its parsed
JSON, for `test_evidence_control.py`, `test_evidence_graded_mc.py`,
`test_evidence_graded_pvt.py` and `test_delay_sizing_mc_control.py`. An edit
takes the envelope and mutates it in place; the parameterised ones return such
an edit. `_problems` and `_coverage` read and format the grader's record rather
than touch an envelope. The name carries no `test_` prefix so discovery does
not collect it. `test_delay_sizing_mc_control.py` keeps its own
`_prepend_conflicting_duplicate` and `_duplicate_measurement`: those repeat a
named measurement of a chosen row, not the first row's first measurement.
"""
import json
import re


def _problems(record):
    """The bullet lines under the verdict; [] when the record says PASS."""
    verdict, _, tail = record.split("## Verdict: ", 1)[1].partition("\n")
    return re.findall(r"^- (.*)$", tail, re.M) if verdict.startswith("FAIL") else []


def _coverage(tag, n, got, group=None):
    where = f"{tag}.envelope.json" + (f" ({group})" if group else "")
    return f"{where}: expected {n} distinct Monte Carlo samples, got {got}"


def _drop_first_id(env):
    del env["corners"][0]["corner_id"]


def _drop_n(env):
    del env["environment"]["monte_carlo"]["n"]


def _empty_samples(env):
    """No sample at all, with the rollups edited to agree (`corner_count: 0`,
    `passed: 0`); `status` stays "pass"."""
    env["corners"] = []
    env["corner_count"] = 0
    env["passed"] = 0


def _drop_other_groups(env):
    """Keep only the first sample's PVT group, whole; the rollups stay."""
    keep = env["corners"][0]["process"]
    env["corners"] = [c for c in env["corners"] if c.get("process") == keep]


def _prepend_conflicting_duplicate(env):
    """An extra row repeating the first sample's ID, placed before it, with one value shifted."""
    dup = json.loads(json.dumps(env["corners"][0]))
    dup["measurements"][0]["value"] += 1e-12
    env["corners"].insert(0, dup)


def _both(*fns):
    def edit(env):
        for fn in fns:
            fn(env)
    return edit


def _declare_n(n):
    def edit(env):
        env["environment"]["monte_carlo"]["n"] = n
    return edit


def _duplicate_measurement(position, delta):
    """Repeat the first sample's first measurement, `delta` away from the original."""
    def edit(env):
        measurements = env["corners"][0]["measurements"]
        duplicate = dict(measurements[0])
        duplicate["value"] += delta
        measurements.insert(1 if position == "after" else 0, duplicate)
    return edit


def _truncate(k):
    """Keep the first `k` samples; the declared `n` and the rollups stay."""
    def edit(env):
        env["corners"] = env["corners"][:k]
    return edit
