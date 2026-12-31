#!/usr/bin/env python3
"""Generate five VCTRL bias-step decks and requests, or verify them and their result tables.

The reference is a single-centre step-probe archive (vmov_step.request.json and
vmov_step.envelope.json). An optional comparison archive contains five bias-step
runs. Only simulator inputs and evidence are read from these directories.
Use --help for arguments and the bench README for historical replay commands.
"""

import argparse
import hashlib
import json
import sys
from collections import Counter
from copy import deepcopy
from pathlib import Path
from tempfile import TemporaryDirectory

ARCHIVED_STEPS = 12
TRAN_END_NS = 2600
CROSSING_START_NS = 1
CROSSING_END_NS = 95
# Four edges per rung in acquisition order (up, down, down, up).
EDGES = tuple(enumerate((s for a in (3, 5, 8, 1, 2, 4) for s in (a, -a, -a, a)), start=1))

CENTRES = (
    ("0600", "0.600", "control"),
    ("0783", "0.783", ""),
    ("0850", "0.850", ""),
    ("0895", "0.895", ""),
    ("1000", "1.000", ""),
)
CORNERS = (("mos_tt", "tt", 1.20), ("mos_ss", "ss", 1.08), ("mos_ff", "ff", 1.32))
LADDER = (1, 2, 3, 4, 5, 8)
MINUS = "\u2212"


def step_onset_ns(index):
    return 100 * index + (100 if index > ARCHIVED_STEPS else 0)


def step_tag(index, size):
    direction = "up" if size > 0 else "dn"
    return f"s{index:02d}_{direction}{abs(size)}mV"


def volts(millivolts, first=False):
    if first and millivolts == 600:
        return "0.6"
    return f"{millivolts / 1000:.4f}"


def nanos(t):
    return "0" if t == 0 else f"{t:g}n"


def pwl(centre):
    """Build the translated waveform in integer millivolts before formatting it."""
    level = centre
    points = [(0, centre)]
    for index, size in EDGES:
        onset = step_onset_ns(index)
        points += [(onset, level), (onset + 0.2, level + size)]
        level += size
        if index == ARCHIVED_STEPS:
            points.append((onset + 100, level))
    if level != centre:
        raise ValueError("the edge sequence does not return to the centre")
    points.append((TRAN_END_NS, centre))
    body = " ".join(f"{nanos(t)} {volts(v, i == 0)}" for i, (t, v) in enumerate(points))
    return "PWL(" + body + ")"


def deck(tag, netlist, archive_format):
    centre = volts(int(tag))
    digest = hashlib.sha256(netlist.encode("utf-8")).hexdigest()
    # These annotations participate in the hash recorded by the simulator.
    if archive_format == "276":
        comments = [
            f"* vmov_cmp VCTRL step probe body at VCTRL centre {centre} V (issue #276). Not a design.\n",
            "* Deck = the archived 0.600 V step probe (results/20261124T024845Z-stepprobe/decks/vmov_step.spice):\n",
            "* its netlist head, then this body. The VCTRL waveform is the archived one (one edge every 100 ns\n",
            "* from 100 ns: +3, -3, -3, +3, +5, -5, -5, +5, +8, -8, -8, +8 mV) translated to this centre, then\n",
            "* continued from 1400 ns with +1, -1, -1, +1, +2, -2, -2, +2, +4, -4, -4, +4 mV at the same 200 ps\n",
            "* edge and 100 ns spacing; the sequence returns to the centre (.tran 20p 2600n).\n",
        ]
    elif archive_format == "346":
        comments = [
            f"* vmov_cmp VCTRL step probe body at VCTRL centre {centre} V (issue #346: the #276 probe on the #340\n",
            "* sensor). Not a design.\n",
            f"* Deck = design/netlist/lock_detector.spice (the #340 vmov_cmp, sha256 {digest[:8]}...), then the body of\n",
            f"* the #276 probe (results/20261205T145942Z-biasstep/decks/vmov_step_{tag}.spice), byte for byte:\n",
            "* VCTRL quiet at the centre, then one edge every 100 ns from 100 ns: +3, -3, -3, +3, +5, -5, -5,\n",
            "* +5, +8, -8, -8, +8 mV, and from 1400 ns +1, -1, -1, +1, +2, -2, -2, +2, +4, -4, -4, +4 mV at the\n",
            "* same 200 ps edge and 100 ns spacing; the sequence returns to the centre (.tran 20p 2600n).\n",
        ]
    else:
        comments = [f"* vmov_cmp VCTRL step probe at {centre} V, netlist sha256 {digest}.\n"]
    if archive_format in ("276", "346"):
        comments.extend(
            [
                "* XDUT: vmov_cmp alone, STILL loaded with 20 fF as in the archived probe; read over the 60 ns after\n",
                "* each edge. XGN section: XDUTG, a second copy of the sensor, drives XGN (nand3_lv) as\n",
                "* lock_detector wires it (XGN s1 s2_n still bad) with s1 and s2_n at vdd, so lock qualification is\n",
                "* enabled; XGI (inv_lv -> good) loads bad as in lock_detector and XIR adds the srlatch R-input load.\n",
            ]
        )
    cards = [
        "Vdd vdd 0 1.2\n",
        f"Vctrl vctrl 0 {pwl(int(tag))}\n",
        "Cl still 0 20f\n",
        "Bhalf half 0 V = 0.5*v(vdd)\n",
        "XDUT vctrl still vdd 0 vmov_cmp\n",
        "XDUTG vctrl stillg vdd 0 vmov_cmp\n",
        "XGN vdd vdd stillg badg vdd 0 nand3_lv\n",
        "XGI badg goodg vdd 0 inv_lv\n",
        "XIR badg rbg vdd 0 inv_lv\n",
    ]
    return netlist + "\n" + "".join(comments + cards)


