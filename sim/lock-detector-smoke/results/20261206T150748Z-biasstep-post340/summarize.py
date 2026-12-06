#!/usr/bin/env python3
"""Tabulate the vmov_cmp bias step probe on the #340 sensor (issue #346) from its five `klt sim` envelopes.

    python3 -I summarize.py            print the tables, the control and the pre-#340 comparison
    python3 -I summarize.py --check    exit 3 if a printed line is missing from record.md

Every level is a percentage of the corner's own supply. Classes of the `STILL` minimum 1-60 ns
after an edge: H = held (at least 99 % of the rail), D = dropped (below 1 %), P = partial
(between). An edge counts as a clear excursion when unloaded `good` reaches 10 % of the rail or
less. A width is the time between the first two half-rail crossings of the named node from 1 to
95 ns after the edge begins. The 0.600 V control is compared with the #340 step probe
(../20261205T155120Z-stepprobe); every centre is also compared, edge by edge, with the pre-#340
probe of the same centre (../20261205T145942Z-biasstep, issue #276). Simulated, never measured.
"""

import hashlib
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

import make_probe  # noqa: E402

CENTRES = (("0600", "0.600", "control"), ("0783", "0.783", ""), ("0850", "0.850", ""),
           ("0895", "0.895", ""), ("1000", "1.000", ""))
CORNERS = (("mos_tt", "tt", "1.20 V"), ("mos_ss", "ss", "1.08 V"), ("mos_ff", "ff", "1.32 V"))
LADDER = (1, 2, 3, 4, 5, 8)
REFERENCE = os.path.join(HERE, "..", "20261205T155120Z-stepprobe", "vmov_step.envelope.json")
PRE340 = os.path.join(HERE, "..", "20261205T145942Z-biasstep")
MINUS = "\u2212"


def read(path):
    with open(path, encoding="utf-8") as fh:
        return json.load(fh)


def sha256_file(path):
    with open(path, "rb") as fh:
        return hashlib.sha256(fh.read()).hexdigest()


def load(path):
    env = read(path)
    remote = env["environment"]["remote"]
    out = {"job": remote["job_id"], "launched": remote["client_launched_at"],
           "deck_sha256": env["environment"]["netlist_sha256"],
           "identity": env["environment"]["netlist_identity"], "corners": {}}
    for corner in env["corners"]:
        meas = {m["name"]: m for m in corner["measurements"]}
        vdd = corner["supply_v"]["Vdd"]

        def pct(name):
            return 100.0 * meas[name]["value"] / vdd

        def times(node, name):
            return (meas["%s_x50_%s" % (node, name)].get("crossings") or {}).get("times") or []

        edges = {}
        for index, size in make_probe.probe276.EDGES:
            name = make_probe.probe276.step_tag(index, size)
            sx, bx = times("still", name), times("badg", name)
            onset = make_probe.probe276.step_onset_ns(index) * 1e-9
            rec = {
                "size": size,
                "still": pct("still_min_" + name),
                "end": pct("still_end_s%02d" % index),
                "stillg": pct("stillg_min_" + name),
                "bad": pct("badg_max_" + name),
                "bad_end": pct("badg_end_s%02d" % index),
                "good": pct("goodg_min_" + name),
                "still_w": (sx[1] - sx[0]) * 1e9 if len(sx) >= 2 else None,
                "bad_w": (bx[1] - bx[0]) * 1e9 if len(bx) >= 2 else None,
                "still_t0": (sx[0] - onset) * 1e9 if sx else None,
            }
            rec["cls"] = "H" if rec["still"] >= 99.0 else ("D" if rec["still"] < 1.0 else "P")
            rec["clear"] = rec["good"] <= 10.0
            edges[index] = rec
        out["corners"][corner["process"]] = {
            "vdd": vdd, "quiet": pct("still_quiet_95n"), "quiet_bad": pct("badg_quiet_95n"),
            "edges": edges, "meas": meas}
    return out


def load_run(root, check_decks):
    run = {}
    for tag, _, _ in CENTRES:
        run[tag] = load(os.path.join(root, "vmov_step_%s.envelope.json" % tag))
        if check_decks:
            deck = sha256_file(os.path.join(HERE, "decks", "vmov_step_%s.spice" % tag))
            if run[tag]["deck_sha256"] != deck:
                raise SystemExit("summarize: the %s envelope did not run the committed deck" % tag)
    return run


