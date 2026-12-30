"""Replay the DLL pump-pin waveforms into the exported CP and a bias control."""

import argparse
import csv
import gzip
import json
import math
import sys
from itertools import groupby, pairwise
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from rest_probe import PUMP_PINS, TOP, replace_once
from rest_trace import load, segment


def extract_pins(raw, ends_ns, warm_ns, path):
    if len(set(ends_ns)) != len(ends_ns) or warm_ns < 1:
        raise ValueError("expected distinct window ends and a positive warm-up")
    wave = load(raw)
    ts = wave["time"]
    nodes = [f"v({TOP}.{pin})" for pin in PUMP_PINS] + ["v(vc)"]
    if any((end - warm_ns - 4) * 1e-9 < ts[0] or end * 1e-9 > ts[-1] for end in ends_ns):
        raise ValueError("requested pump capture outside the saved waveform")
    pins = [wave[n] for n in nodes]
    with gzip.open(path, "wt", newline="") as f:
        writer = csv.writer(f, lineterminator="\n")
        writer.writerow(["end_ns", "time_s", *PUMP_PINS, "vc"])
        for end in ends_ns:
            begin = end - warm_ns - 4
            tr, _ = segment(ts, ts, begin * 1e-9, end * 1e-9)
            values = [segment(ts, pin, begin * 1e-9, end * 1e-9)[1] for pin in pins]
            writer.writerows((end, *row) for row in zip(tr, *values))


