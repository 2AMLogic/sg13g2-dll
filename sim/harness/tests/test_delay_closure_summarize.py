"""delay-closure (#357) records the delay line's device area from the run's saved deck.

`sim/delay-closure/summarize.py` used to re-read the checkout's `design/netlist/dll_top.spice`
and re-apply each candidate's width edits for the area table, so a later design edit moved the
area column of a completed run while its timing evidence still described the original deck
(#489). The table now comes from `OUT_DIR/decks/closure.spice`, which `run.sh` writes before
submitting. These tests replay the committed option-a rounds (decision 0022) on scratch copies
(append-only evidence: the committed tree is never written). Nothing here simulates.

    python3 -I -m unittest discover -s sim/harness/tests
"""
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
SIM = os.path.dirname(os.path.dirname(HERE))
BENCH = os.path.join(SIM, "delay-closure")
SUMMARIZE = os.path.join(BENCH, "summarize.py")
ROUNDS = ("20261209T233611Z", "20261209T233924Z")
ROUND_2 = ROUNDS[1]


def stage(root, run, deck=True):
    """run.sh's layout of a committed run: the deck under decks/, beside the envelope and candidates."""
    for name in ("closure.envelope.json", "candidates.json"):
        shutil.copy(os.path.join(BENCH, "results", run, name), root)
    if deck:
        os.mkdir(os.path.join(root, "decks"))
        shutil.copy(os.path.join(BENCH, "results", run, "decks", "closure.spice"), os.path.join(root, "decks"))
    return root


def run_summarize(script, out, rc=0):
    """(exit code, record.md or None, stderr) of one isolated summarize.py run."""
    proc = subprocess.run([sys.executable, "-I", script, out, str(rc)], capture_output=True, text=True)
    rec = os.path.join(out, "record.md")
    record = None
    if os.path.exists(rec):
        with open(rec, encoding="utf-8") as fh:
            record = fh.read()
    return proc.returncode, record, proc.stderr


def read(path):
    with open(path, encoding="utf-8") as fh:
        return fh.read()


def area_table(record):
    """candidate -> formatted area of the record's device-area table (the only table with backticked edits)."""
    return dict(re.findall(r"^\| (\S+) \| `.*?` \| ([\d.]+) \|$", record, re.M))


def deck_area(deck, k):
    """Independent of summarize.py: W x L over candidate k's delay cell and tap buffer, nine of each."""
    total = 0.0
    for sub in ("delay_cell", "tap_buffer"):
        block = re.search(r"^\.subckt %s_c%d .*?^\.ends" % (sub, k), deck, re.S | re.M).group(0)
        for w, length in re.findall(r" w=([\d.]+)u l=([\d.]+)u", block):
            total += float(w) * float(length) * 9
    return f"{total:.2f}"


