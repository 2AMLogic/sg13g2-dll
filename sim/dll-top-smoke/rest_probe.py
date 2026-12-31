"""Probe the two nominal ss rest states on the loaded DLL (issue #481).

The baseline replay adds observations to the row-8 starts. The disturbance
bench exercises the existing VCTRL preset switch. Recovery holds the added
sampler clear until 200 ns. Intervention measures pump current while briefly
forcing dump tracking. Release runs the six existing supervisor smoke gates.
"""

import argparse
import hashlib
import json
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import near_lock_starts

BASELINE_DUT = HERE / "results/20261230T062000Z-rest-ss-starts/baseline/decks/dut/dll_top.spice"

TOP = "xdut.xdut"
SUP = f"{TOP}.xsup"
WIN = f"{SUP}.xwin"
FILTER_I = "@r.xdut.xdut.xlf.xc1.r1[i]"
PUMP_PINS = ("up", "dn", "ibp", "icp", "ibn", "icn")
NODES = [
    *(f"{TOP}.{pin}" for pin in PUMP_PINS),
    f"{TOP}.refm",
    f"{TOP}.xpfd.reset",
    f"{SUP}.near",
    f"{WIN}.a_up",
    f"{WIN}.a_dn_n",
    f"{WIN}.b_up",
]

# A midrange preset while REF is quiet lets the line fill with zeros before
# the next launch. The last two presets place VCTRL at and below the upper
# rest voltage, where the unclamped response can take hundreds of cycles.
PRESETS = [
    (80, 84, "v(vdd)"),
    (125, 140.1, "0.54"),
    (225, 228, "v(vdd)"),
    (290, 295, "0.7177"),
    (385, 390, "0.70"),
]
STOP_NS = {"disturbance": 435, "recovery": 224, "intervention": 1510}


def replace_once(body, old, new):
    if body.count(old) != 1:
        raise ValueError(f"expected exactly one {old!r} in the staged deck")
    return body.replace(old, new)


def disturb(body):
    clock = "v(vdd)*u(v(tt))*"
    body = replace_once(body, clock, clock + "(1-(u(time-120n)-u(time-140n)))*")
    value = "max(v(vic),0)*v(vdd)"
    gate = "u(v(vic)+0.5)*u(100p-time)"
    levels, enables = [], []
    for start, end, level in PRESETS:
        on = f"(u(time-{start}n)-u(time-{end}n))"
        levels.append(f"{on}*({level}-({value}))")
        enables.append(on)
    body = replace_once(
        body, "Bicv icv 0 V = " + value, "Bicv icv 0 V = " + " + ".join([value, *levels])
    )
    return replace_once(body, gate, " + ".join([gate, *enables]))


def add_detector(body):
    before = "XSUP REF T8 T4 EN VCTRL refm rst VDD VSS supervisor"
    body = replace_once(
        body,
        before,
        "XFRONT T2 T5 T7 rst fault_n VDD VSS front_detector\n"
        + before.replace("rst VDD", "rst fault_n VDD"),
    )
    before = ".subckt supervisor REF TAPN TAPH EN VCTRL REFM RST VDD VSS"
    body = replace_once(body, before, before.replace("RST VDD", "RST FAULT_N VDD"))
    # set = OVER | pt | !EN | !FAULT_N. Qualify the static enable leg so
    # the original short timeout pulse sees the same gates and loads.
    body = replace_once(
        body,
        "XSET over_n pt_n EN set VDD VSS nand3_lv",
        "XENF EN FAULT_N en_fault_b VDD VSS nand2_lv\n"
        "XENFB en_fault_b en_ok VDD VSS inv_lv\n"
        "XSET over_n pt_n en_ok set VDD VSS nand3_lv",
    )
    return body + "\n" + (HERE / "decks/front_detector.spice").read_text()


