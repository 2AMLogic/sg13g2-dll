"""Build the `win_det` sampler probe for issue #477 from the near-lock replay.

Issue #477 needs `b_up`, `a_up` and `a_dn_n` at the REF edge where OVER
asserts, with the T4 and T8 edge times around that edge. The replay requests
(`near_lock_starts.py`) save none of those nodes and run 2 us. A probe
request is the replay's generated request with only four fields changed:
`corners.units` (one unit), the transient stop in `analysis.args`,
`measurements` and `options.save_vectors`. Deck, models, start-state
sources, step and maximum timestep are the replay's, so a probe unit is the
start of its replay unit. Nothing here runs a simulator.
"""

import argparse
import copy
import hashlib
import json
import shutil
import sys
import tempfile
from pathlib import Path

SIM = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(SIM / "harness"))
sys.path.insert(0, str(Path(__file__).resolve().parent))
import near_lock_starts  # noqa: E402

WIN = "xdut.xdut.xsup.xwin"
SUP = "xdut.xdut.xsup"
# The sampler outputs and the `b_up` master, beside the replay's 16 vectors.
PROBE_NODES = [
    f"{WIN}.b_up",
    f"{WIN}.a_up",
    f"{WIN}.a_dn_n",
    f"{WIN}.over_n",
    f"{WIN}.refb",
    f"{WIN}.xbup.qm",
    f"{WIN}.xbup.qmb",
    f"{WIN}.xbup.ckb",
    f"{WIN}.xbup.ckd",
    f"{WIN}.xbup.dn",
    f"{WIN}.xaup.qm",
    f"{WIN}.xadn.qm",
    f"{SUP}.set",
    f"{SUP}.nhi",
    f"{SUP}.near",
    f"{SUP}.rstb",
]
# tag, replay tag, stop time, OVER rise
# times of the 2026-12-22 replay (ns; the first three), what the unit is for.
PROBES = (
    ("tt_s1", "f100", 5e-9, [1.4185], "tt s1 min rail: the held tt reset"),
    ("tt_s5b", "f100", 5e-9, [1.4185], "tt s5b enable while running (EN still low): OVER does not depend on EN"),
    ("tt_s3", "f100", 45e-9, [2.2938, 22.3764, 40.416], "tt s3 mid: three assertions, then the hold"),
    ("ff_s3", "f100", 110e-9, [8.2455, 101.2549], "ff s3 mid: the repeated ff reset, two cycles"),
    ("ff_s2", "f100", 195e-9, [98.2478, 191.2488], "ff s2 max rail: the repeated ff reset after the longest ramp"),
)
# Corner and start state of each probe unit. A probe selects its replay unit by
# this identity, not by position: a replay built for other corners is rejected.
_CORNERS = {"tt": ("mos_tt", 27, 1.2), "ff": ("mos_ff", -40, 1.32)}
_STATES = {  # start state -> (vic, vton)
    "s1": (1.0, -1.0),
    "s2": (0.0, -1.0),
    "s3": (0.5, -1.0),
    "s5b": (-1.0, 200.0),
}


def select_unit(units, tag):
    """The one replay unit with the corner and start state named by tag."""
    corner, state = tag.split("_")
    process, temperature, vdd = _CORNERS[corner]
    vic, vton = _STATES[state]
    supply = {"Vdd": vdd, "vic": vic, "vton": vton, "vtdis": 100000, "vtre": 100000, "vtclk": -1.0}
    found = [
        (index, unit)
        for index, unit in enumerate(units)
        if unit["process"]["name"] == process
        and unit["temperature_c"] == temperature
        and unit["supply_v"] == supply
    ]
    if len(found) != 1:
        raise SystemExit(
            f"probe {tag}: the replay needs exactly one {process} / {vdd:g} V / "
            f"{temperature} C unit for start {state}, found {len(found)}"
        )
    return found[0]


COMMENT = [
    "Issue #477 win_det sampler probe, derived by sim/dll-top-smoke/near_lock_probe.py",
    "from the near-lock replay request named in the manifest: one unit, the",
    "transient stopped after its recorded OVER assertions, the sampler nodes",
    "saved. Deck, models, start state and step are the replay's. Simulated,",
    "never measured; a reduced-set diagnostic that grades no row.",
]


def meas(name, spice, unit="s"):
    return {"name": name, "spice": f".meas tran {name} {spice}", "unit": unit, "optional": True}


