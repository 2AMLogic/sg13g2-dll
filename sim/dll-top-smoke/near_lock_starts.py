"""Build reduced-corner row-8 start-state requests with acquisition traces."""

import argparse
import hashlib
import json
import sys
import tempfile
from pathlib import Path

SIM = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(SIM / "harness"))
import dllbench

# Retain the launch and every tap so a lost edge at start-up can be
# identified before interpreting tap-N phase modulo a period.
# klt also saves the vectors referenced by the row's measurements.
SAVE_VECTORS = [
    "v(inn)",
    "v(enn)",
    "v(vc)",
    "v(lockn)",
    "v(xdut.xdut.rst)",
    "v(xdut.xdut.xsup.over)",
    "v(xdut.xdut.xsup.pt)",
    *(f"v(tn{i})" for i in range(9)),
    "v(icseen)",
    "v(vrh)",
]


def build(out, osdi, processes=("mos_ss",), *, endpoints=False):
    # Keep the row bench's preset values, aliases, late-clock window, limits,
    # and per-unit runtime budget. Build through the harness's reduced-set path
    # so the manifest says `reduced_set` and the checker counts the selected
    # corners per named start. Both endpoints use the 1 GHz target column.
    config = json.loads((SIM / "false-lock/bench.json").read_text())
    if endpoints:
        config["reduced_freq_scales"] = [0.8, 1.2]
    config["reduced_states"] = list(dllbench.STATES)
    spec = json.loads((SIM / "corners.json").read_text())
    corners = spec["reduced_set"]["corners"]
    selected = [c for c in corners if c["process"] in processes]
    for process in processes:
        if sum(c["process"] == process for c in selected) != 1:
            raise SystemExit(
                f"sim/corners.json: reduced_set needs exactly one {process}"
            )
    spec["reduced_set"]["corners"] = selected
    with tempfile.TemporaryDirectory() as tempdir:
        temp = Path(tempdir)
        (temp / "bench.json").write_text(json.dumps(config))
        corner_file = temp / "corners.json"
        corner_file.write_text(json.dumps(spec))
        dllbench.build(
            str(temp),
            str(out),
            str(SIM / "dut/dll_top.json"),
            1e9,
            0.02,
            5.0,
            str(osdi.resolve()),
            corners=str(corner_file),
            reduced=True,
            save_vectors=SAVE_VECTORS,
        )
    if endpoints:
        # The endpoint reducer holds the staged DUT and every report to this.
        path = Path(out) / "manifest.json"
        manifest = json.loads(path.read_text())
        dut = Path(out) / "decks/dut/dll_top.spice"
        manifest["staged_dut_sha256"] = hashlib.sha256(dut.read_bytes()).hexdigest()
        path.write_text(json.dumps(manifest, indent=2) + "\n")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "out", type=Path, help="new directory for the canonical row bench"
    )
    parser.add_argument("osdi", type=Path, help="installed SG13G2 OSDI directory")
    parser.add_argument(
        "--process",
        nargs="+",
        choices=("mos_ss", "mos_tt", "mos_ff"),
        default=["mos_ss"],
        help="reduced-set MOS sections to run (default: mos_ss)",
    )
    parser.add_argument(
        "--endpoints", action="store_true", help="run the 0.8 and 1.2 GHz endpoints of the target column"
    )
    args = parser.parse_args()
    build(args.out, args.osdi, args.process, endpoints=args.endpoints)