def meas(name, card, unit="V"):
    return {"name": name, "spice": f".meas tran {name} {card}", "unit": unit}


def crossings(name, signal, onset_ns):
    return {
        "name": name,
        "crossings": {
            "signal": signal,
            "level": {"frac_of": "Vdd", "fraction": 0.5},
            "edge": "either",
            "from": f"{onset_ns + CROSSING_START_NS}n",
            "to": f"{onset_ns + CROSSING_END_NS}n",
            "max": 16,
        },
    }


def measurements():
    out = [
        meas("still_quiet_95n", "find v(still) at=95n"),
        meas("stillg_quiet_95n", "find v(stillg) at=95n"),
        meas("badg_quiet_95n", "find v(badg) at=95n"),
        meas("goodg_quiet_95n", "find v(goodg) at=95n"),
    ]
    for index, size in EDGES:
        tag = step_tag(index, size)
        onset = step_onset_ns(index)
        window = f"from={onset + 1}n to={onset + 60}n"
        out += [
            meas("still_min_" + tag, f"min v(still) {window}"),
            meas(f"still_end_s{index:02d}", f"find v(still) at={onset + 95}n"),
            meas("stillg_min_" + tag, f"min v(stillg) {window}"),
            meas("badg_max_" + tag, f"max v(badg) {window}"),
            meas(f"badg_end_s{index:02d}", f"find v(badg) at={onset + 95}n"),
            meas("goodg_min_" + tag, f"min v(goodg) {window}"),
            crossings("still_x50_" + tag, "v(still)", onset),
            crossings("badg_x50_" + tag, "v(badg)", onset),
        ]
    return out


def control_measurements(cards):
    by_name = {card["name"]: card for card in cards}
    names = ["still_quiet_95n"]
    for index, size in EDGES[:ARCHIVED_STEPS]:
        names.extend((f"still_min_{step_tag(index, size)}", f"still_end_s{index:02d}"))
    return [by_name[name] for name in names]


