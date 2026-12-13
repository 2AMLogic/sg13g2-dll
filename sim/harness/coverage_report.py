#!/usr/bin/env python3
"""Report DLL lock and phase coverage against the declared PVT corner grid.

Reads `sim/bench-rows.json`, `sim/corners.json`, and committed bench run
manifests and envelopes under the lock-time and phase benches. Reuses the
lock verdict and timing logic from `sim/harness/dllbench.py` without running
any simulator.

    python3 -I sim/harness/coverage_report.py [--format markdown|json] [--out PATH]

Every number is simulated, never measured. Thresholds are provisional until
`spec/target-spec.md` and `sim/corners.json` are ratified.
"""

from __future__ import annotations

import argparse
import hashlib
import itertools
import json
import math
import os
import re
import sys
from collections import Counter, defaultdict

HERE = os.path.dirname(os.path.abspath(__file__))
SIM = os.path.dirname(HERE)
ROOT = os.path.dirname(SIM)
if HERE not in sys.path:
    sys.path.insert(0, HERE)

import dllbench
import evidence
import gridspec

DEFAULT_FREQ_HZ = 1e9
PROVISIONAL_COLUMN_TOL = {1e9: 0.02, 5e8: 0.05, 2e9: 0.01}
COLUMN_NAMES = {1e9: "target", 5e8: "fallback", 2e9: "stretch"}

STATUS_LOCKED_WITH_SPACING = "locked_with_spacing"
STATUS_LOCKED_MISSING_PHASE = "locked_missing_phase"
STATUS_LOCKED_MISSING_PHASE_MEAS = "locked_missing_phase_measurements"
STATUS_LOCKED_MISSING_PERIOD = "locked_missing_measured_period"
STATUS_NO_LOCK = "no_lock"
STATUS_MISSING_LOCK = "missing_lock_evidence"
STATUS_INCOMPLETE_LOCK = "incomplete_lock_evidence"
STATUS_HARNESS_FAULT = "harness_fault"
STATUS_MISSING_BOTH = "missing_lock_and_phase"

# Clock identification is independent of the user-adjustable DUT grading tolerance.
MEASURED_PERIOD_REL_TOL = 0.02
# Bph in dll_tb.spice.in wraps input time (ns) modulo the stimulus period.
CLOCK_PERIOD_RE = re.compile(
    rb"^Bph ph 0 V = \(v\(tt\)/(\d+(?:\.\d+)?(?:e[+-]?\d+)?)-floor\(v\(tt\)/\1\)\)\*\1[ \t\r]*$",
    re.MULTILINE | re.IGNORECASE,
)
TE_RE = re.compile(r"^te_(\d+)$")
SHA256_RE = re.compile(r"[a-fA-F0-9]{64}")
LOCK_PREDICATE_MEASUREMENTS = ("perr", "vcpp", "d8_64", "rail_hi", "rail_lo")


class CoverageError(ValueError):
    pass


def _relpath_posix(path, root):
    rel = os.path.relpath(os.path.abspath(path), os.path.abspath(root))
    if rel.startswith(".."):
        return os.path.abspath(path).replace(os.sep, "/")
    return rel.replace(os.sep, "/")


def _sha256_file(path):
    if not os.path.isfile(path):
        return None
    with open(path, "rb") as fh:
        return hashlib.sha256(fh.read()).hexdigest()


def _resolve_repo_path(root, rel_or_abs):
    if os.path.isabs(rel_or_abs):
        return rel_or_abs
    return os.path.join(root, rel_or_abs)


def _freq_matches(a, b):
    if a is None or b is None or a <= 0 or b <= 0:
        return False
    return abs(float(a) - float(b)) <= 1e-6 * float(b)


def column_thresholds(freq_hz, tol_override=None):
    """Provisional spec-column thresholds for an intended frequency (Hz)."""
    if (
        isinstance(freq_hz, bool)
        or not isinstance(freq_hz, (int, float))
        or not math.isfinite(freq_hz)
        or freq_hz <= 0
    ):
        raise CoverageError(
            f"intended frequency must be positive and finite, got {freq_hz!r}"
        )
    column = None
    tol = None
    lock_limit_s = None
    for col_hz, col_tol in PROVISIONAL_COLUMN_TOL.items():
        if _freq_matches(freq_hz, col_hz):
            column = COLUMN_NAMES[col_hz]
            tol = col_tol
            lock_limit_s = dllbench.lock_limit(col_hz)
            break
    if tol_override is not None:
        if (
            isinstance(tol_override, bool)
            or not math.isfinite(tol_override)
            or tol_override <= 0
        ):
            raise CoverageError(
                f"--tol must be positive and finite, got {tol_override!r}"
            )
        tol = float(tol_override)
    elif tol is None:
        tol = 0.02
    return {
        "column": column or "custom",
        "tol": tol,
        "lock_limit_s": lock_limit_s,
        "provisional": True,
    }


def corner_key(process, vdd, temp_c):
    if process is None or vdd is None or temp_c is None:
        return None
    if isinstance(vdd, bool) or isinstance(temp_c, bool):
        return None
    try:
        v = float(vdd)
        t = float(temp_c)
    except (TypeError, ValueError):
        return None
    if not (math.isfinite(v) and math.isfinite(t)):
        return None
    return (str(process), round(v, 6), round(t, 6))


def _corner_process(corner):
    proc = corner.get("process")
    if isinstance(proc, dict):
        return proc.get("name")
    return proc


def _requested_corners(request, manifest):
    """Index the requested supply rows and process section checks by PVT point."""
    by_corner = defaultdict(list)
    extra = [(e["lib"], e["section"]) for e in manifest.get("sections") or []]
    for unit in gridspec.iter_request_corners(request):
        supply = unit["supply_v"]
        key = corner_key(_corner_process(unit), supply["Vdd"], unit["temperature_c"])
        if key is None:
            raise CoverageError("invalid PVT point in archived request")
        problem = dllbench.process_section_problem(unit["process"], extra)
        by_corner[key].append((supply, problem))
    return by_corner


def _format_corner(corner):
    return f"{corner['process']} / {corner['Vdd']:g} V / {corner['temperature_c']:g} C"


def load_bench_map(root, bench_rows_path=None, corners_path=None, dut_override=None):
    """Read `sim/bench-rows.json` and `sim/corners.json` and derive the full PVT grid."""
    br_path = bench_rows_path or os.path.join(root, "sim", "bench-rows.json")
    try:
        bench_rows = evidence.load(br_path)
    except (OSError, ValueError, json.JSONDecodeError) as exc:
        raise CoverageError(f"cannot read bench-rows map {br_path}: {exc}") from exc

    rows = bench_rows.get("rows")
    if not isinstance(rows, dict):
        raise CoverageError(f"{br_path}: missing 'rows' mapping")

    lock_row = rows.get("7") or {}
    phase_row = rows.get("4") or {}
    lock_bench_rel = lock_row.get("bench")
    phase_bench_rel = phase_row.get("bench")
    if not lock_bench_rel or not phase_bench_rel:
        raise CoverageError(
            f"{br_path}: rows 4 and 7 must name the phase and lock-time benches"
        )

    row9_artifact = (rows.get("9") or {}).get("artifact")
    c_path = corners_path or _resolve_repo_path(
        root, row9_artifact or os.path.join("sim", "corners.json")
    )
    try:
        corners_meta = evidence.load(c_path)
        grid = gridspec.load_corners(c_path)
    except (OSError, ValueError, json.JSONDecodeError, gridspec.GridError) as exc:
        raise CoverageError(f"cannot read corners file {c_path}: {exc}") from exc

    vdd_list = (grid.get("supply_v") or {}).get("Vdd")
    if not vdd_list:
        raise CoverageError(f"{c_path}: supply_v.Vdd is missing or empty")

    declared = [
        {"process": str(proc), "Vdd": float(vdd), "temperature_c": float(temp)}
        for proc in grid["process"]
        for vdd in vdd_list
        for temp in grid["temperature_c"]
    ]
    target_dut = dut_override or bench_rows.get("dut") or "dll_top"

    return {
        "bench_rows_path": _relpath_posix(br_path, root),
        "corners_path": _relpath_posix(c_path, root),
        "target_dut": target_dut,
        "lock_bench_rel": lock_bench_rel,
        "phase_bench_rel": phase_bench_rel,
        "lock_bench_dir": _resolve_repo_path(root, lock_bench_rel),
        "phase_bench_dir": _resolve_repo_path(root, phase_bench_rel),
        "rows_meta": rows,
        "corners_meta": {
            "status": corners_meta.get("status"),
            "ratified_by": corners_meta.get("ratified_by"),
            "device_flavor": corners_meta.get("device_flavor"),
            "declared_count": len(declared),
            "process_count": len(grid["process"]),
            "vdd_count": len(vdd_list),
            "temperature_count": len(grid["temperature_c"]),
        },
        "declared_corners": declared,
    }


