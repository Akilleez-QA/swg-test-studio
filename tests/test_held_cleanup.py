"""Required cleanup failure cannot promote an otherwise successful held run."""
import contextlib
import json
from pathlib import Path
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch

from swg_test_studio import backend


class HeldCleanupTests(unittest.TestCase):
    def exercise(self, close_failed):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            test = {"id": "session", "kind": "client_action", "options": {}}
            selected = {"manifest": {"tests": [test]}, "bindings": {}}
            driver = SimpleNamespace(REPO=root)
            legacy = SimpleNamespace(source_hashes=dict)
            cleanup = Mock(side_effect=OSError("cleanup detail"))
            with patch.object(backend, "plan", return_value=selected), \
                    patch.object(backend, "driver_modules", return_value=(driver, legacy)), \
                    patch.object(backend, "studio_lock", return_value=contextlib.nullcontext()), \
                    patch.object(backend, "HeldPool") as pool:
                pool.return_value.perform.return_value = {}
                pool.return_value.close.return_value = [{"exit_code": int(close_failed)}]
                result = backend.run_suite({"id": "example"}, {"folder": root}, root,
                                           emit=lambda row: None, launcher=lambda *args: (Mock(), cleanup))
                pool.return_value.close.assert_called_once_with()
                cleanup.assert_called_once_with()
            report = json.loads((Path(result["evidence"]) / "result.json").read_text(encoding="utf-8"))
            self.assertFalse(result["passed"])
            self.assertFalse(report["passed"])
            self.assertTrue(report["cases"][0]["passed"])
            self.assertIn("cleanup detail", report["held_cleanup_error"])
            return report

    def test_cleanup_failure_fails_run(self):
        self.assertEqual(self.exercise(False)["error"], "Held session cleanup failed")

    def test_preserves_previous_failure(self):
        self.assertEqual(self.exercise(True)["error"], "A held session did not close cleanly")