def request(tag, reference, archive_format):
    req = deepcopy(reference)
    description = (
        "vmov_cmp VCTRL step probe at candidate in-lock VCTRL biases, issue #276: the archived 0.600 V probe "
        "(results/20261124T024845Z-stepprobe/requests/vmov_step.request.json) with its whole VCTRL waveform "
        "translated to the centre named by the deck, at the tt/ss/ff reduced-set corners with the bench "
        "passive sections as in the archived probe."
    )
    if archive_format == "346":
        description = (
            "vmov_cmp VCTRL step probe at candidate in-lock VCTRL biases on the #340 sensor, issue #346: the #276 probe "
            "(results/20261205T145942Z-biasstep) with its netlist head replaced by the committed #340 "
            "design/netlist/lock_detector.spice and its stimulus, cards, options and corners unchanged, at the tt/ss/ff "
            "reduced-set corners with the bench passive sections as in the archived probe."
        )
    elif archive_format == "new":
        description = f"vmov_cmp VCTRL bias-step probe at {int(tag) / 1000:.3f} V."
    req["_comment"] = [
        description,
        (
            "Not a graded spec result; simulated, never measured. Edges 1-12 are the archived +-3/+-5/+-8 mV "
            "sequence and their still cards are the archived cards; edges 13-24 append +1/-1, +2/-2 and +4/-4 mV "
            "from 1400 ns. The XGN section (nodes stillg, badg, goodg) exercises lock_detector's XGN nand3_lv "
            "with its other inputs enabling lock qualification; each x50 entry lists the times v(still) or "
            "v(badg) crosses half the corner's rail from 1 to 95 ns after the edge begins."
        ),
    ]
    req["netlist"] = f"../decks/vmov_step_{tag}.spice"
    req["analysis"]["args"] = f"20p {TRAN_END_NS}n"
    cards = measurements()
    if req["measurements"] != control_measurements(cards):
        raise ValueError("the reference request must carry the 25 original step-probe cards")
    req["measurements"] = cards
    req["options"]["timeout_s"] = 600
    if archive_format != "276":
        models = [Path(path).name for path in req["options"]["osdi_preload"]]
        if models != ["psp103.osdi", "psp103_nqs.osdi", "r3_cmc.osdi", "mosvar.osdi"]:
            raise ValueError("expected the four step-probe OSDI models")
        req["options"]["osdi_preload"] = ["@OSDI_DIR@/" + name for name in models]
    return req


def reduced_corners(env):
    """The historical tables label one supply and temperature per process."""
    expected = {(p, v, t) for (p, _, v), t in zip(CORNERS, (27, 125, -40))}
    corners = env["corners"]
    actual = {(c["process"], c["supply_v"]["Vdd"], c["temperature_c"]) for c in corners}
    if len(corners) != len(expected) or actual != expected:
        raise ValueError("five-bias tables require the tt/ss/ff reduced-set conditions")
    return corners


def finite_number(value):
    return type(value) in (int, float) and -sys.float_info.max <= value <= sys.float_info.max


def envelope_measurements(env, cards):
    """Require each requested card exactly once in each successful reduced-set unit."""
    names = [card["name"] for card in cards]
    results = {}
    for corner in reduced_corners(env):
        process = corner["process"]
        observations = corner.get("measurements")
        if not isinstance(observations, list):
            raise ValueError(f"{process}: missing or invalid measurement list")
        readings = {}
        for result in observations:
            if not isinstance(result, dict) or not isinstance(name := result.get("name"), str):
                raise ValueError(f"{process}: invalid measurement entry")
            if name in readings:
                raise ValueError(f"{process}: duplicate measurement {name}")
            readings[name] = result
        for name in names:
            if name not in readings:
                raise ValueError(f"{process}: missing measurement {name}")
            reading = readings[name]
            if reading.get("status") != "pass":
                raise ValueError(f"{process}: {name} has measurement status {reading.get('status')!r}")
            if not finite_number(reading.get("value")):
                raise ValueError(f"{process}: {name} has no finite measurement value")
        if extra := readings.keys() - names:
            raise ValueError(f"{process}: unexpected measurements {', '.join(sorted(extra))}")
        if corner.get("status") != "pass":
            raise ValueError(f"{process}: corner status is {corner.get('status')!r}")
        results[process] = readings
    if env.get("status") != "pass":
        raise ValueError(f"envelope status is {env.get('status')!r}")
    return results


def pulse(reading, process, onset_ns, expected_edges):
    label = f"{process}: {reading['name']}"
    crossings = reading.get("crossings")
    if not isinstance(crossings, dict):
        raise ValueError(f"{label} is missing crossing data")
    if crossings.get("truncated") is not False:
        raise ValueError(f"{label} has truncated crossing data or no truncation flag")
    times, edges = crossings.get("times"), crossings.get("edges")
    if (
        not isinstance(times, list)
        or not isinstance(edges, list)
        or len(times) != len(edges)
        or len(times) != reading["value"]
        or not all(finite_number(t) for t in times)
    ):
        raise ValueError(f"{label} has invalid crossing times, directions or count")
    if not times:
        return None, None
    # A single width represents one complete excursion at the signal's active polarity.
    if edges != expected_edges:
        raise ValueError(
            f"{label} has an unsupported pulse sequence {edges!r} (expected one complete {expected_edges!r} pulse)"
        )
    start, end = times
    capture_start = (onset_ns + CROSSING_START_NS) / 1e9
    capture_end = (onset_ns + CROSSING_END_NS) / 1e9
    if not capture_start <= start < end <= capture_end:
        raise ValueError(f"{label} has unordered crossing times or times outside the capture window")
    return (start - onset_ns * 1e-9) * 1e9, (end - start) * 1e9


