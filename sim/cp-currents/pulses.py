"""Construct the decision 0025 pulse stimulus and its matching measurement windows."""
import argparse
import json
from pathlib import Path

WIDTHS_PS = (88, 131, 200, 208, 300, 500)
LOCK_WIDTHS_PS = WIDTHS_PS[:4]
EDGE_PS = 80
CHARGE_FROM_NS, CHARGE_TO_NS = -1, 4
LATE_TO_NS = 17


def pulses():
    start_ns = 160
    for width in WIDTHS_PS:
        legs = ("up", "dn", "both") if width in LOCK_WIDTHS_PS else ("up", "dn")
        for leg in legs:
            yield leg, width, start_ns
            start_ns += 20


def prepare(out, up_open=False):
    deck = out / "decks/cp_bench.spice"
    request = out / "requests/cp.base.request.json"
    spec = json.loads(request.read_text())
    body = deck.read_text()
    if up_open:
        # Remove the sourcing leg only in the staged copy. Guard against a renamed DUT.
        legs = [line for line in body.splitlines()
                if line.split()[:1] == ["XLEGP"] and line.split()[-1] == "cp_leg_p"]
        if len(legs) != 1:
            raise ValueError("expected exactly one XLEGP instance of cp_leg_p")
        body = body.replace(legs[0] + "\n", "* UP-open control: removed " + legs[0] + "\n")

    # Native PWL sources establish breakpoints at every edge. The B sources in the
    # bench scale the normalized waveforms by the corner's own supply.
    waveforms = {leg: ["0 0"] for leg in ("up", "dn")}
    for leg, width, start in pulses():
        t = start * 1000
        points = f"{t}p 0 {t + EDGE_PS}p 1 {t + width}p 1 {t + width + EDGE_PS}p 0"
        for pin, waveform in waveforms.items():
            if leg in (pin, "both"):
                waveform.append(points)
        for metric, op, begin, end, unit in (
            ("q", "integ", CHARGE_FROM_NS, CHARGE_TO_NS, "C"),
            ("min", "min", CHARGE_TO_NS, LATE_TO_NS, "A"),
            ("max", "max", CHARGE_TO_NS, LATE_TO_NS, "A"),
        ):
            name = f"{metric}_{leg}_{width}"
            card = f".meas tran {name} {op} i(Vo) from={start + begin}n to={start + end}n"
            spec["measurements"].append({"name": name, "spice": card, "unit": unit})
    for pin, points in waveforms.items():
        points.append("580n 0")
        body += f"Vshort_{pin} short_{pin} 0 PWL(" + "\n+ ".join(points) + ")\n"
    deck.write_text(body)
    request.write_text(json.dumps(spec, indent=2) + "\n")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("out", type=Path)
    parser.add_argument("--up-open", action="store_true")
    args = parser.parse_args()
    prepare(args.out, args.up_open)