def measured_period(vals):
    """Measured input clock period (s) from recorded `te_<cycle>` edge timestamps.

    Computed as `(te_last - te_first) / (j_last - j_first)` over sorted edge
    indices. Returns None if fewer than two finite timestamps are present or
    if timestamps are non-monotonic. Never falls back to a configured period.
    """
    edges = []
    for name, val in vals.items():
        match = TE_RE.match(name)
        if not match or val is None or isinstance(val, bool):
            continue
        try:
            t = float(val)
        except (TypeError, ValueError):
            return None
        if not math.isfinite(t):
            return None
        edges.append((int(match.group(1)), t))
    if len(edges) < 2:
        return None
    edges.sort(key=lambda pair: pair[0])
    for (j0, t0), (j1, t1) in itertools.pairwise(edges):
        if j1 <= j0 or t1 <= t0:
            return None
    j_first, t_first = edges[0]
    j_last, t_last = edges[-1]
    period = (t_last - t_first) / (j_last - j_first)
    if not math.isfinite(period) or period <= 0.0:
        return None
    return period


def _stimulus_period_problem(env, run_dir, root, requested_s):
    """Cross-check archived bench decks named by the as-run envelope, when available."""
    for entry in (env.get("environment") or {}).get("netlist_closure") or []:
        path = entry.get("path") if isinstance(entry, dict) else None
        if not isinstance(path, str):
            continue
        parent, name = os.path.split(path.replace("\\", "/"))
        if os.path.basename(parent) != "decks" or not name.startswith("tb_"):
            continue
        deck = os.path.join(run_dir, "decks", name)
        if not os.path.isfile(deck):
            continue
        source = _relpath_posix(deck, root)
        try:
            with open(deck, "rb") as fh:
                contents = fh.read()
        except OSError as exc:
            return f"{source}: cannot read archived stimulus ({exc})"
        if hashlib.sha256(contents).hexdigest() != str(entry.get("sha256")).lower():
            return (
                f"{source}: archived stimulus digest differs from the as-run envelope"
            )
        match = CLOCK_PERIOD_RE.search(contents)
        if not match:
            return f"{source}: cannot identify the input clock period in the archived stimulus"
        period_ns = float(match[1])
        if not math.isclose(period_ns, requested_s * 1e9, rel_tol=1e-6):
            return f"{source}: stimulus period {period_ns:g} ns contradicts requested period {requested_s * 1e9:g} ns"
    return None


def raw_spacings(vals):
    """Return `(spacings_s, missing_names)` for raw adjacent intervals `sp0..sp7`."""
    values = []
    missing = []
    for k in range(dllbench.TAPS - 1):
        name = f"sp{k}"
        val = vals.get(name)
        if val is None or isinstance(val, bool):
            missing.append(name)
            continue
        try:
            fval = float(val)
        except (TypeError, ValueError):
            missing.append(name)
            continue
        if not math.isfinite(fval):
            missing.append(name)
            continue
        values.append(fval)
    if missing:
        return None, missing
    return values, []


def spacing_error_fraction(spacings_s, measured_period_s):
    """Worst adjacent-tap spacing error as a fraction of the measured period."""
    n_taps = dllbench.TAPS - 1
    if (
        not spacings_s
        or len(spacings_s) != n_taps
        or measured_period_s is None
        or isinstance(measured_period_s, bool)
        or not math.isfinite(measured_period_s)
        or measured_period_s <= 0.0
    ):
        return None
    ideal = measured_period_s / n_taps
    return max(abs(sp - ideal) / measured_period_s for sp in spacings_s)


def _staged_dut_closure(env):
    closure = (env.get("environment") or {}).get("netlist_closure") or []
    if not isinstance(closure, list):
        return {}, ["netlist_closure must be a list of staged files"]
    entries = {}
    problems = []
    for item in closure:
        path = item.get("path") if isinstance(item, dict) else None
        if not isinstance(path, str) or not path:
            problems.append("staged closure entry has no path")
            continue
        _, separator, filename = ("/" + path.replace("\\", "/")).partition(
            "/decks/dut/"
        )
        if not separator:
            continue
        sha = item.get("sha256")
        if not filename or not isinstance(sha, str) or not SHA256_RE.fullmatch(sha):
            problems.append(f"staged DUT file {path!r} has missing or invalid SHA-256")
            continue
        if filename in entries:
            problems.append(f"staged DUT file {path!r} is listed more than once")
        entries[filename] = sha.lower()
    if not entries:
        problems.append("no staged DUT digest in envelope netlist_closure")
    return entries, problems


def _dut_identity(manifest, env, envelope_rel, manifest_rel):
    dut = manifest.get("dut")
    stand_in = bool(manifest.get("stand_in"))
    raw_netlists = manifest.get("dut_netlists") or []
    problems = []
    netlists = {}
    if not isinstance(raw_netlists, list):
        problems.append(f"{manifest_rel}: dut_netlists must be a list of source files")
        raw_netlists = []
    for item in raw_netlists:
        path = item.get("file") if isinstance(item, dict) else None
        sha = item.get("sha256") if isinstance(item, dict) else None
        if not isinstance(path, str) or not path:
            problems.append(f"{manifest_rel}: DUT source entry has no file")
            continue
        if not isinstance(sha, str) or not SHA256_RE.fullmatch(sha):
            problems.append(
                f"{manifest_rel}: DUT source {path!r} has missing or invalid SHA-256"
            )
            continue
        path = path.replace("\\", "/")
        if path in netlists:
            problems.append(
                f"{manifest_rel}: DUT source {path!r} is listed more than once"
            )
        netlists[path] = sha.lower()
    if not raw_netlists:
        problems.append(f"{manifest_rel}: no DUT source files in dut_netlists")

    netlist_source = (env.get("environment") or {}).get("netlist_source")
    extracted = manifest.get("dut_extracted_from")
    gds_sha = extracted.get("gds_sha256") if isinstance(extracted, dict) else None
    if gds_sha is not None:
        if isinstance(gds_sha, str) and SHA256_RE.fullmatch(gds_sha):
            gds_sha = gds_sha.lower()
        else:
            problems.append(f"{manifest_rel}: invalid extracted GDS SHA-256")
            gds_sha = None
    staged_dut, staged_problems = _staged_dut_closure(env)
    problems.extend(f"{envelope_rel}: {problem}" for problem in staged_problems)
    if not problems:
        # dllbench.stage_dut copies a lone source or concatenates all sources in order.
        if len(netlists) == 1:
            path, sha = next(iter(netlists.items()))
            if staged_dut.get(os.path.basename(path)) != sha:
                problems.append(
                    f"{envelope_rel}: staged DUT digest does not match the sole declared source {path!r}"
                )
        elif f"{dut}.spice" not in staged_dut:
            problems.append(f"{envelope_rel}: missing staged DUT file {dut}.spice")

    netlist_pairs = tuple(netlists.items())
    staged_pairs = tuple(sorted(staged_dut.items()))
    key = (
        ("unverified", envelope_rel)
        if problems
        else (dut, stand_in, netlist_pairs, netlist_source, staged_pairs, gds_sha)
    )
    meta = {
        "dut": dut,
        "stand_in": stand_in,
        "netlist_source": netlist_source or "unrecorded",
        "as_run_netlists": [{"file": f, "sha256": s} for f, s in netlist_pairs],
        "staged_dut_closure": [{"file": f, "sha256": s} for f, s in staged_pairs],
        "gds_sha256": gds_sha,
        "verified": not problems,
    }
    return key, meta, [f"Incomplete DUT identity in {problem}" for problem in problems]


def _state_key(st):
    ic = st.get("ic") or {}
    axes = tuple(round(float(ic[a]), 6) for a in dllbench.AXES)
    return (str(st["name"]), axes, round(float(st.get("ref_ns", 0.0)), 6))


def _format_revision_short(meta):
    if not meta:
        return "-"
    parts = [n["sha256"][:12] for n in meta["as_run_netlists"]]
    digest_str = "+".join(parts) if parts else "unrecorded"
    src = meta.get("netlist_source") or "unrecorded"
    if src == "extracted":
        staged = "+".join(n["sha256"][:12] for n in meta["staged_dut_closure"])
        digest_str += f", staged {staged or 'unrecorded'}"
        if meta["gds_sha256"]:
            digest_str += f", GDS {meta['gds_sha256'][:12]}"
    suffix = "" if meta["verified"] else " (incomplete identity)"
    return f"{meta.get('dut') or '?'} ({src}) `{digest_str}`{suffix}"


