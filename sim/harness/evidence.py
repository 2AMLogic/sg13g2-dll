#!/usr/bin/env python3
"""Read `klt sim` envelopes and grade harness evidence.

Checks are pure (dict in, list of problems out) so they are unit-testable
without a simulator. The CLI writes a Markdown record naming what each
envelope is: corner sweep, initial-condition sweep, or Monte Carlo (with
seed, sample count and the negative-control verdict). All numbers are
simulated, never measured.

usage: evidence.py --out record.md [--title T] [--expect-ic SOURCE=MEAS]
           [--expect TAG=N ...] [--provenance REPO_ROOT]
           [--control CONTROL.json [--control-repeat CONTROL2.json]] ENVELOPE.json...
Exit 1 if any problem is found.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import shutil
import subprocess
import sys
from collections import Counter


def load(path):
    with open(path, encoding="utf-8") as fh:
        return json.load(fh)


def kind(env, ic_source=None):
    """Classify an envelope: 'mc', 'ic' (sweeps `ic_source`), or 'corners'."""
    if (env.get("environment") or {}).get("monte_carlo"):
        return "mc"
    if ic_source and any(ic_source in (c.get("supply_v") or {}) for c in env.get("corners", [])):
        return "ic"
    return "corners"


#: Diagnostic severities that are the simulator narrating a completed solve
#: rather than a harness fault: ngspice recovering an operating point by
#: source stepping, an optional measurement that was legitimately absent.
#: A diagnostic of any other severity, or none, is a fault.
NOTICE_SEVERITY = ("warning", "info")


def measurement_diagnostic_name(diag):
    """Return the card named by klt's measurement diagnostic, if present."""
    if diag.get("code") == "measurement":
        match = re.match(r"measurement '([^']+)'", str(diag.get("message")))
        if match:
            return match[1]
    return None


def corner_diagnostics(env, notice_severity=NOTICE_SEVERITY):
    """(faults, notices) over every corner diagnostic of an envelope, each
    formatted with its corner id. Severities in `notice_severity` (default
    NOTICE_SEVERITY: warning and info) go to `notices`; every other severity,
    or none, goes to `faults`. A corner the simulator could not run reads
    the same on both lists: an errored corner is a fault whatever its
    diagnostics say, and that count is the caller's to read."""
    faults, notices = [], []
    for c in env.get("corners", []):
        cid = c.get("corner_id")
        for d in c.get("diagnostics", []):
            code = f"[{d['code']}] " if d.get("code") is not None else ""
            line = f"{cid}: {code}{d.get('message')}" if cid else f"{code}{d.get('message')}"
            if d.get("recovered_via"):
                line += f" (recovered via {d['recovered_via']})"
            (notices if d.get("severity") in notice_severity else faults).append(line)
    return faults, notices


def engine_failures(corner):
    """Explicit simulator failures of one corner. A nonzero exit or a signal
    leaves no usable result, whatever status or values the corner also reports."""
    code, signal = corner.get("engine_exit_code"), corner.get("engine_killed_by_signal")
    return ([f"engine_exit_code={code}"] if code not in (None, 0) else []) \
        + ([f"killed by signal {signal}"] if signal is not None else [])


def basic_problems(name, env, *, result_status=(), notice_severity=NOTICE_SEVERITY):
    """Envelope-level problems: error, non-pass status, and fault diagnostics.

    Shared diagnostic policy (issue #74, option b): diagnostics whose severity
    is in `notice_severity` (default NOTICE_SEVERITY: warning and info) are not
    problems and are left for `diagnostic_notices` to record beside the verdict;
    any other severity (including "error" or absent) fails grading. Pass
    `notice_severity=()` to treat every diagnostic as a problem.
    A present `error` key always denotes an error envelope. A null payload is
    malformed and fails before sample validation, just like a populated error.
    `result_status` names rollup statuses that are a graded result rather than
    a problem -- `("fail",)` marks a corner that missed its limit, not a
    harness fault -- so their status line never enters the list.
    """
    if "error" in env:
        err = env["error"]
        if err is None:
            return [f"{name}: envelope error payload is null"]
        if isinstance(err, dict):
            return [f"{name}: {err.get('code')}: {err.get('message')}"]
        return [f"{name}: {err}"]
    out = []
    if env.get("status") != "pass" and env.get("status") not in result_status:
        out.append(f"{name}: status={env.get('status')} passed={env.get('passed')}/{env.get('corner_count')}")
    faults, _ = corner_diagnostics(env, notice_severity)
    out += [f"{name} {line[:160]}" if name else line[:160] for line in faults]
    return out