def label(index):
    size = make_probe.probe276.EDGES[index - 1][1]
    return "%s%d mV (s%02d)" % ("+" if size > 0 else MINUS, abs(size), index)


def cell(rec, old=None):
    if rec["cls"] == "D":
        text = "<1 D"
    else:
        text = "%.1f %s" % (rec["still"], rec["cls"])
    if rec["still_w"] is not None:
        text += " \u00b7 %.1f ns" % rec["still_w"]
    if old is not None and old["cls"] != rec["cls"]:
        text += " (pre-#340 %s)" % old["cls"]
    return text


def bracket(edges, sign):
    pairs = {a: [edges[i] for i, s in make_probe.probe276.EDGES if s * sign > 0 and abs(s) == a] for a in LADDER}
    held = [a for a, recs in pairs.items() if all(r["cls"] == "H" for r in recs)]
    part = [a for a, recs in pairs.items() if any(r["cls"] == "P" for r in recs)]
    drop = [a for a, recs in pairs.items() if all(r["cls"] == "D" for r in recs)]
    clears = [a for a, recs in pairs.items() if any(r["clear"] for r in recs)]
    text = []
    for name, rungs in (("H", held), ("P", part), ("D", drop)):
        if rungs:
            text.append(name + " " + ", ".join(map(str, rungs)))
    return {"text": " \u00b7 ".join(text), "hmax": max(held) if held else None,
            "part": part, "dmin": min(drop) if drop else None,
            "clear": min(clears) if clears else None}


def name_part(part):
    return ", ".join("%d mV" % a for a in part) if part else "none"


def shift(now, base):
    changes, direction = [], 0
    for key, label_ in (("hmax", "largest held"), ("dmin", "smallest dropped")):
        if now[key] != base[key]:
            changes.append("%s %s \u2192 %s" % (label_, ("%d mV" % base[key]) if base[key] else "none",
                                                ("%d mV" % now[key]) if now[key] else "none"))
            if now[key] is not None and base[key] is not None:
                direction += 1 if now[key] < base[key] else -1
    if now["part"] != base["part"]:
        changes.append("partial at %s \u2192 %s" % (name_part(base["part"]), name_part(now["part"])))
    return changes, direction


def compare(run, base, tag, proc):
    parts, overall = [], 0
    for sign, name in ((1, "up"), (-1, "down")):
        changes, direction = shift(bracket(run[tag]["corners"][proc]["edges"], sign),
                                   bracket(base[tag]["corners"][proc]["edges"], sign))
        overall += direction
        parts.append("%s: %s" % (name, "; ".join(changes) if changes else "unchanged"))
    if all(p.endswith("unchanged") for p in parts):
        return "unchanged"
    return "%s (%s)" % ("; ".join(parts), "tightened" if overall > 0 else ("loosened" if overall < 0 else "mixed"))


def every_edge(run):
    return [(tag, proc, i, r) for tag, _, _ in CENTRES for proc, _, _ in CORNERS
            for i, r in run[tag]["corners"][proc]["edges"].items()]


def span(values, digits=1):
    values = [v for v in values if v is not None]
    if not values:
        return "\u2014"
    lo, hi = min(values), max(values)
    if round(hi, digits) == round(lo, digits):
        return "%.{0}f".format(digits) % lo
    return "%.{0}f\u2013%.{0}f".format(digits) % (lo, hi)


