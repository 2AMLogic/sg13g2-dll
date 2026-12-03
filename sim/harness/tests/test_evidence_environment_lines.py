"""Unit tests for ``evidence.environment_lines`` (stdlib unittest).

    python3 -I -m unittest discover -s sim/harness/tests

``environment_lines`` writes the provenance lines of a committed ``record.md``:
the engine, engine host and backend are read from each envelope's
``environment`` block, never asserted. A block that records no engine, or no
engine version, must say so with the spelling the helper already uses for the
backend line (``unrecorded``, or the engine name alone) rather than
interpolating the missing keys as ``None`` (issue #265). ``sim/`` is
append-only evidence, so a ``None None`` provenance line cannot be edited away
after the fact; it can only be stopped here.

``render`` writes each envelope's environment through the same helper
(issue #283): the envelope body of a record carries the ``unrecorded``
spelling, the engine host and the batch job metadata, never the ``None`` the
inline formatter interpolated there.

Nothing here simulates.
"""

import json
import os
import sys
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
HARNESS = os.path.dirname(HERE)
sys.path.insert(0, HARNESS)

import evidence  # noqa: E402

ENGINE = "- ngspice (as run): "
LOCAL_BACKEND = {"resolved": "local", "requested": "local"}
BATCH_BACKEND = {"resolved": "batch", "requested": "batch"}


class EngineNotFullyRecorded(unittest.TestCase):
    """A missing engine or version degrades to what was recorded, never to ``None``."""

    def test_no_engine_is_unrecorded(self):
        lines = evidence.environment_lines({"t": {}})
        self.assertEqual(lines, [ENGINE + "unrecorded", "- backend: unrecorded"])
        self.assertNotIn("None", lines[0])

    def test_engine_without_version_is_the_engine_name_alone(self):
        lines = evidence.environment_lines({"t": {"engine": "ngspice"}})
        self.assertEqual(lines[0], ENGINE + "ngspice")
        self.assertNotIn("None", lines[0])

    def test_null_version_counts_as_unrecorded(self):
        lines = evidence.environment_lines({"t": {"engine": "ngspice", "engine_version": None}})
        self.assertEqual(lines[0], ENGINE + "ngspice")

    def test_version_without_engine_is_unrecorded(self):
        """A version with no engine name names no engine."""
        lines = evidence.environment_lines({"t": {"engine_version": "46"}})
        self.assertEqual(lines[0], ENGINE + "unrecorded")
        self.assertNotIn("None", lines[0])


class FullyRecordedBlock(unittest.TestCase):
    """Engine and version both present: the lines render exactly as before issue #265."""

    def test_local_block(self):
        envs = {"ld": {"engine": "ngspice", "engine_version": "46", "engine_host": "local",
                       "backend": LOCAL_BACKEND}}
        self.assertEqual(evidence.environment_lines(envs), [
            ENGINE + "ngspice 46; engine host: local",
            "- backend: local",
        ])

    def test_batch_block_keeps_its_host_suffix_and_jobs_line(self):
        envs = {"g": {"engine": "ngspice", "engine_version": "46", "engine_host": "worker",
                      "backend": BATCH_BACKEND, "remote": {"job_id": "klt-sim-1"}}}
        lines = evidence.environment_lines(envs)
        self.assertEqual(lines[:2], [ENGINE + "ngspice 46; engine host: worker",
                                     "- backend: batch"])
        self.assertEqual(len(lines), 3)
        self.assertIn("klt-sim-1", lines[2])


class MixedEnvelopes(unittest.TestCase):
    """Some envelopes recorded an engine and some did not."""

    def test_engineless_envelope_adds_neither_none_nor_unrecorded(self):
        lines = evidence.environment_lines({"a": {"engine": "ngspice", "engine_version": "46"},
                                            "b": {}})
        self.assertEqual(lines[0], ENGINE + "ngspice 46")
        self.assertNotIn("None", lines[0])
        self.assertNotIn("unrecorded", lines[0])

    def test_each_recorded_engine_is_listed_once_in_sorted_order(self):
        envs = {"c": {}, "a": {"engine": "xyce", "engine_version": "8"},
                "b": {"engine": "ngspice"}, "d": {"engine": "ngspice", "engine_version": None}}
        self.assertEqual(evidence.environment_lines(envs)[0], ENGINE + "ngspice, xyce 8")


class EdgeCases(unittest.TestCase):
    """Shapes around the engine line that the fix must leave as they are."""

    def test_empty_envelopes_dict(self):
        self.assertEqual(evidence.environment_lines({}),
                         [ENGINE + "unrecorded", "- backend: unrecorded"])

    def test_engine_host_without_engine_keeps_the_host_suffix(self):
        envs = {"t": {"engine_host": "local", "backend": LOCAL_BACKEND}}
        self.assertEqual(evidence.environment_lines(envs), [
            ENGINE + "unrecorded; engine host: local",
            "- backend: local",
        ])

    def test_remote_without_engine_keeps_the_jobs_line(self):
        envs = {"g": {"backend": BATCH_BACKEND, "remote": {"job_id": "klt-sim-1"}}}
        lines = evidence.environment_lines(envs)
        self.assertEqual(lines[:2], [ENGINE + "unrecorded", "- backend: batch"])
        self.assertEqual(len(lines), 3)
        self.assertIn("klt-sim-1", lines[2])


