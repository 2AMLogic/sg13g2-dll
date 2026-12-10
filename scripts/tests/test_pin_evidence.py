"""`scripts/pin_evidence.py` rewrites one manifest pin and nothing else (#428).

`klt signoff --manifest` grades an item `stale_evidence` when the manifest's
`content_hash` disagrees with its envelope's `provenance.input.content_hash`,
and `scripts/check-signoff.sh --write` derives the T1 item-1 pin through this
module. Pinned here: the committed manifest, one line per entry with a hash
shared by items 2, 4 and 11, comes back byte-identical except for the
addressed hash, whatever whitespace, key order or line endings the text uses,
and with every other copy of the old hash left alone; an unchanged pin returns
the text itself; an entry that is not an object with a string `content_hash`
is refused, and so is an edit that parses back as anything more than that one
value; and the command rewrites a file only when the hash moved, reporting a
refusal on stderr with a non-zero exit and the file untouched.
Stdlib only; nothing in the repo is written.
"""

import contextlib
import hashlib
import io
import json
import os
import shutil
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

SCRIPTS = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, SCRIPTS)

import pin_evidence  # noqa: E402

COMMITTED = Path(SCRIPTS).parent / "manifests" / "sg13g2-dll.json"
OLD = "sha256:" + "a" * 64
NEW = "sha256:" + "b" * 64
SOURCE = b'{"schema_version": 1}\n'
DIGEST = "sha256:" + hashlib.sha256(SOURCE).hexdigest()
MANIFEST = (
    '{\n'
    '  "block": "fixture",\n'
    '  "kind": "analog",\n'
    '  "evidence": {\n'
    '    "1": {"file": "evidence/1.json", "content_hash": "%s"},\n'
    '    "2": {"file": "evidence/2.json", "content_hash": "%s"}\n'
    '  }\n'
    '}\n' % (OLD, OLD))


def item1_line_repinned(text, digest):
    lines = text.splitlines(keepends=True)
    lines[4] = lines[4].replace(OLD, digest)
    return "".join(lines)


def without(mapping, key):
    return {k: v for k, v in mapping.items() if k != key}


class CommittedManifest(unittest.TestCase):
    def test_repinning_item_1_moves_only_its_hash(self):
        text = COMMITTED.read_text()
        before = json.loads(text)
        after = pin_evidence.repin(text, "1", NEW)
        line = next(l for l in text.splitlines() if l.lstrip().startswith('"1": {'))
        pinned = before["evidence"]["1"]["content_hash"]
        self.assertEqual(after, text.replace(line, line.replace(pinned, NEW)))
        graded = json.loads(after)
        self.assertEqual(graded["evidence"]["1"]["content_hash"], NEW)
        self.assertEqual(without(graded, "evidence"), without(before, "evidence"))
        self.assertEqual(without(graded["evidence"], "1"), without(before["evidence"], "1"))

    def test_an_unchanged_pin_returns_the_text_itself(self):
        text = COMMITTED.read_text()
        pinned = json.loads(text)["evidence"]["1"]["content_hash"]
        self.assertIs(pin_evidence.repin(text, "1", pinned), text)

    def test_an_entry_that_is_a_list_is_refused(self):
        with self.assertRaisesRegex(ValueError, r'evidence\."11" is not an object'):
            pin_evidence.repin(COMMITTED.read_text(), "11", NEW)


