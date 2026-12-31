"""Regression tests for layout/build.sh report publication (PR #222).

Runs a copy of build.sh in a throwaway git checkout with stub KLT / GEN, so no
KLayout, klt or PDK is needed. Covers: exact verdict comparison, preserved
report mode, per-invocation run summaries, and the reproducibility gate on a
cell's flat LVS reference (issue #366).
"""
import hashlib
import os
import shutil
import stat
import subprocess
import tempfile
import time
import unittest
from pathlib import Path

BUILD = Path(__file__).resolve().parent.parent / "build.sh"
CELLS = ("loop_filter", "cp_bias", "cp",
         "inv_lv", "vmov_cmp", "inv2x_lv", "inv4x_lv", "nand2_lv", "nand2x_lv", "nand3_lv",
         "edgedet", "srlatch", "srlatch_buf", "dffr_lv", "timeout_cnt",
         "refmask", "win_det", "front_detector", "pfd", "rail_cmp", "supervisor", "lock_detector",
         "tap_buffer", "delay_cell", "delay_line", "vbp_gen")
FLAT = "edgedet"   # a cell whose generator also writes lvs_reference.spice


def sha(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


class BuildPublish(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.tmp, ignore_errors=True)
        r = self.tmp
        (r / "layout").mkdir()
        shutil.copy(BUILD, r / "layout" / "build.sh")
        (r / "layout" / "check_psd.py").write_text("")
        for c in CELLS:
            (r / "layout" / c).mkdir()
            (r / "layout" / c / f"{c}.gds").write_bytes(b"gds-" + c.encode())
            for n, v in (("drc", "clean"), ("lvs", "match")):
                f = r / "layout" / c / f"{n}_report.json"
                f.write_text('{"status":"%s"}' % v)
                f.chmod(0o644)
            (r / "layout" / c / "lvs_request.json").write_text("{}")
        # Stub klt: prints $DRC_OUT / $LVS_OUT (raw), exit code $KLT_RC.
        klt = r / "klt-stub.sh"
        klt.write_text(
            '#!/usr/bin/env bash\n'
            'case "$1" in drc)\n'
            '  if [ -n "${KLT_STARTED:-}" ]; then\n'
            '    echo x >> "$KLT_STARTED.n"\n'
            '    # pause inside the 2nd cell, after A wrote its first summary row\n'
            '    if [ "$(wc -l < "$KLT_STARTED.n")" = 2 ]; then\n'
            '      touch "$KLT_STARTED"; sleep "${KLT_SLEEP:-0}"; fi\n'
            '  fi\n'
            '  case "$*" in *dll_top*) printf "%s" "${DRC_TOP_OUT:-$DRC_OUT}";;\n'
            '    *) printf "%s" "$DRC_OUT";; esac;; lvs)\n'
            '  case "$2" in *dll_top*) printf "%s" "${LVS_TOP_OUT:-$LVS_OUT}";;\n'
            '    *) printf "%s" "$LVS_OUT";; esac;;'
            ' version) echo stub;; esac\nexit "${KLT_RC:-0}"\n')
        klt.chmod(0o755)
        # The top-level assembly (issue #367) has a stream and, since issue
        # #27, an LVS envelope; since issue #26 a DRC envelope too.
        (r / "layout" / "dll_top").mkdir()
        (r / "layout" / "dll_top" / "dll_top.gds").write_bytes(b"gds-dll_top")
        for n, v in (("drc", "clean"), ("lvs", "match")):
            top = r / "layout" / "dll_top" / f"{n}_report.json"
            top.write_text('{"status":"%s"}' % v)
            top.chmod(0o644)
        (r / "layout" / "dll_top" / "lvs_request.json").write_text("{}")
        git = lambda *a: subprocess.run(
            ["git", "-C", str(r), "-c", "user.name=t", "-c", "user.email=t@t", *a],
            check=True, capture_output=True)
        git("init", "-q")
        git("add", "-A")
        git("commit", "-q", "-m", "init")
        self.reports = [r / "layout" / c / f"{n}_report.json"
                        for c in CELLS for n in ("drc", "lvs")]
        self.reports += [r / "layout" / "dll_top" / f"{n}_report.json"
                         for n in ("drc", "lvs")]

    def run_build(self, drc='{"status":"clean"}', lvs='{"status":"match"}', **env):
        e = dict(os.environ, KLT=str(self.tmp / "klt-stub.sh"),
                 DRC_OUT=drc, LVS_OUT=lvs)
        e.setdefault("GEN", "true")
        e.update(env)
        return subprocess.run(["bash", str(self.tmp / "layout" / "build.sh")],
                              env=e, capture_output=True, text=True)

    def test_good_run_preserves_mode(self):
        r = self.run_build()
        self.assertEqual(r.returncode, 0, r.stderr)
        for f in self.reports:
            self.assertEqual(stat.S_IMODE(f.stat().st_mode), 0o644, f)
        self.assertFalse((self.tmp / "layout" / "runs").exists(),
                         "a plain build created layout/runs")

    def _rejected(self, **kw):
        before = {f: sha(f) for f in self.reports}
        r = self.run_build(**kw)
        self.assertNotEqual(r.returncode, 0)
        self.assertEqual(before, {f: sha(f) for f in self.reports})
        self.assertEqual(list(self.tmp.rglob("*_report.json.*")), [])

    def test_drc_status_trailing_newline_rejected(self):
        self._rejected(drc='{"status":"clean\\n"}')

    def test_lvs_status_trailing_newline_rejected(self):
        self._rejected(lvs='{"status":"match\\n"}')

    def test_dll_top_lvs_must_match(self):
        # Only the final (dll_top) lvs call differs: every cell passes, so
        # the rejection can only come from the new top-level gate (#27).
        self._rejected(LVS_TOP_OUT='{"status":"mismatch"}')
        self._rejected(LVS_TOP_OUT="not json {")

    def test_dll_top_drc_must_be_clean(self):
        # Only the final (dll_top) drc call differs: every cell passes, so
        # the rejection can only come from the top-level DRC gate (#26).
        self._rejected(DRC_TOP_OUT='{"status":"dirty"}')
        self._rejected(DRC_TOP_OUT="not json {")

    def test_wrong_verdict_and_bad_json_rejected(self):
        self._rejected(drc='{"status":"dirty"}')
        self._rejected(lvs="not json {")

    def _flat_reference_tracked(self):
        ref = self.tmp / "layout" / FLAT / "lvs_reference.spice"
        ref.write_text(".subckt edgedet\n")
        git = lambda *a: subprocess.run(  # noqa: E731
            ["git", "-C", str(self.tmp), "-c", "user.name=t", "-c", "user.email=t@t", *a],
            check=True, capture_output=True)
        git("add", "-A")
        git("commit", "-q", "-m", "flat ref")
        return ref

    def test_flat_reference_drift_rejected(self):
        self._flat_reference_tracked()
        # GEN now writes a different flat reference for FLAT: the build must
        # refuse it (and leave every committed report untouched).
        gen = self.tmp / "gen.sh"
        gen.write_text('#!/usr/bin/env bash\ncase "$1" in *%s/generate.py)'
                       ' printf ".subckt edgedet\\nXDRIFT\\n" > "$(dirname "$1")/lvs_reference.spice";;'
                       ' esac\ntrue\n' % FLAT)
        gen.chmod(0o755)
        r = self.run_build(GEN=str(gen))
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("lvs_reference.spice drifted from HEAD", r.stderr)
        # like a drifted GDS, the rebuilt file stays on disk; the committed
        # one is untouched
        committed = subprocess.run(
            ["git", "-C", str(self.tmp), "show", f"HEAD:layout/{FLAT}/lvs_reference.spice"],
            check=True, capture_output=True, text=True).stdout
        self.assertEqual(committed, ".subckt edgedet\n")

    def test_flat_reference_change_accepted_with_regen(self):
        self._flat_reference_tracked()
        gen = self.tmp / "gen.sh"
        gen.write_text('#!/usr/bin/env bash\ncase "$1" in *%s/generate.py)'
                       ' printf ".subckt edgedet\\nXNEW\\n" > "$(dirname "$1")/lvs_reference.spice";;'
                       ' esac\ntrue\n' % FLAT)
        gen.chmod(0o755)
        r = self.run_build(GEN=str(gen), LAYOUT_REGEN="1")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("flat lvs reference changed vs HEAD", r.stdout)

    def test_concurrent_summary_isolated(self):
        # Two real overlapping builds: B fails on its first cell while A is
        # still running; B's exit trap must not touch A's summary, which
        # lives in A's own process.
        runs = self.tmp / "layout" / "runs"
        started = self.tmp / "a-started"
        e = dict(os.environ, KLT=str(self.tmp / "klt-stub.sh"), GEN="true",
                 DRC_OUT='{"status":"clean"}', LVS_OUT='{"status":"match"}',
                 KLT_STARTED=str(started), KLT_SLEEP="1")
        a = subprocess.Popen(
            ["bash", str(self.tmp / "layout" / "build.sh"), "--record"],
            env=e, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
        self.addCleanup(lambda: a.poll() is None and a.kill())
        for _ in range(100):  # wait until A is inside its second cell
            if started.exists():
                break
            time.sleep(0.1)
        self.assertTrue(started.exists(), "build A never started")
        self.assertIsNone(a.poll(), "build A finished before B started")
        self.assertNotEqual(self.run_build(drc='{"status":"dirty"}').returncode, 0)
        out, err = a.communicate(timeout=60)
        self.assertEqual(a.returncode, 0, err)
        records = list(runs.glob("*/record.md"))
        self.assertEqual(len(records), 1)
        self.assertEqual([p.name for p in runs.iterdir()], [records[0].parent.name])
        self.assertEqual([p.name for p in records[0].parent.iterdir()],
                         ["record.md"])
        gds_sha = {c: sha(self.tmp / "layout" / c / f"{c}.gds") for c in CELLS}
        rows = [f"{c} gds={gds_sha[c]} drc=clean lvs=match" for c in CELLS]
        rows.append("dll_top gds=%s drc=clean lvs=match"
                    % sha(self.tmp / "layout" / "dll_top" / "dll_top.gds"))
        self.assertIn("\n".join(rows) + "\n", records[0].read_text())


if __name__ == "__main__":
    unittest.main()
