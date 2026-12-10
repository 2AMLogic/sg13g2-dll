"""delay-closure (#357) builds candidate decks from the committed netlist only.

Candidate 0 with no edits must carry the committed `delay_cell` / `tap_buffer` device lines
verbatim; an edit changes exactly the named device's width; the subckts are renamed per
candidate so two candidates coexist in one deck. Nothing here simulates.
"""
import importlib.util
import json
import os
import re
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
SIM = os.path.dirname(os.path.dirname(HERE))
TOP = os.path.join(SIM, "..", "design", "netlist", "dll_top.spice")
BASE_REQ = os.path.join(SIM, "dll-top-smoke", "requests", "dll.base.request.json")
_SPEC = importlib.util.spec_from_file_location("dc_make_deck", os.path.join(SIM, "delay-closure", "make_deck.py"))
md = importlib.util.module_from_spec(_SPEC)
_SPEC.loader.exec_module(md)


def build(cands):
    d = tempfile.mkdtemp()
    cp, deck, req = (os.path.join(d, n) for n in ("c.json", "d.spice", "r.json"))
    json.dump(cands, open(cp, "w"))
    md.main(TOP, cp, deck, req, BASE_REQ)
    return open(deck).read(), json.load(open(req))


class MakeDeck(unittest.TestCase):
    def test_unedited_candidate_is_the_committed_cell(self):
        deck, _ = build([{"name": "base", "edits": {}}])
        top = open(TOP).read()
        for sub in ("delay_cell", "tap_buffer"):
            committed = md.subckt_block(top, sub).splitlines()[1:]
            body = md.subckt_block(deck, f"{sub}_c0").splitlines()[1:]
            self.assertEqual(committed, body)

    def test_edit_changes_only_the_named_width(self):
        deck, _ = build([{"name": "a", "edits": {}}, {"name": "b", "edits": {"delay_cell": {"XMPH1": "10u"}}}])
        a = md.subckt_block(deck, "delay_cell_c0").splitlines()
        b = md.subckt_block(deck, "delay_cell_c1").splitlines()
        diff = [(x, y) for x, y in zip(a[1:], b[1:]) if x != y]
        self.assertEqual(len(diff), 1)
        self.assertIn("XMPH1", diff[0][1])
        self.assertIn("w=10u", diff[0][1])

    def test_unknown_device_is_refused(self):
        with self.assertRaises(SystemExit):
            build([{"name": "x", "edits": {"delay_cell": {"XNOPE": "1u"}}}])

    def test_measurements_are_optional_and_per_candidate(self):
        _, req = build([{"name": "a", "edits": {}}, {"name": "b", "edits": {}}])
        names = {m["name"] for m in req["measurements"]}
        self.assertIn("d8_c1_v6", names)
        self.assertTrue(all(m.get("optional") for m in req["measurements"]))
        self.assertEqual(len(names), 2 * len(md.VC_FRAC) * len(md.TAPS))


if __name__ == "__main__":
    unittest.main()