def _lock_sample_evidence(vals, st, period, tol, window):
    """Find gaps in the settled suffix and detect a measured unsettled end."""
    j_end = window.get("j_end")
    if (
        not window.get("samples")
        or type(j_end) is not int
        or j_end < dllbench.SAMPLE_STEP
    ):
        return ["sample window"], False

    missing = []
    ref = st["ref_ns"] * 1e-9
    later_edge = None
    samples = range(dllbench.SAMPLE_STEP, j_end + 1, dllbench.SAMPLE_STEP)
    for j in reversed(samples):
        te_name, ds_name = f"te_{j}", f"ds_{j}"
        te, ds = vals.get(te_name), vals.get(ds_name)
        if te is not None and te < ref:
            if later_edge is None:
                missing.append(f"{te_name} at or after enable")
            break
        if ds is not None and abs(ds - period) > tol * period:
            return missing, j == samples[-1]
        if te is None:
            missing.append(te_name)
        else:
            if later_edge is not None and te >= later_edge:
                missing.append(f"monotonic {te_name}")
            later_edge = te
        if ds is None:
            missing.append(ds_name)
    return missing, False


def _lock_predicate_failures(facts, vals, tol):
    """List measured violations even when other predicate readings are absent."""
    reasons = []
    perr = vals.get("perr")
    vcpp = vals.get("vcpp")
    if perr is not None and perr > tol:
        reasons.append(f"perr={100 * perr:.2f}%>{100 * tol:.2g}%")
    if vcpp is not None and vcpp > dllbench.VC_PP_MAX:
        reasons.append(f"vcpp={vcpp * 1e3:.2f}mV>{dllbench.VC_PP_MAX * 1e3:g}mV")
    delay_periods = facts["delay_periods"]
    if delay_periods is not None and delay_periods != 1:
        reasons.append(f"delay={delay_periods}T!=1T")
    if any(
        rail in vals and vals[rail] < dllbench.RAIL_MARGIN
        for rail in ("rail_hi", "rail_lo")
    ):
        reasons.append("on_rail")
    return reasons


def _split_problems(envelope_rel, problems):
    env_faults = []
    corner_faults = {}
    prefix_env = f"{envelope_rel}:"
    prefix_corner = f"{envelope_rel} "
    for p in problems:
        if p.startswith(prefix_env):
            env_faults.append(p)
        elif p.startswith(prefix_corner):
            rest = p[len(prefix_corner) :]
            cid, sep, _ = rest.partition(": ")
            if sep:
                corner_faults.setdefault(cid, []).append(p)
            else:
                env_faults.append(p)
        else:
            env_faults.append(p)
    return env_faults, corner_faults


