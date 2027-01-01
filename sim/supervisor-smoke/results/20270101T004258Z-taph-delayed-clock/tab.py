#!/usr/bin/env python3
"""Reduce the #511 reports to the tables quoted in record.md (tables.txt).

Run from any directory: python3 -I tab.py > tables.txt
Stdlib only. Reads out/<request>/report.json, ss-ordered/*.envelope.json, the
tt smoke envelope in ../20270101T005927Z and the archived #509 draw table.

A unit that did not complete, or lacks a reading, is listed as UNGRADED and
takes no part in a bracket. A request with no report is listed as ungraded.
The reducer raises if a capture is not monotonic in pin lead, if a mismatch
draw's seeds differ between leads, or if the mismatch shards ran different
ngspice builds (pooling builds would need the common-source-point check of the
archived reducer; this run has one build, so no pooling takes place).
"""

import json
import re
import statistics
from pathlib import Path

HERE = Path(__file__).resolve().parent
RESULTS = HERE.parent
VDD = {"ss": 1.08, "tt": 1.2, "ff": 1.32, "sf": 1.08}
PVT = {"ss": "mos_ss / 1.080 V / 125 C", "tt": "mos_tt / 1.200 V / 27 C",
       "ff": "mos_ff / 1.320 V / -40 C", "sf": "mos_sf / 1.080 V / 125 C"}
UNGRADED = []


def shards(report):
    """(job_id, ngspice binary sha256, capacity wait requested) per fleet job."""
    remote = report["environment"].get("remote") or {}
    out = []
    for s in remote.get("fleet") or [remote]:
        build = ((s.get("worker_environment") or {}).get("simulator") or {}).get("binary_sha256", "?")
        wait = (s.get("capacity_wait") or {}).get("requested_s")
        out.append((s.get("job_id"), build, wait))
    return out


def units(name):
    """Yield (unit, readings) for the graded units of one collected report."""
    path = HERE / "out" / name / "report.json"
    if not path.is_file():
        print(f"  {name}: no report -> ungraded")
        UNGRADED.append(f"{name}: request has no report")
        return
    report = json.loads(path.read_text())
    if "corners" not in report:  # a refused or failed submission
        print(f"  {name}: report has no units -> ungraded")
        UNGRADED.append(f"{name}: report has no units (status {report.get('status')})")
        return
    jobs = shards(report)
    builds = sorted({b[:12] for _, b, _ in jobs})
    waits = sorted({w for _, _, w in jobs}, key=str)
    print(f"  {name}: {len(report['corners'])} units, report status {report['status']}, "
          f"ngspice build(s) {', '.join(builds)}, capacity wait requested {waits} s, "
          f"job(s) {', '.join(str(j) for j, _, _ in jobs)}")
    for unit in report["corners"]:
        ok = unit.get("engine_exit_code") == 0 and not unit.get("engine_killed_by_signal")
        readings = {m["name"]: m.get("value") for m in unit["measurements"]}
        if not ok or any(v is None for v in readings.values()):
            print(f"    UNGRADED {unit['corner_id']}")
            UNGRADED.append(f"{name}: {unit['corner_id']}")
            continue
        yield unit, readings


def pin_ps(r):
    # Crossings are reported to six significant digits: 0.01 ps near 1.5 ns.
    return round((r["t_ref_r2"] - r["t_taph_f"]) * 1e12, 2)


def bracket(points, half):
    """(last stale-high lead, first low lead, monotonic) from (lead, bup_end)."""
    high = [p for p, v in points if v >= half]
    low = [p for p, v in points if v < half]
    if not high or not low:
        return (max(high) if high else None), (min(low) if low else None), None
    return max(high), min(low), max(high) < min(low)


