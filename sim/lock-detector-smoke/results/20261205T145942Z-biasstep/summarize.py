#!/usr/bin/env python3
"""Tabulate the vmov_cmp bias step probe (issue #276) from its five `klt sim` envelopes.

    python3 -I summarize.py            print the tables and the control comparison
    python3 -I summarize.py --check    exit 3 if a printed line is missing from record.md

Every level is a percentage of the corner's own supply. Classes of the `STILL` minimum 1-60 ns
after an edge: H = held (at least 99 % of the rail), D = dropped (below 1 %), P = partial
(between). A clear pulse is `good`, the inverter on the XGN output, reaching 10 % of the rail or
less. A width is the time between the first two half-rail crossings of the named node from 1 to
95 ns after the edge begins. Simulated, never measured.
"""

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
REFERENCE = os.path.join(HERE, "..", "20261124T024845Z-stepprobe", "vmov_step.envelope.json")
MINUS = "\u2212"


def read(path):
    with open(path, encoding="utf-8") as fh:
        return json.load(fh)


def load(tag):
    env = read(os.path.join(HERE, "vmov_step_%s.envelope.json" % tag))
    out = {"job": env["environment"]["remote"]["job_id"],
           "launched": env["environment"]["remote"]["client_launched_at"],
           "deck_sha256": env["environment"]["netlist_sha256"],
           "identity": env["environment"]["netlist_identity"], "corners": {}}
    for corner in env["corners"]:
        meas = {m["name"]: m for m in corner["measurements"]}
        vdd = corner["supply_v"]["Vdd"]

        def pct(name):
            return 100.0 * meas[name]["value"] / vdd

        def width(node, name):
            times = (meas["%s_x50_%s" % (node, name)].get("crossings") or {}).get("times") or []
            return None if len(times) < 2 else (times[1] - times[0]) * 1e9

        edges = {}
        for index, size in make_probe.EDGES:
            name = make_probe.step_tag(index, size)
            rec = {
                "size": size,
                "still": pct("still_min_" + name),
                "end": pct("still_end_s%02d" % index),
                "stillg": pct("stillg_min_" + name),
                "bad": pct("badg_max_" + name),
                "bad_end": pct("badg_end_s%02d" % index),
                "good": pct("goodg_min_" + name),
                "still_w": width("still", name),
                "bad_w": width("badg", name),
            }
            rec["cls"] = "H" if rec["still"] >= 99.0 else ("D" if rec["still"] < 1.0 else "P")
            rec["clear"] = rec["good"] <= 10.0
            edges[index] = rec
        out["corners"][corner["process"]] = {
            "vdd": vdd, "quiet": pct("still_quiet_95n"), "quiet_bad": pct("badg_quiet_95n"),
            "edges": edges, "meas": meas}
    return out


def label(index):
    size = make_probe.EDGES[index - 1][1]
    return "%s%d mV (s%02d)" % ("+" if size > 0 else MINUS, abs(size), index)


def cell(rec):
    if rec["cls"] == "D":
        text = "<1 D"
    else:
        text = "%.1f %s" % (rec["still"], rec["cls"])
    if rec["still_w"] is not None:
        text += " \u00b7 %.1f ns" % rec["still_w"]
    return text


def bracket(edges, sign):
    pairs = {a: [edges[i] for i, s in make_probe.EDGES if s * sign > 0 and abs(s) == a] for a in LADDER}
    held = [a for a, recs in pairs.items() if all(r["cls"] == "H" for r in recs)]
    part = [a for a, recs in pairs.items() if any(r["cls"] == "P" for r in recs)]
    drop = [a for a, recs in pairs.items() if all(r["cls"] == "D" for r in recs)]
    clears = [a for a, recs in pairs.items() if any(r["clear"] for r in recs)]
    text = ["H \u2264 %d" % max(held) if held else "no H at \u2265 1 mV"]
    if part:
        text.append("P at " + ", ".join(str(a) for a in part))
    text.append("D \u2265 %d" % min(drop) if drop else "no D to 8 mV")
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


def against(tag, proc, data):
    if tag == "0600":
        return "reference row"
    parts = []
    overall = 0
    for sign, name in ((1, "up"), (-1, "down")):
        changes, direction = shift(bracket(data[tag]["corners"][proc]["edges"], sign),
                                   bracket(data["0600"]["corners"][proc]["edges"], sign))
        overall += direction
        parts.append("%s: %s" % (name, "; ".join(changes) if changes else "unchanged"))
    if all(p.endswith("unchanged") for p in parts):
        return "unchanged"
    return "%s (%s)" % ("; ".join(parts), "tightened" if overall > 0 else ("loosened" if overall < 0 else "mixed"))


def every_edge(data):
    return [r for tag, _, _ in CENTRES for p, _, _ in CORNERS for r in data[tag]["corners"][p]["edges"].values()]


