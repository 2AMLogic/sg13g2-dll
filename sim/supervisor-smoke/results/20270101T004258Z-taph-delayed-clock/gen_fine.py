#!/usr/bin/env python3
"""Stage the #511 mismatch run and the 1 ps nominal refinements.

The source leads were chosen from the 5 ps nominal grid (out/setup_ss and
out/setup_tt). Run: python3 -I gen_fine.py (writes requests/ beside this file).
"""

import json

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import gen  # noqa: E402

T_REFD = {"name": "t_refd_r2", "spice": ".meas tran t_refd_r2 when v(xwin.refd)=v(half) rise=2", "unit": "s"}


def ns(values_ps):
    return [round(ps / 1000, 6) for ps in values_ps]


def base():
    request = json.loads((gen.SETUP / "requests/setup_tapbuf_ss_fine.request.json").read_text())
    request["measurements"] = [m for m in request["measurements"] if m["name"] != "t_bup_r"] + [T_REFD]
    return request


# Last stale-high source lead (ps) of the 5 ps grid, per corner.
LAST_HIGH_PS = {"ss": 150, "tt": 100, "ff": 65, "sf": 110}


def main():
    # 1 ps steps inside each 5 ps nominal bracket.
    for corner, last in LAST_HIGH_PS.items():
        gen.write_request(f"fine_{corner}", base(), f"#511 falling-TAPH setup, {corner}, 1 ps source steps.",
                          "setup_tapbuf.spice", corner, 30, "VLEAD", ns(range(last + 1, last + 5)))

    # Mismatch: 3 ps steps across the ss nominal bracket (source 150-155 ps,
    # pin lead -15 to -10 ps), and source leads near the 100 ps pin lead,
    # including the 265 ps source point shared with the archived runs.
    request = base()
    request["monte_carlo"] = {"n": 32, "seed": 20261211, "vary": "mismatch", "seed_scope": "shared"}
    leads = ns([*range(134, 177, 3), 255, 260, 262, 265])
    gen.write_request("mc_ss", request, "#511 ss MOS mismatch, 32 shared draws, seed 20261211.",
                      "setup_tapbuf.spice", "ss", 30, "VLEAD", leads, mc=True)
    request = json.loads((gen.HERE / "requests/mc_ss.request.json").read_text())
    request["batch"] = {"max_units_per_job": 320, "max_concurrent_jobs": 2, "capacity_wait_s": 600}
    (gen.HERE / "requests/mc_ss.request.json").write_text(json.dumps(request, indent=2) + "\n")


if __name__ == "__main__":
    main()
