"""Stage the ss near-lock transient. Run klt sim on the emitted request."""

import argparse
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
ARCHIVE = HERE / "results/20261203T171313Z-near-lock"
# Delay of each launched REF edge, in ps. Densify around the 0.9 T failure.
DELAYS = [800, 820, *range(840, 961, 5), 980, 1000, 1800]
PERIODS = 10
NODES = {
    "bup": "xdut.xwin.b_up",
    "aup": "xdut.xwin.a_up",
    "adnn": "xdut.xwin.a_dn_n",
    "over": "xdut.over",
    "set": "xdut.set",
    "rst": "rst",
}


def tap_source(node, divisor):
    # Each output edge comes from one identifiable REF edge. In particular,
    # changing the delay cannot make a mux glitch between different clocks.
    lines = [f"V{node} {node} 0 PWL(0 0"]
    for index, delay in enumerate(DELAYS):
        for cycle in range(index * PERIODS, (index + 1) * PERIODS):
            t = 500 + cycle * 1000 + delay / divisor
            # Keep half-picosecond breakpoints even when the absolute time
            # in ps needs more than the six significant digits of default `:g`.
            lines.append(
                f"+ {t:.1f}p 0 {t + 30:.1f}p 1.08 {t + 500:.1f}p 1.08 {t + 530:.1f}p 0"
            )
    lines[-1] += ")"
    return "\n".join(lines)


def stage(out, osdi):
    out.mkdir(parents=True, exist_ok=False)
    (out / "decks").mkdir()
    (out / "requests").mkdir()
    export = (HERE.parents[1] / "design/netlist/supervisor.spice").read_text()
    deck = "\n".join(
        [
            "* #321. Same 1 GHz launch clock, bias, loads and EN as the #211 probe.",
            "Vdd vdd 0 1.08",
            "Vref ref 0 PULSE(0 1.08 0.5n 30p 30p 0.47n 1n)",
            tap_source("tapn", 1),
            tap_source("taph", 2),
            "Ven en 0 PWL(0 0 3n 0 3.1n 1.08)",
            "Vlp lp 0 0.6",
            "Rlp lp vctrl 20k",
            "Cl vctrl 0 0.05p",
            "XDUT ref tapn taph en vctrl refm rst vdd 0 supervisor",
            "Cm refm 0 4f",
        ]
    )
    (out / "decks/sweep.spice").write_text(export + "\n" + deck + "\n")
    request = json.loads((ARCHIVE / "requests/near-lock.json").read_text())
    request["_comment"] = [
        "#321 ordered phase sweep, one ss transient. No spec grades."
    ]
    request["netlist"] = "../decks/sweep.spice"
    request["options"]["osdi_preload"] = [
        str(osdi / Path(path).name) for path in request["options"]["osdi_preload"]
    ]
    request["analysis"]["args"] = f"2p {len(DELAYS) * PERIODS}n"
    request["options"]["timeout_s"] = 1800
    measurements = []

    def measure(name, expression, unit):
        measurements.append(
            {"name": name, "spice": f".meas tran {name} {expression}", "unit": unit}
        )

    for index, delay in enumerate(DELAYS):
        window = f"from={index * PERIODS + 7}n to={index * PERIODS + 9}n"
        for tag, node in NODES.items():
            for op in ("min", "max"):
                measure(f"{tag}_{delay}_{op}", f"{op} v({node}) {window}", "V")
    for tag in ("bup", "over", "set", "rst"):
        measure(f"first_{tag}", f"when v({NODES[tag]})=0.54 td=7n rise=1", "s")
    measure("pt_peak", f"max v(xdut.pt) from=7n to={len(DELAYS) * PERIODS - 1}n", "V")
    request["measurements"] = measurements
    (out / "requests/sweep.json").write_text(json.dumps(request, indent=2) + "\n")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("out", type=Path, help="new evidence directory")
    parser.add_argument("osdi", type=Path, help="installed SG13G2 OSDI directory")
    args = parser.parse_args()
    stage(args.out, args.osdi.resolve())