def corner_data(meas, process, vdd):
    def pct(name):
        return 100.0 * meas[name]["value"] / vdd

    edges = {}
    for index, size in EDGES:
        name = step_tag(index, size)
        onset_ns = step_onset_ns(index)
        still_t0, still_w = pulse(meas[f"still_x50_{name}"], process, onset_ns, ["fall", "rise"])
        _, bad_w = pulse(meas[f"badg_x50_{name}"], process, onset_ns, ["rise", "fall"])
        rec = {
            "size": size,
            "still": pct("still_min_" + name),
            "end": pct(f"still_end_s{index:02d}"),
            "stillg": pct("stillg_min_" + name),
            "bad": pct("badg_max_" + name),
            "bad_end": pct(f"badg_end_s{index:02d}"),
            "good": pct("goodg_min_" + name),
            "still_w": still_w,
            "bad_w": bad_w,
            "still_t0": still_t0,
        }
        rec["cls"] = "H" if rec["still"] >= 99.0 else ("D" if rec["still"] < 1.0 else "P")
        rec["clear"] = rec["good"] <= 10.0
        edges[index] = rec
    return {
        "vdd": vdd,
        "quiet": pct("still_quiet_95n"),
        "quiet_bad": pct("badg_quiet_95n"),
        "edges": edges,
        "meas": meas,
    }


def envelope_data(env):
    readings = envelope_measurements(env, measurements())
    remote = env["environment"]["remote"]
    out = {
        "job": remote["job_id"],
        "launched": remote["client_launched_at"],
        "deck_sha256": env["environment"]["netlist_sha256"],
        "identity": env["environment"]["netlist_identity"],
    }
    out["corners"] = {process: corner_data(readings[process], process, vdd) for process, _, vdd in CORNERS}
    return out


def load_run(root):
    run = {}
    for tag, _, _ in CENTRES:
        stem = f"vmov_step_{tag}"
        path = root / f"{stem}.envelope.json"
        try:
            row = envelope_data(json.loads(path.read_bytes()))
        except (KeyError, ValueError) as err:
            raise ValueError(f"{path}: {err}") from err
        deck_path = root / "decks" / f"{stem}.spice"
        if row["deck_sha256"] != hashlib.sha256(deck_path.read_bytes()).hexdigest():
            raise ValueError(f"{stem}.envelope.json does not match {deck_path}")
        run[tag] = row
    return run


def label(index):
    size = EDGES[index - 1][1]
    sign = "+" if size > 0 else MINUS
    return f"{sign}{abs(size)} mV (s{index:02d})"


def cell(rec, old, previous):
    if rec["cls"] == "D":
        text = "<1 D"
    else:
        text = "{:.1f} {}".format(rec["still"], rec["cls"])
    if rec["still_w"] is not None:
        text += " \u00b7 {:.1f} ns".format(rec["still_w"])
    if old is not None and old["cls"] != rec["cls"]:
        text += f" ({previous} {old['cls']})"
    return text


def bracket(edges, sign):
    pairs = {a: [edges[i] for i, s in EDGES if s * sign > 0 and abs(s) == a] for a in LADDER}
    held = [a for a, recs in pairs.items() if all(r["cls"] == "H" for r in recs)]
    part = [a for a, recs in pairs.items() if any(r["cls"] == "P" for r in recs)]
    drop = [a for a, recs in pairs.items() if all(r["cls"] == "D" for r in recs)]
    clears = [a for a, recs in pairs.items() if any(r["clear"] for r in recs)]
    text = []
    for name, rungs in (("H", held), ("P", part), ("D", drop)):
        if rungs:
            text.append(name + " " + ", ".join(map(str, rungs)))
    return {
        "text": " \u00b7 ".join(text),
        "hmax": max(held) if held else None,
        "part": part,
        "dmin": min(drop) if drop else None,
        "clear": min(clears) if clears else None,
    }


def name_part(part):
    return ", ".join(f"{a} mV" for a in part) if part else "none"


