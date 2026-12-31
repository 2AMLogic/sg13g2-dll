"""Sweep the added supervisor request against physical REF-to-T8 flight time at 1 GHz."""

import argparse
import hashlib
import json
import math
import sys
import tempfile
from bisect import bisect_left
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parent / "supervisor-smoke"))
import rest_summary
import rest_trace
import supervisor_grid

# Permille of each unit's own rail. Concentrate points near the operating
# region, including 1.08 V * 0.496 = 0.536 V at the observed s3 rest.
BIASES = sorted(
    set(range(0, 1001, 25)) | set(range(350, 701, 5)) | set(range(480, 511)), reverse=True
)
DWELL_NS = 20
PER_BANK = 12
TAPS = [f"t{i}" for i in range(9)]


def write_json(path, value):
    path.write_text(json.dumps(value, indent=2) + "\n")


def deck(biases):
    levels = ["0 0"]
    clear = ["0 1"]
    for i, permille in enumerate(biases):
        start = DWELL_NS * i
        if i:
            levels.append(f"{start}n {biases[i - 1] / 1000:g}")
            clear += [f"{start - 0.1:g}n 0", f"{start}n 1"]
        levels.append(f"{start + 0.1:g}n {permille / 1000:g}")
        clear += [f"{start + 5}n 1", f"{start + 5.1:g}n 0"]
    return "\n".join(
        [
            "* Physical delay sweep, 100 ps REF edges, 20 fF public outputs.",
            ".include dll_top.spice",
            "Vdd vdd 0 1.2",
            "Vclock ck 0 PULSE(0 1 0.5n 100p 100p 400p 1n)",
            "Bref ref 0 V=v(ck)*v(vdd)",
            "Vbias bias 0 PWL(" + " ".join(levels) + ")",
            "Bvc vc 0 V=v(bias)*v(vdd)",
            "Xdut vdd ref vdd " + " ".join(TAPS) + " lock vc 0 dll_top",
            *(f"C{node} {node} 0 20f" for node in TAPS + ["lock"]),
            # Use the same exported cell on the physical inputs without doubling
            # their load. Only the shadow receiver can be re-armed independently.
            *(f"Es{i} sense{i} 0 t{i} 0 1" for i in (2, 5, 7)),
            "Vclear cl 0 PWL(" + " ".join(clear) + ")",
            "Bclear clear 0 V=v(cl)*v(vdd)",
            "Xshadow sense2 sense5 sense7 clear raw_n vdd 0 front_detector",
            "",
        ]
    )


def build(out, osdi):
    if out.exists():
        raise FileExistsError(out)
    out.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=out.parent) as tmp:
        stage = Path(tmp) / "range"
        stage.mkdir()
        write_requests(stage, osdi)
        stage.rename(out)


def write_requests(out, osdi):
    (out / "decks").mkdir()
    (out / "requests").mkdir()
    dut = (HERE.parents[1] / "design/netlist/dll_top.spice").read_bytes()
    (out / "decks/dll_top.spice").write_bytes(dut)
    units = supervisor_grid.reduced_units()
    nodes = [
        "ref",
        *TAPS,
        "vc",
        "raw_n",
        "xdut.rst",
        "xdut.fault_n",
        "xdut.xsup.over",
        "xdut.xsup.pt",
    ]
    banks = {}
    for start in range(0, len(BIASES), PER_BANK):
        biases = BIASES[start : start + PER_BANK]
        tag = f"bias-{biases[0]:04d}-{biases[-1]:04d}"
        banks[tag] = biases
        (out / f"decks/{tag}.spice").write_text(deck(biases))
        stop = DWELL_NS * len(biases)
        write_json(
            out / f"requests/{tag}.json",
            {
                "engine": "ngspice",
                "netlist": f"../decks/{tag}.spice",
                "netlist_source": "schematic",
                "models": {"pdk": "ihp-sg13g2", "lib": "libs.tech/ngspice/models/cornerMOSlv.lib"},
                "analysis": {"kind": "tran", "args": f"5p {stop}n 0 5p"},
                "corners": {"units": [with_cap_typ(unit) for unit in units]},
                "measurements": [
                    {
                        "name": "end_vc",
                        "unit": "V",
                        "spice": f".meas tran end_vc find v(vc) at={stop - 1}n",
                    }
                ],
                "options": {
                    "waveforms": True,
                    "save_vectors": [f"v({n})" for n in nodes],
                    "osdi_preload": [
                        str(osdi.resolve() / f"{name}.osdi")
                        for name in ("psp103", "psp103_nqs", "r3_cmc", "mosvar")
                    ],
                    "stage_model_inputs": True,
                    "keep_artifacts": True,
                    "threads_per_worker": 1,
                    "timeout_s": 3000,
                },
                "batch": {"job_ceiling_check": "split"},
            },
        )
    write_json(
        out / "manifest.json", {"export_sha256": hashlib.sha256(dut).hexdigest(), "banks": banks}
    )