def diagnostic_notices(name, env, notice_severity=NOTICE_SEVERITY):
    """The diagnostics `basic_problems` set aside under `notice_severity`,
    prefixed with `name`, for a record to quote beside the verdict."""
    if "error" in env:
        return []
    _, notices = corner_diagnostics(env, notice_severity)
    return [f"{name} {line}" if name else line for line in notices]


def tag_of(path):
    """Bench tag from an envelope file name: inv_lv.envelope.json -> inv_lv."""
    return os.path.basename(path).split(".")[0]


def check_expected_count(name, env, n):
    """Every one of the `n` expected corners ran and passed."""
    if "error" in env or (env.get("corner_count") == n and env.get("passed") == n):
        return []
    return [f"{name}: expected {n}/{n} pass, got passed={env.get('passed')}/{env.get('corner_count')}"]


def check_samples_present(name, env):
    """The `corners` array holds at least one sample, whatever the envelope's kind.

    Read off the array, not a declared count: an emptied envelope also zeroes
    its own `corner_count`/`passed` and keeps `status` "pass", so no number it
    records about itself is left to cross -- `basic_problems` reads that status
    and each corner's diagnostics, and an empty array has no corner to carry
    one. A Monte Carlo envelope is read against the `n` it declares
    (`check_sample_coverage`); a corner or start-state sweep declares none, and
    the reading cannot go by `kind()`: an `ic` envelope is recognised by
    `ic_source` in some corner's `supply_v`, so emptied it reads "corners" and
    `check_ic_applied` never runs (issue #396). Zero samples is not evidence.
    """
    if env.get("corners"):
        return []
    return [f"{name}: corners array holds no sample"]


def mc_facts(env):
    """Seed, sample count, vary and scope as recorded in the envelope."""
    mc = (env.get("environment") or {}).get("monte_carlo") or {}
    return {k: mc.get(k) for k in ("seed", "n", "vary", "seed_scope")}


def mc_sigmas(env):
    """{"<measurement> @ <corner>": stddev} -- the spread within ONE process
    corner. The pooled stddev also contains corner-to-corner spread, which is
    not Monte Carlo variation, so it is only a fallback when the envelope has
    no per-corner block."""
    out = {}
    for m in env.get("measurements", []):
        block = m.get("monte_carlo")
        if block is None:
            continue
        per = block.get("by_corner")
        if per:
            for c in per:
                out[f"{m['name']} @ {c['corner_id']}"] = c.get("stddev")
        else:
            out[m["name"]] = block.get("stddev")
    return out


def check_mc_recorded(name, env):
    problems = []
    facts = mc_facts(env)
    for k in ("seed", "n"):
        if facts.get(k) is None:
            problems.append(f"{name}: envelope does not record monte_carlo {k}")
    if not mc_sigmas(env):
        problems.append(f"{name}: no per-measurement monte_carlo statistics")
    return problems


def check_negative_control(name, env):
    """Every measurement sigma is exactly 0 with the mismatch switch off."""
    problems = check_mc_recorded(name, env)
    for meas, sigma in mc_sigmas(env).items():
        if sigma is None or sigma != 0:
            problems.append(f"{name}: negative control sigma({meas})={sigma}, expected exactly 0")
    return problems


def check_signal_present(name, env):
    """The positive side: a mismatch-on run must show nonzero spread somewhere."""
    if any(s not in (None, 0) for s in mc_sigmas(env).values()):
        return []
    return [f"{name}: mismatch-on Monte Carlo shows zero spread in every measurement"]


def mvals(corner):
    """{measurement name: value} for one corner block of an envelope."""
    return {m["name"]: m.get("value") for m in corner.get("measurements", [])}


def _values(env):
    return {
        c["corner_id"]: mvals(c)
        for c in env.get("corners", [])
    }


def check_reproducible(name, env_a, env_b):
    """Same request, same seed -> identical per-corner measurement values."""
    a, b = _values(env_a), _values(env_b)
    if a.keys() != b.keys():
        return [f"{name}: repeat run has different corners"]
    return [f"{name}: {cid} measurement values differ between repeat runs" for cid in a if a[cid] != b[cid]]


def _valid_id(c):
    cid = c.get("corner_id")
    return isinstance(cid, str) and bool(cid)


