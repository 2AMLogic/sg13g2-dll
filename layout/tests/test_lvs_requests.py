"""Every committed LVS request anchors its top-level pins, and its committed
report says so (issue #422). klt 0.8.0's compare pairs nets by topology and
does not tie a top-level pin name to a net, so an unanchored envelope cannot
tell which labelled boundary net is which: a reference with two boundary nets
swapped still compares `match`. `options.anchor_top_level_pins` ties every pin
name declared on both sides to its own net before the compare, and the report
discloses that in one `topology.top_level_pins_anchored` warning. Stdlib only:
this runs in CI without klayout, klt or the PDK, and never skips.
"""
import json
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from flatref import parse_subckts  # noqa: E402

LAYOUT = Path(__file__).resolve().parent.parent
ANCHORED = "topology.top_level_pins_anchored"
SAMPLE = 20                     # names the disclosure lists before truncating


def cells():
    """(cell, request, report) for every committed stream that has a request."""
    out = []
    for req in sorted(LAYOUT.glob("*/lvs_request.json")):
        cell = req.parent
        if (cell / f"{cell.name}.gds").is_file():
            out.append((cell.name, req, cell / "lvs_report.json"))
    return out


def reference_pins(request, cell):
    """The top-level pin names of the cell's reference subckt."""
    ref = request["reference"]
    with open(LAYOUT / cell / ref["netlist"], encoding="utf-8") as fh:
        blocks, _ = parse_subckts(fh.read())
    by_lower = {k.lower(): v for k, v in blocks.items()}
    return by_lower[ref.get("top", cell).lower()][0]


def problems(request, report, pins):
    """Why (request, report) is not a matching envelope whose every reference
    pin is bound by name; empty when it is."""
    bad = []
    if request.get("options", {}).get("anchor_top_level_pins") is not True:
        bad.append("request does not set options.anchor_top_level_pins: true")
    if report.get("options", {}).get("anchor_top_level_pins") is not True:
        bad.append("report does not echo options.anchor_top_level_pins: true")
    if report.get("status") != "match":
        bad.append("report status is %r, not 'match'" % report.get("status"))
    want = sorted(p.upper() for p in pins)
    entries = [m for m in report.get("mismatches", []) if m["category"] == ANCHORED]
    if len(entries) != 1:
        bad.append("report carries %d %s entries, want 1" % (len(entries), ANCHORED))
        return bad
    entry = entries[0]
    if entry["severity"] != "warning":
        bad.append("%s entry is severity %r, not 'warning'" % (ANCHORED, entry["severity"]))
    details = entry["details"]
    if details["pin_count"] != len(want):
        bad.append("report anchored %d pin name(s), the reference declares %d"
                   % (details["pin_count"], len(want)))
    if details["pins"] != want[:SAMPLE]:
        bad.append("report's anchored names are %r, not %r" % (details["pins"], want[:SAMPLE]))
    if details["pins_truncated"] != (len(want) > SAMPLE):
        bad.append("pins_truncated is %r for %d pin name(s)"
                   % (details["pins_truncated"], len(want)))
    return bad


class AnchoredPins(unittest.TestCase):
    def test_every_request_anchors_and_its_report_says_so(self):
        found = cells()
        self.assertTrue({"delay_line", "dll_top", "cp", "inv_lv"}
                        <= {cell for cell, _, _ in found}, "no requests found")
        for cell, req, rep in found:
            request = json.loads(req.read_text(encoding="utf-8"))
            report = json.loads(rep.read_text(encoding="utf-8"))
            self.assertEqual(problems(request, report, reference_pins(request, cell)), [],
                             msg=cell)

    def _delay_line(self):
        req = LAYOUT / "delay_line" / "lvs_request.json"
        request = json.loads(req.read_text(encoding="utf-8"))
        return request, json.loads((req.parent / "lvs_report.json").read_text(encoding="utf-8"))

    def test_request_without_the_option_is_reported(self):
        request, report = self._delay_line()
        pins = reference_pins(request, "delay_line")
        del request["options"]["anchor_top_level_pins"]
        self.assertEqual(problems(request, report, pins),
                         ["request does not set options.anchor_top_level_pins: true"])

    def test_unanchored_report_is_reported(self):
        # The shape of every per-cell envelope before #422: the option echoed
        # as null and no anchoring disclosure.
        request, report = self._delay_line()
        pins = reference_pins(request, "delay_line")
        report["options"]["anchor_top_level_pins"] = None
        report["mismatches"] = [m for m in report["mismatches"] if m["category"] != ANCHORED]
        self.assertEqual(problems(request, report, pins), [
            "report does not echo options.anchor_top_level_pins: true",
            "report carries 0 %s entries, want 1" % ANCHORED])

    def test_report_that_bound_fewer_names_is_reported(self):
        request, report = self._delay_line()
        pins = reference_pins(request, "delay_line")
        entry = next(m for m in report["mismatches"] if m["category"] == ANCHORED)
        entry["details"]["pin_count"] -= 1
        entry["details"]["pins"] = entry["details"]["pins"][1:]
        found = problems(request, report, pins)
        self.assertIn("report anchored 13 pin name(s), the reference declares 14", found)
        self.assertTrue(any(p.startswith("report's anchored names are") for p in found), found)


if __name__ == "__main__":
    unittest.main()