def with_cap_typ(unit):
    process = unit["process"]
    cap = {"lib": "libs.tech/ngspice/models/cornerCAP.lib", "section": "cap_typ"}
    return {**unit, "process": {**process, "sections": [*process["sections"], cap]}}


def summarize(raw, supply, biases):
    """Score cycles only after the new bias and all tap fronts have settled."""
    wave = rest_trace.load(raw)
    time = wave["time"]
    if (
        not time
        or any(b <= a for a, b in zip(time, time[1:]))
        or not math.isclose(time[-1], len(biases) * DWELL_NS * 1e-9, abs_tol=1e-14)
        or not all(math.isfinite(v) for values in wave.values() for v in values)
    ):
        raise ValueError(f"{raw}: incomplete waveform")

    def edges(node):
        return rest_trace.crossings(time, wave[f"v({node})"], supply / 2)

    refs = edges("ref")
    arrivals = rest_trace.matched(refs, [edges(node) for node in TAPS])
    for i, permille in enumerate(biases):
        # 8 launches, plus a tail for their arrival inside the same plateau.
        start = (DWELL_NS * i + 8) * 1e-9
        end = start + 8e-9
        launches = refs[bisect_left(refs, start) : bisect_left(refs, end)]
        paths = [
            (arrivals[r] - r) * 1e9
            for r in launches
            if r in arrivals and arrivals[r] < (i + 1) * DWELL_NS * 1e-9
        ]
        a, b = bisect_left(time, start), bisect_left(time, end)

        def values(node):
            return wave[f"v({node})"][a:b]

        if max(abs(v - permille / 1000 * supply) for v in values("vc")) > 1e-5:
            raise ValueError(f"{raw}: VCTRL does not match {permille}/1000 of {supply}")
        raw_min = min(values("raw_n"))
        yield {
            "bias_permille": permille,
            "vctrl_v": supply * permille / 1000,
            "traced": len(paths),
            "min_delay_ns": min(paths) if paths else None,
            "max_delay_ns": max(paths) if paths else None,
            "raw_min_v": raw_min,
            "raw_request": raw_min < supply / 2,
            "legacy_over": max(values("xdut.xsup.over")) >= supply / 2,
            "timeout": max(values("xdut.xsup.pt")) >= supply / 2,
            "wired_request": min(values("xdut.fault_n")) < supply / 2,
            "rst_high": max(values("xdut.rst")) >= supply / 2,
            "gradeable": len(launches) == len(paths) == 8,
        }


