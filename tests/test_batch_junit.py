"""Exercise the scheduler's interruption boundary with in-memory jobs."""
from pathlib import Path
import tempfile
import unittest
import xml.etree.ElementTree as ET

from swg_test_studio.batch import schedule, write_report
from swg_test_studio.store import read_json


class BatchJUnitTests(unittest.TestCase):
    def exercise(self, expected, *, interrupt=None, fail=False):
        prepared = [{"id": key, "suite": {"id": "driver_guards"}, "scopes": set()}
                    for key in ("batch", "next_job")]
        results = {}

        def run(job):
            row = {"id": job["id"], "suite": job["suite"]["id"], "passed": True}
            if fail and job["id"] == "batch":
                row.update(passed=False, error="PRIVATE_SENTINEL\x01<&")
            return row

        def emit(event):
            if interrupt == (event["event"], event["id"]):
                raise KeyboardInterrupt

        completed = schedule(prepared, 1, run, results, emit)
        self.assertEqual(completed, interrupt is None)
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            event = write_report(root, prepared, results, completed, 1)
            report = read_json(root / "batch-result.json")
            raw = (root / "batch-junit.xml").read_bytes()
        self.assertEqual([row["id"] for row in report["runs"]], ["batch", "next_job"])
        self.assertEqual(report["interrupted"], not completed)
        self.assertEqual(report["passed"], completed and not fail)
        self.assertEqual(event["passed"], report["passed"])
        if fail:
            self.assertIn("PRIVATE_SENTINEL", report["runs"][0]["error"])
        self.assertNotIn(b"PRIVATE_SENTINEL", raw)
        xml = ET.fromstring(raw)
        nodes = xml.findall("testcase")
        self.assertEqual([node.get("name") for node in nodes], list(expected))
        self.assertEqual(int(xml.get("tests")), len(nodes))
        self.assertEqual(int(xml.get("skipped")), len(xml.findall("testcase/skipped")))
        self.assertEqual(int(xml.get("failures")), len(xml.findall("testcase/failure")))
        self.assertEqual(report["passed"], not xml.findall("testcase/failure"))
        for node in nodes:
            state = expected[node.get("name")]
            self.assertEqual([child.tag for child in node], [state] if state else [])

    def test_interrupted_before_first_submission(self):
        self.exercise({"batch": "skipped", "next_job": "skipped", "[batch]": "failure"},
                      interrupt=("batch_job_started", "batch"))

    def test_interrupted_between_suites(self):
        self.exercise({"batch": None, "next_job": "skipped", "[batch]": "failure"},
                      interrupt=("batch_job_started", "next_job"))

    def test_interrupted_after_last_result(self):
        self.exercise({"batch": None, "next_job": None, "[batch]": "failure"},
                      interrupt=("batch_job_finished", "next_job"))

    def test_failed_suite_no_duplicate_or_raw_exception(self):
        self.exercise({"batch": "failure", "next_job": "skipped"}, fail=True,
                      interrupt=("batch_job_started", "next_job"))

    def test_clean_batch(self):
        self.exercise({"batch": None, "next_job": None})
