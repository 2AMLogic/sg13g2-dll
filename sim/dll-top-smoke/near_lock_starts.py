"""Build 1 GHz reduced-corner row-8 start-state requests with acquisition traces."""

import argparse
import json
import sys
import tempfile
from pathlib import Path

SIM = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(SIM / "harness"))
import dllbench


def build(out, osdi, processes=("mos_ss",)):
    # Keep the row bench's preset values, aliases, late-clock window, limits,
    # and per-unit runtime budget. Build through the harness's reduced-set path
    # so the manifest says `reduced_set` and the checker counts the selected
    # corners per named start. Keep all nine named starts at 1 GHz.
    config = json.loads((SIM / "false-lock/bench.json").read_text())
    config["freq_scales"] = [1.0]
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
        )

    # Retain the launch and every tap so a lost edge at start-up can be
    # identified before interpreting tap-N phase modulo a period.
    for path in sorted((out / "requests").glob("*.json")):
        request = json.loads(path.read_text())
        # klt adds the vectors referenced by the row's measurements.
        nodes = [
            "inn",
            "enn",
            "vc",
            "lockn",
            "xdut.xdut.rst",
            "xdut.xdut.xsup.over",
            "xdut.xdut.xsup.pt",
            *(f"tn{i}" for i in range(9)),
        ]
        request["options"].update(
            waveforms=True, save_vectors=[f"v({n})" for n in nodes]
        )
        path.write_text(json.dumps(request, indent=2) + "\n")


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
    args = parser.parse_args()
    build(args.out, args.osdi, args.process)