def shift(now, base):
    changes, direction = [], 0
    for key, label_ in (("hmax", "largest held"), ("dmin", "smallest dropped")):
        if now[key] != base[key]:
            changes.append(
                "{} {} \u2192 {}".format(
                    label_,
                    f"{base[key]} mV" if base[key] else "none",
                    f"{now[key]} mV" if now[key] else "none",
                )
            )
            if now[key] is not None and base[key] is not None:
                direction += 1 if now[key] < base[key] else -1
    if now["part"] != base["part"]:
        changes.append("partial at {} \u2192 {}".format(name_part(base["part"]), name_part(now["part"])))
    return changes, direction


def compare(now_edges, base_edges):
    parts, overall = [], 0
    for sign, name in ((1, "up"), (-1, "down")):
        changes, direction = shift(bracket(now_edges, sign), bracket(base_edges, sign))
        overall += direction
        parts.append("{}: {}".format(name, "; ".join(changes) if changes else "unchanged"))
    if all(p.endswith("unchanged") for p in parts):
        return "unchanged"
    return "{} ({})".format(
        "; ".join(parts), "tightened" if overall > 0 else ("loosened" if overall < 0 else "mixed")
    )


def span(values, digits=1):
    values = [v for v in values if v is not None]
    if not values:
        return "\u2014"
    lo, hi = min(values), max(values)
    if round(hi, digits) == round(lo, digits):
        return f"{lo:.{digits}f}"
    return f"{lo:.{digits}f}–{hi:.{digits}f}"


def identity_lines(run, reference, control_label):
    try:
        control = envelope_measurements(reference, control_measurements(measurements()))
    except (KeyError, ValueError) as err:
        raise ValueError(f"reference envelope: {err}") from err
    out = [
        "### Deck identity, jobs and the 0.600 V control",
        "",
        f"| centre | deck `sha256` | klt netlist identity | batch job | launched (UTC) | control against the {control_label} |",
        "|---|---|---|---|---|---|",
    ]
    for tag, volt, _ in CENTRES:
        this = run[tag]
        if tag == "0600":
            worst = []
            for process, readings in control.items():
                mine = this["corners"][process]["meas"]
                deltas = [abs(mine[name]["value"] - reading["value"]) for name, reading in readings.items()]
                worst.append("{} {:.1e} V".format(process[4:], max(deltas)))
            control = "control: largest difference over the 25 archived cards is " + ", ".join(worst)
        else:
            control = "candidate bias"
        out.append(
            "| {} V | `sha256:{}` | `{}` | `{}` | {} | {} |".format(
                volt,
                this["deck_sha256"],
                this["identity"],
                this["job"],
                this["launched"][:19].replace("T", " "),
                control,
            )
        )
    return out


def totals(run, pre, previous):
    edges = [
        r
        for tag, _, _ in CENTRES
        for proc, _, _ in CORNERS
        for r in run[tag]["corners"][proc]["edges"].values()
    ]
    held = [r for r in edges if r["cls"] == "H"]
    partial = [r for r in edges if r["cls"] == "P"]
    dropped = [r for r in edges if r["cls"] == "D"]
    old_counts = Counter()
    moves = Counter()
    old_clears = 0
    if pre is not None:
        for tag, _, _ in CENTRES:
            for proc, _, _ in CORNERS:
                for i, old in pre[tag]["corners"][proc]["edges"].items():
                    old_counts[old["cls"]] += 1
                    old_clears += old["clear"]
                    new_cls = run[tag]["corners"][proc]["edges"][i]["cls"]
                    if old["cls"] != new_cls:
                        moves[f"{old['cls']}→{new_cls}"] += 1

    def count(rows, cls):
        suffix = f" ({previous} {old_counts[cls]})" if pre is not None else ""
        return f"{len(rows)}{suffix}"

    def extreme(rows, select, key, digits):
        return f"{select(r[key] for r in rows):.{digits}f} %" if rows else "n/a"

    all_clear = ("yes" if all(r["clear"] for r in dropped) else "no") if dropped else "n/a"
    out = [
        "",
        f"### Totals over the {len(edges)} edge readings (5 centres × 3 corners × 24 edges)",
        "",
        (
            f"- held (H): {count(held, 'H')}; least `STILL` {extreme(held, min, 'still', 2)} of the rail; "
            f"greatest XGN output peak {extreme(held, max, 'bad', 2)}."
        ),
        (
            f"- partial (P): {count(partial, 'P')}; with a clear excursion at `good`: {sum(r['clear'] for r in partial)}; "
            f"with the XGN output reaching 1 % of the rail or more: {sum(r['bad'] >= 1 for r in partial)}."
        ),
        (
            f"- dropped (D): {count(dropped, 'D')}; least XGN output peak {extreme(dropped, min, 'bad', 1)} of the rail; "
            f"`good` highest edge minimum {extreme(dropped, max, 'good', 2)} of the rail; "
            f"clear excursion on every one: {all_clear}."
        ),
    ]
    if pre is not None:
        changes = ", ".join(f"{k} {v}" for k, v in sorted(moves.items())) or "none"
        out.append(
            f"- clear excursion at `good`: {sum(r['clear'] for r in edges)} of {len(edges)} edges "
            f"({previous} {old_clears}); class changes against the {previous} probe at the same "
            f"centre, corner and edge: {changes}."
        )
    out += [
        "- quiet baseline: least `STILL` at 95 ns (5 ns before the first edge) {:.2f} % of the rail; greatest XGN output {:.2f} %.".format(
            min(run[t]["corners"][p]["quiet"] for t, _, _ in CENTRES for p, _, _ in CORNERS),
            max(run[t]["corners"][p]["quiet_bad"] for t, _, _ in CENTRES for p, _, _ in CORNERS),
        ),
        "- recovery: least `STILL` 95 ns after an edge {:.2f} % of the rail; greatest XGN output 95 ns after an edge {:.2f} %.".format(
            min(r["end"] for r in edges), max(r["bad_end"] for r in edges)
        ),
    ]
    return out