def pvt_id(corner):
    """klt leaves a single supply unlabelled and sorts multiple sources by name."""
    supply = corner["supply_v"]
    if len(supply) == 1:
        axes = f"{next(iter(supply.values())):.3f}"
    else:
        axes = "_".join(f"{k}={v:.3f}" for k, v in sorted(supply.items()))
    return f"{corner['process']}/{axes}V/{corner['temperature_c']:g}C"


def check_sample_ids(name, env):
    """Every sample in the `corners` array carries a nonempty, unique `corner_id`.

    `check_reproducible` keys samples by ID: a missing ID raises there, and a
    repeated one is collapsed so an extra conflicting row is never compared.
    A caller validates both envelopes here first (#240).
    """
    problems, seen = [], {}
    for i, c in enumerate(env.get("corners", [])):
        if not _valid_id(c):
            problems.append(f"{name}: sample {i} has no corner_id")
        else:
            seen[c["corner_id"]] = seen.get(c["corner_id"], 0) + 1
    problems += [f"{name}: corner_id {cid!r} appears {k} times" for cid, k in seen.items() if k > 1]
    return problems


def duplicate_measurement_names(name, env):
    """Yield (measurement name, diagnostic) once per repeated name in each sample."""
    for i, corner in enumerate(env.get("corners", [])):
        counts = Counter(m["name"] for m in corner.get("measurements", []))
        sample = corner.get("corner_id") or f"sample {i}"
        for measurement, count in counts.items():
            if count > 1:
                yield measurement, f"{name}: {sample} duplicate measurement {measurement!r}"


def check_measurement_names(name, env):
    """Each sample names each measurement once.

    `mvals` keys a sample's measurements by name, so a repeated name collapses
    to the last row and the value it hides is never compared (#382).
    """
    return [diagnostic for _, diagnostic in duplicate_measurement_names(name, env)]


def check_sample_count(name, env, n):
    """The `corners` array holds `n` distinct corner IDs.

    Counted off the array, not the `corner_count` rollup `check_expected_count`
    reads: a control whose array was cut short keeps its declared count, and two
    equally cut copies then repeat "identically" (#240).
    """
    got = len({c["corner_id"] for c in env.get("corners", []) if _valid_id(c)})
    return [] if got == n else [f"{name}: expected {n} distinct Monte Carlo samples, got {got}"]


def _pvt(c):
    """The PVT point a Monte Carlo sample was drawn at."""
    return (c.get("process"), json.dumps(c.get("supply_v") or {}, sort_keys=True), c.get("temperature_c"))


def check_sample_coverage(name, env):
    """Every PVT group of a Monte Carlo envelope holds the `n` distinct samples
    `monte_carlo.n` declares, and the groups together are the `corner_count`
    the envelope rolled up.

    `n` is per group, not per envelope: a control crossed with two model
    sections runs n x 2 corners (`sim/harness-example`), so `check_sample_count`
    reads each group's corners against `n`. A group cut out entirely leaves the
    others complete, so the whole array is then read against the rollup; that
    reading is skipped when a group is already short, so one cut reports once
    (#382). An array holding no sample at all has no group to be short and,
    with the rollups edited to agree, no rollup to be crossed, so a declared
    `n` is read against the empty array itself (#394). An envelope recording
    no `n` gets the rollup reading only -- `check_mc_recorded` names the
    missing fact.
    """
    n = mc_facts(env)["n"]
    groups = {}
    for c in env.get("corners", []):
        groups.setdefault(_pvt(c), []).append(c)
    problems = []
    if n is not None:
        if not groups:
            problems += check_sample_count(name, env, n)
        for corners in groups.values():
            label = f"{name} ({corners_of({'corners': corners})})" if len(groups) > 1 else name
            problems += check_sample_count(label, {"corners": corners}, n)
    rolled_up = env.get("corner_count")
    if not problems and isinstance(rolled_up, int):
        problems += check_sample_count(name, env, rolled_up)
    return problems


def check_mc_samples(name, env):
    """One Monte Carlo envelope's samples read on their own -- a graded envelope,
    or a negative control before any repeat comparison: every sample carries a
    nonempty, unique `corner_id`, names each measurement once, and every PVT
    group ran the samples the envelope declares.

    -> (problems, keys valid). `check_reproducible` keys samples by `corner_id`
    and measurements by name -- a missing key raises there and a repeated one
    is silently collapsed -- so a caller compares two envelopes only when both
    come back keys valid (#240, #382). `check_mc_recorded` and
    `check_signal_present` read `environment.monte_carlo` and the sigma
    rollups, so on their own they pass a `corners` array that never held the
    samples it declares (#392).
    """
    keys = check_sample_ids(name, env) + check_measurement_names(name, env)
    return keys + check_sample_coverage(name, env), not keys


