"""Run reports must not turn failed setup into a green JUnit file."""
import contextlib
import json
from pathlib import Path
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch
import xml.etree.ElementTree as ET

from swg_test_studio import backend


class RunJUnitTests(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.root = Path(directory.name)

    def invoke(self, *, source_error=None, codes=(0, 0, 0), emit=None, kind="driver_unit", **kwargs):
        tests = [{"id": name, "kind": kind, "options": {}} for name in ("run", "middle", "last")]
        self.legacy = SimpleNamespace(validate=Mock(), source_hashes=Mock(return_value={}, side_effect=source_error),
                                      command=Mock(return_value=[]),
                                      execute=Mock(side_effect=[(code, False) for code in codes]))
        driver = SimpleNamespace(REPO=self.root)
        selected = {"manifest": {"tests": tests}, "bindings": {}}
        with patch.object(backend, "plan", return_value=selected), \
                patch.object(backend, "driver_modules", return_value=(driver, self.legacy)), \
                patch.object(backend, "studio_lock", return_value=contextlib.nullcontext()), \
                patch.object(backend, "verified_tool_root", return_value=self.tools()), \
                patch.object(backend, "tool_environment", return_value={}):
            env = {"folder": self.root, "binary": self.root / "driver"}
            return backend.run_suite({"id": "example"}, env, self.root, emit or (lambda row: None), **kwargs)

    def tools(self):
        adapter = self.root / "teststudio_server" / "retained_peer.py"
        adapter.parent.mkdir()
        adapter.touch()
        return self.root

    def check_results(self, outcomes):
        folder, = (self.root / "runs").iterdir()
        report = json.loads((folder / "result.json").read_text(encoding="utf-8"))
        raw = (folder / "junit.xml").read_bytes()
        self.assertNotIn(b"PRIVATE_SENTINEL", raw)
        xml = ET.fromstring(raw)
        nodes = xml.findall("testcase")
        self.assertEqual([node.get("name") for node in nodes], list(outcomes))
        self.assertEqual(int(xml.get("tests")), len(nodes))
        self.assertEqual(xml.get("skipped"), str(len(xml.findall("testcase/skipped"))))
        self.assertEqual(int(xml.get("failures")), len(xml.findall("testcase/failure")))
        self.assertEqual(report["passed"], not xml.findall("testcase/failure"))
        for node in nodes:
            state = outcomes[node.get("name")]
            self.assertEqual([child.tag for child in node], [state] if state else [])
        return report

    def test_setup_refused(self):
        event = self.invoke(source_error=FileNotFoundError("PRIVATE_SENTINEL\x01<&"))
        self.assertFalse(event["passed"])
        self.legacy.execute.assert_not_called()
        report = self.check_results({"run": "skipped", "middle": "skipped", "last": "skipped", "[run]": "failure"})
        self.assertEqual(report["cases"], [])
        self.assertIn("PRIVATE_SENTINEL", report["error"])

    def test_setup_exit_without_error_text(self):
        # A status-only failure also passes through finally. Preserve the exception.
        with self.assertRaises(SystemExit):
            self.invoke(source_error=SystemExit(2))
        report = self.check_results({"run": "skipped", "middle": "skipped", "last": "skipped", "[run]": "failure"})
        self.assertNotIn("error", report)

    def test_interrupted_after_one_pass(self):
        def interrupt(event):
            if event["event"] == "case_finished":
                raise KeyboardInterrupt
        self.assertFalse(self.invoke(emit=interrupt)["passed"])
        self.check_results({"run": None, "middle": "skipped", "last": "skipped", "[run]": "failure"})

    def test_case_failure_is_counted_once(self):
        self.assertFalse(self.invoke(codes=(0, 1))["passed"])
        self.check_results({"run": None, "middle": "failure", "last": "skipped"})

    def test_clean_run(self):
        self.assertTrue(self.invoke()["passed"])
        self.check_results({"run": None, "middle": None, "last": None})

    def test_session_close_failure_keeps_all_passing_cases(self):
        with patch.object(backend, "HeldPool") as pool:
            pool.return_value.perform.return_value = {}
            pool.return_value.close.return_value = [{"exit_code": 1}]
            event = self.invoke(kind="client_action", launcher=lambda *args: (Mock(), Mock()))
        self.assertFalse(event["passed"])
        self.check_results({"run": None, "middle": None, "last": None, "[run]": "failure"})