def setup():
    print("\n== Nominal falling-TAPH setup. Pin lead = REF 50 % rise - TAPH 50 % fall (ps); "
          "b_up scored at 2.4 ns against half rail")
    rows = []
    for corner, vdd in VDD.items():
        points, delays, peaks = [], [], []
        for name in (f"setup_{corner}", f"fine_{corner}"):
            for _, r in units(name):
                points.append((pin_ps(r), r["bup_end"]))
                if r["bup_end"] < vdd / 2:
                    peaks.append((r["bup_max"], r["over_pk"]))
                if "t_refd_r2" in r:
                    delays.append((r["t_refd_r2"] - r["t_ref_r2"]) * 1e12)
        if not points:
            print(f"{corner}: ungraded")
            continue
        last, first, mono = bracket(points, vdd / 2)
        assert mono, f"{corner}: capture is not monotonic in pin lead"
        near = sorted(points, key=lambda pv: abs(pv[0] - 100))[:2]
        assert all(v < vdd / 2 for _, v in near), f"{corner}: a point next to 100 ps is stale high"
        rows.append((corner, last, first, len(points), min(p for p, _ in points), max(p for p, _ in points),
                     near, max(p[0] for p in peaks), max(p[1] for p in peaks), min(delays), max(delays)))
    print("\ncorner  PVT                        last stale-high  first low  width  margin to 100 ps  "
          "points  pin-lead range        REF->refd 50 % rise  first-low lead to refd rise")
    for corner, last, first, n, lo, hi, _, _, _, d0, d1 in rows:
        print(f"{corner:6}  {PVT[corner]:25}  {last:15.2f}  {first:9.2f}  {first - last:5.2f}  {100 - first:16.2f}  "
              f"{n:6}  {lo:7.2f} to {hi:6.2f}  {d0:8.1f} to {d1:5.1f}  {first + d0:12.1f} to {first + d1:5.1f}")
    print("\nrefd is the delayed sampling clock (win_det.XCK2 output); its 50 % rise is the effective sampling edge. "
          "It is read in the fine_* units only.\nfirst-low lead to refd rise = first-low pin lead + REF->refd delay.")
    print("\nAll listed captures are monotonic in pin lead (every stale-high point lies below every low point).")
    print("100 ps classification (the two sampled pin leads nearest 100 ps, settled b_up):")
    for corner, _, _, _, _, _, near, bmax, opk, _, _ in rows:
        print(f"  {corner}: " + ", ".join(f"{p:.2f} ps -> {v * 1e3:.2f} mV (low)" for p, v in near)
              + f"; over all low captures max b_up {bmax * 1e3:.1f} mV, max OVER {opk * 1e3:.2f} mV; "
              f"half rail {VDD[corner] * 500:.0f} mV -> captures low at 100 ps")


def mismatch():
    print("\n== ss MOS mismatch (mos_ss_mismatch / 1.080 V / 125 C), 32 draws, seed 20261211, "
          "vary mismatch, seed_scope shared")
    path = HERE / "out/mc_ss/report.json"
    builds = {b for _, b, _ in shards(json.loads(path.read_text()))}
    assert len(builds) == 1, f"mismatch shards ran different ngspice builds: {builds}"
    draws, seeds, delays = {}, {}, []
    for unit, r in units("mc_ss"):
        sample = unit["monte_carlo"]
        k = sample["sample_index"]
        seed = (sample["seed"], sample["process_seed"], sample["mismatch_seed"])
        assert seeds.setdefault(k, seed) == seed, f"draw {k}: seed differs between leads"
        draws.setdefault(k, []).append((pin_ps(r), r["bup_end"]))
        delays.append((r["t_refd_r2"] - r["t_ref_r2"]) * 1e12)
    assert sorted(draws) == list(range(32)), "not all 32 draws are present"
    sizes = {len(v) for v in draws.values()}
    print(f"  one build for all shards ({builds.pop()[:12]}): no cross-build pooling. "
          f"Source leads per draw: {sorted(sizes)}; seeds identical across the leads of each draw.")
    archive = {}
    table = RESULTS / "20261231T214338Z-taph-100ps-settle/mc_tab_settle.txt"
    for line in table.read_text().splitlines():
        f = line.split()
        if len(f) == 5 and f[0].isdigit():
            archive[int(f[0])] = (float(f[1]), float(f[2]), f[4])
    assert sorted(archive) == list(range(32)), "archived draw table is incomplete"
    lasts, firsts, count, moved = [], [], {"pass": 0, "fail": 0, "unresolved": 0}, []
    print("\n      ------------- this run (changed DUT) -------------   --- archived #509 baseline ---")
    print("draw  last high  first low  width  at 100 ps  100 - first low   last high  first low  at 100 ps   first low moved by")
    for k, points in sorted(draws.items()):
        last, first, mono = bracket(points, VDD["ss"] / 2)
        assert mono, f"draw {k}: capture is not bracketed and monotonic"
        result = "pass" if first < 100 else "fail" if last > 100 else "unresolved"
        count[result] += 1
        a = archive[k]
        lasts.append(last)
        firsts.append(first)
        moved.append(a[1] - first)
        print(f"{k:4}  {last:9.2f}  {first:9.2f}  {first - last:5.2f}  {result:9}  {100 - first:15.2f}   "
              f"{a[0]:9.2f}  {a[1]:9.2f}  {a[2]:9}   {a[1] - first:18.2f}")
    fails = sum(v[2] == "fail" for v in archive.values())
    print(f"\nAt 100 ps, {len(draws)} draws: {count['fail']} fail, {count['pass']} pass, {count['unresolved']} unresolved "
          f"(archived baseline: {fails} fail, {32 - fails} pass). A simulated sample count, not a yield.")
    print(f"first-low pin lead over the 32 draws: min {min(firsts):.2f}, median {statistics.median(firsts):.2f}, "
          f"max {max(firsts):.2f}, mean {statistics.mean(firsts):.2f}, sample sigma {statistics.stdev(firsts):.2f} ps; "
          f"largest last stale-high {max(lasts):.2f} ps")
    print(f"smallest margin 100 - first low: {100 - max(firsts):.2f} ps (draw {firsts.index(max(firsts))}); "
          f"bracket widths {min(f - l for f, l in zip(firsts, lasts)):.2f} to {max(f - l for f, l in zip(firsts, lasts)):.2f} ps; "
          f"first-low shift against the archive {min(moved):.2f} to {max(moved):.2f} ps")
    direct = [(p, v) for pts in draws.values() for p, v in pts if 85 < p < 115]
    print(f"units sampled at pin leads of {min(p for p, _ in direct):.2f} to {max(p for p, _ in direct):.2f} ps: "
          f"{len(direct)}, stale high among them: {sum(v >= VDD['ss'] / 2 for _, v in direct)}")
    print(f"REF->refd 50 % rise over all units: {min(delays):.1f} to {max(delays):.1f} ps")