def check_ic_applied(name, env, source, meas, tol=0.02, min_states=2):
    """The start-state axis took effect: measurement `meas` equals the swept
    `source` value in every row, and at least `min_states` distinct states ran.

    `min_states` is the arity the caller's request declares for THIS axis. A
    bench that deliberately sweeps one start state passes `min_states=1`: one
    state is not an axis fault there, and the per-row read-back leg above is
    what actually proves the axis took effect. The default 2 is the sanity
    floor for a caller that cannot say what it swept (the `--expect-ic` CLI).
    """
    problems = []
    for c in env.get("corners", []):
        want = (c.get("supply_v") or {}).get(source)
        got = mvals(c).get(meas)
        if want is None or got is None:
            problems.append(f"{name} {c['corner_id']}: missing {source!r} or measurement {meas!r}")
            continue
        if abs(got - want) > tol:
            problems.append(f"{name} {c['corner_id']}: {meas}={got} but {source}={want}")
    states = {(c.get("supply_v") or {}).get(source) for c in env.get("corners", [])} - {None}
    if len(states) < min_states:
        problems.append(f"{name}: {source}: an initial-condition sweep needs "
                        f">= {min_states} distinct start states, saw {len(states)}")
    return problems


def render_envelopes(items, ic_source=None):
    """Per-envelope body of a record: heading, status, environment and, for a
    Monte Carlo envelope, its facts. Each envelope ends with one blank line,
    so a caller composing its own record joins the list directly
    (dllbench.grade) instead of slicing the header off `render()`.

    The environment goes through `environment_lines`: one spelling of the
    engine, host, backend and batch jobs across the module, and a block that
    records none of them says `unrecorded`, never `None`.
    """
    lines = []
    for path, env in items:
        name = os.path.basename(path)
        if "error" in env:
            err = env["error"]
            message = err.get("message") if isinstance(err, dict) else err
            lines += [f"## {name}", f"- error: {message}", ""]
            continue
        k = kind(env, ic_source)
        lines.append(f"## {name} ({k})")
        lines.append(f"- status: {env.get('status')}; corners: {env.get('passed')}/{env.get('corner_count')} pass")
        lines += environment_lines({tag_of(path): env.get("environment") or {}})
        if k == "mc":
            f = mc_facts(env)
            lines.append(f"- Monte Carlo: seed={f['seed']} n={f['n']} vary={f['vary']} seed_scope={f['seed_scope']}")
            lines.append("- sigma within one process corner: " + ", ".join(f"{m}={s}" for m, s in mc_sigmas(env).items()))
        lines.append("")
    return lines


def render(items, ic_source=None, title="Harness evidence record"):
    return "\n".join([f"# {title}", "", "SIMULATED results, never measured.", ""]
                     + render_envelopes(items, ic_source))


def backend_of(environment):
    """The backend `klt sim` resolved, read from an envelope's `environment`.

    klt 0.8.0 (the pin in scripts/klt.sh) writes `environment.backend` at
    exactly one site, always as the provenance dict {"resolved", "source",
    "requested"} its sim.py builds before assigning it, so the dict is the
    only shape the schema produces and `resolved` is read straight out of it.
    A missing backend (an envelope from an older klt, or a fixture that
    records no environment) reads as None. A bare string is not a shape the
    pin can produce and is deliberately not handled -- the summarizers route
    through here so there is one spelling of that contract, not three.
    """
    return ((environment or {}).get("backend") or {}).get("resolved")


def corners_of(env):
    """The PVT corners this envelope recorded, as a record line.

    One `process/Vdd V/temp C` group per distinct corner, in envelope order, so
    a record can never quote a corner the run did not use and never implies a
    combination it did not run. A Monte Carlo or Vc-sweep envelope collapses to
    one group; a reduced-set envelope renders each of its corners. A missing
    component is omitted and the rest kept; no corners at all reads as
    "corner not recorded".
    """
    groups = []
    for c in (env or {}).get("corners") or []:
        supply = c.get("supply_v") or {}
        vdd, temp = supply.get("Vdd"), c.get("temperature_c")
        parts = []
        if c.get("process") is not None:
            parts.append(str(c["process"]))
        if vdd is not None:
            parts.append(f"{vdd:g} V")
        if temp is not None:
            parts.append(f"{temp:g} C")
        group = "/".join(parts)
        if group and group not in groups:
            groups.append(group)
    return ", ".join(groups) if groups else "corner not recorded"


