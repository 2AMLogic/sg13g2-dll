"""Bracket the ss setup threshold per draw, optionally adding same-seed batch reports."""

import argparse
from collections import Counter, defaultdict
from decimal import Decimal
import json
import math
from pathlib import Path
import statistics
import sys

HERE = Path(__file__).resolve().parent
ARCHIVE = HERE / "setup_tapbuf_ss_mc.envelope.json/report.json"
sys.path.insert(0, str(HERE.parents[2] / "harness"))
import evidence

TARGET_PS = 100


def observation(unit):
    """Return the pin lead and capture outcome for one completed transient."""
    if unit["engine_exit_code"] != 0 or unit["engine_killed_by_signal"]:
        raise ValueError(f"{unit['corner_id']}: transient did not complete")
    expected_error = False
    for diagnostic in unit["diagnostics"]:
        if diagnostic["severity"] in ("info", "warning"):
            continue
        # In the archived run t_bup_r can be absent when capture is low.
        if (diagnostic["code"] == "measurement"
                and "measurement 't_bup_r' produced no value" in diagnostic["message"]):
            expected_error = True
            continue
        raise ValueError(f"{unit['corner_id']}: {diagnostic['message']}")
    # Any grade but pass disqualifies the readings, however finite they are.
    status = unit["status"]
    if status != "pass" and not (status == "error" and expected_error):
        raise ValueError(f"{unit['corner_id']}: unit graded {status}")
    readings = {m["name"]: m["value"] for m in unit["measurements"] if m["status"] == "pass"}
    for name in ("t_ref_r2", "t_taph_f", "bup_end"):
        if readings.get(name) is None or not math.isfinite(readings[name]):
            raise ValueError(f"{unit['corner_id']}: missing or invalid {name}")
    # Subtract the reported decimals exactly so float roundoff cannot break a tie.
    pin_ps = (Decimal(str(readings["t_ref_r2"])) - Decimal(str(readings["t_taph_f"]))) * 10**12
    captured_low = readings["bup_end"] < 0.54
    if status == "error" and not captured_low:
        raise ValueError(f"{unit['corner_id']}: t_bup_r missing although b_up is high")
    return pin_ps, captured_low


def read_draws(paths):
    """Return pooled pin observations and the builds without an archive replay."""
    draws = defaultdict(dict)
    seeds = {}
    archive_identity = None
    archive_sources = None
    sources_by_build = defaultdict(set)
    for path in paths:
        report = json.loads(path.read_text())
        problems, _ = evidence.check_mc_samples(str(path), report)
        if problems:
            raise ValueError("\n".join(problems))
        env = report["environment"]
        if evidence.mc_facts(report) != {"n": 32, "seed": 20261211, "seed_scope": "shared", "vary": "mismatch"}:
            raise ValueError(f"{path}: expected the original 32 shared mismatch draws")
        if env["backend"]["resolved"] != "batch":
            raise ValueError(f"{path}: expected a collected batch report")
        identity = (env["netlist_sha256"], env["engine_version"],
                    {m["name"]: m["sha256"] for m in env["staged_model_inputs"]})
        if archive_identity is None:
            archive_identity = identity
        if identity != archive_identity:
            raise ValueError(f"{path}: deck, engine or staged models differ from the archive")

        build = env.get("engine_build") or {}
        binary_sha = build.get("binary_sha256")
        if build.get("binary_kind") == "launcher":
            binary_sha = build.get("launcher_target_sha256")
        if not binary_sha:
            raise ValueError(f"{path}: missing worker ngspice binary SHA-256")

        indices = defaultdict(set)
        for unit in report["corners"]:
            sample = unit["monte_carlo"]
            index = sample["sample_index"]
            seed = tuple(sample[k] for k in ("seed", "process_seed", "mismatch_seed"))
            if sample["seed_scope"] != "shared" or seed != seeds.setdefault(index, seed):
                raise ValueError(f"{path}: different seed for draw {index}")
            supply = unit["supply_v"]
            if (unit["process"], supply["Vdd"], unit["temperature_c"]) != ("mos_ss_mismatch", 1.08, 125):
                raise ValueError(f"{path}: unexpected PVT for draw {index}")
            source = supply["VLEAD"]
            indices[source].add(index)
            point = observation(unit)
            if draws[index].setdefault(source, point) != point:
                raise ValueError(f"{path}: pin lead or capture changed for draw {index} at VLEAD={source}")
        if not indices or any(group != set(range(32)) for group in indices.values()):
            raise ValueError(f"{path}: expected draw indices 0 to 31 at every source lead")
        if archive_sources is None:
            archive_sources = set(indices)
        sources_by_build[binary_sha].update(indices)

    # Each shared lead has all 32 draws, and their pin leads and capture have
    # already been compared above. A build can supply its replay in a separate shard.
    missing_replays = [build for build, sources in sources_by_build.items()
                       if archive_sources.isdisjoint(sources)]
    return {index: list(points.values()) for index, points in draws.items()}, missing_replays


def bracket(points):
    last_fail = max(lead for lead, captured in points if not captured)
    first_pass = min(lead for lead, captured in points if captured)
    if last_fail >= first_pass:
        raise ValueError(f"non-monotonic capture: fail at {last_fail} ps, pass at {first_pass} ps")
    # A rounded crossing at the target can lie on either side of it.
    if last_fail > TARGET_PS:
        return last_fail, first_pass, "fail"
    if first_pass < TARGET_PS:
        return last_fail, first_pass, "pass"
    return last_fail, first_pass, "unresolved"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("refinements", type=Path, nargs="*", help="additional collected mismatch report(s)")
    args = parser.parse_args()
    draws, missing_replays = read_draws([ARCHIVE, *args.refinements])
    count_label = "At"
    if missing_replays:
        builds = ", ".join(build[:12] for build in missing_replays)
        print(f"Cross-build replay unverified: worker ngspice build(s) {builds} "
              "share no source lead with the original grid.")
        count_label = "Provisional pooled result at"
    counts = Counter()
    widths = []
    passing = []
    print("draw  last fail (ps)  first pass (ps)  at 100 ps")
    for index, points in sorted(draws.items()):
        last_fail, first_pass, result = bracket(points)
        print(f"{index:4}  {last_fail:14.2f}  {first_pass:15.2f}  {result}")
        counts[result] += 1
        widths.append(first_pass - last_fail)
        passing.append(first_pass)
    print(f"{count_label} 100 ps ({len(draws)} draws): {counts['fail']} fail, {counts['pass']} pass, "
          f"{counts['unresolved']} unresolved")
    print(f"Per-draw bracket width: {min(widths):.2f} to {max(widths):.2f} ps")
    print(f"Smallest passing pin lead (ps): min {min(passing):.1f}, median {statistics.median(passing):.1f}, "
          f"max {max(passing):.1f}, mean {statistics.mean(passing):.1f}, sample sigma {statistics.stdev(passing):.1f}")


if __name__ == "__main__":
    main()
