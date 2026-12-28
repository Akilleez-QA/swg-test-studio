"""Exercise the shipped CLI, report reader and web panel with anonymous local records."""
from contextlib import redirect_stderr, redirect_stdout
from io import StringIO
import json
from pathlib import Path
import runpy
import sys
import tempfile
import unittest
from unittest.mock import patch
import xml.etree.ElementTree as ET

from swg_test_studio.results import open_saved_report, result_steps
from swg_test_studio.web_fleet.panel import result_review


LAUNCHER = Path(__file__).resolve().parents[1] / "swg-tests.py"
BUILD = "0123456789abcdef" * 4
BASE = 1_700_000_000_000


def tick(start, stop, game, actors=(1, 2), process=1):
    return dict(process=process, game=game, window=[BASE + start, BASE + stop], actors=list(actors))


def observations():
    # Counter deltas start at zero. Both complete observer requests fit
    # between the initial and final HUD measurements of both actors.
    return {
        "schema": "swg-world-v1", "sha256": BUILD,
        "clients": [
            dict(actor=i, samples=[[BASE + k * 500, k * 30] for k in range(81)],
                 hud=[BASE, BASE + 40000], logout_ms=BASE + 45000,
                 roster_ms=BASE + 75000, closed_ms=BASE + 76000, clean=True,
                 offline_ms=[BASE + 78000, BASE + 81000]) for i in (1, 2)
        ],
        "ticks": [tick(1000, 2101, 11), tick(38200, 39601, 49)],
    }


class WorldCliTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        root = Path(tmp.name).resolve()
        self.source = root / "input cohort.json"
        self.output = root / "saved review"
        self.workspace = root / "unused workspace"

    def invoke(self, *args, status, usage=False):
        argv = [str(LAUNCHER), "--workspace", str(self.workspace), "web-fleet", "world", *map(str, args)]
        stdout, stderr = StringIO(), StringIO()
        with patch.object(sys, "argv", argv), redirect_stdout(stdout), redirect_stderr(stderr), \
                patch("subprocess.Popen", side_effect=AssertionError("Unexpected process")) as launch, \
                patch("socket.create_connection", side_effect=AssertionError("Unexpected network")) as connect, \
                self.assertRaises(SystemExit) as exit_info:
            runpy.run_path(str(LAUNCHER), run_name="__main__")
        launch.assert_not_called()
        connect.assert_not_called()
        self.assertFalse(self.workspace.exists())
        self.assertEqual(exit_info.exception.code, status, stdout.getvalue() + stderr.getvalue())
        if usage:
            self.assertEqual(stdout.getvalue(), "")
            self.assertIn("usage", stderr.getvalue().lower())
            return
        self.assertEqual(stderr.getvalue(), "")
        event, = stdout.getvalue().splitlines()
        return json.loads(event)

    def run_cohort(self, data, *, passed):
        raw = json.dumps(data).encode("utf-8")
        self.source.write_bytes(raw)
        event = self.invoke(self.source, "--expected-sha", BUILD, "--output", self.output,
                            status=0 if passed else 1)
        self.assertEqual(raw, self.source.read_bytes())
        self.assertEqual(event["event"], "fleet_result")
        index = Path(event["report"])
        self.assertEqual(index, self.output / "batch-result.json")
        self.assertIs(json.loads(index.read_text(encoding="utf-8"))["passed"], passed)
        summary = event["summary"]
        self.assertEqual(summary["kind"], "world")
        self.assertIs(summary["passed"], passed)
        sidecar = self.output / "fleet-summary.json"
        self.assertEqual(summary, json.loads(sidecar.read_text(encoding="utf-8")))
        self.assertEqual(result_review(index), result_review(sidecar))
        self.assertEqual(bool(result_review(index).issue), not passed)
        source, = open_saved_report(index).values()
        return summary, result_steps(source)

    def test_full_cli_to_studio_and_junit(self):
        data = observations()
        summary, cases = self.run_cohort(data, passed=True)
        self.assertEqual(summary["sha"], BUILD)
        self.assertTrue(summary["cleanup_ok"])
        self.assertEqual((summary["valid"], summary["peak_clients"], summary["peak_world"]), (2, 2, 2))
        self.assertEqual(summary["witness_ms"], [t["window"] for t in data["ticks"]])
        self.assertEqual([s.status for s in cases], ["Passed", "Passed", "Passed"])
        review = result_review(self.output / "batch-result.json")
        self.assertIn("Advancing HUD peak 2", review.summary)
        self.assertIn("Paired server observations 2", review.summary)
        self.assertEqual(ET.parse(self.output / "batch-junit.xml").getroot().get("failures"), "0")
        for file in self.output.rglob("*"):
            if file.is_file():
                self.assertNotIn(str(self.source.parent), file.read_text(encoding="utf-8"))

    def test_two_individual_passes_cannot_replace_a_joint_observation(self):
        data = observations()
        data["ticks"] = [tick(1000, 2000, 11, [1]), tick(1000, 2000, 11, [2], 2),
                         tick(38000, 39000, 48, [1]), tick(38000, 39000, 48, [2], 2)]
        summary, cases = self.run_cohort(data, passed=False)
        self.assertEqual((summary["valid"], summary["peak_clients"], summary["peak_world"]), (2, 2, 1))
        self.assertEqual([s.status for s in cases], ["Passed", "Passed", "Failed"])
        self.assertIn("cohort", cases[-1].reason.lower())

    def test_missing_cleanup_preserves_independent_progress_and_failure(self):
        data = observations()
        data["clients"][1]["offline_ms"].pop()
        summary, cases = self.run_cohort(data, passed=False)
        self.assertFalse(summary["cleanup_ok"])
        self.assertEqual((summary["valid"], summary["peak_clients"], summary["peak_world"]), (1, 2, 1))
        self.assertIn("offline", cases[1].reason.lower())
        self.assertEqual(ET.parse(self.output / "batch-junit.xml").getroot().get("failures"), "1")

    def test_long_sampling_gap_excludes_a_server_window(self):
        data = observations()
        del data["clients"][1]["samples"][1:16]
        summary, cases = self.run_cohort(data, passed=False)
        self.assertTrue(summary["cleanup_ok"])
        self.assertEqual((summary["valid"], summary["peak_world"]), (1, 1))
        self.assertEqual(cases[1].status, "Failed")

    def test_conflicting_active_and_offline_evidence_never_publishes(self):
        for start in (77999, 78000, 81001):
            data = observations()
            data["ticks"].append(tick(start, start + 50, 95, [2]))
            self.source.write_text(json.dumps(data), encoding="utf-8")
            event = self.invoke(self.source, "--output", self.output, status=1)
            self.assertEqual(event["event"], "error")
            self.assertIn("offline", event["error"].lower())
            self.assertFalse(self.output.exists())

    def test_rejected_inputs_are_redacted_without_a_partial_report(self):
        private = dict(observations(), unexpected="private-placeholder")
        for raw in (b"{", b'{"x":"private-placeholder","x":1}', b"\xff", json.dumps(private).encode()):
            self.source.write_bytes(raw)
            event = self.invoke(self.source, "--output", self.output, status=1)
            self.assertEqual(event["event"], "error")
            self.assertNotIn("private-placeholder", event["error"])
            self.assertNotIn(str(self.source), event["error"])
            self.assertFalse(self.output.exists())

    def test_wrong_or_short_digest_cannot_publish(self):
        self.source.write_text(json.dumps(observations()), encoding="utf-8")
        for digest in ("f" * 64, BUILD[:8], ""):
            event = self.invoke(self.source, "--expected-sha", digest, "--output", self.output, status=1)
            self.assertEqual(event["event"], "error")
            self.assertFalse(self.output.exists())

    def test_existing_report_cannot_be_replaced(self):
        self.run_cohort(observations(), passed=True)
        index = self.output / "batch-result.json"
        original = index.read_bytes()
        event = self.invoke(self.source, "--output", self.output, status=1)
        self.assertEqual(event["event"], "error")
        self.assertEqual(original, index.read_bytes())

    def test_mismatched_companion_batch_is_refused(self):
        self.run_cohort(observations(), passed=True)
        index = self.output / "batch-result.json"
        data = json.loads(index.read_text(encoding="utf-8"))
        data["runs"][0]["suite"] = "another_suite"
        index.write_text(json.dumps(data), encoding="utf-8")
        with self.assertRaises(ValueError):
            result_review(index)

    def test_cli_requires_one_document_and_disallows_launch_options(self):
        for args in ((), (self.source,), ("--output", self.output),
                     (self.source, self.source, "--output", self.output),
                     (self.source, "--output", self.output, "--target", "unused=local")):
            self.invoke(*args, status=2, usage=True)
            self.assertFalse(self.output.exists())
