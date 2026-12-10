"""sim/mc-spacing/summarize.py binds its scope paragraph to the extraction the
manifest records (issue #173; PR #418 review).

    python3 -I -m unittest discover -s sim/harness/tests -p 'test_mc_spacing_summarize.py' -v

No simulation runs: a build-only-shaped manifest with no envelopes is enough.
"""
import hashlib
import importlib.util
import json
import os
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, "..", "..", ".."))
spec = importlib.util.spec_from_file_location("mc_spacing_summarize", os.path.join(ROOT, "sim", "mc-spacing", "summarize.py"))
S = importlib.util.module_from_spec(spec)
spec.loader.exec_module(S)

PEX = os.path.join(ROOT, S.PEX_REL)


def manifest(sha):
    return {"dut": "dll_top_pex", "f0_hz": 1e9, "run_s": 1e-6, "tmax_s": 1e-6, "tol": 0.02, "period_s": 1e-9,
            "dut_netlists": [{"file": S.PEX_REL, "sha256": sha}], "requests": []}


def record(m):
    with tempfile.TemporaryDirectory() as d:
        with open(os.path.join(d, "manifest.json"), "w", encoding="utf-8") as fh:
            json.dump(m, fh)
        S.main(d)
        with open(os.path.join(d, "record.md"), encoding="utf-8") as fh:
            return fh.read()


class ScopeText(unittest.TestCase):
    def test_current_extraction_is_described_as_matched(self):
        with open(PEX, "rb") as fh:
            sha = hashlib.sha256(fh.read()).hexdigest()
        text = record(manifest(sha))
        self.assertIn(sha[:16], text)
        self.assertIn("per-tap load matching", text)
        self.assertNotIn("the unmatched stream", text)
        self.assertNotIn("8.8-10.0", text)
        caps = S.tap_substrate_ff(PEX)
        self.assertEqual(len(caps), 9)
        self.assertIn(f"{caps[4]:.1f} fF on T4", text)
        self.assertIn(f"{caps[8]:.1f} fF on T8", text)

    def test_historical_manifest_keeps_the_unmatched_description(self):
        text = record(manifest(S.UNMATCHED_PEX + "0" * 48))
        self.assertIn("unmatched stream", text)
        self.assertIn("95.9 fF on T4", text)

    def test_unknown_extraction_is_not_described(self):
        text = record(manifest("f" * 64))
        self.assertNotIn("95.9 fF", text)
        self.assertNotIn("per-tap load matching", text)
        self.assertIn("not one this script describes", text)


if __name__ == "__main__":
    unittest.main()
