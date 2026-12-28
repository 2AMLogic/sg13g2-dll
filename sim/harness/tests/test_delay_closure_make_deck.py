"""delay-closure (#357) builds candidate decks from the committed netlist only.

Candidate 0 with no edits must carry the committed `delay_cell` / `tap_buffer` device lines
verbatim; an edit changes exactly the named device's width; the subckts are renamed per
candidate so two candidates coexist in one deck. The request names its own deck relative to
its directory and takes the runner's OSDI directory into the model preload paths alone,
whatever characters that path holds. Nothing here simulates.
"""
import importlib.util
import json
import os
import subprocess
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
SIM = os.path.dirname(os.path.dirname(HERE))
TOP = os.path.join(SIM, "..", "design", "netlist", "dll_top.spice")
BASE_REQ = os.path.join(SIM, "dll-top-smoke", "requests", "dll.base.request.json")
MAKE_DECK = os.path.join(SIM, "delay-closure", "make_deck.py")
MODELS = ("psp103.osdi", "psp103_nqs.osdi", "r3_cmc.osdi", "mosvar.osdi")
OSDI_DIRS = ("/opt/pdk/osdi", "/opt/pdk/a&b", '/opt/pdk/a"b')
_SPEC = importlib.util.spec_from_file_location("dc_make_deck", MAKE_DECK)
md = importlib.util.module_from_spec(_SPEC)
_SPEC.loader.exec_module(md)


def layout(d):
    """run.sh's layout: the deck under decks/, the request under requests/."""
    deck, req = os.path.join(d, "decks", "d.spice"), os.path.join(d, "requests", "r.json")
    os.mkdir(os.path.dirname(deck))
    os.mkdir(os.path.dirname(req))
    return deck, req


def generate(cands, *osdi_dir):
    d = tempfile.mkdtemp()
    deck, req = layout(d)
    cands_path = os.path.join(d, "c.json")
    json.dump(cands, open(cands_path, "w"))
    md.main(TOP, cands_path, deck, req, BASE_REQ, *osdi_dir)
    return deck, req


def build(cands):
    deck, req = generate(cands)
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

    def test_without_the_osdi_argument_the_options_keep_the_placeholder(self):
        template = json.load(open(BASE_REQ))
        _, req = build([{"name": "base", "edits": {}}])
        self.assertEqual(req["options"], template["options"])

    def test_request_takes_the_osdi_directory_and_names_its_deck(self):
        for osdi in OSDI_DIRS:
            with self.subTest(osdi=osdi):
                deck, req_path = generate([{"name": "base", "edits": {}}], osdi)
                req = json.load(open(req_path))
                self.assertEqual(req["netlist"], "../decks/d.spice")
                self.assertEqual(os.path.normpath(os.path.join(os.path.dirname(req_path), req["netlist"])), deck)
                self.assertEqual(req["options"]["osdi_preload"], [f"{osdi}/{m}" for m in MODELS])
                self.assertNotIn("@OSDI_DIR@", open(req_path).read())

    def test_cli_takes_the_osdi_directory_as_its_sixth_argument(self):
        d = tempfile.mkdtemp()
        deck, req = layout(d)
        cands = os.path.join(d, "c.json")
        json.dump([{"name": "base", "edits": {}}], open(cands, "w"))
        subprocess.run([sys.executable, "-I", MAKE_DECK, TOP, cands, deck, req, BASE_REQ, OSDI_DIRS[1]], check=True)
        self.assertEqual(json.load(open(req))["options"]["osdi_preload"], [f"{OSDI_DIRS[1]}/{m}" for m in MODELS])


if __name__ == "__main__":
    unittest.main()