def measurements(vdd, over_rises, stop):
    """Optional cross-checks: the OVER and RST edges and the three sampler
    outputs half a nanosecond after each recorded OVER rise and at the end.
    The tracer reads the same quantities from the waveform."""
    half = f"={0.5 * vdd:g}"
    out = []
    for n in range(1, 4):
        out.append(meas(f"over_r{n}", f"when v({SUP}.over){half} rise={n}"))
        out.append(meas(f"rst_r{n}", f"when v(xdut.xdut.rst){half} rise={n}"))
        out.append(meas(f"rst_f{n}", f"when v(xdut.xdut.rst){half} fall={n}"))
    samples = [("end", stop - 20e-12)]
    samples += [(f"o{n + 1}", t * 1e-9 + 0.5e-9) for n, t in enumerate(over_rises[:3])]
    for node in ("b_up", "a_up", "a_dn_n"):
        for tag, at in samples:
            out.append(meas(f"{node}_{tag}", f"find v({WIN}.{node}) at={at:g}", "V"))
    return out


def build(out, osdi, source=None):
    out = Path(out)
    if source is None:
        with tempfile.TemporaryDirectory() as tempdir:
            replay = Path(tempdir) / "starts"
            near_lock_starts.build(replay, Path(osdi), ("mos_tt", "mos_ff"))
            return build(out, osdi, replay)
    source = Path(source)
    # Select every unit before writing, using the same bytes for staging and hashing.
    replays = {}
    unit_indices = {}
    for tag, rtag, *_ in PROBES:
        if rtag not in replays:
            raw = (source / "requests" / f"{rtag}.request.json").read_bytes()
            replays[rtag] = json.loads(raw), hashlib.sha256(raw).hexdigest()
        replay_request, _ = replays[rtag]
        unit_indices[tag], _ = select_unit(replay_request["corners"]["units"], tag)
    out.mkdir(parents=True, exist_ok=False)
    (out / "requests").mkdir()
    shutil.copytree(source / "decks", out / "decks")
    replay_manifest = json.loads((source / "manifest.json").read_text())
    entries = []
    for tag, rtag, stop, over_rises, note in PROBES:
        replay_request, digest = replays[rtag]
        request = copy.deepcopy(replay_request)
        index = unit_indices[tag]
        unit = request["corners"]["units"][index]
        vdd = unit["supply_v"]["Vdd"]
        tstep, _, tstart, tmax = request["analysis"]["args"].split()
        request["analysis"]["args"] = f"{tstep} {stop:g} {tstart} {tmax}"
        request["corners"]["units"] = [unit]
        request["measurements"] = measurements(vdd, over_rises, stop)
        request["options"]["save_vectors"] += [f"v({n})" for n in PROBE_NODES]
        request["_comment"] = COMMENT
        (out / "requests" / f"{tag}.request.json").write_text(json.dumps(request, indent=2) + "\n")
        entries.append(
            {
                "tag": tag,
                "replay_tag": rtag,
                "replay_request_sha256": digest,
                "unit_index": index,
                "process": unit["process"]["name"],
                "temperature_c": unit["temperature_c"],
                "supply_v": unit["supply_v"],
                "stop_s": stop,
                "over_rises_ns_of_replay": over_rises,
                "note": note,
            }
        )
    manifest = {
        "probe": "issue #477 win_det sampler probe (sim/dll-top-smoke/near_lock_probe.py)",
        "replay_manifest": {
            k: replay_manifest[k] for k in ("bench", "profile", "f0_hz", "run_s", "reduced_set", "dut_netlists", "tmax_s")
            if k in replay_manifest
        },
        "replay_record": "results/20261222T000300Z-near-lock-ttff/record.md",
        "changed_from_replay": ["corners.units", "analysis.args (stop time)", "measurements", "options.save_vectors"],
        "probe_nodes": PROBE_NODES,
        "probes": entries,
    }
    (out / "manifest.json").write_text(json.dumps(manifest, indent=2) + "\n")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("out", type=Path, help="new directory for the probe requests")
    parser.add_argument("osdi", type=Path, help="installed SG13G2 OSDI directory (unused with --from)")
    parser.add_argument("--from", dest="source", type=Path, help="an already built replay set to derive from")
    args = parser.parse_args()
    build(args.out, args.osdi, args.source)
    for dllbench_check in sorted((args.out / "requests").glob("*.json")):
        print(f"wrote {dllbench_check}")