def build(pins, out, osdi, step_ps=1.0):
    """Each segment ends with four scored periods. Slew for 1 ns between segments."""
    if out.exists():
        raise FileExistsError(out)
    if not math.isfinite(step_ps) or step_ps <= 0:
        raise ValueError("expected a positive, finite transient step")
    with gzip.open(pins, "rt", newline="") as f:
        records = list(csv.DictReader(f))
    if not records:
        raise ValueError("empty pump pin capture")
    vertices = {pin: [] for pin in (*PUMP_PINS, "vc")}
    intervals = []
    seen = set()
    offset = 0.0
    for end, group in groupby(records, key=lambda row: int(row["end_ns"])):
        if end in seen:
            raise ValueError("noncontiguous pump window")
        seen.add(end)
        rows = list(group)
        times = [float(row["time_s"]) for row in rows]
        if any(b <= a for a, b in pairwise(times)):
            raise ValueError("non-increasing pump waveform time")
        if not math.isclose(times[-1], end * 1e-9, abs_tol=1e-15):
            raise ValueError("incomplete pump window")
        if times[-1] - times[0] <= 4e-9:
            raise ValueError("missing pump warm-up")
        for row, t in zip(rows, times):
            at = offset + (t - times[0])
            for pin, points in vertices.items():
                voltage = float(row[pin])
                if not math.isfinite(voltage) or not math.isfinite(at):
                    raise ValueError("nonfinite pump pin capture")
                points.append(f"+ {at:.15g} {voltage:.15g}")
        stop = offset + (times[-1] - times[0])
        intervals.append((end, stop))
        offset = stop + 1e-9

    # Expose both steering legs at their common output. The sum also includes
    # the dump buffer's input current, which is sensed by Vsum.
    cp = (HERE.parents[1] / "design/netlist/cp.spice").read_text()
    for leg, terminal in (("P", "UP UPB"), ("N", "DN DNB")):
        signal = f"{terminal} VOUT VDUMP"
        cp = replace_once(
            cp,
            f"{signal} {'VDD' if leg == 'P' else 'VSS'} cp_leg_{leg.lower()}",
            f"{terminal} out_{leg} VDUMP {'VDD' if leg == 'P' else 'VSS'} cp_leg_{leg.lower()}"
            f"\nVsense{leg} out_{leg} VOUT 0",
        )
    # In the tracking copy only, hold the steering legs' dump node at VOUT.
    # Its own dump buffer still sees VOUT and drives its original output load
    # inside cp_dumpbuf. Keep one definition of each shared child subcircuit.
    top, children = cp.split("\n.ends\n", 1)
    tracking = replace_once(top, ".subckt cp ", ".subckt cp_tracking ")
    tracking = replace_once(
        tracking,
        "IBP VDUMP VDD VSS cp_dumpbuf",
        "IBP buffer_out VDD VSS cp_dumpbuf\nEtrack VDUMP VSS VOUT VSS 1",
    )
    body = [
        "* Nominal ss CP driven by captured DLL voltages",
        top,
        ".ends",
        tracking,
        ".ends",
        children,
        "Vdd vdd 0 1.08",
    ]
    for pin, points in vertices.items():
        body += [f"V{pin} {pin} 0 PWL(", *points, "+ )"]

    measures = []
    for suffix, shift in (("observed", 0), ("lower", -0.12), ("tracking", 0)):
        cell = "cp_tracking" if suffix == "tracking" else "cp"
        body += [
            f"X{suffix} up dn ibp icp ibn icn out_{suffix} vdd 0 {cell}",
            f"Vsum_{suffix} out_{suffix} vc {shift}",
        ]
        for end, stop in intervals:
            if suffix == "observed":
                for node, vector in (("vc", "vc"), ("dump", "xobserved.vdump")):
                    name = f"avg_{end}_{node}"
                    measures.append(
                        {
                            "name": name,
                            "unit": "V",
                            "spice": f".meas tran {name} avg v({vector}) from={stop - 4e-9:.15g} to={stop:.15g}",
                        }
                    )
            for kind, branch in (
                ("sum", f"vsum_{suffix}"),
                ("p", f"v.x{suffix}.vsensep"),
                ("n", f"v.x{suffix}.vsensen"),
            ):
                name = f"q_{end}_{suffix}_{kind}"
                measures.append(
                    {
                        "name": name,
                        "unit": "C",
                        "spice": f".meas tran {name} integ i({branch}) from={stop - 4e-9:.15g} to={stop:.15g}",
                    }
                )
    out.mkdir(parents=True)
    (out / "pump.spice").write_text("\n".join(body) + "\n")

    # The archived ss unit fixes models and passive sections; the captured
    # voltages supply all initial-condition and clock-dependent pin values.
    reference = HERE / "results/20261225T192024Z-near-lock-ss/requests/f100.request.json"
    req = json.loads(reference.read_text())
    unit = req["corners"]["units"][0]
    unit["supply_v"] = {"Vdd": unit["supply_v"]["Vdd"]}
    req.update(
        netlist="pump.spice",
        measurements=measures,
        _comment=["Pump-pin replay with output-bias and ideal dump-tracking controls."],
    )
    req["corners"]["units"] = [unit]
    req["analysis"]["args"] = f"{step_ps:g}p {intervals[-1][1] + 1e-12:.15g} 0 {step_ps:g}p"
    req["options"].pop("save_vectors")
    req["options"].update(
        waveforms=False,
        threads_per_worker=1,
        osdi_preload=[str(osdi.resolve() / Path(n).name) for n in req["options"]["osdi_preload"]],
    )
    (out / "request.json").write_text(json.dumps(req, indent=2) + "\n")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(required=True, dest="command")
    capture = sub.add_parser("capture")
    capture.add_argument("waveform", type=Path)
    capture.add_argument("pins_csv_gz", type=Path)
    capture.add_argument(
        "end_ns", type=int, nargs="+", help="end of each four-cycle integral, in ns"
    )
    capture.add_argument("--warm-ns", type=int, default=12)
    generate = sub.add_parser("build")
    generate.add_argument("pins_csv_gz", type=Path)
    generate.add_argument("out", type=Path)
    generate.add_argument("osdi", type=Path)
    generate.add_argument("--step-ps", type=float, default=1.0, help="maximum pump replay step")
    args = parser.parse_args()
    if args.command == "capture":
        extract_pins(args.waveform, args.end_ns, args.warm_ns, args.pins_csv_gz)
    else:
        build(args.pins_csv_gz, args.out, args.osdi, args.step_ps)
