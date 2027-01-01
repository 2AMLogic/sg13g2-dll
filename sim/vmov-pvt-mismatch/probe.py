#!/usr/bin/env python3
"""Stage a vmov_cmp receiver step ladder on the committed schematic export."""

import argparse
import hashlib
import itertools
import json
import math
import os
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
SIM = HERE.parent
ROOT = SIM.parent
sys.path.insert(0, str(SIM / "harness"))
import gridspec

DUT = ROOT / "design/netlist/lock_detector.spice"
GRID = SIM / "corners.json"
BIASES = (600, 783, 850, 895, 1000)  # mV
LADDER = (1, 2, 3, 4, 5, 6, 7, 8, 12, 20)
DIRECTIONS = ("up", "dn")
HOLD = 700  # ns on the stepped level
REST = 1100  # ns back at the centre before the next challenge
START = 100
END = START + 2 * len(LADDER) * (HOLD + REST)
SEED = 20270101
TYP = ("typ", "typ")
EXTREMA = tuple(p for p in itertools.product(("typ", "bcs", "wcs"), repeat=2) if p != TYP)
VECTORS = ("v(still)", "v(bad)", "v(good)", "v(lag)", "i(vsense)")


def events():
    for i, (amplitude, direction) in enumerate(itertools.product(LADDER, DIRECTIONS)):
        yield direction, amplitude, START + i * (HOLD + REST)


def deck(netlist):
    # The detector tail includes the real GOOD fan-out, latch reset path and output load.
    # Only the two qualifying inputs and REF are forced to static levels.
    tail = netlist.split("XMOV VCTRL still VDD VSS vmov_cmp\n", 1)[1].split(".ends", 1)[0]
    points = ["0 0"]
    for direction, amplitude, t in events():
        level = amplitude if direction == "up" else -amplitude
        points.append(f"+ {t}n 0 {t}.2n {level}m {t + HOLD}n {level}m {t + HOLD}.2n 0")
    return netlist + f"""
* #323 qualified receiver, REF stopped. Vsense positive from Vdd into the sensor.
.subckt receiver s1 s2_n still bad good REF LOCK VDD VSS
{tail}.ends
Vdd vdd 0 1.2
Vsense vdd svdd 0
Vbias bias 0 0.600
Vstep ctrl bias PWL({chr(10).join(points)})
XMOV ctrl still svdd 0 vmov_cmp
Xrec vdd vdd still bad good 0 lock vdd 0 receiver
Cload lock 0 20f
Blag lag 0 V=v(xmov.vsb0)-v(xmov.vsb)
"""


def measure(name, expression, unit="V"):
    return {"name": name, "spice": f".meas tran {name} {expression}", "unit": unit}


def measurements():
    cards = [measure("quiet_i", "avg i(vsense) from=50n to=99n", "A"),
             measure("dc_lag", "avg v(lag) from=50n to=99n")]
    for node in ("still", "bad", "good"):
        cards.append({"name": f"{node}_x", "crossings": {"signal": f"v({node})",
                      "level": {"frac_of": "Vdd", "fraction": 0.5}, "edge": "either",
                      "max": 512}})
    for direction, amplitude, t in events():
        tag = f"{direction}{amplitude}"
        # Include the complete outward transition, including narrow BAD/GOOD pulses.
        for node, op in (("still", "min"), ("bad", "max"), ("good", "min")):
            cards.append(measure(f"{tag}_{node}", f"{op} v({node}) from={t}n to={t + HOLD}n"))
    # The recovery window at the centre is also the next challenge's baseline.
    ends = [t for _, _, t in events()] + [END]
    for i, end in enumerate(ends):
        for node in ("still", "good", "bad", "lag"):
            for op in ("min", "max"):
                name = f"q{i}_{node}_{op}"
                cards.append(measure(name, f"{op} v({node}) from={end-40}n to={end-1}n"))
    return cards


def corner_grid(reduced=False, path=GRID):
    if reduced:
        return gridspec.load_reduced_set(path)["units"]
    return list(gridspec.iter_request_corners({"corners": gridspec.load_corners(path)}))


def unit(corner, bias, passive=TYP, mismatch=False):
    suffix = "_mismatch" if mismatch else ""
    mos = corner["process"] + suffix
    sections = [dict(p, section=p["section"].replace("typ", value) + suffix)
                for p, value in zip(gridspec.PASSIVES, passive, strict=True)]
    # Keep process identity unique even when two units differ only in passives.
    bundle = gridspec.process_bundle(mos, sections)
    bundle["name"] = ".".join((mos, *(s["section"] for s in sections)))
    return dict(corner, process=bundle, supply_v={**corner["supply_v"], "Vbias": bias / 1000})