class DelayClosureAreaFromDeck(unittest.TestCase):
    def _scratch(self):
        d = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, d, True)
        return d

    def test_round_2_replays_the_committed_record(self):
        out = stage(self._scratch(), ROUND_2)
        rc, record, stderr = run_summarize(SUMMARIZE, out)
        self.assertEqual((rc, stderr), (0, ""))
        self.assertEqual(record, read(os.path.join(BENCH, "results", ROUND_2, "record.md")))

    def test_area_table_is_each_candidates_area_in_its_deck(self):
        """Both rounds: one row per candidate, in order, equal to the saved deck's own W x L sum."""
        for run in ROUNDS:
            with self.subTest(run=run):
                out = stage(self._scratch(), run)
                rc, record, stderr = run_summarize(SUMMARIZE, out)
                self.assertEqual((rc, stderr), (0, ""))
                deck = read(os.path.join(out, "decks", "closure.spice"))
                cands = json.loads(read(os.path.join(out, "candidates.json")))
                table = area_table(record)
                self.assertEqual(list(table), [c["name"] for c in cands])
                self.assertEqual(table, {c["name"]: deck_area(deck, k) for k, c in enumerate(cands)})
                self.assertEqual((table["base_0020"], table["st10_tapL"]), ("30.71", "41.77"), "decision 0022's figures")

    def test_area_ignores_the_working_design_netlist(self):
        """A checkout netlist with every width changed leaves the record of a completed run as it was."""
        root = self._scratch()
        bench = os.path.join(root, "sim", "delay-closure")
        os.makedirs(os.path.join(root, "design", "netlist"))
        os.makedirs(bench)
        for name in ("summarize.py", "make_deck.py"):
            shutil.copy(os.path.join(BENCH, name), bench)
        committed = read(os.path.join(SIM, "..", "design", "netlist", "dll_top.spice"))
        edited, n = re.subn(r"\bw=[\d.]+u", "w=9u", committed)
        self.assertGreater(n, 0)
        with open(os.path.join(root, "design", "netlist", "dll_top.spice"), "w", encoding="utf-8") as fh:
            fh.write(edited)
        out = stage(self._scratch(), ROUND_2)
        rc, record, stderr = run_summarize(os.path.join(bench, "summarize.py"), out)
        self.assertEqual((rc, stderr), (0, ""))
        self.assertEqual(record, read(os.path.join(BENCH, "results", ROUND_2, "record.md")))

    def test_area_follows_the_deck_not_candidates_json(self):
        """Widening st10_tapL's two starving devices 10u -> 12u in the deck alone adds 2 x 0.13 x 2 x 9 um^2."""
        out = stage(self._scratch(), ROUND_2)
        path = os.path.join(out, "decks", "closure.spice")
        deck = read(path)
        block = re.search(r"^\.subckt delay_cell_c1 .*?^\.ends", deck, re.S | re.M).group(0)
        widened, n = re.subn(r"\bw=10u ", "w=12u ", block)
        self.assertEqual(n, 2)
        with open(path, "w", encoding="utf-8") as fh:
            fh.write(deck.replace(block, widened))
        rc, record, stderr = run_summarize(SUMMARIZE, out)
        self.assertEqual((rc, stderr), (0, ""))
        table = area_table(record)
        self.assertEqual(table["st10_tapL"], "46.45")
        self.assertEqual(table["base_0020"], "30.71")

    def test_missing_envelope_is_recorded_without_a_deck(self):
        out = self._scratch()
        rc, record, stderr = run_summarize(SUMMARIZE, out, 3)
        self.assertEqual((rc, stderr), (1, ""))
        self.assertTrue(record.rstrip().endswith("RESULT: NOT-RUN (klt exit 3)"))

    def test_envelope_without_the_deck_is_a_harness_fault(self):
        out = stage(self._scratch(), ROUND_2, deck=False)
        rc, record, stderr = run_summarize(SUMMARIZE, out)
        self.assertEqual(rc, 1)
        self.assertIn("FileNotFoundError", stderr)
        self.assertIn("decks/closure.spice", stderr)
        self.assertIsNone(record)

    def test_errored_corner_is_a_harness_fault(self):
        out = stage(self._scratch(), ROUND_2)
        path = os.path.join(out, "closure.envelope.json")
        env = json.loads(read(path))
        env["corners"][1]["status"] = "errored"
        with open(path, "w", encoding="utf-8") as fh:
            json.dump(env, fh)
        rc, record, stderr = run_summarize(SUMMARIZE, out)
        self.assertEqual((rc, stderr), (1, ""))
        self.assertIn("Errored corners: mos_ss/1.080V/125C", record)

    def test_candidate_missing_from_the_deck_is_a_harness_fault(self):
        out = stage(self._scratch(), ROUND_2)
        path = os.path.join(out, "candidates.json")
        cands = json.loads(read(path))
        cands.append({"name": "ghost", "edits": {}})
        with open(path, "w", encoding="utf-8") as fh:
            json.dump(cands, fh)
        rc, record, stderr = run_summarize(SUMMARIZE, out)
        self.assertEqual(rc, 1)
        self.assertIn("no subckt delay_cell_c6", stderr)
        self.assertIsNone(record)


if __name__ == "__main__":
    unittest.main()
