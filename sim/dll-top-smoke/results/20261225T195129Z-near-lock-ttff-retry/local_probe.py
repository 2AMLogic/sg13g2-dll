"""Build a one-unit local transient-OP probe request from a generated request.

Usage: python3 -I local_probe.py SRC_REQUEST DST_REQUEST UNIT_INDEX TSTOP_S ['{"ngspice": "options"}']

A probe keeps the generated deck, models, corner and start-state sources, runs
one unit for a short TSTOP (2e-08 in the records) and caps ngspice at two
threads. It is a debug aid for choosing retry settings, never a graded result.
Set PROBE_WAVES=1 to keep the request's saved waveform vectors.
"""

import json
import os
import sys
from pathlib import Path

src, dst, unit_index, tstop = sys.argv[1], sys.argv[2], int(sys.argv[3]), sys.argv[4]
opts = json.loads(sys.argv[5]) if len(sys.argv) > 5 else {}
r = json.loads(Path(src).read_text())
r["corners"]["units"] = [r["corners"]["units"][unit_index]]
r["netlist"] = str((Path(src).parent / r["netlist"]).resolve())
r["analysis"]["args"] = f"5e-12 {tstop} 0 2e-11"
waves = os.environ.get("PROBE_WAVES") == "1"
r["options"]["waveforms"] = waves
if not waves:
    r["options"].pop("save_vectors", None)
r["options"]["keep_artifacts"] = True
r["options"]["timeout_s"] = 300
r["options"]["ngspice_init"] = ["set num_threads=2"]
r.pop("batch", None)
if opts:
    r["options"]["ngspice_options"] = opts
r["_comment"] = [
    "Local single-unit transient-OP probe; a debug aid, not a graded result.",
    *r["_comment"],
]
Path(dst).parent.mkdir(parents=True, exist_ok=True)
Path(dst).write_text(json.dumps(r, indent=2) + "\n")
print(r["corners"]["units"][0]["process"]["name"], r["corners"]["units"][0]["supply_v"],
      r["options"].get("ngspice_options"))