def _extract_bench_records(
    bench_dir,
    root,
    expected_profile,
    target_dut,
    intended_freqs,
    thresholds_by_freq,
    declared_keys,
):
    records = defaultdict(list)
    discovered_runs = []
    input_problems = []
    skipped_runs = []
    all_notices = []
    revision_entries = []

    results_root = os.path.join(bench_dir, "results")
    if not os.path.isdir(results_root):
        input_problems.append(
            f"{_relpath_posix(results_root, root)}: results directory missing"
        )
        return (
            records,
            discovered_runs,
            input_problems,
            skipped_runs,
            all_notices,
            revision_entries,
        )

    run_names = sorted(
        entry
        for entry in os.listdir(results_root)
        if os.path.isdir(os.path.join(results_root, entry))
    )
    if not run_names:
        input_problems.append(
            f"{_relpath_posix(results_root, root)}: no run directories found"
        )
        return (
            records,
            discovered_runs,
            input_problems,
            skipped_runs,
            all_notices,
            revision_entries,
        )

    for run_stamp in run_names:
        run_dir = os.path.join(results_root, run_stamp)
        man_path = os.path.join(run_dir, "manifest.json")
        man_rel = _relpath_posix(man_path, root)
        if not os.path.isfile(man_path):
            input_problems.append(f"{man_rel}: missing manifest.json")
            continue
        try:
            manifest = evidence.load(man_path)
        except (OSError, ValueError, json.JSONDecodeError) as exc:
            input_problems.append(f"{man_rel}: unreadable manifest ({exc})")
            continue

        profile = manifest.get("profile")
        if profile != expected_profile:
            skipped_runs.append(
                f"{man_rel}: profile {profile!r} does not match expected {expected_profile!r}"
            )
            continue

        dut = manifest.get("dut")
        stand_in = bool(manifest.get("stand_in"))
        if dut != target_dut or (stand_in and target_dut != "standin"):
            skipped_runs.append(
                f"{man_rel}: DUT {dut!r} (stand_in={stand_in}) skipped for target DUT {target_dut!r}"
            )
            continue

        for req in manifest.get("requests") or []:
            tag = req.get("tag")
            req_freq = req.get("freq_hz")
            req_period = req.get("period_s")
            matched_indices = [
                idx
                for idx, fhz in enumerate(intended_freqs)
                if _freq_matches(req_freq, fhz)
            ]
            if not matched_indices:
                skipped_runs.append(
                    f"{man_rel} request {tag!r}: frequency {req_freq!r} Hz does not match intended frequencies"
                )
                continue

            env_path = os.path.join(run_dir, f"{tag}.envelope.json")
            env_rel = _relpath_posix(env_path, root)
            run_info = {
                "bench": manifest.get("bench"),
                "profile": profile,
                "run_stamp": run_stamp,
                "manifest_path": man_rel,
                "envelope_path": env_rel,
                "request_tag": tag,
                "freq_hz": req_freq,
                "period_s": req_period,
                "reduced_set": bool(manifest.get("reduced_set")),
                "dut": dut,
                "stand_in": stand_in,
                "as_run_netlists": manifest.get("dut_netlists") or [],
            }
            discovered_runs.append(run_info)

            if not os.path.isfile(env_path):
                input_problems.append(
                    f"{env_rel}: missing envelope for request {tag!r} ({req_freq:g} Hz)"
                )
                continue
            try:
                env = evidence.load(env_path)
            except (OSError, ValueError, json.JSONDecodeError) as exc:
                input_problems.append(f"{env_rel}: unreadable envelope ({exc})")
                continue

            id_key, id_meta, identity_problems = _dut_identity(
                manifest, env, env_rel, man_rel
            )
            input_problems.extend(identity_problems)
            for nl in id_meta["as_run_netlists"]:
                revision_entries.append(
                    {
                        "manifest_path": man_rel,
                        "envelope_path": env_rel,
                        "bench": manifest.get("bench"),
                        "netlist_source": id_meta["netlist_source"],
                        "file": nl["file"],
                        "as_run_sha256": nl["sha256"],
                    }
                )

            if "error" in env:
                run_info["request_fault"] = True
                input_problems.extend(evidence.basic_problems(env_rel, env))
                continue

            if (
                not req_period
                or req_period <= 0
                or not _freq_matches(1.0 / req_period, req_freq)
            ):
                input_problems.append(
                    f"{man_rel} request {tag!r}: period_s={req_period!r} inconsistent with freq_hz={req_freq!r}"
                )
                continue

            stimulus_problem = _stimulus_period_problem(env, run_dir, root, req_period)
            if stimulus_problem:
                input_problems.append(f"{env_rel}: {stimulus_problem}")
                continue

            results_ok = ("fail",)
            rpath = os.path.join(run_dir, "requests", f"{tag}.request.json")
            request_rel = _relpath_posix(rpath, root)
            requested_corners = None
            try:
                req_json = evidence.load(rpath)
                requested_corners = _requested_corners(req_json, manifest)
            except FileNotFoundError:
                pass  # Older archives may contain only a manifest and an envelope.
            except (OSError, ValueError, KeyError, TypeError, AttributeError) as exc:
                input_problems.append(
                    f"{request_rel}: invalid archived request ({exc})"
                )
                continue
            if requested_corners is not None and env.get("status") == "pass_partial":
                expected_n = dllbench.manifest_corners(manifest) * len(
                    req.get("states") or []
                )
                if dllbench.optional_absence_only(
                    env, req_json.get("measurements") or [], expected_n
                ):
                    results_ok = ("fail", "pass_partial")

            raw_problems = evidence.basic_problems(
                env_rel,
                env,
                result_status=results_ok,
                notice_severity=evidence.NOTICE_SEVERITY,
            )
            corners_list = env.get("corners") or []
            errored = sum(c.get("status") == "error" for c in corners_list)
            if (
                env.get("status") == "error"
                and errored
                and env.get("errored") == errored
            ):
                # basic_problems lists the batch status first. Keep it in the
                # input diagnostics while assigning engine errors to their rows.
                input_problems.append(raw_problems.pop(0))
            raw_problems += evidence.check_samples_present(env_rel, env)
            raw_problems += evidence.check_sample_ids(env_rel, env)
            raw_problems += dllbench.axis_problems(env_rel, env, req)
            if isinstance(env.get("corner_count"), int) and env["corner_count"] != len(
                corners_list
            ):
                raw_problems.append(
                    f"{env_rel}: corner_count={env['corner_count']} does not match {len(corners_list)} corner record(s)"
                )
            if env.get("errored", 0) != errored:
                raw_problems.append(
                    f"{env_rel}: errored={env.get('errored', 0)} does not match {errored} errored corner record(s)"
                )
            if raw_problems:
                input_problems += raw_problems

            notices = evidence.diagnostic_notices(env_rel, env)
            all_notices += notices
            env_faults, corner_fault_map = _split_problems(env_rel, raw_problems)

            window = req.get("window") or {}
            j_end = window.get("j_end")
            has_samples = bool(window.get("samples")) and type(j_end) is int

            for corner in corners_list:
                cid = corner.get("corner_id") or ""
                c_faults = list(env_faults) + list(corner_fault_map.get(cid, ()))
                measurements = Counter(
                    m.get("name") for m in corner.get("measurements") or []
                )
                for mname, count in measurements.items():
                    if count > 1:
                        msg = f"{env_rel} {cid}: duplicate measurement {mname!r}"
                        c_faults.append(msg)
                        input_problems.append(msg)

                proc = _corner_process(corner)
                supply = corner.get("supply_v") or {}
                vdd = supply.get("Vdd")
                temp_c = corner.get("temperature_c")
                ck = corner_key(proc, vdd, temp_c)
                if requested_corners is not None:
                    section_problems = [
                        problem
                        for row, problem in requested_corners.get(ck, ())
                        if row.items() <= supply.items()
                    ]
                    if not section_problems:
                        input_problems.append(
                            f"{env_rel} {cid}: PVT point ({proc}, Vdd={vdd}, T={temp_c}) and supply row "
                            f"do not match the archived request {request_rel}"
                        )
                        continue
                    # The envelope cannot disambiguate matching supply rows with
                    # different model selections.
                    if problem := next((p for p in section_problems if p), None):
                        input_problems.append(
                            f"{env_rel} {cid}: archived request {request_rel}: {problem}"
                        )
                        continue
                if ck is None or ck not in declared_keys:
                    skipped_runs.append(
                        f"{env_rel} {cid}: corner ({proc}, Vdd={vdd}, T={temp_c}) is not in declared grid"
                    )
                    continue

                st = dllbench.state_of(req, corner)
                if st is None:
                    input_problems.append(
                        f"{env_rel} {cid}: start-state axes match no manifest state"
                    )
                    continue

                for diag in corner.get("diagnostics") or []:
                    if diag.get("severity") not in evidence.NOTICE_SEVERITY:
                        msg = f"{env_rel} {cid}: diagnostic severity={diag.get('severity')!r} {diag.get('message')}"
                        if msg not in c_faults:
                            c_faults.append(msg)
                if corner.get("status") not in ("pass", "fail"):
                    c_faults.append(
                        f"{env_rel} {cid}: corner status={corner.get('status')!r}"
                    )
                if corner.get("engine_exit_code") not in (None, 0):
                    c_faults.append(
                        f"{env_rel} {cid}: engine_exit_code={corner.get('engine_exit_code')}"
                    )
                if corner.get("engine_killed_by_signal") is not None:
                    c_faults.append(
                        f"{env_rel} {cid}: killed by signal {corner.get('engine_killed_by_signal')}"
                    )
                raw_values = evidence.mvals(corner)
                vals = {
                    name: value
                    for name, value in raw_values.items()
                    if type(value) in (int, float) and math.isfinite(value)
                }
                t_meas = measured_period(raw_values)
                if (
                    t_meas is not None
                    and abs(t_meas - req_period) > MEASURED_PERIOD_REL_TOL * req_period
                ):
                    input_problems.append(
                        f"{env_rel} {cid}: measured input period {t_meas * 1e9:g} ns contradicts "
                        f"requested period {req_period * 1e9:g} ns"
                    )
                    continue
                missing_predicate = [
                    name for name in LOCK_PREDICATE_MEASUREMENTS if name not in vals
                ]
                st_key = _state_key(st)

                measurement_problems = set()
                for freq_idx in matched_indices:
                    thresh = thresholds_by_freq[freq_idx]
                    eff_tol = thresh["tol"]
                    limit = thresh["lock_limit_s"]
                    missing_lock_inputs = list(missing_predicate)
                    unsettled_end = False
                    if expected_profile == "samples":
                        if has_samples:
                            facts = dllbench.grade_corner(
                                "samples", req_period, st, vals, eff_tol, j_end, limit
                            )
                        else:
                            facts = dllbench.grade_corner(
                                "predicate", req_period, st, vals, eff_tol
                            )
                            facts["lock_time_s"] = None
                            facts["lock_time_ok"] = False
                            facts["lock_latency_ok"] = None
                        if not c_faults:
                            missing_samples, unsettled_end = _lock_sample_evidence(
                                vals, st, req_period, eff_tol, window
                            )
                            missing_lock_inputs.extend(missing_samples)
                        if (
                            not missing_lock_inputs
                            and facts["row8_pass"]
                            and facts["lock_time_s"] is not None
                            and t_meas is None
                        ):
                            measurement_problems.add(
                                "at least two finite, monotonic te_* timestamps for the measured period"
                            )
                        raw_sp, missing_sp = None, []
                    else:
                        facts = dllbench.grade_corner(
                            "phase", req_period, st, vals, eff_tol
                        )
                        raw_sp, missing_sp = raw_spacings(raw_values)

                    failures = _lock_predicate_failures(facts, vals, eff_tol)
                    if unsettled_end and not failures:
                        failures.append("no_lock_time")

                    measurement_problems.update(missing_lock_inputs)
                    if facts["row8_pass"]:
                        measurement_problems.update(missing_sp)

                    rec = {
                        "run_stamp": run_stamp,
                        "bench": manifest.get("bench"),
                        "profile": profile,
                        "manifest_path": man_rel,
                        "envelope_path": env_rel,
                        "request_tag": tag,
                        "freq_hz": req_freq,
                        "period_s": req_period,
                        "manifest_tol": manifest.get("tol"),
                        "graded_tol": eff_tol,
                        "reduced_set": bool(manifest.get("reduced_set")),
                        "corner_id": cid,
                        "start_state": st["name"],
                        "aliases": [
                            alias
                            for alias, canonical in (
                                req.get("state_aliases") or {}
                            ).items()
                            if canonical == st["name"] and alias in dllbench.STATES
                        ],
                        "start_state_ic": dict(st["ic"]),
                        "ref_ns": st.get("ref_ns"),
                        "identity_meta": id_meta,
                        "facts": facts,
                        "measured_period_s": t_meas,
                        "raw_sp": raw_sp,
                        "missing_sp": missing_sp,
                        "missing_lock_inputs": missing_lock_inputs,
                        "raw_sp_count": (dllbench.TAPS - 1) - len(missing_sp)
                        if expected_profile == "phase"
                        else None,
                        "vals_summary": {
                            "d8_64": vals.get("d8_64"),
                            "perr": vals.get("perr"),
                            "vcpp": vals.get("vcpp"),
                            "vcmin": vals.get("vcmin"),
                            "vcmax": vals.get("vcmax"),
                            "rail_hi": vals.get("rail_hi"),
                            "rail_lo": vals.get("rail_lo"),
                            "lock_end": vals.get("lock_end"),
                        },
                        "acquisition_failures": failures,
                        "faults": c_faults,
                    }
                    records[(freq_idx, ck, id_key, st_key)].append(rec)

                if measurement_problems and not c_faults:
                    input_problems.append(
                        f"{env_rel} {cid}: missing or invalid measurements: "
                        + ", ".join(sorted(measurement_problems))
                    )

    return (
        records,
        discovered_runs,
        input_problems,
        skipped_runs,
        all_notices,
        revision_entries,
    )


def _pair_attempts(lock_records, phase_records):
    """Pair unique runs. For retries, use a unique shared run stamp."""
    if len(lock_records) <= 1 and len(phase_records) <= 1:
        yield next(iter(lock_records), None), next(iter(phase_records), None)
        return

    lock_by_stamp, phase_by_stamp = defaultdict(list), defaultdict(list)
    for record in lock_records:
        lock_by_stamp[record["run_stamp"]].append(record)
    for record in phase_records:
        phase_by_stamp[record["run_stamp"]].append(record)
    for stamp in sorted(lock_by_stamp.keys() | phase_by_stamp.keys()):
        locks, phases = lock_by_stamp[stamp], phase_by_stamp[stamp]
        if len(locks) == len(phases) == 1:
            yield locks[0], phases[0]
        else:
            yield from ((lock, None) for lock in locks)
            yield from ((None, phase) for phase in phases)


