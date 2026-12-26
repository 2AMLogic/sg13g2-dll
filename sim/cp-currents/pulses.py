"""Construct the decision 0025 pulse stimulus and its matching measurement windows."""
import argparse
import json
from pathlib import Path

WIDTHS_PS = (88, 131, 200, 208, 300, 500)
LOCK_WIDTHS_PS = WIDTHS_PS[:4]
EDGE_PS = 80
CHARGE_FROM_NS, CHARGE_TO_NS = -1, 4
LATE_TO_NS = 17
ISOLATED_MEASUREMENTS = (
    ("q", "integ", CHARGE_FROM_NS, CHARGE_TO_NS, "C"),
    ("qtail", "integ", CHARGE_TO_NS, LATE_TO_NS, "C"),
    ("min", "min", CHARGE_TO_NS, LATE_TO_NS, "A"),
    ("max", "max", CHARGE_TO_NS, LATE_TO_NS, "A"),
)
PHASE_BUDGET_PS = 20
OFFSETS_PS = {"dn": -PHASE_BUDGET_PS, "equal": 0, "up": PHASE_BUDGET_PS}
TRAIN_START_NS = 620
TRAIN_CYCLES = 64
SAMPLED_CYCLES = (32, 61, 62, 63, 64)


def pulses():
    """Isolated events for the excess-charge and late-current windows."""
    start_ns = 160
    for width in WIDTHS_PS:
        legs = ("up", "dn", "both") if width in LOCK_WIDTHS_PS else ("up", "dn")
        for leg in legs:
            yield leg, width, start_ns
            start_ns += 20


def pulse_points(start_ps, width_ps):
    """A normalized PWL pulse with the given half-amplitude width."""
    fall_ps = start_ps + width_ps
    return f"{start_ps}p 0 {start_ps + EDGE_PS}p 1 {fall_ps}p 1 {fall_ps + EDGE_PS}p 0"


def add_periodic_trains(waveforms, measurements):
    """Drive each overlap and offset for 64 cycles. Return the end time in ns."""
    start_ns = TRAIN_START_NS
    for width in LOCK_WIDTHS_PS:
        for extension, offset in OFFSETS_PS.items():
            for cycle in range(1, TRAIN_CYCLES + 1):
                # The shorter pulse rises 100 ps into the period. Both fall
                # together, including when the other leg starts 20 ps earlier.
                rise_ps = start_ns * 1000 + 100
                for pin, advance in (("up", max(offset, 0)), ("dn", max(-offset, 0))):
                    waveforms[pin].append(pulse_points(rise_ps - advance, width + advance))
                if cycle in SAMPLED_CYCLES:
                    name = f"qcycle_{width}_{extension}_{cycle}"
                    card = f".meas tran {name} integ i(Vo) from={start_ns}n to={start_ns + 1}n"
                    measurements.append({"name": name, "spice": card, "unit": "C"})
                start_ns += 1
    return start_ns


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
        points = pulse_points(start * 1000, width)
        for pin, waveform in waveforms.items():
            if leg in (pin, "both"):
                waveform.append(points)
        for metric, op, begin, end, unit in ISOLATED_MEASUREMENTS:
            name = f"{metric}_{leg}_{width}"
            card = f".meas tran {name} {op} i(Vo) from={start + begin}n to={start + end}n"
            spec["measurements"].append({"name": name, "spice": card, "unit": unit})
    stop_ns = add_periodic_trains(waveforms, spec["measurements"])
    spec["analysis"]["args"] = spec["analysis"]["args"].replace("@TRAIN_END@", f"{stop_ns}n")
    for pin, points in waveforms.items():
        points.append(f"{stop_ns}n 0")
        body += f"Vshort_{pin} short_{pin} 0 PWL(" + "\n+ ".join(points) + ")\n"
    deck.write_text(body)
    request.write_text(json.dumps(spec, indent=2) + "\n")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("out", type=Path)
    parser.add_argument("--up-open", action="store_true")
    args = parser.parse_args()
    prepare(args.out, args.up_open)