def envelope(environment, **over):
    """A passing one-corner envelope around an `environment` block."""
    env = {"status": "pass", "passed": 1, "corner_count": 1, "environment": environment}
    env.update(over)
    return ("f100.envelope.json", env)


class RenderRoutesThroughEnvironmentLines(unittest.TestCase):
    """`render()` writes each envelope's environment through `environment_lines`."""

    def lines(self, environment):
        return evidence.render([envelope(environment)]).splitlines()

    def test_missing_engine_version_and_backend_are_unrecorded_never_none(self):
        lines = self.lines({})
        self.assertEqual(lines[-3:], ["- status: pass; corners: 1/1 pass",
                                      ENGINE + "unrecorded", "- backend: unrecorded"])
        self.assertNotIn("None", "\n".join(lines))

    def test_engine_without_version_is_the_engine_name_alone(self):
        lines = self.lines({"engine": "ngspice"})
        self.assertEqual(lines[-2:], [ENGINE + "ngspice", "- backend: unrecorded"])
        self.assertNotIn("None", "\n".join(lines))

    def test_null_environment_degrades_cleanly(self):
        lines = self.lines(None)
        self.assertEqual(lines[-2:], [ENGINE + "unrecorded", "- backend: unrecorded"])
        self.assertNotIn("None", "\n".join(lines))

    def test_engine_host_and_remote_metadata_appear_when_recorded(self):
        remote = {"job_id": "klt-sim-1", "instance_type": "c7i.2xlarge", "ami_id": "ami-1234", "lifecycle": "spot"}
        lines = self.lines({"engine": "ngspice", "engine_version": "44", "engine_host": "worker",
                            "backend": BATCH_BACKEND, "remote": remote})
        self.assertEqual(lines[-3:], [ENGINE + "ngspice 44; engine host: worker",
                                      "- backend: batch",
                                      '- batch jobs: {"f100": ' + json.dumps(remote) + "}"])

    def test_the_inline_engine_and_batch_job_spelling_is_gone(self):
        text = evidence.render([envelope({"engine": "ngspice", "engine_version": "44",
                                          "backend": BATCH_BACKEND, "remote": {"job_id": "klt-sim-1"}})])
        self.assertNotIn("- engine:", text)
        self.assertNotIn("- batch job:", text)


class RenderEnvelopes(unittest.TestCase):
    """`render_envelopes` is the per-envelope body `render()` prepends its
    header to (issue #283), so a caller composing its own record (dllbench)
    shares it instead of slicing the header off `render()`'s output."""

    HEADER = ["# Harness evidence record", "", "SIMULATED results, never measured.", ""]

    def test_render_is_the_header_joined_to_the_envelope_body(self):
        items = [envelope({"engine": "ngspice", "engine_version": "44", "backend": LOCAL_BACKEND}),
                 ("ctl.envelope.json", {"error": {"code": "c", "message": "no capacity"}})]
        self.assertEqual(evidence.render(items), "\n".join(self.HEADER + evidence.render_envelopes(items)))

    def test_each_envelope_ends_with_one_blank_line(self):
        lines = evidence.render_envelopes([envelope({"engine": "ngspice", "engine_version": "44"}),
                                           ("ctl.envelope.json", {"error": {"code": "c", "message": "no capacity"}}),
                                           envelope({})])
        self.assertEqual(lines, [
            "## f100.envelope.json (corners)", "- status: pass; corners: 1/1 pass",
            ENGINE + "ngspice 44", "- backend: unrecorded", "",
            "## ctl.envelope.json", "- error: no capacity", "",
            "## f100.envelope.json (corners)", "- status: pass; corners: 1/1 pass",
            ENGINE + "unrecorded", "- backend: unrecorded", "",
        ])

    def test_no_envelopes_is_an_empty_body(self):
        self.assertEqual(evidence.render_envelopes([]), [])
        self.assertEqual(evidence.render([]), "\n".join(self.HEADER))

    def test_monte_carlo_facts_follow_the_environment_lines(self):
        mc = {"seed": 7, "n": 50, "vary": "process", "seed_scope": "global"}
        env = {"status": "pass", "passed": 1, "corner_count": 1, "environment": {"monte_carlo": mc},
               "measurements": [{"name": "d", "monte_carlo": {"stddev": 2e-12}}]}
        lines = evidence.render_envelopes([("mc.envelope.json", env)])
        self.assertEqual(lines, [
            "## mc.envelope.json (mc)", "- status: pass; corners: 1/1 pass",
            ENGINE + "unrecorded", "- backend: unrecorded",
            "- Monte Carlo: seed=7 n=50 vary=process seed_scope=global",
            "- sigma within one process corner: d=2e-12", "",
        ])


if __name__ == "__main__":
    unittest.main()
