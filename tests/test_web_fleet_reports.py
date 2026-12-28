"""Exercise the actual Studio reader on reports from the web fleet."""
from concurrent.futures import ThreadPoolExecutor
import json
import os
from pathlib import Path
import tempfile
import threading
import unittest
from unittest.mock import patch
import xml.etree.ElementTree as ET

from swg_test_studio.results import LOG_LIMIT, REPORT_LIMIT, open_saved_report, result_steps
from swg_test_studio.store import read_json
from swg_test_studio.web_fleet import reports


def row(name="world_run"):
    return {"id": name, "suite": "world_login", "passed": True,
            "cases": [{"id": "login", "passed": True, "log": "World reached.\n"}]}


class FleetReportsTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.base = Path(temporary.name)
        self.root = self.base / "batch"

    def test_reader_and_junit_after_moving_the_complete_batch(self):
        self.root.mkdir()
        (self.root / "evidence.txt").write_text("untouched", encoding="utf-8")
        full = row()
        full["account"] = "private_binding"
        full["cases"][0]["settings"] = "private_binding"
        failed = row("combat_run")
        failed["cases"].append({"id": "target", "passed": False,
                                "log": "STUDIO_STEP start 2 acquire_target\nSCENARIO_FAILURE Lost target\n"})
        blocked = dict(row("blocked_run"), passed=False, cases=[], error="No test slot")
        index = reports.write_reports(self.root, [full, failed, blocked], max_workers=32)
        self.assertEqual(index, self.root / "batch-result.json")
        self.assertEqual((self.root / "evidence.txt").read_text(encoding="utf-8"), "untouched")
        moved = self.base / "review"
        self.root.rename(moved)
        summary = read_json(moved / index.name, max_bytes=REPORT_LIMIT)
        self.assertIs(summary["passed"], False)
        self.assertIs(summary["interrupted"], False)
        self.assertEqual(summary["max_workers"], 32)
        saved = open_saved_report(moved / index.name)
        self.assertEqual(list(saved), ["world_run", "combat_run", "blocked_run"])
        good, = result_steps(saved["world_run"])
        self.assertEqual(good.status, "Passed")
        self.assertEqual(good.log.read_text(encoding="utf-8"), "World reached.\n")
        first, check = result_steps(saved["combat_run"])
        self.assertEqual((first.status, check.status), ("Passed", "Failed"))
        self.assertEqual((check.action, check.reason), ("Action 2 · Acquire target", "Lost target"))
        self.assertIn("Lost target", check.log.read_text(encoding="utf-8"))
        setup, = result_steps(saved["blocked_run"])
        self.assertEqual((setup.name, setup.status, setup.reason), ("Run setup", "Failed", "No test slot"))
        junit = ET.parse(moved / "batch-junit.xml").getroot()
        self.assertEqual((junit.get("tests"), junit.get("failures"), junit.get("skipped")), ("3", "2", "0"))
        for name, report in saved.items():
            self.assertEqual(report.report.parent.parent.parent.name, name)
            events = [json.loads(line) for line in report.log.read_text(encoding="utf-8").splitlines()]
            self.assertEqual(events[-1]["passed"], name == "world_run")
            detail = ET.parse(report.report.with_name("junit.xml")).getroot()
            self.assertEqual(detail.get("failures"), "0" if name == "world_run" else "1")
        for artifact in moved.rglob("*"):
            if artifact.is_file():
                self.assertNotIn(b"private_binding", artifact.read_bytes())

    def test_input_validation_fails_without_publishing(self):
        for entries in ([], None, [row("bad-name")], [row("ab")], [row("a" * 65)], [row("../escape")],
                        [dict(row(), passed=1)], [dict(row(), suite="../bad")], [row(), row()],
                        [dict(row(), cases=[])], [dict(row(), cases=None)], [dict(row(), skipped=True)],
                        [dict(row(), error=123)], [dict(row(), cases=row()["cases"] * 2)],
                        [dict(row(), cases=[{"id": "step", "passed": "false"}])],
                        [dict(row(), cases=[{"id": "../step", "passed": False}])]):
            with self.subTest(entries=entries), self.assertRaises(ValueError):
                reports.write_reports(self.root, entries, max_workers=12)
            self.assertFalse(self.root.exists() and any(self.root.iterdir()))
        for args in ({"max_workers": 0}, {"max_workers": True}, {"max_workers": 1, "interrupted": 1}):
            with self.subTest(args=args), self.assertRaises(ValueError):
                reports.write_reports(self.root, [row()], **args)

    def test_explicit_failure_and_empty_diagnostic_never_become_a_pass(self):
        bad = row("bad_check")
        bad["cases"][0].update(passed=False, log="SCENARIO_FAILURE \n")
        problem = dict(row("cleanup_timeout"), error="Cleanup timed out")
        no_error = dict(row("missing_result"), passed=False)
        error_only = row("client_error")
        error_only["cases"][0].update(error="Lost link", action="Reconnect")
        index = reports.write_reports(self.root, [bad, problem, no_error, error_only],
                                      max_workers=10, interrupted=True)
        data = read_json(index)
        self.assertIs(data["interrupted"], True)
        self.assertTrue(all(run["passed"] is False for run in data["runs"]))
        reader = open_saved_report(index)
        for key, source in reader.items():
            with self.subTest(key=key):
                self.assertTrue(any(s.status == "Failed" and s.reason for s in result_steps(source)))
        check, = result_steps(reader["client_error"])
        self.assertEqual((check.reason, check.action), ("Lost link", "Reconnect"))

    def test_interruption_fails_overall_even_after_all_cases_passed(self):
        index = reports.write_reports(self.root, [row()], max_workers=4, interrupted=True)
        self.assertFalse(read_json(index)["passed"])
        self.assertEqual(ET.parse(self.root / "batch-junit.xml").getroot().get("failures"), "1")

    def test_bounded_multibyte_messages_and_valid_xml(self):
        item = row()
        item["cases"][0].update(passed=False, error="<&>\x00\ud800\uffff" + "🌙" * 1600,
                                action="Inspect" * 500, log="Ω" * LOG_LIMIT + "\nFinal observation.\n")
        index = reports.write_reports(self.root, [item], max_workers=3)
        source = open_saved_report(index)["world_run"]
        step, = result_steps(source)
        self.assertLessEqual(len(step.action.encode()), 512)
        self.assertLessEqual(len(step.reason.encode()), 2048)
        self.assertIn("[truncated]", step.reason)
        self.assertLessEqual(step.log.stat().st_size, LOG_LIMIT)
        self.assertTrue(step.log.read_text(encoding="utf-8").endswith("Final observation.\n"))
        for path in (self.root / "batch-junit.xml", source.report.with_name("junit.xml")):
            message = ET.parse(path).find("testcase/failure").get("message")
            self.assertTrue(message.startswith("<&>"))

    def test_large_batch_opens_every_run(self):
        runs = [row(f"client_{i:04}") for i in range(192)]
        index = reports.write_reports(self.root, runs, max_workers=128)
        self.assertTrue(read_json(index)["passed"])
        saved = open_saved_report(index)
        self.assertEqual(len(saved), 192)
        self.assertEqual([result_steps(source)[0].status for source in saved.values()], ["Passed"] * 192)

    def test_index_can_omit_repeated_messages_without_losing_detail(self):
        rows = [dict(row(f"client_{i}"), passed=False, error="timeout" * 62) for i in range(5)]
        with patch.object(reports, "REPORT_LIMIT", 1024):
            index = reports.write_reports(self.root, rows, max_workers=8)
        self.assertLessEqual(index.stat().st_size, 1024)
        for source in open_saved_report(index).values():
            self.assertEqual(result_steps(source)[0].reason, "timeout" * 62)

    def test_refuse_an_oversized_individual_report(self):
        with patch.object(reports, "REPORT_LIMIT", 96), self.assertRaisesRegex(ValueError, "Split"):
            reports.write_reports(self.root, [row()], max_workers=8)
        self.assertFalse(any(self.root.iterdir()))

    def test_linked_destinations_do_not_escape_the_results_folder(self):
        elsewhere = self.base / "elsewhere"
        elsewhere.mkdir()
        try:
            self.root.symlink_to(elsewhere, target_is_directory=True)
        except (NotImplementedError, OSError) as exc:
            self.skipTest(str(exc))
        for path in (self.root, self.root / "nested" / "results"):
            with self.assertRaises(ValueError):
                reports.write_reports(path, [row()], max_workers=1)
        self.root.unlink()
        self.root.mkdir()
        for filename in ("world_run", "batch-result.json", ".web-fleet-publish", "batch-junit.xml"):
            link = self.root / filename
            link.symlink_to(elsewhere / "missing")
            with self.subTest(filename=filename), self.assertRaises(FileExistsError):
                reports.write_reports(self.root, [row()], max_workers=1)
            self.assertTrue(link.is_symlink())
            link.unlink()
        self.assertFalse(any(elsewhere.iterdir()))

    def test_concurrent_publishers_cannot_mix_reports(self):
        gate = threading.Barrier(12)

        def submit(i):
            name = f"client_{i}"
            gate.wait(timeout=10)
            try:
                reports.write_reports(self.root, [row(name)], max_workers=5)
            except FileExistsError:
                return None
            return name

        with ThreadPoolExecutor(max_workers=12) as pool:
            published = list(filter(None, pool.map(submit, range(12))))
        self.assertEqual(len(published), 1)
        self.assertEqual(list(open_saved_report(self.root / "batch-result.json")), published)
        self.assertEqual([p.name for p in self.root.iterdir() if p.is_dir()], published)

    def test_late_worker_updates_cannot_change_validated_destinations_or_results(self):
        records = [row("first"), row("second")]
        writer = reports._write

        def update_during_write(path, data):
            records[-1]["id"] = "later"
            records[-1]["cases"][0].update(id="updated", passed=False)
            return writer(path, data)

        with patch.object(reports, "_write", update_during_write):
            index = reports.write_reports(self.root, records, max_workers=2)
        saved = open_saved_report(index)
        self.assertEqual(list(saved), ["first", "second"])
        step, = result_steps(saved["second"])
        self.assertEqual((step.name, step.status), ("login", "Passed"))

    def test_collision_at_commit_never_overwrites_another_report(self):
        link = os.link

        def collision(source, target):
            if target.name == "batch-result.json":
                target.write_bytes(b"Another publisher")
            return link(source, target)

        with patch.object(os, "link", collision), self.assertRaises(FileExistsError):
            reports.write_reports(self.root, [row()], max_workers=2)
        index = self.root / "batch-result.json"
        self.assertEqual(list(self.root.iterdir()), [index])
        self.assertEqual(index.read_bytes(), b"Another publisher")

    def test_interruption_after_commit_preserves_the_complete_result(self):
        link = os.link

        def interrupt(source, target):
            link(source, target)
            if target.name == "batch-result.json":
                raise KeyboardInterrupt

        with patch.object(os, "link", interrupt), self.assertRaises(KeyboardInterrupt):
            reports.write_reports(self.root, [row()], max_workers=1)
        step, = result_steps(open_saved_report(self.root / "batch-result.json")["world_run"])
        self.assertEqual(step.status, "Passed")
        self.assertEqual(ET.parse(self.root / "batch-junit.xml").getroot().get("failures"), "0")
        self.assertFalse((self.root / ".web-fleet-publish").exists())

    def test_publication_failure_retains_other_evidence_and_can_retry(self):
        self.root.mkdir()
        original = self.root / "other.log"
        original.write_bytes(b"already here")
        link = os.link

        def simulate_short_write(source, target):
            if target.name == "batch-result.json":
                self.assertFalse(target.exists())
                ET.parse(self.root / "batch-junit.xml")
                for name in ("first", "second"):
                    path, = (self.root / name / "runs").glob("*/result.json")
                    self.assertTrue(read_json(path)["passed"])
                raise OSError("Out of space")
            return link(source, target)

        with patch.object(os, "link", simulate_short_write), self.assertRaisesRegex(OSError, "Out of space"):
            reports.write_reports(self.root, [row("first"), row("second")], max_workers=4)
        self.assertEqual(list(self.root.iterdir()), [original])
        self.assertEqual(original.read_bytes(), b"already here")
        index = reports.write_reports(self.root, [row()], max_workers=4)
        self.assertTrue(read_json(index)["passed"])

    def test_existing_folder_is_never_replaced(self):
        folder = self.root / "world_run"
        folder.mkdir(parents=True)
        (folder / "raw.log").write_bytes(b"preserve this")
        with self.assertRaises(FileExistsError):
            reports.write_reports(self.root, [row()], max_workers=8)
        self.assertEqual((folder / "raw.log").read_bytes(), b"preserve this")
        self.assertFalse((self.root / "batch-result.json").exists())