def rise():
    print("\n== Rising TAPH. Offset = TAPH 50 % rise - REF 50 % rise at the pins (ps); b_up scored at 2.4 ns")
    rows = []
    for corner in ("ss", "tt", "ff"):
        points = [(round((r["t_taph_r"] - r["t_ref_r2"]) * 1e12, 2), r["bup_end"], r["bup_max"], r["over_pk"])
                  for _, r in units(f"rise_{corner}")]
        if not points:
            print(f"{corner}: ungraded")
            continue
        half = VDD[corner] / 2
        high = [p for p in points if p[1] >= half]
        low = [p for p in points if p[1] < half]
        assert high and low and max(p[0] for p in high) < min(p[0] for p in low), f"{corner}: not monotonic"
        steps = sorted(b[0] - a[0] for a, b in zip(sorted(points), sorted(points)[1:]))
        rows.append((corner, max(p[0] for p in high), min(p[0] for p in low), min(p[0] for p in points),
                     max(p[0] for p in points), len(points), steps[0], steps[-1],
                     max(p[2] for p in low), max(p[3] for p in low), half))
    print("\ncorner  latest captured high  first not captured  tested range       points  pin step      "
          "late rises settling low: peak b_up  peak OVER  half rail")
    for c, hi, lo, t0, t1, n, s0, s1, bmax, opk, half in rows:
        print(f"{c:6}  {hi:20.2f}  {lo:18.2f}  {t0:7.2f} to {t1:6.2f}  {n:6}  {s0:5.2f}-{s1:5.2f}  "
              f"{bmax * 1e3:29.1f} mV  {opk * 1e3:6.2f} mV  {half * 1e3:6.0f} mV")


def level(r, node, half):
    lo, hi = r[f"{node}_min"], r[f"{node}_max"]
    return "H" if lo > half else "L" if hi < half else "M"


def spans(rows, node):
    out, prev = [], None
    for d in sorted(rows):
        if rows[d][node] != prev:
            out.append([d, d, rows[d][node]])
            prev = rows[d][node]
        out[-1][1] = d
    return ", ".join(f"{s} {a:.2f}-{b:.2f}" if a != b else f"{s} {a:.2f}" for a, b, s in out)


