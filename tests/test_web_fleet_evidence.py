"""Synthetic native harness records only. No browser, network, or game assets."""
from copy import deepcopy
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from swg_test_studio.results import open_saved_report, result_steps
from swg_test_studio.web_fleet import evidence, importer
from swg_test_studio.web_fleet.evidence import inspect_run, summarize_runs
from swg_test_studio.web_fleet.importer import import_runs


BASE = 1_700_000_000.0
BUILD = "0123456789abcdef" * 4


def utc(seconds):
    return datetime.fromtimestamp(BASE + seconds, timezone.utc).isoformat().replace("+00:00", "Z")


def state(loops):
    return dict(loops=loops, done=0, gameOver=0, uiClosed=0, ioTop=True, uiOpen=True, hwnd=True)


def fixture(name="Healthy-1-a", mode="idle", offset=0, samples=((1, 10), (3, 20), (5, 30))):
    def event(t, **values):
        return dict(utc=utc(offset + t), **values)

    events = [event(0, tag=name, mode=mode, hash=BUILD, pid=1, which=0)]
    if mode == "recovery":
        events += [event(.1, refused={"levels": 0, "messages": ["TEST: sound refused"]}),
                   event(.2, line="[win32] WinMain returned 0"),
                   event(.3, intentionalExit={"messages": ["WinMain returned 0"]})]
    watch = {"build": "test-" + BUILD[:8], "last": state(9)}
    events += [event(.4, preload={"preload": True, "status": "Running."}),
               event(.5, watch=watch)]
    if mode == "recovery":
        events.append(event(.6, restored={"positive": 4, "refused": False}))
    world = mode in ("world1", "world2")
    if world:
        events += [event(.7, ready=True), event(.8, step="key w")]
    for t, loops in samples:
        observed = dict(time=int(t * 1000), state=state(loops), status="Running.", routes=[])
        events.append(event(t, **observed))
    last = samples[-1][0]
    if world:
        events.append(event(last + .25, step="done"))
    events += [event(last + .5, event="Target.detachedFromTarget"),
               event(last + 1, code=0, signal=None)]
    result = dict(tag=name, variant=mode, hash=BUILD, elapsed=last,
                  end="fixture-stop" if world else "elapsed", observation=deepcopy(observed),
                  watch=dict(build=watch["build"], last=state(samples[-1][1] + 1)), lines=[])
    return events, result


class EvidenceTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)

    def save(self, events, result):
        folder = self.root / events[0]["tag"]
        folder.mkdir(exist_ok=True)
        (folder / "events.jsonl").write_text("".join(json.dumps(e) + "\n" for e in events))
        (folder / "result.json").write_text(json.dumps(result))
        return folder

    def receipt(self, *args, **kwargs):
        return inspect_run(self.save(*fixture(*args, **kwargs)))

    def rejected(self, folder):
        record = inspect_run(folder)
        self.assertFalse(record["valid"])
        self.assertTrue(record["issues"])
        self.assertEqual(record["intervals"], [])
        self.assertEqual(summarize_runs([record])["peak_loops"], 0)
        return record

    def test_login_identity_clocks_and_counter_delta(self):
        directory = self.save(*fixture())
        run = inspect_run(directory, expected_sha=BUILD)
        self.assertTrue(run["valid"], run["issues"])
        self.assertEqual(run["sha"], BUILD)
        self.assertEqual(run["mode"], "idle")
        self.assertEqual(run["id"], "healthy_1_a")
        self.assertEqual(run["classification"], "login")
        self.assertEqual((run["started"], run["ended"]), (BASE, BASE + 6))
        self.assertEqual((run["first_loop"], run["last_loop"]), (BASE + 1, BASE + 5))
        self.assertEqual((run["loops"], run["duration"]), (20, 4.0))
        self.assertEqual(run["intervals"], [[BASE + 1, BASE + 5]])
        self.assertEqual(run, inspect_run(directory, expected_sha=BUILD[:8]))
        self.assertFalse(inspect_run(directory, expected_sha="f" * 64)["valid"])
        for pin in ("", "abc", "ABCDEF01", "f" * 65, True):
            with self.subTest(pin=pin), self.assertRaises(ValueError):
                inspect_run(directory, expected_sha=pin)

    def test_labels_are_bounded_and_private_payload_is_not_exported(self):
        for name in ("9", "A" * 200, "a-b", "not.a.label"):
            events, report = fixture(name)
            events[1]["other"] = {"detail": "private-placeholder"}
            report["lines"] = ["private-placeholder"]
            run = inspect_run(self.save(events, report))
            self.assertRegex(run["id"], r"^[a-z][a-z0-9_]{2,63}$")
            self.assertNotIn("private-placeholder", json.dumps(run))
            self.assertNotIn("not.a.label", json.dumps(run))
        bad = self.receipt(mode="private-placeholder")
        self.assertNotIn("private-placeholder", json.dumps(bad))
        self.assertFalse(bad["valid"])
        self.assertEqual(bad["classification"], "other")
        unverified = self.rejected(self.root / "private_dir")
        self.assertNotIn("private_dir", json.dumps(unverified))

    def test_failure_and_exit_events_override_completed_fixture(self):
        failures = [{"failure": "private-placeholder"}, {"workerError": "error"},
                    {"workerFailure": "failed"}, {"stepError": True}, {"pipe": "broken"},
                    {"trap": "error"}, {"exception": "error"}, {"watchError": "error"},
                    {"event": "Target.targetCrashed"}, {"event": "memory-guard"},
                    {"line": "WinMain returned 0"}, {"line": "WebGL context lost"},
                    {"line": "LANE_REJECTION"}, {"memoryGuard": True}, {"guard": True},
                    {"exit": "ended"}, {"routes": ["QUITROUTE loop ended"]}]
        for failure in failures:
            with self.subTest(reason=list(failure)):
                events, result = fixture(mode="world2")
                events.insert(-3, dict(utc=utc(5.1), **failure))
                run = self.rejected(self.save(events, result))
                self.assertNotIn("private-placeholder", json.dumps(run))
                self.assertEqual(summarize_runs([run])["peak_browser"], 1)

    def test_known_optional_worker_timeout_is_visible(self):
        events, result = fixture()
        events.insert(1, dict(utc=utc(.1), workerFailure="Error: Timeout Runtime.evaluate"))
        run = inspect_run(self.save(events, result))
        self.assertTrue(run["valid"], run["issues"])
        self.assertTrue(run["warnings"])

    def test_missing_or_invalid_final_result(self):
        for change in (dict(tag="other"), dict(hash="f" * 64), dict(variant="control"),
                       dict(end="exit"), dict(end="fixture-stop"), dict(lines=["FATAL"]),
                       dict(observation={}), dict(elapsed=True), dict(elapsed=1), dict(elapsed=10),
                       dict(watch=None), dict(error="failed"), dict(memoryGuard=True)):
            with self.subTest(fields=list(change)):
                events, result = fixture()
                result.update(change)
                self.rejected(self.save(events, result))
        missing = self.save(*fixture())
        (missing / "result.json").unlink()
        self.rejected(missing)
        (missing / "events.jsonl").unlink()
        run = self.rejected(missing)
        self.assertIsNone(run["loops"])
        self.assertIsNone(run["started"])
        self.assertEqual(summarize_runs([run])["peak_browser"], 0)

    def test_watch_checks_initial_final_and_transient_failures(self):
        for target, change in (("start", {"last": state(15)}), ("end", {"last": state(25)}),
                               ("start", {"build": "bad-ffffffff"}), ("end", {"build": "other"}),
                               ("end", {"changes": [state(22), state(11)]}),
                               ("end", {"changes": [dict(state(22), done=1)]})):
            with self.subTest(target=target, fields=list(change)):
                events, result = fixture()
                watch = (events[2] if target == "start" else result)["watch"]
                watch.update(change)
                self.rejected(self.save(events, result))
        events, result = fixture()
        events.pop(2)
        result.pop("watch")
        self.rejected(self.save(events, result))

    def test_bad_samples_and_clock_discontinuities(self):
        changes = [dict(utc=utc(0)), dict(utc=utc(1)), dict(utc="2023-12-31T01:00:00"),
                   dict(time=1000), dict(time=-1), dict(status="Client stopped"),
                   dict(state=None), dict(state=dict(state(20), uiOpen=False)),
                   dict(state=dict(state(20), gameOver=1)), dict(state=dict(state(20), done=1))]
        changes += [dict(state={"loops": k}) for k in (None, -1, 0, 2**32, True, "1", 12.5, 5)]
        for change in changes:
            with self.subTest(change=change):
                events, result = fixture()
                events[4].update(change)
                self.rejected(self.save(events, result))

    def test_no_health_claim_without_moving_loops_preload_and_clean_exit(self):
        for samples in (((1, 10),), ((1, 10), (3, 10)), ((1, 10), (9, 50)),
                        ((1, 10), (3, 20), (5, 20), (8, 20), (10, 20))):
            self.rejected(self.save(*fixture(samples=samples)))
        for edit in (lambda e: e.pop(1), lambda e: e.pop(), lambda e: e.append(e[-1]),
                     lambda e: e[0].update(pid=0), lambda e: e[-1].update(code=False),
                     lambda e: e[-1].update(signal="SIGKILL"), lambda e: e.insert(1, e[0])):
            events, result = fixture()
            edit(events)
            self.rejected(self.save(events, result))

    def test_gaps_and_stalled_samples_never_count_as_progress_intervals(self):
        run = self.receipt(samples=((1, 10), (3, 20), (5, 20), (7, 30), (14, 50)))
        self.assertTrue(run["valid"], run["issues"])
        self.assertEqual(run["intervals"], [[BASE + 1, BASE + 3], [BASE + 5, BASE + 7]])
        self.assertEqual(len(run["warnings"]), 2)
        self.assertEqual(summarize_runs([run])["peak_intervals"]["loops"], run["intervals"])

    def test_world_input_requires_ready_action_and_confirmed_fixture_end(self):
        self.assertEqual(self.receipt(mode="world1")["classification"], "world-input")
        for index in (3, 4, -3):
            events, result = fixture(mode="world2")
            events.pop(index)
            run = self.rejected(self.save(events, result))
            if index != -3:
                self.assertEqual(run["classification"], "other")
        events, result = fixture(mode="world1")
        events[4]["step"] = "hold"
        self.rejected(self.save(events, result))

    def test_world_progress_before_first_input_is_not_world_concurrency(self):
        events, result = fixture(mode="world1")
        action = events.pop(4)
        events.insert(6, dict(action, utc=utc(4)))
        run = inspect_run(self.save(events, result))
        self.assertTrue(run["valid"], run["issues"])
        self.assertEqual(run["first_input"], BASE + 4)
        summary = summarize_runs([run])
        self.assertEqual(summary["peak_intervals"]["world_inputs"], [[BASE + 4, BASE + 5]])
        self.assertEqual(summary["peak_intervals"]["loops"], [[BASE + 1, BASE + 5]])

    def test_recovery_control_requires_both_preload_refusal_and_restoration(self):
        control = self.receipt(mode="recovery")
        self.assertTrue(control["valid"], control["issues"])
        for index in (1, 3, 6):
            events, result = fixture(mode="recovery")
            events.pop(index)
            self.rejected(self.save(events, result))
        events, result = fixture(mode="recovery")
        events.insert(-2, dict(utc=utc(5.1), line="[win32] WinMain returned 0"))
        self.rejected(self.save(events, result))

    def test_truncated_duplicate_nonfinite_and_overlong_json(self):
        for raw in (b'{"private-placeholder":', b'{"x":1,"x":1}', b'{"a": NaN}',
                    b'{"a":1e999}', b'{"a":' + b'1' * 100 + b'}', b'[]', b'\xff'):
            for file in ("events.jsonl", "result.json"):
                folder = self.save(*fixture())
                (folder / file).write_bytes(raw)
                self.assertNotIn("private-placeholder", json.dumps(self.rejected(folder)))
        for key in ("_EVENT_LIMIT", "_RESULT_LIMIT", "_MAX_EVENTS", "_LINE_LIMIT"):
            with self.subTest(limit=key), patch.object(evidence, key, 2):
                self.rejected(self.save(*fixture()))

    def test_event_change_during_final_report_validation_fails_closed(self):
        folder = self.save(*fixture())
        original = evidence._Run.finish

        def changed(run, data):
            original(run, data)
            with (folder / "events.jsonl").open("ab") as stream:
                stream.write(b"{")

        with patch.object(evidence._Run, "finish", changed):
            run = self.rejected(folder)
        self.assertEqual(run["browser_exit"], "unknown")
        self.assertEqual(summarize_runs([run])["peak_browser"], 0)

    @unittest.skipUnless(os.name == "posix", "Requires POSIX symlinks and FIFOs")
    def test_path_substitution_and_special_files(self):
        folder = self.save(*fixture())
        alias = self.root / "redirected"
        alias.symlink_to(folder, target_is_directory=True)
        self.rejected(alias)
        parent_alias = self.root / "ancestor"
        parent_alias.symlink_to(self.root, target_is_directory=True)
        self.rejected(parent_alias / folder.name)
        for name in ("events.jsonl", "result.json"):
            path = folder / name
            moved = path.rename(self.root / name)
            path.symlink_to(moved)
            self.rejected(folder)
            path.unlink()
            os.mkfifo(path)
            self.rejected(folder)
            path.unlink()
            moved.rename(path)

    def test_concurrency_half_open_and_occupancy_is_distinct(self):
        rows = [self.receipt("one"), self.receipt("two", offset=4),
                self.receipt("three", mode="world2", offset=2)]
        events, result = fixture("four", offset=3)
        result.update(end="exit")
        rows.append(self.rejected(self.save(events, result)))
        summary = summarize_runs(rows)
        self.assertEqual((summary["total"], summary["valid"], summary["invalid"]), (4, 3, 1))
        self.assertEqual(summary["peak_browser"], 4)
        self.assertEqual(summary["peak_loops"], 2)
        self.assertEqual(summary["peak_world_inputs"], 1)
        self.assertEqual(summary["peak_login"], 1)
        self.assertEqual(summary["peak_intervals"]["browser"], [[BASE + 4, BASE + 6]])
        self.assertEqual(summary["peak_intervals"]["loops"], [[BASE + 3, BASE + 7]])
        self.assertEqual(summarize_runs(rows[::-1]), summary)

    def test_summary_rejects_duplicates_or_self_overlaps(self):
        run = self.receipt()
        with self.assertRaises(ValueError):
            summarize_runs([run, run])
        for spans in ([], run["intervals"] * 2, [[BASE, BASE + 1]], [[BASE + 1, BASE + 7]],
                      [[BASE + 5, BASE + 4]], [[BASE + 1, float("inf")]]):
            with self.subTest(spans=spans), self.assertRaises(ValueError):
                summarize_runs([dict(run, intervals=spans)])

    def test_empty_and_synthetic_high_concurrency_summaries(self):
        blank = summarize_runs([])
        self.assertTrue(all(not val for val in blank["peak_intervals"].values()))
        self.assertEqual(blank["peak_loops"], 0)
        base = self.receipt()
        simulated = [dict(base, id=f"synthetic_{n}") for n in range(1024)]
        self.assertEqual(summarize_runs(simulated)["peak_loops"], len(simulated))

    def test_import_publishes_relocatable_sanitized_studio_reports(self):
        first = self.save(*fixture("login_one"))
        events, result = fixture("input_two", mode="world2", offset=2)
        events[1]["other"] = "private-placeholder"
        result["lines"] = ["private-placeholder"]
        second = self.save(events, result)
        root = self.root / "reports"
        summary = import_runs([first, second], root, expected_sha=BUILD[:8])
        self.assertTrue(summary["passed"])
        self.assertTrue(summary["cleanup_ok"])
        self.assertEqual(summary["kind"], "import")
        self.assertEqual((summary["valid"], summary["total"]), (2, 2))
        self.assertEqual((summary["peak_clients"], summary["peak_world"]), (2, 1))
        self.assertEqual(summary["browser_exit_clean"], 2)
        self.assertEqual(summary["profile_cleanup"], "unknown")
        self.assertEqual(summary["descendant_cleanup"], "unknown")
        moved = root.rename(self.root / "review")
        self.assertEqual(summary, json.loads((moved / "fleet-summary.json").read_text()))
        report = open_saved_report(moved / "batch-result.json")
        self.assertEqual(list(report), ["login_one", "input_two"])
        for saved in report.values():
            case, = result_steps(saved)
            self.assertEqual(case.status, "Passed")
            self.assertIn(BUILD, case.log.read_text())
        for artifact in moved.rglob("*"):
            if artifact.is_file():
                self.assertNotIn("private-placeholder", artifact.read_text())
                self.assertNotIn(str(self.root), artifact.read_text())

    def test_import_keeps_failed_receipts_and_separates_browser_cleanup(self):
        good = self.save(*fixture("good"))
        events, result = fixture("failed")
        events.insert(1, {"utc": utc(.1), "exception": "private-placeholder"})
        failed = self.save(events, result)
        root = self.root / "report"
        summary = import_runs([good, failed], root)
        self.assertFalse(summary["passed"])
        self.assertTrue(summary["cleanup_ok"])
        self.assertEqual((summary["total"], summary["valid"]), (2, 1))
        self.assertEqual((summary["peak_browser"], summary["peak_clients"]), (2, 1))
        report = open_saved_report(root / "batch-result.json")
        case, = result_steps(report["failed"])
        self.assertEqual(case.status, "Failed")
        self.assertTrue(case.reason)
        self.assertNotIn("private-placeholder", case.log.read_text())
        self.assertFalse(json.loads((root / "batch-result.json").read_text())["passed"])

    def test_missing_abnormal_and_untrustworthy_browser_exit_evidence(self):
        missing, report = fixture("missing")
        missing.pop()
        abnormal, result = fixture("abnormal")
        abnormal[-1].update(code=None, signal="SIGTERM")
        partial, last = fixture("partial")
        del partial[-1]["signal"]
        damaged = self.save(*fixture("damaged"))
        with (damaged / "events.jsonl").open("ab") as output:
            output.write(b"{")
        folders = [self.save(missing, report), self.save(abnormal, result),
                   self.save(partial, last), damaged]
        summary = import_runs(folders, self.root / "report")
        self.assertFalse(summary["passed"])
        self.assertFalse(summary["cleanup_ok"])
        self.assertEqual(summary["browser_exit_clean"], 0)
        self.assertEqual(summary["browser_exit_abnormal"], 1)
        self.assertEqual(summary["browser_exit_unknown"], 3)
        self.assertEqual(summary["peak_clients"], 0)

    def test_import_unexpected_build_fails_and_is_reported(self):
        good = self.save(*fixture())
        summary = import_runs([good], self.root / "report", expected_sha="f" * 64)
        self.assertFalse(summary["passed"])
        self.assertEqual(summary["valid"], 0)
        self.assertEqual(summary["sha"], BUILD)
        self.assertEqual(summary["issues"]["Unexpected build SHA-256"], 1)

    def test_structural_errors_do_not_publish(self):
        first = self.save(*fixture("test-one"))
        collision = self.save(*fixture("test_one"))
        events, result = fixture("different")
        events[0]["hash"] = result["hash"] = "f" * 64
        events[2]["watch"]["build"] = result["watch"]["build"] = "test-ffffffff"
        second = self.save(events, result)
        out = self.root / "report"
        for inputs in ([], [first, first], [first, collision], [first, second]):
            with self.subTest(inputs=len(inputs)), self.assertRaises(ValueError):
                import_runs(inputs, out)
            self.assertFalse(out.exists())
        for dest in (first, self.root, first / "nested"):
            with self.assertRaises(ValueError):
                import_runs([first], dest)
            self.assertFalse((dest / "fleet-summary.json").exists())

    def test_publication_rollback_and_no_replacement(self):
        source = self.save(*fixture())
        out = self.root / "report"
        with patch.object(importer, "write_reports", side_effect=OSError("failed")):
            with self.assertRaises(OSError):
                import_runs([source], out)
        self.assertEqual(list(out.iterdir()), [])
        import_runs([source], out)
        previous = (out / "fleet-summary.json").read_bytes()
        with self.assertRaises(FileExistsError):
            import_runs([source], out, expected_sha="f" * 64)
        self.assertEqual(previous, (out / "fleet-summary.json").read_bytes())

    @unittest.skipUnless(os.name == "posix", "Requires symlinks")
    def test_import_refuses_redirected_outputs_and_sidecar_collisions(self):
        source = self.save(*fixture())
        real = self.root / "real"
        real.mkdir()
        alias = self.root / "alias"
        alias.symlink_to(real, target_is_directory=True)
        with self.assertRaises(ValueError):
            import_runs([source], alias / "reports")
        self.assertFalse((real / "reports").exists())
        (real / "fleet-summary.json").symlink_to(self.root / "absent")
        with self.assertRaises(FileExistsError):
            import_runs([source], real)
        self.assertFalse((self.root / "absent").exists())
