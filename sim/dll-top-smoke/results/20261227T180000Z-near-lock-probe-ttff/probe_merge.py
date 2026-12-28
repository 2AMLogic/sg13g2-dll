"""Merge the per-unit probe traces, only if every unit in the manifest is there.

Usage: python3 -I probe_merge.py RESULT_DIR

Reads RESULT_DIR/manifest.json and RESULT_DIR/<tag>.trace.json for each probe
in it, and writes RESULT_DIR/probe_trace.json. A missing, empty or wrong-unit
trace is an error and nothing is written.
"""

import json
import sys
from pathlib import Path


def unit_name(probe):
    """The collected unit directory name of a manifest probe entry."""
    supply = "_".join(
        f"{key}{'n' if value < 0 else ''}{abs(value):.3f}".replace(".", "p")
        for key, value in sorted(probe["supply_v"].items())
    )
    temperature = probe["temperature_c"]
    return f"{probe['process']}_{supply}V_{'n' if temperature < 0 else ''}{abs(temperature)}C"


def merge(result):
    result = Path(result)
    merged = {}
    for probe in json.loads((result / "manifest.json").read_text())["probes"]:
        path = result / f"{probe['tag']}.trace.json"
        if not path.is_file() or not path.stat().st_size:
            raise SystemExit(f"{path}: missing or empty trace")
        trace = json.loads(path.read_text())
        expected = unit_name(probe)
        if list(trace) != [expected]:
            raise SystemExit(f"{path}: expected unit {expected}, found {list(trace)}")
        merged[expected] = trace[expected]
    return merged


if __name__ == "__main__":
    if len(sys.argv) != 2:
        raise SystemExit(__doc__)
    merged = merge(sys.argv[1])
    (Path(sys.argv[1]) / "probe_trace.json").write_text(json.dumps(merged, indent=1) + "\n")