def _build_revision_table(root, revision_entries):
    seen = set()
    out = []
    for ent in revision_entries:
        key = (
            ent["manifest_path"],
            ent["netlist_source"],
            ent["file"],
            ent["as_run_sha256"],
        )
        if key in seen:
            continue
        seen.add(key)
        disk_path = _resolve_repo_path(root, ent["file"])
        current_sha = _sha256_file(disk_path)
        if current_sha is None:
            freshness = "absent_in_checkout"
        elif current_sha == ent["as_run_sha256"]:
            freshness = "current"
        else:
            freshness = "stale"
        out.append(
            {
                "manifest_path": ent["manifest_path"],
                "envelope_path": ent["envelope_path"],
                "bench": ent["bench"],
                "netlist_source": ent["netlist_source"],
                "file": ent["file"],
                "as_run_sha256": ent["as_run_sha256"],
                "current_checkout_sha256": current_sha,
                "freshness": freshness,
            }
        )
    return out


def _collect_remaining_gaps(
    bench_map, freq_reports, revisions, input_problems, skipped_runs
):
    gaps = []
    cmeta = bench_map["corners_meta"]
    if cmeta.get("status") != "ratified":
        gaps.append(
            f"Spec and corner set are unratified (`{bench_map['corners_path']}` status: "
            f"`{cmeta.get('status')}`, ratified_by: `{cmeta.get('ratified_by')}`); all thresholds are provisional."
        )

    for fr in freq_reports:
        f_ghz = fr["freq_hz"] / 1e9
        s = fr["summary"]
        total = s["declared_corners"]
        untested = total - s["corners_with_any_record"]
        if untested > 0:
            gaps.append(
                f"Corner coverage gap at {f_ghz:g} GHz: {untested}/{total} declared PVT corners have no lock-time or phase evidence "
                f"({s['corners_with_any_record']}/{total} covered)."
            )
        if fr["reduced_set_rows"] > 0:
            gaps.append(
                f"Reduced-set evidence at {f_ghz:g} GHz: {fr['reduced_set_rows']} row(s) come from `reduced_set` runs "
                "(fast iteration only, never a recorded spec result per `spec/decisions/0001`)."
            )
        covered_states = fr["covered_start_states"]
        missing_states = [st for st in dllbench.STATES if st not in covered_states]
        if missing_states:
            gaps.append(
                f"Start-state coverage gap at {f_ghz:g} GHz: covered {len(covered_states)}/{len(dllbench.STATES)} "
                f"row-8 start state(s) ({', '.join(covered_states) or 'none'}); missing {', '.join(missing_states)}."
            )
        if s["no_lock"] > 0:
            gaps.append(
                f"Acquisition failures at {f_ghz:g} GHz: {s['no_lock']} attempt(s) failed lock acquisition."
            )
        if s["lock_deadline_missed"] > 0:
            gaps.append(
                f"Row 7 deadline misses at {f_ghz:g} GHz: {s['lock_deadline_missed']} attempt(s) acquired lock after the provisional limit."
            )
        if s[STATUS_INCOMPLETE_LOCK] > 0:
            gaps.append(
                f"Incomplete lock evidence at {f_ghz:g} GHz: {s[STATUS_INCOMPLETE_LOCK]} attempt(s) lack predicate or timing measurements."
            )
        if s["locked_spacing_fail_provisional"] > 0:
            gaps.append(
                f"Provisional spacing limit failures at {f_ghz:g} GHz: {s['locked_spacing_fail_provisional']} locked row(s) "
                f"exceed the provisional {100 * fr['thresholds']['tol']:g} % of T_meas threshold."
            )
        if s["locked_missing_phase"] > 0:
            gaps.append(
                f"Missing phase evidence at {f_ghz:g} GHz: {s['locked_missing_phase']} locked row(s) lack compatible phase bench evidence."
            )
        if s["locked_missing_phase_measurements"] > 0:
            gaps.append(
                f"Missing phase measurements at {f_ghz:g} GHz: {s['locked_missing_phase_measurements']} locked row(s) "
                "lack phase lock predicate readings or raw spacing intervals."
            )
        if s["locked_missing_measured_period"] > 0:
            gaps.append(
                f"Missing measured period at {f_ghz:g} GHz: {s['locked_missing_measured_period']} locked row(s) "
                "lack >=2 valid monotonic `te_*` timestamps."
            )
        if s["missing_lock_evidence"] > 0:
            gaps.append(
                f"Missing lock evidence at {f_ghz:g} GHz: {s['missing_lock_evidence']} phase-only row(s) have no paired "
                "lock-time evidence (a phase result alone cannot establish lock)."
            )
        if s["harness_fault"] > 0:
            gaps.append(
                f"Harness or simulator faults at {f_ghz:g} GHz: {s['harness_fault']} row(s) had simulator/harness faults."
            )
        if s["request_faults"] > 0:
            gaps.append(
                f"Request-level simulator faults at {f_ghz:g} GHz: {s['request_faults']} request(s) returned an error envelope without corner records."
            )
        if fr["compatibility_mismatches"]:
            gaps.append(
                f"Incompatible lock/phase evidence at {f_ghz:g} GHz: {len(fr['compatibility_mismatches'])} corner(s) "
                "carry lock-time and phase records with mismatched DUT/netlist identity or start state (kept uncombined)."
            )

        designs = fr["extracted_spacing_by_design"]
        if not designs:
            gaps.append(
                f"Post-layout verification gap at {f_ghz:g} GHz: 0/{total} declared PVT corners "
                "have qualifying extracted row 4 spacing measurements (T1 item 7)."
            )
        grid_passed = any(design["passing_corners"] == total for design in designs)
        for design in designs:
            measured, passing = design["measured_corners"], design["passing_corners"]
            if grid_passed and measured == passing:
                continue
            gaps.append(
                f"Post-layout verification gap at {f_ghz:g} GHz: {measured}/{total} declared PVT corners "
                f"have qualifying extracted row 4 spacing measurements and {passing}/{total} "
                f"pass the provisional limit for {_format_revision_short(design['identity'])} (T1 item 7)."
            )

    stale = [r for r in revisions if r["freshness"] == "stale"]
    if stale:
        files = sorted(
            {
                f"`{r['file']}` (as-run `sha256:{r['as_run_sha256']}` vs checkout `sha256:{r['current_checkout_sha256']}`)"
                for r in stale
            }
        )
        gaps.append(
            "Stale design revision relative to current checkout: as-run netlist digest differs for "
            + "; ".join(files)
            + "."
        )

    row6 = (bench_map.get("rows_meta") or {}).get("6") or {}
    row6_note = f"row 6 jitter (`{row6.get('status', 'unknown')}`)"
    gaps.append(
        "Other spec rows outside this lock+phase table remain unclosed: rows 2/8 false-lock (5 frequencies x 9 start states x 45 corners), "
        f"{row6_note}, row 10 power (45 corners), and Monte Carlo spacing."
    )
    if input_problems:
        gaps.append(
            f"Input integrity issues recorded ({len(input_problems)}): see input problems section."
        )
    if skipped_runs:
        gaps.append(
            f"Non-matching or non-target runs skipped ({len(skipped_runs)}): see skipped runs section."
        )
    gaps.append(
        "Signoff citation gap: `manifests/sg13g2-dll.json` carries no T1 item 8 citation until the spec is ratified "
        "and full passing characterization evidence exists."
    )
    return gaps