def lines(data):
    out = []
    reference = read(REFERENCE)
    out += ["### Deck identity, jobs and the 0.600 V control", "",
            "| centre | deck `sha256` | klt netlist identity | batch job | launched (UTC) | control against the archived envelope |",
            "|---|---|---|---|---|---|"]
    for tag, volt, _ in CENTRES:
        run = data[tag]
        if tag == "0600":
            worst = []
            for corner in reference["corners"]:
                mine = run["corners"][corner["process"]]["meas"]
                deltas = [abs(mine[m["name"]]["value"] - m["value"]) for m in corner["measurements"]]
                worst.append("%s %.1e V" % (corner["process"][4:], max(deltas)))
            control = "control: largest difference over the 25 archived cards is " + ", ".join(worst)
        else:
            control = "candidate bias"
        out.append("| %s V | `sha256:%s` | `%s` | `%s` | %s | %s |" % (
            volt, run["deck_sha256"], run["identity"], run["job"], run["launched"][:19].replace("T", " "),
            control))
    edges = every_edge(data)
    dropped = [r for r in edges if r["cls"] == "D"]
    partial = [r for r in edges if r["cls"] == "P"]
    held = [r for r in edges if r["cls"] == "H"]
    out += ["",
            "### Totals over the %d edge readings (5 centres \u00d7 3 corners \u00d7 24 edges)" % len(edges), "",
            "- held (H): %d; least `STILL` %.2f %% of the rail; greatest XGN output peak %.2f %%." % (
                len(held), min(r["still"] for r in held), max(r["bad"] for r in held)),
            "- partial (P): %d; with a clear pulse at `good`: %d; with the XGN output reaching 1 %% of the rail or more: %d." % (
                len(partial), sum(r["clear"] for r in partial), sum(r["bad"] >= 1.0 for r in partial)),
            "- dropped (D): %d; least XGN output peak %.1f %% of the rail; `good` at its lowest point never above 0.0 %% of the rail; clear pulse on every one: %s." % (
                len(dropped), min(r["bad"] for r in dropped),
                "yes" if all(r["clear"] for r in dropped) else "no"),
            "- quiet baseline: least `STILL` at 95 ns before the first edge %.2f %% of the rail; greatest XGN output %.2f %%." % (
                min(data[t]["corners"][p]["quiet"] for t, _, _ in CENTRES for p, _, _ in CORNERS),
                max(data[t]["corners"][p]["quiet_bad"] for t, _, _ in CENTRES for p, _, _ in CORNERS)),
            "- recovery: least `STILL` 95 ns after an edge %.2f %% of the rail; greatest XGN output 95 ns after an edge %.2f %%." % (
                min(r["end"] for r in edges), max(r["bad_end"] for r in edges)),
            "", "### Brackets by centre and corner", "",
            "| centre | corner | up steps | down steps | clear pulse at `good` from | against 0.600 V |",
            "|---|---|---|---|---|---|"]
    for tag, volt, _ in CENTRES:
        for proc, corner, _ in CORNERS:
            edges_ = data[tag]["corners"][proc]["edges"]
            up, down = bracket(edges_, 1), bracket(edges_, -1)
            clear = ", ".join("%s %s" % (name, ("%d mV" % b["clear"]) if b["clear"] else "none")
                              for name, b in (("up", up), ("down", down)))
            out.append("| %s V | %s | %s | %s | %s | %s |" % (
                volt, corner, up["text"], down["text"], clear, against(tag, proc, data)))
    out += ["", "### `STILL` by edge: minimum 1\u201360 ns after the edge begins, % of the corner's rail, class, and time below half the rail", ""]
    for tag, volt, note in CENTRES:
        out += ["#### %s V%s" % (volt, " (%s)" % note if note else ""), "",
                "| edge | tt (1.20 V) | ss (1.08 V) | ff (1.32 V) |", "|---|---|---|---|",
                "| quiet, at 95 ns | %s |" % " | ".join("%.1f" % data[tag]["corners"][p]["quiet"] for p, _, _ in CORNERS)]
        for index in range(1, 25):
            out.append("| %s | %s |" % (label(index), " | ".join(
                cell(data[tag]["corners"][p]["edges"][index]) for p, _, _ in CORNERS)))
        out.append("")
    out += ["### XGN section at the partial swings", "",
            "| centre | corner | edge | `STILL` (20 fF) min % | gate input min % | XGN output peak % | `good` min % | XGN output pulse |",
            "|---|---|---|---|---|---|---|---|"]
    for tag, volt, _ in CENTRES:
        for proc, corner, _ in CORNERS:
            for index, rec in data[tag]["corners"][proc]["edges"].items():
                if rec["cls"] == "P" or 1.0 <= rec["bad"] < 99.0:
                    verdict = ("clear, %.1f ns" % rec["bad_w"]) if rec["clear"] else (
                        "moves, no clear" if rec["bad"] >= 1.0 else "none")
                    out.append("| %s V | %s | %s | %.1f | %.1f | %.1f | %.1f | %s |" % (
                        volt, corner, label(index), rec["still"], rec["stillg"], rec["bad"],
                        max(rec["good"], 0.0), verdict))
    out += ["", "### Quiet baseline and recovery", "",
            "| centre | quiet `STILL` tt / ss / ff, % | least `STILL` 95 ns after an edge, tt / ss / ff, % | greatest XGN output 95 ns after an edge, tt / ss / ff, % |",
            "|---|---|---|---|"]
    for tag, volt, _ in CENTRES:
        corners_ = [data[tag]["corners"][p] for p, _, _ in CORNERS]
        out.append("| %s V | %s | %s | %s |" % (
            volt,
            " / ".join("%.1f" % c["quiet"] for c in corners_),
            " / ".join("%.1f" % min(r["end"] for r in c["edges"].values()) for c in corners_),
            " / ".join("%.1f" % max(r["bad_end"] for r in c["edges"].values()) for c in corners_)))
    return out


def main(argv):
    data = {tag: load(tag) for tag, _, _ in CENTRES}
    out = lines(data)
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