def release_control(out, osdi, detector):
    smoke = HERE.parent / "supervisor-smoke"
    request = json.loads((smoke / "requests/sup.request.json").read_text())
    request["options"]["osdi_preload"] = [
        str(osdi.resolve() / Path(n).name) for n in request["options"]["osdi_preload"]
    ]
    request["options"]["threads_per_worker"] = 1
    request["options"]["waveforms"] = True
    request["options"]["save_vectors"] = [f"v({n})" for n in ("ref", "rst", "refm", "vctrl")]
    # The original t_timeout card can pass on a barely half-rail pulse.
    request["measurements"] += [
        {
            "name": "rst_timeout_peak",
            "unit": "V",
            "spice": ".meas tran rst_timeout_peak max v(rst) from=66n to=90n",
        },
        {
            "name": "rst_timeout_width",
            "unit": "s",
            "spice": ".meas tran rst_timeout_width trig v(rst) val=0.6 rise=1 td=55n "
            "targ v(rst) val=0.6 fall=1 td=55n",
        },
    ]
    body = (smoke / "decks/sup_body.spice").read_text()
    # The archived row-8 input contains the original export followed by its
    # bench wrapper. The standalone release deck used the export on its own.
    netlist, marker, _ = BASELINE_DUT.read_text().partition("* Bench wrapper for the item-1 netlist")
    if not marker:
        raise ValueError("missing row-8 wrapper in the archived baseline")
    if detector:
        netlist = add_detector(netlist)
        old = "XDUT ref tapn taph en vctrl refm rst vdd 0 supervisor"
        body = replace_once(body, old, old.replace("rst vdd", "rst fault_n vdd"))
        for tap in (2, 5, 7):
            # Same ideal delay changes and edges as T4/T8 in the smoke deck.
            for tag, delay in (("08", 0.8), ("18", 1.8)):
                at = 0.5 + tap * delay / 8
                body += f"Vt{tap}_{tag} t{tap}_{tag} 0 PULSE(0 1 {at:g}n 30p 30p 0.47n 1n)\n"
            body += f"Bt{tap} t{tap} 0 V = v(vdd)*(v(sa)*v(t{tap}_18)+(1-v(sa))*v(t{tap}_08))\n"
        body += "XFRONT t2 t5 t7 rst fault_n vdd 0 front_detector\n"
        request["options"]["save_vectors"].append("v(fault_n)")
    (out / "decks").mkdir(parents=True)
    (out / "requests").mkdir()
    (out / "decks/sup_1GHz.spice").write_text(netlist + "\n" + body)
    (out / "requests/release.request.json").write_text(json.dumps(request, indent=2) + "\n")


