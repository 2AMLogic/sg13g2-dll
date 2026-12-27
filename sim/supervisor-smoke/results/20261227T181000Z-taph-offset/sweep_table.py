"""Render the settled table of the #477 TAPH-offset sweep from its envelopes.

Usage: python3 -I sweep_table.py sweep-tt.envelope.json sweep-ff.envelope.json

H means the minimum over the two-cycle window exceeds half the corner's
supply; L means the maximum is below it. Values are volts.
"""

import json
import re
import sys
from pathlib import Path

NAME = re.compile(r"^o(\d+)_d(\d+)_")

HERE = Path(__file__).resolve().parent
NODES = (("b_up", "bup"), ("a_up", "aup"), ("a_dn_n", "adnn"), ("OVER", "over"), ("set", "set"), ("RST", "rst"))


def main(paths):
    rows = []
    for path in paths:
        env = json.loads(Path(path).read_text())
        for corner in env["corners"]:
            vdd = corner["supply_v"]["Vdd"]
            vdd = vdd[0] if isinstance(vdd, list) else vdd
            half = vdd / 2
            vals = {m["name"]: m["value"] for m in corner["measurements"]}
            points = sorted({(int(m.group(1)), int(m.group(2))) for m in (NAME.match(n) for n in vals) if m})
            for offset, d in points:
                name = f"o{offset}_d{d}"
                cells = []
                for _, key in NODES:
                    lo, hi = vals.get(f"{name}_{key}_min"), vals.get(f"{name}_{key}_max")
                    if lo is None or hi is None:
                        cells.append("-")
                    elif lo > half:
                        cells.append("H")
                    elif hi < half:
                        cells.append("L")
                    else:
                        cells.append(f"{lo:.3f}-{hi:.3f}")
                rows.append((corner["process"], vdd, corner["temperature_c"], offset, d, cells, vals.get(f"{name}_rst_min"), vals.get(f"{name}_rst_max")))
    rows.sort(key=lambda r: (r[0], r[3], r[4]))
    print("| Corner | TAPH offset (ps) | d/T | b_up | a_up | a_dn_n | OVER | set | RST | RST min (V) | RST max (V) |")
    print("|---|---:|---:|:---:|:---:|:---:|:---:|:---:|:---:|---:|---:|")
    for process, vdd, temp, offset, d, cells, rmin, rmax in rows:
        rst = cells.pop()
        print(
            f"| {process} / {vdd:g} V / {temp} °C | {offset} | {d / 1000:.3f} | "
            + " | ".join(cells)
            + f" | {rst} | {'-' if rmin is None else f'{rmin:.5f}'} | {'-' if rmax is None else f'{rmax:.5f}'} |"
        )


if __name__ == "__main__":
    main(sys.argv[1:])