def lines(run, pre):
    out = []
    reference = read(REFERENCE)
    out += ["### Deck identity, jobs and the 0.600 V control", "",
            "| centre | deck `sha256` | klt netlist identity | batch job | launched (UTC) | control against the #340 step probe envelope |",
            "|---|---|---|---|---|---|"]
    for tag, volt, _ in CENTRES:
        this = run[tag]
        if tag == "0600":
            worst = []
            for corner in reference["corners"]:
                mine = this["corners"][corner["process"]]["meas"]
                deltas = [abs(mine[m["name"]]["value"] - m["value"]) for m in corner["measurements"]]
                worst.append("%s %.1e V" % (corner["process"][4:], max(deltas)))
            control = "control: largest difference over the 25 archived cards is " + ", ".join(worst)
        else:
            control = "candidate bias"
        out.append("| %s V | `sha256:%s` | `%s` | `%s` | %s | %s |" % (
            volt, this["deck_sha256"], this["identity"], this["job"], this["launched"][:19].replace("T", " "),
            control))
    edges = every_edge(run)
    old_edges = every_edge(pre)
    dropped = [r for _, _, _, r in edges if r["cls"] == "D"]
    partial = [r for _, _, _, r in edges if r["cls"] == "P"]
    held = [r for _, _, _, r in edges if r["cls"] == "H"]
    old_count = {c: sum(1 for _, _, _, r in old_edges if r["cls"] == c) for c in "HPD"}
    moves = {}
    for (_, _, _, r), (_, _, _, o) in zip(edges, old_edges):
        if o["cls"] != r["cls"]:
            moves["%s\u2192%s" % (o["cls"], r["cls"])] = moves.get("%s\u2192%s" % (o["cls"], r["cls"]), 0) + 1
    out += ["",
            "### Totals over the %d edge readings (5 centres \u00d7 3 corners \u00d7 24 edges)" % len(edges), "",
            "- held (H): %d (pre-#340 %d); least `STILL` %.2f %% of the rail; greatest XGN output peak %.2f %%." % (
                len(held), old_count["H"], min(r["still"] for r in held), max(r["bad"] for r in held)),
            "- partial (P): %d (pre-#340 %d); with a clear excursion at `good`: %d; with the XGN output reaching 1 %% of the rail or more: %d." % (
                len(partial), old_count["P"], sum(r["clear"] for r in partial), sum(r["bad"] >= 1.0 for r in partial)),
            "- dropped (D): %d (pre-#340 %d); least XGN output peak %.1f %% of the rail; `good` highest edge minimum %.2f %% of the rail; clear excursion on every one: %s." % (
                len(dropped), old_count["D"], min(r["bad"] for r in dropped), max(r["good"] for r in dropped),
                "yes" if all(r["clear"] for r in dropped) else "no"),
            "- clear excursion at `good`: %d of %d edges (pre-#340 %d); class changes against the pre-#340 probe at the same centre, corner and edge: %s." % (
                sum(r["clear"] for _, _, _, r in edges), len(edges), sum(r["clear"] for _, _, _, r in old_edges),
                ", ".join("%s %d" % (k, moves[k]) for k in sorted(moves)) if moves else "none"),
            "- quiet baseline: least `STILL` at 95 ns (5 ns before the first edge) %.2f %% of the rail; greatest XGN output %.2f %%." % (
                min(run[t]["corners"][p]["quiet"] for t, _, _ in CENTRES for p, _, _ in CORNERS),
                max(run[t]["corners"][p]["quiet_bad"] for t, _, _ in CENTRES for p, _, _ in CORNERS)),
            "- recovery: least `STILL` 95 ns after an edge %.2f %% of the rail; greatest XGN output 95 ns after an edge %.2f %%." % (
                min(r["end"] for _, _, _, r in edges), max(r["bad_end"] for _, _, _, r in edges)),
            "", "### Sampled step sizes by centre and corner", "",
            "| centre | corner | up steps (mV) | down steps (mV) | smallest sampled clear at `good` | against 0.600 V | against the pre-#340 sensor at this centre |",
            "|---|---|---|---|---|---|---|"]
    for tag, volt, _ in CENTRES:
        for proc, corner, _ in CORNERS:
            edges_ = run[tag]["corners"][proc]["edges"]
            up, down = bracket(edges_, 1), bracket(edges_, -1)
            clear = ", ".join("%s %s" % (name, ("%d mV" % b["clear"]) if b["clear"] else "none")
                              for name, b in (("up", up), ("down", down)))
            within = "reference row" if tag == "0600" else compare(run, run, tag, proc)
            out.append("| %s V | %s | %s | %s | %s | %s | %s |" % (
                volt, corner, up["text"], down["text"], clear, within, compare(run, pre, tag, proc)))
    out += ["", "### Least `STILL` minimum over the four edges of each amplitude, % of the corner's rail, pre-#340 / #340", "",
            "| centre | corner | " + " | ".join("%d mV" % a for a in LADDER) + " |",
            "|---|---|" + "---|" * len(LADDER)]
    for tag, volt, _ in CENTRES:
        for proc, corner, _ in CORNERS:
            cells = []
            for a in LADDER:
                pair = []
                for source in (pre, run):
                    recs = [r for i, r in source[tag]["corners"][proc]["edges"].items() if abs(r["size"]) == a]
                    pair.append("%.1f" % min(r["still"] for r in recs))
                cells.append("%s / %s" % tuple(pair))
            out.append("| %s V | %s | %s |" % (volt, corner, " | ".join(cells)))
    out += ["", "### `STILL` by edge: minimum 1\u201360 ns after the edge begins, % of the corner's rail, class, and time below half the rail", ""]
    for tag, volt, note in CENTRES:
        out += ["#### %s V%s" % (volt, " (%s)" % note if note else ""), "",
                "| edge | tt (1.20 V) | ss (1.08 V) | ff (1.32 V) |", "|---|---|---|---|",
                "| quiet, at 95 ns | %s |" % " | ".join("%.1f" % run[tag]["corners"][p]["quiet"] for p, _, _ in CORNERS)]
        for index in range(1, 25):
            out.append("| %s | %s |" % (label(index), " | ".join(
                cell(run[tag]["corners"][p]["edges"][index], pre[tag]["corners"][p]["edges"][index])
                for p, _, _ in CORNERS)))
        out.append("")
    out += ["### XGN section at the partial swings and at dropped edges without a clear excursion", "",
            "| centre | corner | edge | `STILL` (20 fF) min % | gate input min % | XGN output peak % | `good` min % | XGN output pulse |",
            "|---|---|---|---|---|---|---|---|"]
    for tag, volt, _ in CENTRES:
        for proc, corner, _ in CORNERS:
            for index, rec in run[tag]["corners"][proc]["edges"].items():
                if rec["cls"] == "P" or (1.0 <= rec["bad"] < 99.0) or (rec["cls"] == "D" and not rec["clear"]):
                    verdict = ("clear, %.1f ns" % rec["bad_w"]) if rec["clear"] else (
                        "moves, no clear" if rec["bad"] >= 1.0 else "none")
                    out.append("| %s V | %s | %s | %.1f | %.1f | %.1f | %.1f | %s |" % (
                        volt, corner, label(index), rec["still"], rec["stillg"], rec["bad"],
                        rec["good"], verdict))
    out += ["", "### Dropped edges: onset of the `STILL` pulse after the edge begins, its width, and the XGN output pulse against it (ns)", "",
            "| centre | corner | amplitude | dropped / edges | `STILL` reaches half the rail | `STILL` below half the rail | XGN output pulse shorter than `STILL` low |",
            "|---|---|---|---|---|---|---|"]
    for tag, volt, _ in CENTRES:
        for proc, corner, _ in CORNERS:
            for a in LADDER:
                recs = [r for r in run[tag]["corners"][proc]["edges"].values()
                        if abs(r["size"]) == a and r["cls"] == "D"]
                if recs:
                    out.append("| %s V | %s | %d mV | %d / 4 | %s | %s | %s |" % (
                        volt, corner, a, len(recs), span([r["still_t0"] for r in recs]),
                        span([r["still_w"] for r in recs]),
                        span([r["still_w"] - r["bad_w"] for r in recs], 2)))
    out += ["", "### Quiet baseline and recovery", "",
            "| centre | quiet `STILL` tt / ss / ff, % | least `STILL` 95 ns after an edge, tt / ss / ff, % | greatest XGN output 95 ns after an edge, tt / ss / ff, % |",
            "|---|---|---|---|"]
    for tag, volt, _ in CENTRES:
        corners_ = [run[tag]["corners"][p] for p, _, _ in CORNERS]
        out.append("| %s V | %s | %s | %s |" % (
            volt,
            " / ".join("%.1f" % c["quiet"] for c in corners_),
            " / ".join("%.1f" % min(r["end"] for r in c["edges"].values()) for c in corners_),
            " / ".join("%.1f" % max(r["bad_end"] for r in c["edges"].values()) for c in corners_)))
    return out


def main(argv):
    run = load_run(HERE, True)
    pre = load_run(PRE340, False)
    out = lines(run, pre)
    if "--check" not in argv[1:]:
        print("\n".join(out))
        return 0
    with open(os.path.join(HERE, "record.md"), encoding="utf-8") as fh:
        record = fh.read().splitlines()
    missing = [line for line in out if line and line not in record]
    for line in missing:
        print("summarize: record.md lacks: %s" % line[:120])
    print("summarize: %s" % ("stale" if missing else "ok"))
    return 3 if missing else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