def build_coverage(
    root=None,
    *,
    bench_rows_path=None,
    corners_path=None,
    freqs_hz=None,
    tol_override=None,
    dut_override=None,
):
    """Build the structured lock + phase coverage report against the declared corner grid."""
    repo_root = os.path.abspath(root or ROOT)
    intended_freqs = list(freqs_hz) if freqs_hz else [DEFAULT_FREQ_HZ]
    thresholds_by_freq = [
        column_thresholds(f, tol_override=tol_override) for f in intended_freqs
    ]

    bench_map = load_bench_map(
        repo_root,
        bench_rows_path=bench_rows_path,
        corners_path=corners_path,
        dut_override=dut_override,
    )
    declared_corners = bench_map["declared_corners"]
    declared_keys = {
        corner_key(c["process"], c["Vdd"], c["temperature_c"]) for c in declared_corners
    }

    lock_recs, lock_runs, lock_probs, lock_skipped, lock_notices, lock_revs = (
        _extract_bench_records(
            bench_map["lock_bench_dir"],
            repo_root,
            "samples",
            bench_map["target_dut"],
            intended_freqs,
            thresholds_by_freq,
            declared_keys,
        )
    )
    phase_recs, phase_runs, phase_probs, phase_skipped, phase_notices, phase_revs = (
        _extract_bench_records(
            bench_map["phase_bench_dir"],
            repo_root,
            "phase",
            bench_map["target_dut"],
            intended_freqs,
            thresholds_by_freq,
            declared_keys,
        )
    )

    input_problems = lock_probs + phase_probs
    skipped_runs = lock_skipped + phase_skipped
    notices = lock_notices + phase_notices
    revisions = _build_revision_table(repo_root, lock_revs + phase_revs)

    freq_reports = []
    for freq_idx, freq_hz in enumerate(intended_freqs):
        thresh = thresholds_by_freq[freq_idx]
        rows = []
        mismatches = []
        covered_corners = set()
        observed_states = set()
        covered_states = set()
        extracted_by_design = {}
        reduced_set_rows = 0

        counts = {
            "declared_corners": len(declared_corners),
            "corners_with_any_record": 0,
            "total_rows": 0,
            STATUS_LOCKED_WITH_SPACING: 0,
            "locked_spacing_pass_provisional": 0,
            "locked_spacing_fail_provisional": 0,
            "lock_deadline_missed": 0,
            STATUS_LOCKED_MISSING_PHASE: 0,
            STATUS_LOCKED_MISSING_PHASE_MEAS: 0,
            STATUS_LOCKED_MISSING_PERIOD: 0,
            STATUS_NO_LOCK: 0,
            STATUS_MISSING_LOCK: 0,
            STATUS_INCOMPLETE_LOCK: 0,
            STATUS_HARNESS_FAULT: 0,
            "request_faults": sum(
                run.get("request_fault", False)
                and _freq_matches(run["freq_hz"], freq_hz)
                for run in itertools.chain(lock_runs, phase_runs)
            ),
            STATUS_MISSING_BOTH: 0,
        }

        for corner in declared_corners:
            ck = corner_key(corner["process"], corner["Vdd"], corner["temperature_c"])
            l_keys = {
                (id_key, st_key)
                for (fi, ckey, id_key, st_key) in lock_recs
                if fi == freq_idx and ckey == ck
            }
            p_keys = {
                (id_key, st_key)
                for (fi, ckey, id_key, st_key) in phase_recs
                if fi == freq_idx and ckey == ck
            }
            all_keys = sorted(
                l_keys | p_keys, key=lambda pair: (str(pair[1][0]), str(pair[0]))
            )

            if not all_keys:
                counts[STATUS_MISSING_BOTH] += 1
                rows.append(
                    {
                        "freq_hz": freq_hz,
                        "corner": dict(corner),
                        "start_state": None,
                        "start_state_aliases": [],
                        "gds_sha256": None,
                        "coverage_status": STATUS_MISSING_BOTH,
                        "lock_status": "missing",
                        "phase_status": "missing",
                        "lock_time_s": None,
                        "lock_deadline_status": None,
                        "measured_period_s": None,
                        "spacing_error_frac": None,
                        "provisional_spacing_pass": None,
                        "reduced_set": False,
                        "lock_source": None,
                        "lock_manifest": None,
                        "phase_source": None,
                        "phase_manifest": None,
                        "as_run_netlists": [],
                        "staged_dut_closure": [],
                        "dut_identity_verified": None,
                        "netlist_source": None,
                        "dut": None,
                        "design_revision_label": "-",
                        "lock_facts": None,
                        "lock_values": None,
                        "lock_failure_reasons": [],
                        "phase_facts": None,
                        "phase_raw_sp_count": None,
                        "missing_sp": [],
                        "missing_lock_inputs": [],
                        "missing_phase_lock_inputs": [],
                        "faults": [],
                    }
                )
                continue

            covered_corners.add(ck)
            if l_keys and p_keys and (l_keys - p_keys or p_keys - l_keys):
                l_only_desc = sorted(
                    {
                        f"{st[0]}@{_format_revision_short(lock_recs[(freq_idx, ck, idk, st)][0]['identity_meta'])}"
                        for idk, st in (l_keys - p_keys)
                    }
                )
                p_only_desc = sorted(
                    {
                        f"{st[0]}@{_format_revision_short(phase_recs[(freq_idx, ck, idk, st)][0]['identity_meta'])}"
                        for idk, st in (p_keys - l_keys)
                    }
                )
                mismatches.append(
                    f"{_format_corner(corner)}: incompatible lock/phase keys kept uncombined "
                    f"(lock-only: {', '.join(l_only_desc) or 'none'}; phase-only: {', '.join(p_only_desc) or 'none'})"
                )

            attempts = (
                (id_key, lock, phase)
                for id_key, st_key in all_keys
                for lock, phase in _pair_attempts(
                    lock_recs.get((freq_idx, ck, id_key, st_key), ()),
                    phase_recs.get((freq_idx, ck, id_key, st_key), ()),
                )
            )
            for id_key, lrec, prec in attempts:
                ref_rec = lrec or prec
                st_name = ref_rec["start_state"]
                observed_states.add(st_name)
                stimuli = [rec for rec in (lrec, prec) if rec and not rec["faults"]]
                aliases = sorted({alias for rec in stimuli for alias in rec["aliases"]})
                if stimuli:
                    covered_states.add(st_name)
                covered_states.update(aliases)
                id_meta = ref_rec["identity_meta"]
                is_reduced = bool(
                    (lrec and lrec["reduced_set"]) or (prec and prec["reduced_set"])
                )
                if is_reduced:
                    reduced_set_rows += 1

                if lrec is None:
                    lock_status = "missing"
                elif lrec["faults"]:
                    lock_status = "harness_fault"
                elif lrec["acquisition_failures"]:
                    lock_status = "no_lock"
                elif lrec["missing_lock_inputs"]:
                    lock_status = "incomplete"
                elif (
                    lrec["facts"]["row8_pass"]
                    and lrec["facts"]["lock_time_s"] is not None
                ):
                    lock_status = "locked"
                else:
                    lock_status = "no_lock"

                deadline_status = None
                if lock_status == "locked" and thresh["lock_limit_s"] is not None:
                    deadline_status = (
                        "met" if lrec["facts"]["lock_time_ok"] else "missed"
                    )
                    counts["lock_deadline_missed"] += deadline_status == "missed"

                if prec is None:
                    phase_status = "missing"
                elif prec["faults"]:
                    phase_status = "harness_fault"
                elif prec["acquisition_failures"]:
                    phase_status = "unlocked"
                elif prec["missing_lock_inputs"]:
                    phase_status = "missing_measurements"
                elif not prec["facts"]["row8_pass"]:
                    phase_status = "unlocked"
                elif prec["missing_sp"]:
                    phase_status = "missing_measurements"
                else:
                    phase_status = "present"

                t_meas = (
                    lrec["measured_period_s"]
                    if lrec is not None and not lrec["faults"]
                    else None
                )
                sp_err = None
                prov_pass = None

                acquisition_failed = (
                    lock_status == "no_lock" or phase_status == "unlocked"
                )
                if lock_status == "harness_fault" or phase_status == "harness_fault":
                    cov_status = STATUS_HARNESS_FAULT
                elif lock_status == "missing":
                    cov_status = STATUS_MISSING_LOCK
                elif acquisition_failed:
                    cov_status = STATUS_NO_LOCK
                elif lock_status == "incomplete":
                    cov_status = STATUS_INCOMPLETE_LOCK
                elif phase_status == "missing":
                    cov_status = STATUS_LOCKED_MISSING_PHASE
                elif phase_status == "missing_measurements":
                    cov_status = STATUS_LOCKED_MISSING_PHASE_MEAS
                elif t_meas is None:
                    cov_status = STATUS_LOCKED_MISSING_PERIOD
                else:
                    sp_err = spacing_error_fraction(prec["raw_sp"], t_meas)
                    if sp_err is None:
                        cov_status = STATUS_LOCKED_MISSING_PHASE_MEAS
                    else:
                        cov_status = STATUS_LOCKED_WITH_SPACING
                        prov_pass = sp_err <= thresh["tol"]

                counts[cov_status] += 1
                if acquisition_failed and cov_status != STATUS_NO_LOCK:
                    counts[STATUS_NO_LOCK] += 1
                if cov_status == STATUS_LOCKED_WITH_SPACING:
                    if prov_pass:
                        counts["locked_spacing_pass_provisional"] += 1
                    else:
                        counts["locked_spacing_fail_provisional"] += 1

                if (
                    id_meta["netlist_source"] == "extracted"
                    and id_meta["verified"]
                    and not id_meta["stand_in"]
                    and id_meta["dut"] != "standin"
                ):
                    _, corner_results = extracted_by_design.setdefault(
                        id_key, (id_meta, {})
                    )
                    if not is_reduced and cov_status == STATUS_LOCKED_WITH_SPACING:
                        corner_results[ck] = corner_results.get(ck, True) and prov_pass

                failure_reasons = []
                if lock_status == "no_lock":
                    failure_reasons += [
                        f"lock:{r}" for r in lrec["acquisition_failures"]
                    ]
                if deadline_status == "missed":
                    elapsed_ns = lrec["facts"]["lock_time_s"] * 1e9
                    limit_ns = thresh["lock_limit_s"] * 1e9
                    failure_reasons.append(
                        f"lock:lock_time={elapsed_ns:.1f}ns>{limit_ns:g}ns"
                    )
                if phase_status == "unlocked":
                    failure_reasons += [
                        f"phase:{r}" for r in prec["acquisition_failures"]
                    ]

                rows.append(
                    {
                        "freq_hz": freq_hz,
                        "corner": dict(corner),
                        "start_state": st_name,
                        "start_state_aliases": aliases,
                        "gds_sha256": id_meta["gds_sha256"],
                        "coverage_status": cov_status,
                        "lock_status": lock_status,
                        "phase_status": phase_status,
                        "lock_time_s": lrec["facts"]["lock_time_s"]
                        if lock_status == "locked"
                        else None,
                        "lock_deadline_status": deadline_status,
                        "measured_period_s": t_meas,
                        "spacing_error_frac": sp_err,
                        "provisional_spacing_pass": prov_pass,
                        "reduced_set": is_reduced,
                        "lock_source": lrec["envelope_path"] if lrec else None,
                        "lock_manifest": lrec["manifest_path"] if lrec else None,
                        "phase_source": prec["envelope_path"] if prec else None,
                        "phase_manifest": prec["manifest_path"] if prec else None,
                        "as_run_netlists": list(id_meta["as_run_netlists"]),
                        "staged_dut_closure": list(id_meta["staged_dut_closure"]),
                        "dut_identity_verified": id_meta["verified"],
                        "netlist_source": id_meta["netlist_source"],
                        "dut": id_meta["dut"],
                        "design_revision_label": _format_revision_short(id_meta),
                        "lock_facts": dict(lrec["facts"]) if lrec else None,
                        "lock_values": dict(lrec["vals_summary"]) if lrec else None,
                        "lock_failure_reasons": failure_reasons,
                        "phase_facts": dict(prec["facts"]) if prec else None,
                        "phase_raw_sp_count": prec["raw_sp_count"] if prec else None,
                        "missing_sp": list(prec["missing_sp"]) if prec else [],
                        "missing_lock_inputs": lrec["missing_lock_inputs"]
                        if lrec
                        else [],
                        "missing_phase_lock_inputs": prec["missing_lock_inputs"]
                        if prec
                        else [],
                        "faults": list(
                            (lrec["faults"] if lrec else [])
                            + (prec["faults"] if prec else [])
                        ),
                    }
                )

        counts["corners_with_any_record"] = len(covered_corners)
        counts["total_rows"] = len(rows)
        freq_reports.append(
            {
                "freq_hz": freq_hz,
                "nominal_period_s": 1.0 / freq_hz,
                "thresholds": thresh,
                "declared_corner_count": len(declared_corners),
                "summary": counts,
                "observed_start_states": sorted(observed_states),
                "covered_start_states": sorted(covered_states),
                "extracted_spacing_by_design": [
                    {
                        "identity": identity,
                        "measured_corners": len(results),
                        "passing_corners": sum(results.values()),
                    }
                    for identity, results in extracted_by_design.values()
                ],
                "reduced_set_rows": reduced_set_rows,
                "compatibility_mismatches": mismatches,
                "rows": rows,
            }
        )

    remaining_gaps = _collect_remaining_gaps(
        bench_map, freq_reports, revisions, input_problems, skipped_runs
    )
    return {
        "schema_version": 1,
        "simulated_only": True,
        "provisional_thresholds": True,
        "inputs": {
            "bench_rows_path": bench_map["bench_rows_path"],
            "corners_path": bench_map["corners_path"],
            "target_dut": bench_map["target_dut"],
            "lock_bench": bench_map["lock_bench_rel"],
            "phase_bench": bench_map["phase_bench_rel"],
            "corners_meta": bench_map["corners_meta"],
            "discovered_lock_runs": lock_runs,
            "discovered_phase_runs": phase_runs,
            "revisions": revisions,
            "input_problems": input_problems,
            "skipped_runs": skipped_runs,
            "simulator_notices": notices,
        },
        "frequencies": freq_reports,
        "remaining_gaps": remaining_gaps,
    }