def bracket_lines(run, pre, previous):
    header = "| centre | corner | up steps (mV) | down steps (mV) | smallest sampled clear at `good` | against 0.600 V |"
    if pre is not None:
        header += f" against the {previous} sensor at this centre |"
    out = [
        "",
        "### Sampled step sizes by centre and corner",
        "",
        header,
        "|" + "---|" * (header.count("|") - 1),
    ]
    for tag, volt, _ in CENTRES:
        for proc, corner, _ in CORNERS:
            edges_ = run[tag]["corners"][proc]["edges"]
            up, down = bracket(edges_, 1), bracket(edges_, -1)
            clear = ", ".join(
                "{} {}".format(name, f"{b['clear']} mV" if b["clear"] else "none")
                for name, b in (("up", up), ("down", down))
            )
            within = (
                "reference row" if tag == "0600" else compare(edges_, run["0600"]["corners"][proc]["edges"])
            )
            row = [f"{volt} V", corner, up["text"], down["text"], clear, within]
            if pre is not None:
                row.append(compare(edges_, pre[tag]["corners"][proc]["edges"]))
            out.append("| " + " | ".join(row) + " |")
    return out


def amplitude_lines(run, pre, previous, current):
    out = [
        "",
        f"### Least `STILL` minimum over the four edges of each amplitude, % of the corner's rail, {previous} / {current}",
        "",
        "| centre | corner | " + " | ".join(f"{a} mV" for a in LADDER) + " |",
        "|---|---|" + "---|" * len(LADDER),
    ]
    for tag, volt, _ in CENTRES:
        for proc, corner, _ in CORNERS:
            cells = []
            for a in LADDER:
                pair = []
                for source in (pre, run):
                    recs = [r for r in source[tag]["corners"][proc]["edges"].values() if abs(r["size"]) == a]
                    pair.append("{:.1f}".format(min(r["still"] for r in recs)))
                cells.append(" / ".join(pair))
            out.append("| {} V | {} | {} |".format(volt, corner, " | ".join(cells)))
    return out


def edge_lines(run, pre, previous):
    out = [
        "",
        "### `STILL` by edge: minimum 1\u201360 ns after the edge begins, % of the corner's rail, class, and time below half the rail",
        "",
    ]
    for tag, volt, note in CENTRES:
        out += [
            "#### {} V{}".format(volt, f" ({note})" if note else ""),
            "",
            "| edge | tt (1.20 V) | ss (1.08 V) | ff (1.32 V) |",
            "|---|---|---|---|",
            "| quiet, at 95 ns | {} |".format(
                " | ".join("{:.1f}".format(run[tag]["corners"][p]["quiet"]) for p, _, _ in CORNERS)
            ),
        ]
        for index, _ in EDGES:
            cells = []
            for proc, _, _ in CORNERS:
                old = pre[tag]["corners"][proc]["edges"][index] if pre is not None else None
                cells.append(cell(run[tag]["corners"][proc]["edges"][index], old, previous))
            out.append("| {} | {} |".format(label(index), " | ".join(cells)))
        out.append("")
    return out