def stages(mode, extra=(), grid_file=GRID):
    reduced = corner_grid(reduced=True, path=grid_file)
    if mode == "smoke":
        tt = next(c for c in reduced if c["process"] == "mos_tt")
        yield "tt0600", [unit(tt, 600)], None
    elif mode == "nominal":
        for bias in BIASES:
            yield f"nominal{bias}", [unit(c, bias) for c in corner_grid(path=grid_file)], None
    elif mode == "passive":
        grid = corner_grid(path=grid_file)
        for bias in BIASES:
            corners = [c for c in grid if c in reduced or
                       (c["process"], c["supply_v"]["Vdd"], c["temperature_c"], bias) in extra]
            yield f"passive{bias}", [unit(c, bias, p) for c in corners for p in EXTREMA], None
    else:
        for bias in (600, 895):
            for c in reduced:
                count = 32 if mode == "mismatch" else 2
                mc = gridspec.monte_carlo_block(count, SEED, "mismatch", seed_scope="shared")
                yield f"{mode}{bias}_{c['process']}", [unit(c, bias, mismatch=mode != "control")], mc


def stage(out, mode, pdk_root, extra, max_step):
    pdk_root = pdk_root.resolve()
    subprocess.run([SIM / "check-pins.sh"], check=True,
                   env={**os.environ, "PDK_ROOT": str(pdk_root), "PDK": "ihp-sg13g2"})
    pdk = pdk_root / "ihp-sg13g2"
    osdis = [str(pdk / p) for p in json.loads((SIM / "pdk.json").read_text())["installed_tree_must_contain"]
             if p.endswith(".osdi")]
    for path in osdis:
        if not Path(path).is_file():
            raise ValueError(f"missing OSDI input {path}")
    main_commit = subprocess.check_output(["git", "-C", ROOT, "rev-parse", "origin/main"], text=True).strip()
    raw = DUT.read_bytes()
    if raw != subprocess.check_output(["git", "-C", ROOT, "show", f"{main_commit}:{DUT.relative_to(ROOT)}"]):
        raise ValueError("detector export differs from origin/main; verify the revision before staging")
    source = deck(raw.decode())
    base = {"engine": "ngspice", "netlist": "../decks/step.spice", "netlist_source": "schematic",
            "models": {"pdk": "ihp-sg13g2", "lib": "libs.tech/ngspice/models/cornerMOSlv.lib"},
            "analysis": {"kind": "tran", "args": f"{max_step:g}n {END}n"},
            "measurements": measurements(),
            "options": {"osdi_preload": osdis, "stage_model_inputs": True, "timeout_s": 1200,
                        "threads_per_worker": 1, "save_vectors": list(VECTORS), "keep_artifacts": True}}
    requests = {}
    for tag, units, mc in stages(mode, extra):
        req = gridspec.build_request(base, {"units": units}, mc=mc)
        if mode != "smoke":
            req.update(backend="batch", batch={"job_ceiling_check": "split", "max_concurrent_jobs": 4})
        requests[tag] = req
    out.mkdir(parents=True, exist_ok=False)
    (out / "corners.json").write_bytes(GRID.read_bytes())
    (out / "decks").mkdir()
    (out / "decks/step.spice").write_text(source)
    inventory = {}
    for tag, req in requests.items():
        path = out / f"requests/{tag}.json"
        gridspec.write_request(req, str(path))
        inventory[tag] = {"units": len(req["corners"]["units"]) * req.get("monte_carlo", {}).get("n", 1),
                          "sha256": sha256(path)}
    manifest = {"mode": mode, "main_commit": main_commit,
        "dut_sha256": hashlib.sha256(raw).hexdigest(), "deck_sha256": sha256(out / "decks/step.spice"),
        "corner_grid_sha256": sha256(GRID), "pdk_tag": "v0.3.0", "requests": inventory}
    if mode == "passive":
        manifest["limiting"] = sorted(extra)
    gridspec.write_request(manifest, str(out / "conditions.json"))
    print(f"{out}: {sum(r['units'] for r in inventory.values())} units")


def sha256(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("mode", choices=("smoke", "nominal", "passive", "mismatch", "control", "repeat"))
    ap.add_argument("out", type=Path)
    ap.add_argument("--pdk-root", type=Path, default=os.environ.get("PDK_ROOT"))
    ap.add_argument("--max-step-ns", type=float, default=0.5)
    ap.add_argument("--limiting", type=Path, help="JSON array of [MOS, VDD, temperature_C, bias_mV]")
    args = ap.parse_args()
    if not args.pdk_root or not math.isfinite(args.max_step_ns) or args.max_step_ns <= 0:
        ap.error("set PDK_ROOT or --pdk-root and use a finite, positive maximum step")
    extra = {tuple(p) for p in json.loads(args.limiting.read_text())} if args.limiting else set()
    valid = {(c["process"], c["supply_v"]["Vdd"], c["temperature_c"], b)
             for c in corner_grid() for b in BIASES}
    if not extra <= valid or (args.limiting and args.mode != "passive"):
        ap.error("--limiting must name points in the nominal grid and mode must be passive")
    stage(args.out, args.mode, args.pdk_root, extra, args.max_step_ns)


if __name__ == "__main__":
    main()