def _fmt_lock_detail(row):
    lv = row.get("lock_values")
    lf = row.get("lock_facts")
    if not lv or not lf:
        return "-"
    period_s = 1.0 / row["freq_hz"]
    parts = []
    if lv.get("d8_64") is not None:
        parts.append(f"d8={lv['d8_64'] * 1e12:.1f} ps ({lv['d8_64'] / period_s:.2f} T)")
    else:
        parts.append("d8=absent")
    if lv.get("perr") is not None:
        parts.append(f"perr={100 * lv['perr']:.2f} %")
    else:
        parts.append("perr=absent")
    if lv.get("vcpp") is not None:
        parts.append(f"vcpp={lv['vcpp'] * 1e3:.2f} mV")
    else:
        parts.append("vcpp=absent")
    if lv.get("rail_hi") is None or lv.get("rail_lo") is None:
        parts.append("on_rail=unavailable")
    else:
        parts.append(f"on_rail={'yes' if lf.get('on_rail') else 'no'}")
    return ", ".join(parts)


def _fmt_phase_status(row):
    ps = row["phase_status"]
    if ps == "missing":
        return "missing"
    if ps == "harness_fault":
        return "harness_fault"
    if ps == "missing_measurements":
        miss = ", ".join(row["missing_phase_lock_inputs"] + row["missing_sp"])
        return f"missing_measurements ({miss})"
    if ps == "unlocked":
        cnt = row.get("phase_raw_sp_count")
        return f"unlocked ({cnt}/{dllbench.TAPS - 1} raw sp* withheld)"
    if ps == "present":
        if row["coverage_status"] == STATUS_LOCKED_WITH_SPACING:
            return f"present ({dllbench.TAPS - 1}/{dllbench.TAPS - 1} sp*)"
        return f"present ({row.get('phase_raw_sp_count')}/{dllbench.TAPS - 1} sp*, withheld)"
    return ps


def _fmt_provisional_grade(row):
    if row["provisional_spacing_pass"] is None:
        return "-"
    return (
        "pass (provisional)"
        if row["provisional_spacing_pass"]
        else "fail (provisional)"
    )


def _fmt_sources(row):
    parts = []
    if row.get("lock_source"):
        parts.append(f"lock: `{row['lock_source']}`")
    if row.get("phase_source"):
        parts.append(f"phase: `{row['phase_source']}`")
    return "; ".join(parts) if parts else "-"


