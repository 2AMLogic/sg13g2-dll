#!/usr/bin/env python3
"""Sensor-only tables for an incomplete paired bypass run (#557): the two nominal slew sweeps.

Usage, from the repository root:
    python3 -I <run>/partial/sensor_preview.py <run> <new output json>

Runs assert_probe's per-envelope checks (check_results, check_duration, check_simulated) and
sensor_corner on each side's sensor envelope. check_identity needs the loop envelope as well
and is not run here. The candidate's TRACK is held low in these decks.
"""
import json
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[5] if "results" in Path(__file__).resolve().parts else Path.cwd()
sys.path.insert(0, str(REPO / "sim/lock-assert"))
sys.path.insert(0, str(REPO / "sim/harness"))
import assert_probe as probe  # noqa: E402

run = Path(sys.argv[1])
result = {"issue": 557, "note": "SIMULATED, never measured. Sensor alone, nominal slews, TRACK low on the candidate. "
                                "Sensor envelopes only: evaluate's check_identity was not run (no complete loop envelope).",
          "sides": {}}
for variant in ("control", "bypass"):
    d = run / variant / "sensor"
    request = probe.evidence.load(str(d / "requests/slew.request.json"))
    env = json.loads((d / "slew.envelope.json").read_text())
    probe.check_results("sensor/slew", env, request)
    probe.check_duration("sensor/slew", env, request, probe.SENSOR_STOP, probe._ns(probe.SENSOR_STOP), [probe.end_card()])
    probe.check_simulated("sensor/slew", env, (d / "decks/slew.spice").read_bytes())
    sensor = [probe.sensor_corner(c) for c in env["corners"]]
    result["sides"][variant] = {"deck_sha256": probe._sha((d / "decks/slew.spice").read_bytes()), "sensor": sensor}
    lines = probe.tables({"loop": [], "sensor": sensor})
    start = next(i for i, line in enumerate(lines) if line.startswith("### Sensor alone"))
    print(f"#### {variant}\n")
    print("\n".join(line.replace("### Sensor alone", "##### Sensor alone") for line in lines[start:]))
    print()
with open(sys.argv[2], "x") as fh:
    json.dump(result, fh, indent=1)
    fh.write("\n")
