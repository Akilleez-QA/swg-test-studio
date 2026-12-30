"""Exercise the offline activity command through Studio's real argument parser."""
from contextlib import redirect_stderr, redirect_stdout
from io import StringIO
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from swg_test_studio.cli import main
from test_web_fleet_activity import BUILD, RUN, recording


class ActivityCliTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name).resolve()
        self.source = self.root / "local recording.json"
        self.command = ["--workspace", str(self.root / "unused"), "web-fleet", "activity"]

    def invoke(self, *, status, sha=BUILD, run=RUN):
        before = self.source.read_bytes() if self.source.exists() else None
        stdout, stderr = StringIO(), StringIO()
        with redirect_stdout(stdout), redirect_stderr(stderr), \
                patch("subprocess.Popen") as launch, patch("socket.create_connection") as connect:
            code = main([*self.command, str(self.source), "--expected-sha", sha, "--expected-run", run])
        launch.assert_not_called()
        connect.assert_not_called()
        self.assertEqual(code, status, stdout.getvalue() + stderr.getvalue())
        self.assertEqual(stderr.getvalue(), "")
        self.assertEqual(list(self.root.iterdir()), [self.source] if before is not None else [])
        if before is not None:
            self.assertEqual(self.source.read_bytes(), before)
        line, = stdout.getvalue().splitlines()
        for private in (str(self.root), "private-placeholder", RUN, run, "evidence_sha256"):
            self.assertNotIn(private, line)
        return json.loads(line)

    def test_one_anonymous_summary_without_workspace_or_report(self):
        self.source.write_text(json.dumps(recording()), encoding="utf-8")
        result = self.invoke(status=0)
        self.assertTrue(result["passed"])
        self.assertEqual(result["kind"], "activity")
        self.assertEqual(result["sha"], BUILD)
        self.assertEqual(result["peak_actions"], 2)
        self.assertEqual(result["qualified_per_minute"], 2)

    def test_real_failures_and_incomplete_cleanup_preserve_metrics(self):
        data = recording()
        data["jobs"][0]["proof"]["passed"] = False
        self.source.write_text(json.dumps(data), encoding="utf-8")
        result = self.invoke(status=1)
        self.assertFalse(result["passed"])
        self.assertEqual(result["qualified_outcomes"], 2)
        self.assertEqual(result["passed_outcomes"], 1)
        data = recording()
        data["clients"][1]["offline_ms"].pop()
        self.source.write_text(json.dumps(data), encoding="utf-8")
        result = self.invoke(status=1)
        self.assertFalse(result["cleanup_ok"])
        self.assertEqual(result["qualified_outcomes"], 1)

    def test_missing_malformed_or_unpinned_evidence_is_rejected(self):
        self.assertEqual(self.invoke(status=1)["event"], "error")
        for blob in (b"{", b"\xff", b'{"extra":"private-placeholder"}'):
            self.source.write_bytes(blob)
            self.assertEqual(self.invoke(status=1)["event"], "error")
        self.source.write_text(json.dumps(recording()), encoding="utf-8")
        for pins in (dict(sha="f" * 64), dict(run="f" * 32), dict(run="private-placeholder")):
            self.assertEqual(self.invoke(status=1, **pins)["event"], "error")

    def test_requires_both_pins_and_forbids_launch_and_output_options(self):
        pins = ["--expected-sha", BUILD, "--expected-run", RUN]
        for args in (pins[:2], pins[2:], [*pins, "--output", "unused"], [*pins, "--target", "test=local"]):
            with self.subTest(args=args), redirect_stderr(StringIO()), self.assertRaises(SystemExit) as exit_info:
                main([*self.command, str(self.source), *args])
            self.assertEqual(exit_info.exception.code, 2)
        self.assertFalse(list(self.root.iterdir()))