def remote_facts(remote):
    """What a record keeps of an envelope's `environment.remote`: the job id,
    instance and lifecycle of a one-job run, or, for a sharded run (klt
    `fleet[]`, one block per job, `null` for a lost shard), its `job_ids`
    roll-up and the instance types and lifecycles its shards reported."""
    remote = remote or {}
    if remote.get("fleet") is None and remote.get("job_ids") is None:
        return {k: remote.get(k) for k in ("job_id", "instance_type", "ami_id", "lifecycle")}
    fleet = [f for f in remote.get("fleet") or [] if f]
    return {"job_ids": list(remote.get("job_ids") or [f.get("job_id") for f in fleet]),
            "instance_types": sorted({str(f["instance_type"]) for f in fleet if f.get("instance_type")}),
            "lifecycles": sorted({str(f["lifecycle"]) for f in fleet if f.get("lifecycle")})}


def environment_lines(envs):
    """Engine, engine host, backend and batch jobs as the envelopes recorded them.

    `envs` maps request tag -> that envelope's `environment` block. Every fact
    here is read, never asserted: a run on another backend, simulator version
    or host records what it actually used, and the batch-jobs line appears only
    when an envelope carries `environment.remote`.
    """
    engines = sorted({" ".join(str(v[k]) for k in ("engine", "engine_version") if v.get(k))
                      for v in envs.values() if v.get("engine")})
    hosts = sorted({str(v["engine_host"]) for v in envs.values() if v.get("engine_host")})
    backends = sorted({str(b) for b in map(backend_of, envs.values()) if b})
    remote = {t: remote_facts(v["remote"]) for t, v in envs.items() if v.get("remote")}
    lines = [
        f"- ngspice (as run): {', '.join(engines) or 'unrecorded'}"
        + (f"; engine host: {', '.join(hosts)}" if hosts else ""),
        f"- backend: {', '.join(backends) or 'unrecorded'}",
    ]
    if remote:
        lines.append(f"- batch jobs: {json.dumps(remote)}")
    return lines


def _git(root, *args):
    return subprocess.run(["git", "-C", root, *args], capture_output=True, text=True).stdout.strip()


def openvaf_tag(root):
    """OpenVAF-Reloaded tag from the vendored build script's own --print-pins (the pin authority)."""
    script = os.path.join(root, "sim", "harness", "common", "build-osdi.sh")
    out = subprocess.run(["bash", script, "--print-pins"], capture_output=True, text=True, check=True).stdout
    return json.loads(out)["openvaf_tag"]


def provenance_lines(root, items):
    """Commit, PDK pin, OSDI hashes, run environment and tool versions for a record.

    The klt line degrades to `not on PATH` where klt is not installed: this
    function is also driven by the simulator-free unit job, which deliberately
    has no klt (see .github/workflows/tests.yml).
    """
    pin = load(os.path.join(root, "sim", "pdk.json"))
    envs = {tag_of(p): e.get("environment") or {} for p, e in items if "error" not in e}
    first = next(iter(envs.values()), {})
    osdi = {o["name"]: o["sha256"] for o in first.get("osdi_preload", [])}
    dirty = bool(_git(root, "status", "--porcelain", "--", "sim", "reuse.lock.json"))
    klt = ""
    if shutil.which("klt"):
        klt = subprocess.run(["klt", "--version"], capture_output=True, text=True).stdout.strip()
    return [
        f"- sg13g2-dll commit: `{_git(root, 'rev-parse', 'HEAD')}`" + (" (working tree dirty under sim/)" if dirty else ""),
        f"- PDK pin: IHP-Open-PDK `{pin['release_tag']}` (`sim/pdk.json`)",
        "- OSDI models (sha256 of the binaries the run loaded): " + "; ".join(f"`{k}` {v[:16]}…" for k, v in osdi.items()),
        f"- OSDI build: `sim/harness/common/build-osdi.sh` (OpenVAF-Reloaded {openvaf_tag(root)}), see `reuse.lock.json`",
    ] + environment_lines(envs) + [f"- klt: {klt or 'not on PATH'}"]