def render_markdown(report):
    """Render the structured coverage report as reproducible Markdown."""
    inp = report["inputs"]
    cmeta = inp["corners_meta"]
    lines = [
        "# DLL lock and phase coverage report",
        "",
        "SIMULATED evidence only, never measured.",
        (
            "Thresholds are **provisional** (`spec/target-spec.md` and `sim/corners.json` are "
            f"`{cmeta.get('status')}`; not a T1 item 8 signoff artifact)."
        ),
        "",
        "## Inputs and configuration",
        "",
        (
            f"- Bench map: `{inp['bench_rows_path']}` (target DUT: `{inp['target_dut']}`, "
            f"lock-time row 7: `{inp['lock_bench']}`, phase row 4: `{inp['phase_bench']}`)"
        ),
        (
            f"- Declared corner grid: `{inp['corners_path']}` (status: `{cmeta.get('status')}`, "
            f"ratified_by: `{cmeta.get('ratified_by')}`, {cmeta['declared_count']} corners = "
            f"{cmeta['process_count']} process x {cmeta['vdd_count']} Vdd x {cmeta['temperature_count']} temperature)"
        ),
        f"- Discovered lock-time runs: {len(inp['discovered_lock_runs'])}; discovered phase runs: {len(inp['discovered_phase_runs'])}",
    ]

    if inp["revisions"]:
        lines += [
            "",
            "## As-run design revisions vs current checkout",
            "",
            "| bench | manifest | netlist source | file | as-run SHA-256 | current checkout SHA-256 | freshness |",
            "|---|---|---|---|---|---|---|",
        ]
        for rev in inp["revisions"]:
            cur = (
                f"`sha256:{rev['current_checkout_sha256']}`"
                if rev["current_checkout_sha256"]
                else "-"
            )
            lines.append(
                f"| {rev['bench']} | `{rev['manifest_path']}` | {rev['netlist_source']} | `{rev['file']}` | "
                f"`sha256:{rev['as_run_sha256']}` | {cur} | {rev['freshness']} |"
            )

    for fr in report["frequencies"]:
        f_ghz = fr["freq_hz"] / 1e9
        t_nom_ps = fr["nominal_period_s"] * 1e12
        th = fr["thresholds"]
        lim_str = (
            "-" if th["lock_limit_s"] is None else f"{th['lock_limit_s'] * 1e9:g} ns"
        )
        s = fr["summary"]
        lines += [
            "",
            f"## Coverage summary ({f_ghz:g} GHz)",
            "",
            (
                f"- Intended frequency: `{f_ghz:g} GHz` (nominal period `{t_nom_ps:g} ps`; column `{th['column']}`, provisional thresholds: "
                f"lock time <= `{lim_str}`, phase/spacing tolerance <= `{100 * th['tol']:g} %` of period, "
                f"`vcpp <= {dllbench.VC_PP_MAX * 1e3:g} mV`, rail margin `>= {dllbench.RAIL_MARGIN * 1e3:g} mV`, "
                f"`{dllbench.SAMPLE_STEP}`-cycle lock-time sample resolution)"
            ),
            "",
            "| metric | count | notes |",
            "|---|---|---|",
            f"| Declared PVT corners | {s['declared_corners']} | full cross product from `{inp['corners_path']}` |",
            f"| Declared corners with any record | {s['corners_with_any_record']} | {s['corners_with_any_record']}/{s['declared_corners']} ({s['total_rows']} total table rows) |",
            f"| Row 7 deadline misses | {s['lock_deadline_missed']} | acquired lock after the provisional deadline |",
            f"| Locked with measured-period spacing error (`{STATUS_LOCKED_WITH_SPACING}`) | {s[STATUS_LOCKED_WITH_SPACING]} | compatible lock + phase + >=2 monotonic `te_*` + all 8 `sp0..sp7` |",
            f"| Locked, provisional spacing pass (<= {100 * th['tol']:g} % of T_meas) | {s['locked_spacing_pass_provisional']} | provisional threshold |",
            f"| Locked, provisional spacing fail (> {100 * th['tol']:g} % of T_meas) | {s['locked_spacing_fail_provisional']} | provisional threshold |",
            f"| Locked, missing phase bench evidence (`{STATUS_LOCKED_MISSING_PHASE}`) | {s[STATUS_LOCKED_MISSING_PHASE]} | lock-time locked, no paired phase record |",
            f"| Locked, missing phase measurements (`{STATUS_LOCKED_MISSING_PHASE_MEAS}`) | {s[STATUS_LOCKED_MISSING_PHASE_MEAS]} | phase lock predicate readings or raw spacing intervals unavailable |",
            f"| Locked, missing measured period (`{STATUS_LOCKED_MISSING_PERIOD}`) | {s[STATUS_LOCKED_MISSING_PERIOD]} | compatible lock+phase locked, <2 valid `te_*` timestamps |",
            f"| Attempted acquisition failure (`{STATUS_NO_LOCK}`) | {s[STATUS_NO_LOCK]} | counted once per row when either bench measures failure, including rows with a companion fault or missing record |",
            f"| Missing lock evidence (`{STATUS_MISSING_LOCK}`) | {s[STATUS_MISSING_LOCK]} | phase record without paired lock-time evidence |",
            f"| Incomplete lock evidence (`{STATUS_INCOMPLETE_LOCK}`) | {s[STATUS_INCOMPLETE_LOCK]} | lock-time record lacks predicate or timing measurements |",
            f"| Harness / simulator fault (`{STATUS_HARNESS_FAULT}`) | {s[STATUS_HARNESS_FAULT]} | errored corner, batch fault, error diagnostic, or axis fault |",
            f"| Request-level simulator fault (`request_faults`) | {s['request_faults']} | whole-request error envelope without corner records |",
            f"| Untested (`{STATUS_MISSING_BOTH}`) | {s[STATUS_MISSING_BOTH]} | no lock-time or phase record at this corner and frequency |",
        ]

        if fr["compatibility_mismatches"]:
            lines += ["", "Compatibility mismatches (not combined):", ""]
            lines += [f"- {m}" for m in fr["compatibility_mismatches"]]

        lines += [
            "",
            f"## Per-corner lock and phase table ({f_ghz:g} GHz)",
            "",
            (
                "Units: frequency in `GHz`, supply `Vdd` in `V`, temperature in `C`, lock time in `ns`, "
                "measured period `T_meas` in `ps`, tap-N delay `d8` in `ps`, `vc pp` in `mV`, "
                "worst spacing error in `% of T_meas` (shown only for locked samples with compatible `te_*` and all 8 `sp0..sp7`)."
            ),
            "",
            "Each attempt retains its source. When a matching corner, state and DUT have retries, the report pairs unique lock-time and phase records from the same run stamp. Unmatched attempts have their own rows.",
            "",
            "| freq (GHz) | corner (process / Vdd / temp) | start state | coverage status | lock status | lock time (ns) | T_meas (ps) | lock detail | phase status | worst spacing err (% of T_meas) | provisional spacing grade | row 7 deadline (provisional) | design revision (as-run) | source paths |",
            "|---|---|---|---|---|---|---|---|---|---|---|---|---|---|",
        ]
        for row in fr["rows"]:
            state = row["start_state"] or "-"
            if row["start_state_aliases"]:
                state += " (also covers " + ", ".join(row["start_state_aliases"]) + ")"
            lstat = row["lock_status"]
            if row["reduced_set"] and lstat != "missing":
                lstat = f"{lstat} (reduced_set)"
            lt_str = (
                "-" if row["lock_time_s"] is None else f"{row['lock_time_s'] * 1e9:.1f}"
            )
            tm_str = (
                "-"
                if row["measured_period_s"] is None
                else f"{row['measured_period_s'] * 1e12:.2f}"
            )
            sp_str = (
                "-"
                if row["spacing_error_frac"] is None
                else f"{100.0 * row['spacing_error_frac']:.2f} %"
            )
            lines.append(
                f"| {row['freq_hz'] / 1e9:g} | {_format_corner(row['corner'])} | {state} | "
                f"{row['coverage_status']} | {lstat} | {lt_str} | {tm_str} | {_fmt_lock_detail(row)} | "
                f"{_fmt_phase_status(row)} | {sp_str} | {_fmt_provisional_grade(row)} | "
                f"{row['lock_deadline_status'] or '-'} | {row['design_revision_label']} | {_fmt_sources(row)} |"
            )

    if inp["input_problems"]:
        lines += ["", "## Input problems", ""] + [
            f"- {p}" for p in inp["input_problems"]
        ]

    if inp["skipped_runs"]:
        lines += ["", "## Skipped runs", ""] + [f"- {s}" for s in inp["skipped_runs"]]

    if inp["simulator_notices"]:
        lines += ["", "## Simulator notices (non-fatal)", ""] + [
            f"- {n}" for n in inp["simulator_notices"]
        ]

    lines += ["", "## Remaining gaps before T1 item 8", ""] + [
        f"- {g}" for g in report["remaining_gaps"]
    ]
    return "\n".join(lines) + "\n"


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument(
        "--root",
        default=ROOT,
        help="repository root (default: checkout containing this script)",
    )
    ap.add_argument(
        "--bench-rows",
        help="path to bench-rows.json (default: <root>/sim/bench-rows.json)",
    )
    ap.add_argument(
        "--corners",
        help="path to corners.json (default: row 9 artifact from bench-rows.json)",
    )
    ap.add_argument("--dut", help="target DUT name (default: dut from bench-rows.json)")
    ap.add_argument(
        "--freq-hz",
        type=float,
        action="append",
        help="intended frequency in Hz (repeatable; default: 1e9)",
    )
    ap.add_argument(
        "--tol",
        type=float,
        help="provisional phase/spacing tolerance as a fraction of T",
    )
    ap.add_argument(
        "--format",
        choices=("markdown", "json"),
        default="markdown",
        help="output format (default: markdown)",
    )
    ap.add_argument("-o", "--out", help="write output to PATH instead of stdout")
    args = ap.parse_args(argv)

    try:
        report = build_coverage(
            args.root,
            bench_rows_path=args.bench_rows,
            corners_path=args.corners,
            freqs_hz=args.freq_hz,
            tol_override=args.tol,
            dut_override=args.dut,
        )
        if args.format == "json":
            output = json.dumps(report, indent=2) + "\n"
        else:
            output = render_markdown(report)
        if args.out:
            parent = os.path.dirname(os.path.abspath(args.out))
            if parent:
                os.makedirs(parent, exist_ok=True)
            with open(args.out, "w", encoding="utf-8") as fh:
                fh.write(output)
        else:
            sys.stdout.write(output)
    except (
        CoverageError,
        gridspec.GridError,
        dllbench.BenchError,
        OSError,
        KeyError,
        json.JSONDecodeError,
    ) as exc:
        print(f"coverage_report: FAIL -- {exc}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