def xgn_lines(run, with_comparison):
    title = "### XGN section at the partial swings"
    if with_comparison:
        title += " and at dropped edges without a clear excursion"
    out = [
        title,
        "",
        "| centre | corner | edge | `STILL` (20 fF) min % | gate input min % | XGN output peak % | `good` min % | XGN output pulse |",
        "|---|---|---|---|---|---|---|---|",
    ]
    for tag, volt, _ in CENTRES:
        for proc, corner, _ in CORNERS:
            for index, rec in run[tag]["corners"][proc]["edges"].items():
                if (
                    rec["cls"] == "P"
                    or (1.0 <= rec["bad"] < 99.0)
                    or (with_comparison and rec["cls"] == "D" and not rec["clear"])
                ):
                    verdict = (
                        ("clear, {} ns".format(span([rec["bad_w"]])))
                        if rec["clear"]
                        else ("moves, no clear" if rec["bad"] >= 1.0 else "none")
                    )
                    out.append(
                        "| {} V | {} | {} | {:.1f} | {:.1f} | {:.1f} | {:.1f} | {} |".format(
                            volt,
                            corner,
                            label(index),
                            rec["still"],
                            rec["stillg"],
                            rec["bad"],
                            rec["good"],
                            verdict,
                        )
                    )
    return out


def dropped_lines(run):
    out = [
        "",
        "### Dropped edges: onset of the `STILL` pulse after the edge begins, its width, and the XGN output pulse against it (ns)",
        "",
        "| centre | corner | amplitude | dropped / edges | `STILL` reaches half the rail | `STILL` below half the rail | XGN output pulse shorter than `STILL` low |",
        "|---|---|---|---|---|---|---|",
    ]
    for tag, volt, _ in CENTRES:
        for proc, corner, _ in CORNERS:
            for a in LADDER:
                recs = [
                    r
                    for r in run[tag]["corners"][proc]["edges"].values()
                    if abs(r["size"]) == a and r["cls"] == "D"
                ]
                if recs:
                    onset = span([r["still_t0"] for r in recs])
                    width = span([r["still_w"] for r in recs])
                    delta = span(
                        [
                            r["still_w"] - r["bad_w"]
                            for r in recs
                            if r["still_w"] is not None and r["bad_w"] is not None
                        ],
                        2,
                    )
                    out.append(
                        f"| {volt} V | {corner} | {a} mV | {len(recs)} / 4 | {onset} | {width} | {delta} |"
                    )
    return out


def recovery_lines(run):
    out = [
        "",
        "### Quiet baseline and recovery",
        "",
        "| centre | quiet `STILL` tt / ss / ff, % | least `STILL` 95 ns after an edge, tt / ss / ff, % | greatest XGN output 95 ns after an edge, tt / ss / ff, % |",
        "|---|---|---|---|",
    ]
    for tag, volt, _ in CENTRES:
        corners_ = [run[tag]["corners"][p] for p, _, _ in CORNERS]
        out.append(
            "| {} V | {} | {} | {} |".format(
                volt,
                " / ".join("{:.1f}".format(c["quiet"]) for c in corners_),
                " / ".join("{:.1f}".format(min(r["end"] for r in c["edges"].values())) for c in corners_),
                " / ".join("{:.1f}".format(max(r["bad_end"] for r in c["edges"].values())) for c in corners_),
            )
        )
    return out


def table_lines(run, reference, pre=None, archive_format="new"):
    previous, current = ("pre-#340", "#340") if archive_format == "346" else ("previous", "current")
    control_label = "#340 step probe envelope" if archive_format == "346" else "archived envelope"
    out = identity_lines(run, reference, control_label)
    out.extend(totals(run, pre, previous))
    out.extend(bracket_lines(run, pre, previous))
    if pre is not None:
        out.extend(amplitude_lines(run, pre, previous, current))
    out.extend(edge_lines(run, pre, previous))
    out.extend(xgn_lines(run, pre is not None))
    if pre is not None:
        out.extend(dropped_lines(run))
    out.extend(recovery_lines(run))
    return out


def inputs(netlist, reference, archive_format):
    files = {}
    for tag, _, _ in CENTRES:
        stem = f"vmov_step_{tag}"
        files[f"decks/{stem}.spice"] = deck(tag, netlist, archive_format).encode("utf-8")
        req = request(tag, reference, archive_format)
        files[f"requests/{stem}.request.json"] = json.dumps(req, indent=2).encode("utf-8")
    return files