def measurement_rows(items):
    """One table row per corner: request tag, corner, status, measurement values."""
    rows = ["| request | corner | status | measurements (V, s, A) |", "|---|---|---|---|"]
    for path, env in items:
        for c in env.get("corners", []) if "error" not in env else []:
            vals = ", ".join(
                f"{m['name']}={m['value']:.4g}" if m.get("value") is not None else f"{m['name']}=none"
                for m in c.get("measurements", [])
            )
            rows.append(f"| {tag_of(path)} | {c['corner_id']} | {c['status']} | {vals} |")
    return rows


def _load_for_record(path, problems):
    try:
        env = load(path)
        if not isinstance(env, dict):
            raise ValueError("expected a JSON object")
        return env
    except FileNotFoundError:
        problems.append(f"{os.path.basename(path)}: no envelope (klt sim failed before reporting; see {tag_of(path)}.stderr)")
    except (OSError, ValueError) as exc:
        problems.append(f"{os.path.basename(path)}: unreadable envelope: {exc}")
    return None


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("envelopes", nargs="+")
    ap.add_argument("--out", required=True)
    ap.add_argument("--expect-ic", metavar="SOURCE=MEAS", help="envelopes sweeping this source are start-state sweeps; MEAS must equal the source value")
    ap.add_argument("--title", default="Harness evidence record", help="record heading")
    ap.add_argument("--expect", action="append", default=[], metavar="TAG=N", help="envelope TAG must have N/N corners passing (repeatable)")
    ap.add_argument("--provenance", metavar="REPO_ROOT", help="add commit, pin, OSDI hashes, tool versions, batch jobs and a measurement table")
    ap.add_argument("--control", help="negative-control envelope (mismatch switch off)")
    ap.add_argument("--control-repeat", help="second run of the same control request")
    args = ap.parse_args(argv)
    ic_source, _, ic_meas = (args.expect_ic or "").partition("=")
    expect = {t: int(n) for t, _, n in (e.partition("=") for e in args.expect)}
    items, problems, notices = [], [], []
    for p in args.envelopes:
        env = _load_for_record(p, problems)
        if env is not None:
            items.append((p, env))
    for name, env in items:
        if tag_of(name) in expect:
            problems += check_expected_count(name, env, expect[tag_of(name)])
        problems += basic_problems(name, env)
        if "error" in env:
            continue
        notices += diagnostic_notices(name, env)
        present = check_samples_present(name, env)
        if kind(env, ic_source) == "mc":
            problems += check_mc_recorded(name, env) + check_signal_present(name, env)
            mc_problems = check_mc_samples(name, env)[0]
            # The coverage reading names an emptied array with the count the
            # envelope declares; the generic reading would repeat it.
            problems += mc_problems or present
        else:
            problems += present
        if kind(env, ic_source) == "ic":
            problems += check_ic_applied(name, env, ic_source, ic_meas)
    if args.control:
        ctl = _load_for_record(args.control, problems)
        ctl_ok = False
        if ctl is not None:
            items.append((args.control, ctl))
            problems += basic_problems(args.control, ctl)
            if "error" not in ctl:
                notices += diagnostic_notices(args.control, ctl)
                problems += check_negative_control(args.control, ctl)
                ctl_problems, ctl_ok = check_mc_samples(args.control, ctl)
                problems += ctl_problems
        if args.control_repeat:
            rep = _load_for_record(args.control_repeat, problems)
            if rep is not None:
                problems += basic_problems(args.control_repeat, rep)
                if "error" not in rep:
                    notices += diagnostic_notices(args.control_repeat, rep)
                    rep_problems, rep_ok = check_mc_samples(args.control_repeat, rep)
                    problems += check_mc_recorded(args.control_repeat, rep) + rep_problems
                    if ctl_ok and rep_ok:
                        problems += check_reproducible(args.control, ctl, rep)
    text = render(items, ic_source, args.title)
    if args.provenance:
        text += "\n## Provenance\n\n" + "\n".join(provenance_lines(args.provenance, items) + [""] + measurement_rows(items)) + "\n"
    if notices:
        text += "\n## Simulator notices\n\n" + "\n".join(f"- {n}" for n in notices) + "\n"
    text += "\n## Verdict: " + ("FAIL" if problems else "PASS") + "\n"
    if problems:
        text += "\n" + "\n".join(f"- {p}" for p in problems) + "\n"
    with open(args.out, "w", encoding="utf-8") as fh:
        fh.write(text)
    for p in problems:
        print(f"evidence: {p}", file=sys.stderr)
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