def stage(out, osdi, mode, detector):
    if mode == "release":
        release_control(out, osdi, detector)
        return
    near_lock_starts.build(out, osdi, archived_dut=BASELINE_DUT)

    dut = out / "decks/dut/dll_top.spice"
    if detector:
        body = add_detector(dut.read_text())
        if mode == "recovery":
            # Hold only the new sampler clear. Let the physical line settle
            # after clock restart before enabling detection at 200 ns.
            old = "XFRONT T2 T5 T7 rst fault_n"
            body = replace_once(
                body,
                old,
                "Bhold rst_test VSS V = "
                "max(v(rst,VSS),v(VDD,VSS)*u(200n-time))\n" + old.replace(" rst ", " rst_test "),
            )
        dut.write_text(body)
    elif mode == "intervention":
        old = "XCP up dn ibp icp ibn icn VCTRL VDD VSS cp"
        body = replace_once(
            dut.read_text(), old, old.replace("VCTRL", "cpout") + "\nVcp cpout VCTRL 0"
        )
        # A bench servo on the dump node draws no current from VCTRL. Switch
        # it on only after settling, then release it to check reversibility.
        old = "XBUF VOUT IBN IBP VDUMP VDD VSS cp_dumpbuf"
        body = replace_once(
            body,
            old,
            old + "\nBtrack VDUMP VSS I = v(VDUMP,VOUT)*"
            "min(1,max(0,(time-1400n)/100p))*min(1,max(0,(1420n-time)/100p))",
        )
        dut.write_text(body)

    for file in sorted((out / "requests").glob("*.json")):
        request = json.loads(file.read_text())
        if mode != "replay":
            if file.name != "f100.request.json":
                file.unlink()
                continue
            preset = 1.0 if mode == "intervention" else 0.5
            units = [u for u in request["corners"]["units"] if u["supply_v"]["vic"] == preset]
            if len(units) != 1:
                raise ValueError(f"expected one ss preset {preset:g} unit")
            if mode == "recovery":
                # Start from an explicit power-up reset. The diagnostic
                # fault is injected later while REF is quiet (125–140 ns).
                units[0]["supply_v"].update(vic=-1.0, vton=5.0)
            request["corners"]["units"] = units
            stop_ns = STOP_NS[mode]
            request["analysis"]["args"] = f"5e-12 {stop_ns}n 0 2e-11"
            request["measurements"] = [
                {
                    "name": "end_vc",
                    "spice": f".meas tran end_vc find v(vc) at={stop_ns - 1}n",
                    "unit": "V",
                },
            ]
            if mode in ("disturbance", "recovery"):
                deck = file.parent / request["netlist"]
                deck.write_text(disturb(deck.read_text()))
            else:
                request["options"]["save_vectors"].append(f"v({TOP}.xcp.vdump)")
                for end in (104, 1384, 1406, 1418, 1426, 1504):
                    name = f"qcp_{end}"
                    request["measurements"].append(
                        {
                            "name": name,
                            "unit": "C",
                            "spice": f".meas tran {name} integ i(v.xdut.xdut.vcp) from={end - 4}n to={end}n",
                        }
                    )
        if detector:
            request["_comment"] = ["Staged front-detector candidate on the loaded DLL, issue #481."]
        request["options"]["save_vectors"] += [f"v({n})" for n in NODES] + [FILTER_I]
        if detector:
            request["options"]["save_vectors"] += [
                f"v({TOP}.{node})" for node in ("fault_n", "xfront.q5", "xfront.q7b")
            ]
        if mode == "recovery":
            request["options"]["save_vectors"].append(f"v({TOP}.rst_test)")
        request["options"]["threads_per_worker"] = 1
        file.write_text(json.dumps(request, indent=2) + "\n")

    manifest_path = out / "manifest.json"
    manifest = json.loads(manifest_path.read_text())
    dut_hash = hashlib.sha256(dut.read_bytes()).hexdigest()
    if mode in ("disturbance", "recovery"):
        manifest = {
            "bench": "rest-state disturbance",
            "initial_state": "s3_mid",
            "process": "mos_ss",
            "temperature_c": 125,
            "supply_v": 1.08,
            "stop_ns": STOP_NS[mode],
            "ref_low_ns": [120, 140],
            "preset_windows_ns": [p for p in PRESETS if p[0] < STOP_NS[mode]],
        }
        if mode == "recovery":
            manifest["initial_state"] = "power-up reset, no VCTRL preset, EN rises at 5 ns"
            manifest["detector_armed_at_ns"] = 200
    elif mode == "intervention":
        manifest = {
            "bench": "CP dump intervention",
            "initial_state": "s1_min_rail",
            "stop_ns": STOP_NS[mode],
            "dump_tracking_ns": [1400, 1420],
        }
    elif detector:
        manifest.update(dut="front-detector candidate", dut_note="Modified bench copy of dll_top.")
        manifest["baseline_netlists"] = manifest["dut_netlists"]
        manifest["dut_netlists"] = [{"file": str(dut.relative_to(out)), "sha256": dut_hash}]
    manifest["staged_dut_sha256"] = dut_hash
    manifest["front_detector"] = detector
    manifest_path.write_text(json.dumps(manifest, indent=2) + "\n")


def build(out, osdi, mode, detector=False):
    if out.exists():
        raise FileExistsError(out)
    if mode == "intervention" and detector:
        raise ValueError("current intervention uses the baseline DLL")
    out.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=out.parent) as tmp:
        staging = Path(tmp) / "stage"
        stage(staging, osdi, mode, detector or mode == "recovery")
        staging.rename(out)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "mode", choices=("replay", "disturbance", "recovery", "release", "intervention")
    )
    parser.add_argument("out", type=Path)
    parser.add_argument("osdi", type=Path)
    parser.add_argument(
        "--detector", action="store_true", help="stage the bench-only front detector"
    )
    args = parser.parse_args()
    build(args.out, args.osdi, args.mode, args.detector)