def write_inputs(out_dir, files):
    """Publish the full set at once, so an interrupted write can be retried."""
    out_dir.parent.mkdir(parents=True, exist_ok=True)
    if out_dir.exists():
        raise ValueError(f"output directory already exists: {out_dir}")
    with TemporaryDirectory(dir=out_dir.parent) as tmp:
        staged = Path(tmp) / "inputs"
        for name, content in files.items():
            path = staged / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(content)
        staged.rename(out_dir)


def verify_file(path, expected):
    if path.read_bytes() != expected:
        raise ValueError(f"{path} differs from fresh generation")


def verify_comparison_inputs(root, reference):
    """The #346 repeat promises an identical stimulus and the same #276 request cards."""
    for tag, _, _ in CENTRES:
        stem = f"vmov_step_{tag}"
        path = root / "decks" / f"{stem}.spice"
        head, marker, _ = path.read_bytes().partition(b"\n* vmov_cmp VCTRL step probe body at VCTRL centre ")
        if not marker:
            raise ValueError(f"missing #276 probe body in {path}")
        verify_file(path, deck(tag, head.decode("utf-8"), "276").encode("utf-8"))
        req = request(tag, reference, "276")
        verify_file(root / "requests" / f"{stem}.request.json", json.dumps(req, indent=2).encode("utf-8"))


def verify_tables(record, tables):
    # Compare the entire section, including row order and repeated rows across centres.
    heading, found, rest = record.partition(b"## Tables\n\n")
    if not found or (heading and not heading.endswith(b"\n")):
        raise ValueError("record.md is missing the Tables section")
    actual = rest.partition(b"\n## ")[0].rstrip(b"\n")
    if actual != tables.encode("utf-8"):
        raise ValueError("record.md Tables section differs from fresh generation")


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("out_dir", type=Path, help="new run directory, or the archive to verify")
    parser.add_argument(
        "--reference", required=True, type=Path, help="single-centre step-probe control archive"
    )
    parser.add_argument("--netlist", required=True, type=Path, help="lock_detector SPICE netlist")
    parser.add_argument("--sha256", required=True, help="expected SHA-256 of the netlist file")
    parser.add_argument("--compare", type=Path, help="five-bias archive for position-matched comparisons")
    parser.add_argument(
        "--archive-format",
        choices=("276", "346"),
        default="new",
        help="reproduce the historical annotations for one of these two records",
    )
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument(
        "--check", action="store_true", help="verify decks, requests, envelope hashes and record tables"
    )
    mode.add_argument(
        "--tables", action="store_true", help="verify inputs and print the tables from collected envelopes"
    )
    args = parser.parse_args(argv)
    if args.archive_format == "346" and not args.compare:
        parser.error("--archive-format 346 requires --compare with the #276 archive")
    if args.archive_format == "276" and args.compare:
        parser.error("the #276 record has no five-bias comparison")

    try:
        raw = args.netlist.read_bytes()
        if hashlib.sha256(raw).hexdigest() != args.sha256:
            raise ValueError(f"{args.netlist} differs from the expected SHA-256")
        reference = json.loads((args.reference / "requests/vmov_step.request.json").read_bytes())
        files = inputs(raw.decode("utf-8"), reference, args.archive_format)
        if args.archive_format == "346":
            verify_comparison_inputs(args.compare, reference)
        if not (args.check or args.tables):
            write_inputs(args.out_dir, files)
            print(f"step_probe: wrote {len(files)} decks and requests in {args.out_dir}")
            return 0

        for name, content in files.items():
            verify_file(args.out_dir / name, content)
        ref_env = json.loads((args.reference / "vmov_step.envelope.json").read_bytes())
        control = args.reference / "decks/vmov_step.spice"
        if hashlib.sha256(control.read_bytes()).hexdigest() != ref_env["environment"]["netlist_sha256"]:
            raise ValueError(f"reference envelope does not match {control}")
        run = load_run(args.out_dir)
        pre = load_run(args.compare) if args.compare else None
        tables = "\n".join(table_lines(run, ref_env, pre, args.archive_format))
        if args.tables:
            print(tables)
        else:
            verify_tables((args.out_dir / "record.md").read_bytes(), tables)
            print(f"step_probe: ok ({args.out_dir})")
        return 0
    except (OSError, ValueError, KeyError) as err:
        print(f"step_probe: {err}", file=sys.stderr)
        return 3


if __name__ == "__main__":
    sys.exit(main())