class FixtureManifest(unittest.TestCase):
    def test_whitespace_key_order_and_line_endings_are_kept(self):
        spaced = '{ "evidence" : { "1" : { "content_hash" : "%s" , "file": "1.json" } } }'
        crlf = '{\r\n\t"evidence":\t{\r\n\t\t"1": {"content_hash": "%s",\r\n\t\t      "file": "1.json"}\r\n\t}\r\n}\r\n'
        multiline = '{"evidence": {\n  "1": {\n    "file": "1.json",\n    "content_hash": "%s"\n  }\n}}\n'
        quoted = '{"note": "pins %s too", "evidence": {"1": {"content_hash": "%s", "file": "1.json"}}}'
        for layout, old, new in ((spaced, (OLD,), (NEW,)), (crlf, (OLD,), (NEW,)),
                                 (multiline, (OLD,), (NEW,)), (quoted, (OLD, OLD), (OLD, NEW))):
            with self.subTest(layout=layout):
                self.assertEqual(pin_evidence.repin(layout % old, "1", NEW), layout % new)

    def test_a_hash_nested_under_another_key_is_left_alone(self):
        text = ('{"evidence": {"1": {"meta": {"content_hash": "%s"}, '
                '"content_hash": "%s"}}}' % (OLD, OLD))
        self.assertEqual(pin_evidence.repin(text, "1", NEW),
                         '{"evidence": {"1": {"meta": {"content_hash": "%s"}, '
                         '"content_hash": "%s"}}}' % (OLD, NEW))

    def test_a_hash_shared_with_another_item_moves_only_for_the_addressed_item(self):
        text = json.dumps({"evidence": {"2": {"file": "b", "content_hash": OLD},
                                        "4": {"file": "d", "content_hash": OLD}}})
        for item, other in (("2", "4"), ("4", "2")):
            with self.subTest(item=item):
                after = json.loads(pin_evidence.repin(text, item, NEW))
                self.assertEqual(after["evidence"][item]["content_hash"], NEW)
                self.assertEqual(after["evidence"][other]["content_hash"], OLD)

    def test_nothing_to_pin_is_refused(self):
        for text in ('{"evidence": {}}', '{"evidence": {"1": {"file": "1.json"}}}',
                     '{"evidence": {"1": {"file": "1.json", "content_hash": null}}}',
                     '{"evidence": []}', '{"block": "no evidence map"}', '[1]', 'not json'):
            with self.subTest(text=text):
                with self.assertRaises(ValueError):
                    pin_evidence.repin(text, "1", NEW)

    def test_an_edit_that_changed_anything_else_is_refused(self):
        with mock.patch.object(pin_evidence, "_offset", return_value=MANIFEST.index('"evidence/1.json"')):
            with self.assertRaisesRegex(ValueError, "changed more than content_hash"):
                pin_evidence.repin(MANIFEST, "1", NEW)


class Command(unittest.TestCase):
    def setUp(self):
        d = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, d, ignore_errors=True)
        self.manifest = d / "m.json"
        self.manifest.write_text(MANIFEST)
        self.source = d / "source.json"
        self.source.write_bytes(SOURCE)

    def run_main(self, *argv):
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            rc = pin_evidence.main(list(argv))
        return rc, out.getvalue(), err.getvalue()

    def test_a_moved_hash_is_written_once_and_then_the_file_is_left_alone(self):
        self.assertEqual(self.run_main(str(self.manifest), "1", str(self.source)), (0, "", ""))
        self.assertEqual(self.manifest.read_text(), item1_line_repinned(MANIFEST, DIGEST))
        mtime = self.manifest.stat().st_mtime_ns
        self.assertEqual(self.run_main(str(self.manifest), "1", str(self.source)), (0, "", ""))
        self.assertEqual(self.manifest.stat().st_mtime_ns, mtime)

    def test_crlf_line_endings_survive(self):
        self.manifest.write_bytes(MANIFEST.replace("\n", "\r\n").encode())
        pin_evidence.main([str(self.manifest), "1", str(self.source)])
        self.assertEqual(self.manifest.read_bytes(),
                         item1_line_repinned(MANIFEST, DIGEST).replace("\n", "\r\n").encode())

    def test_a_refusal_is_reported_and_leaves_the_manifest_untouched(self):
        runs = ((str(self.manifest), "11", str(self.source)),
                (str(self.manifest), "1", str(self.source.parent / "missing.json")),
                (str(self.manifest.parent / "missing.json"), "1", str(self.source)))
        for argv in runs:
            with self.subTest(argv=argv):
                rc, out, err = self.run_main(*argv)
                self.assertEqual((rc, out), (1, ""))
                self.assertTrue(err.startswith("pin_evidence.py: "), err)
        self.assertEqual(self.manifest.read_text(), MANIFEST)

    def test_a_wrong_argument_count_prints_the_usage(self):
        for argv in ((), (str(self.manifest),), (str(self.manifest), "1", str(self.source), "extra")):
            with self.subTest(argv=argv):
                rc, out, err = self.run_main(*argv)
                self.assertEqual((rc, out), (2, ""))
                self.assertIn("usage:", err)


if __name__ == "__main__":
    unittest.main()