def collect(staged, envelopes):
    """Read each bank's actual PVT and waveform from its collected report."""
    plan = json.loads((staged / "manifest.json").read_text())
    digest = hashlib.sha256((staged / "decks/dll_top.spice").read_bytes()).hexdigest()
    if digest != plan["export_sha256"]:
        raise ValueError("staged DLL export has changed")
    rows = []
    units = supervisor_grid.reduced_units()
    expected = {(u["process"]["name"], u["temperature_c"], u["supply_v"]["Vdd"]) for u in units}
    for path in envelopes:
        report = json.loads(path.read_text())
        if report["environment"]["backend"]["resolved"] != "batch":
            raise ValueError(f"{path}: expected a batch report for the three-corner sweep")
        deck_hash = report["environment"]["netlist_sha256"]
        banks = [
            tag
            for tag in plan["banks"]
            if hashlib.sha256((staged / f"decks/{tag}.spice").read_bytes()).hexdigest() == deck_hash
        ]
        (bank,) = banks
        rest_summary.check_closure(path, report, {"DUT": digest})
        for unit in report["corners"]:
            pvt = (unit["process"], unit["temperature_c"], unit["supply_v"]["Vdd"])
            if pvt not in expected:
                raise ValueError(f"{path}: unexpected PVT {pvt}")
            if unit["status"] not in ("pass", "fail"):
                raise ValueError(f"{path}: incomplete unit {unit['corner_id']}")
            rest_summary.check_worker(path, report, unit, digest)
            for row in summarize(Path(unit["artifacts"]["raw"]), pvt[2], plan["banks"][bank]):
                rows.append({"process": pvt[0], "temperature_c": pvt[1], "supply_v": pvt[2], **row})
    summary = {}
    for unit in units:
        corner = unit["process"]["name"]
        points = sorted((r for r in rows if r["process"] == corner), key=lambda r: -r["vctrl_v"])
        if [round(r["vctrl_v"] / unit["supply_v"]["Vdd"] * 1000) for r in points] != BIASES:
            raise ValueError(f"{corner}: missing or duplicate bias points")
        valid = [r for r in points if r["gradeable"]]
        transitions = [
            {
                "asserted_after": b["raw_request"],
                "bias_permille": [a["bias_permille"], b["bias_permille"]],
                "before_ns": [a["min_delay_ns"], a["max_delay_ns"]],
                "after_ns": [b["min_delay_ns"], b["max_delay_ns"]],
            }
            for a, b in zip(points, points[1:])
            if a["gradeable"] and b["gradeable"] and a["raw_request"] != b["raw_request"]
        ]
        summary[corner] = {
            "gradeable_points": len(valid),
            "total_points": len(points),
            "min_ns": min((r["min_delay_ns"] for r in valid), default=None),
            "max_ns": max((r["max_delay_ns"] for r in valid), default=None),
            "raw_transition_brackets_ns": transitions,
            "sampled_neighbors_ns": {
                str(target): {
                    "below": max(
                        (r["max_delay_ns"] for r in valid if r["max_delay_ns"] < target),
                        default=None,
                    ),
                    "above": min(
                        (r["min_delay_ns"] for r in valid if r["min_delay_ns"] > target),
                        default=None,
                    ),
                }
                for target in ((1.5, 2.0, 2.1563, 2.2360) if corner == "ss" else (1.5, 2.0))
            },
            "sampled_sub_1p5_points": sum(r["max_delay_ns"] < 1.5 for r in valid),
            "sub_1p5_assertions": [
                r
                for r in valid
                if r["max_delay_ns"] < 1.5 and (r["raw_request"] or r["wired_request"])
            ],
            "ungraded_vctrl_v": [r["vctrl_v"] for r in points if not r["gradeable"]],
            "over_1p5_without_raw_or_over": [
                r
                for r in valid
                if r["min_delay_ns"] > 1.5 and not (r["raw_request"] or r["legacy_over"])
            ],
            "ss_rest_samples": [
                r
                for r in valid
                if corner == "ss" and r["max_delay_ns"] >= 2.1563 and r["min_delay_ns"] <= 2.2360
            ],
        }
    return {"export_sha256": digest, "summary": summary, "points": rows}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="cmd", required=True)
    stage = sub.add_parser("stage")
    stage.add_argument("out", type=Path)
    stage.add_argument("osdi", type=Path)
    grade = sub.add_parser("grade")
    grade.add_argument("staged", type=Path)
    grade.add_argument("envelope", type=Path, nargs="+")
    args = parser.parse_args()
    if args.cmd == "stage":
        build(args.out, args.osdi)
    else:
        print(json.dumps(collect(args.staged, args.envelope), indent=2))