def periodic():
    print("\n== Periodic bench, one delay d per unit (d in T = 1 ns). H = min over 12-20 ns above half rail, "
          "L = max below, M = neither")
    for corner in ("ss", "tt", "ff"):
        half = VDD[corner] / 2
        for name, label in ((f"nearlock_{corner}", "near lock"), (f"overdelay_{corner}", "over-delay")):
            rows = {unit["supply_v"]["Vd"]: {n: level(r, n, half) for n in ("bup", "aup", "adnn", "over", "set", "rst")}
                    for unit, r in units(name)}
            if not rows:
                print(f"   {corner} {label}: ungraded")
                continue
            ds = sorted(rows)
            print(f"   {corner} {label}: {len(ds)} delays, {ds[0]:.2f} to {ds[-2 if ds[-1] == 1.8 and label == 'near lock' else -1]:.2f} T"
                  + (" and the 1.80 T control" if label == "near lock" and ds[-1] == 1.8 else ""))
            for node in ("bup", "aup", "adnn", "over", "set", "rst"):
                print(f"      {node:4}: {spans(rows, node)}")


def ordered():
    print("\n== ss ordered phase sweep (the archived 20261210T201000Z-near-lock bench on the changed DUT), "
          "one local unit")
    done = False
    for path in sorted((HERE / "ss-ordered").glob("*.envelope.json")):
        report = json.loads(path.read_text())
        unit = report["corners"][0]
        got = {m["name"]: m.get("value") for m in unit["measurements"]}
        have = sum(v is not None for v in got.values())
        env = report["environment"]
        print(f"  {path.name}: report status {report['status']}, backend {env['backend']['resolved']}, "
              f"ngspice {env['engine_build']['binary_sha256'][:12]} (launcher target "
              f"{(env['engine_build'].get('launcher_target_sha256') or '?')[:12]}), runtime {unit.get('runtime_s')} s, "
              f"{have} of {len(got)} readings")
        if unit.get("engine_exit_code") != 0 or have != len(got):
            print("    UNGRADED (unit did not complete)")
            UNGRADED.append(f"ss-ordered/{path.name}: unit did not complete ({have} of {len(got)} readings)")
            continue
        done = True
        plateaus = {}
        for name, value in got.items():
            m = re.fullmatch(r"(bup|aup|adnn|over|set|rst)_(\d+)_(min|max)", name)
            if m:
                plateaus.setdefault(int(m.group(2)) / 1000, {})[f"{m.group(1)}_{m.group(3)}"] = value
        rows = {d: {n: level(r, n, VDD["ss"] / 2) for n in ("bup", "aup", "adnn", "over", "set", "rst")}
                for d, r in plateaus.items()}
        print(f"    {len(rows)} plateaus: " + " ".join(f"{d:.3f}" for d in sorted(rows)))
        print("    d/T    b_up a_up a_dn_n OVER set RST   RST min (V)  RST max (V)")
        for d in sorted(rows):
            r = rows[d]
            print(f"    {d:.3f}  {r['bup']:4} {r['aup']:4} {r['adnn']:6} {r['over']:4} {r['set']:3} {r['rst']:3}  "
                  f"{plateaus[d]['rst_min']:12.5f} {plateaus[d]['rst_max']:12.5f}")
    if not done:
        print("  no completed unit: the ss ordered sweep is ungraded")


def smoke():
    print("\n== tt smoke gates (sim/supervisor-smoke/run.sh, tt / 1.200 V / 27 C, local single unit)")
    report = json.loads((RESULTS / "20270101T005927Z/sup.envelope.json").read_text())
    unit = report["corners"][0]
    print(f"  report status {report['status']}, unit {unit['corner_id']} status {unit['status']}, "
          f"deck sha256 {report['environment']['netlist_sha256'][:12]}")
    for m in unit["measurements"]:
        print(f"    {m['name']:15} {m['value']:.6e} s  {m['status']}")
    assert report["status"] == "pass" and all(m["status"] == "pass" for m in unit["measurements"])
    assert len(unit["measurements"]) == 6


if __name__ == "__main__":
    setup()
    mismatch()
    rise()
    periodic()
    ordered()
    smoke()
    for receipt in sorted((HERE / "out").glob("*/batch-receipt.json")):
        if not (receipt.parent / "report.json").is_file():
            job = json.loads(receipt.read_text())
            UNGRADED.append(f"out/{receipt.parent.name}: job {job['job_id']} ({job['unit_count']} units) was staged, "
                            f"receipt state '{job['state']}', never launched and never collected")
    print("\n== Ungraded (missing or failed units and requests)")
    for entry in UNGRADED or ["none"]:
        print(f"  {entry}")
