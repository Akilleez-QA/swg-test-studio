"""Exercise the desktop coordinator without a display, network or game."""
import json
import os
from pathlib import Path
import tempfile
import threading
import time
import unittest
from unittest.mock import patch

from swg_test_studio.web_fleet import desktop, panel, plan, runner
from swg_test_studio.web_fleet.claims import ClaimStore


class DesktopTests(unittest.TestCase):
    def setUp(self):
        pin = patch.dict("os.environ", SWG_WEB_TEST_SERVER="10.23.0.7:45001")
        pin.start()
        self.addCleanup(pin.stop)
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name).resolve()
        self.workspace = self.root / "lab"
        self.ledger = self.workspace / "web-fleet" / "claims.sqlite3"
        self.path = self.root / "review.json"
        self.out = self.root / "run"
        self.jobs = []
        for name in ("subprocess.Popen", "socket.create_connection", "os.system"):
            guard = patch(name, side_effect=AssertionError("Unexpected external operation"))
            blocked = guard.start()
            self.addCleanup(guard.stop)
            self.addCleanup(blocked.assert_not_called)
        self.addCleanup(self.stop_jobs)

    def job(self):
        job = desktop.DesktopJob(self.workspace)
        self.jobs.append(job)
        return job

    def stop_jobs(self):
        for job in self.jobs:
            if job.running:
                job.cancel()
                self.drain(job)

    def save(self, kind="simulation", *, path=None, hosts=1, blocked=False, **changes):
        data = plan.template()
        data.update(kind=kind, clients=3, parallel=2, stagger_ms=0, hold_s=1, timeout_s=15)
        data["hosts"] = data["hosts"][:hosts]
        if blocked:
            data["hosts"][0]["cpu_cores"] = 0
        if kind != "simulation":
            data["wasm_sha256"] = "1" * 64
            for i, host in enumerate(data["hosts"]):
                host["port"] = 27000 + i
        data.update(changes)
        path = path or self.path
        path.write_text(json.dumps(data), encoding="utf-8")
        return plan.plan_summary(path)["sha256"]

    def drain(self, job):
        deadline = time.monotonic() + 8
        while not job.finished:
            if time.monotonic() >= deadline:
                self.fail("Desktop worker did not finish")
            time.sleep(.003)
        self.assertFalse(job.running)
        events = job.poll()
        self.assertEqual(job.poll(), [])
        self.assertLessEqual(len(events), 64)
        self.assertIn(events[-1]["event"], ("fleet_result", "error"))
        self.assertTrue(all(row["event"] in ("wave", "wave_done", "wave_progress") for row in events[:-1]))
        return events

    def attempt(self, digest, **action):
        job = self.job()
        job.start(self.path, digest, self.out, **action)
        return self.drain(job)

    def refused(self, digest, **action):
        event, = self.attempt(digest, **action)
        self.assertEqual(event["event"], "error")
        self.assertNotIn("private", event["error"])
        self.assertFalse(self.out.exists())
        self.assertFalse(self.ledger.exists())
        return event["error"]

    def test_one_explicit_rehearsal_publishes_a_readable_report_and_releases_claims(self):
        digest = self.save()
        job = self.job()
        self.assertFalse(job.finished or job.running or self.ledger.exists())
        self.assertEqual(job.poll(), [])
        with patch.object(runner, "command") as command:
            job.start(self.path, digest, self.out)
            events = self.drain(job)
            command.assert_not_called()
        self.assertEqual([e["event"] for e in events], ["wave", "wave_done"] * 2 + ["fleet_result"])
        result = events[-1]
        self.assertEqual(Path(result["report"]), self.out / "batch-result.json")
        summary = result["summary"]
        self.assertEqual(summary["plan_sha256"], digest)
        self.assertEqual(summary, json.loads((self.out / "fleet-summary.json").read_bytes()))
        self.assertEqual((summary["valid"], summary["peak_reserved"], summary["peak_clients"]), (3, 2, 0))
        self.assertTrue(summary["passed"])
        self.assertFalse(panel.result_review(Path(result["report"])).issue)
        self.assertTrue(self.ledger.is_file())
        self.assertEqual(ClaimStore(self.ledger).snapshot(), [])
        with self.assertRaises(RuntimeError):
            job.start(self.path, digest, self.root / "second")

    def test_undrained_queue_is_bounded_and_preserves_the_terminal_result(self):
        events = self.attempt(self.save(clients=45, parallel=1))
        self.assertEqual(len(events), 64)
        self.assertEqual(events[-2]["wave"], 45)
        self.assertEqual(events[-1]["summary"]["valid"], 45)

    def test_requires_exact_reviewed_bytes_and_runnable_budget(self):
        with patch.object(runner, "run") as launch:
            digest = self.save()
            for value in (None, "", False, digest[:8], digest.upper(), "0" * 64, digest + "\n"):
                with self.subTest(value=value):
                    self.assertIn("preview", self.refused(value).lower())
            self.path.write_bytes(self.path.read_bytes() + b"\n")
            self.assertIn("changed", self.refused(digest))
            self.path.write_text('{"private": "untrusted"}', encoding="utf-8")
            self.assertIn("plan", self.refused(digest))
            self.path.unlink()
            self.assertIn("plan", self.refused(digest))
            self.assertIn("blocked", self.refused(self.save(blocked=True)))
            launch.assert_not_called()

    def test_live_action_cannot_be_inferred_from_plan_or_bindings(self):
        with patch.object(runner, "run") as launch:
            binding = ["worker_01=local"]
            simulation = self.save()
            self.refused(simulation, live=True, bindings=binding)
            self.refused(simulation, bindings=binding)
            for kind in ("login", "multi"):
                digest = self.save(kind)
                self.refused(digest)
                self.refused(digest, bindings=binding)
                self.refused(digest, live=True)
                for value in ("true", 1, None):
                    self.refused(digest, live=value, bindings=binding)
            launch.assert_not_called()

    def test_bindings_must_be_complete_distinct_and_specified_outside_the_file(self):
        digest = self.save("login", hosts=2)
        first = "worker_01=local"
        with patch.object(runner, "run") as launch:
            for bad in (None, first, (first,), [first, first], [first, "worker_02=local"],
                        [first, "worker_02=private@example.com"], [first, "worker_03=test"],
                        [first, "worker_02=-options"], [first, None], [first] * 129):
                with self.subTest(binding=str(bad)[:54]):
                    self.refused(digest, live=True, bindings=bad)
            launch.assert_not_called()

    def test_existing_files_folders_and_dangling_links_are_refused_before_handoff(self):
        digest = self.save()
        with patch.object(runner, "run") as launch:
            self.out.write_text("preserve")
            for folder in (False, True):
                if folder:
                    self.out.unlink()
                    self.out.mkdir()
                error, = self.attempt(digest)
                self.assertIn("already exists", error["error"])
                if not folder:
                    self.assertEqual(self.out.read_text(), "preserve")
            self.out.rmdir()
            try:
                self.out.symlink_to(self.root / "missing")
            except OSError:
                pass
            else:
                error, = self.attempt(digest)
                self.assertIn("already exists", error["error"])
                self.assertTrue(self.out.is_symlink())
            launch.assert_not_called()
        self.assertFalse(self.ledger.exists())

    def test_output_created_after_check_still_prevents_dispatch(self):
        run = runner.run

        def race(*args, **kwargs):
            self.out.mkdir()
            return run(*args, **kwargs)

        with patch.object(runner, "run", race), patch.object(runner, "_dispatch") as dispatch:
            event, = self.attempt(self.save())
            self.assertEqual(event["event"], "error")
            self.assertEqual(list(self.out.iterdir()), [])
            dispatch.assert_not_called()

    def test_cancel_before_start_or_during_read_is_latched_without_blocking(self):
        digest = self.save()
        job = self.job()
        job.cancel()
        job.start(self.path, digest, self.out)
        self.assertIn("Cancelled", self.drain(job)[0]["error"])
        entered, release = threading.Event(), threading.Event()

        def delayed(path):
            entered.set()
            if not release.wait(4):
                raise RuntimeError("UI blocked")
            return plan.read_plan(path)

        with patch.object(desktop, "read_plan", delayed), patch.object(runner, "run") as launch:
            job = self.job()
            job.start(self.path, digest, self.out)
            try:
                self.assertTrue(entered.wait(4))
                self.assertTrue(job.running)
                self.assertEqual(job.poll(), [])
                with self.assertRaises(RuntimeError):
                    job.start(self.path, digest, self.out)
                job.cancel()
                job.cancel()
            finally:
                release.set()
            self.assertIn("Cancelled", self.drain(job)[0]["error"])
            launch.assert_not_called()
        self.assertFalse(self.ledger.exists() or self.out.exists())

    def test_cancellation_after_publication_keeps_the_saved_verdict(self):
        run = runner.run
        published, release = threading.Event(), threading.Event()

        def delayed(*args, **kwargs):
            summary = run(*args, **kwargs)
            published.set()
            release.wait(4)
            return summary

        with patch.object(runner, "run", delayed):
            job = self.job()
            job.start(self.path, self.save(), self.out)
            try:
                self.assertTrue(published.wait(4))
                job.cancel()
            finally:
                release.set()
            result = self.drain(job)[-1]
        self.assertTrue(result["summary"]["passed"])
        self.assertFalse(result["summary"]["interrupted"])

    def test_internal_errors_do_not_expose_arguments_paths_or_tracebacks(self):
        with patch.object(runner, "run", side_effect=RuntimeError("private sensitive details")):
            result, = self.attempt(self.save())
        self.assertEqual(result["event"], "error")
        self.assertNotIn("private", str(result))
        self.assertNotIn(str(self.root), str(result))

    @unittest.skipUnless(os.name == "posix", "Web worker supervision requires POSIX")
    def test_distinct_live_modes_share_a_ledger_and_complete_with_synthetic_receipts(self):
        both = threading.Barrier(2, timeout=4)

        def peer(argv, request, stop, receive):
            both.wait()
            receive(dict(event="verified", at=100, clients=1, wasm_sha256=request["wasm_sha256"]))
            if argv[-1] == "multi":
                receive(dict(event="multi", at=100.01, clients=1, switch_ms=250))
            receive(dict(event="starting", at=100.02, index=0, available_mib=16384))
            receive(dict(event="presenting", at=100.05, index=0))
            receive(dict(event="hold", at=100.06, presenting=1))
            # Terminal verification requires the coordinator to observe the hold duration.
            stop.wait(1.1)
            result = dict(index=0, passed=True, started=100.02, first_frame=100.04,
                          last_frame=101.07, ended=101.07, frames=20)
            receive(dict(event="client", **result))
            receive(dict(event="complete", clean=True, results=[result]))
            return 0

        jobs = {}
        with patch.object(runner, "exchange", side_effect=peer):
            for kind in ("login", "multi"):
                path = self.root / (kind + ".json")
                digest = self.save(kind, path=path, clients=1, parallel=1)
                jobs[kind] = self.job()
                jobs[kind].start(path, digest, self.root / kind,
                                 bindings=(f"worker_01=fake_{kind}",), live=True)
            for kind, job in jobs.items():
                final = self.drain(job)[-1]
                summary = final["summary"]
                self.assertEqual((summary["kind"], summary["passed"], summary["cleanup_ok"]), (kind, True, True))
                self.assertEqual((summary["peak_clients"], summary["peak_world"]), (1, 0))
                self.assertFalse(panel.result_review(Path(final["report"])).issue)
        self.assertEqual(ClaimStore(self.ledger).snapshot(), [])

    @unittest.skipUnless(os.name == "posix", "Web worker supervision requires POSIX")
    def test_frozen_binding_and_clean_guard_refusal_never_retry(self):
        digest = self.save("login")
        entered, release = threading.Event(), threading.Event()
        original = "worker_01=private_worker"
        selected = [original]

        def delayed(path):
            entered.set()
            release.wait(4)
            return plan.read_plan(path)

        def busy(argv, request, stop, receive):
            receive(dict(event="complete", results=[], clean=True, guard_exit=75, error="worker already busy"))
            return 75

        with patch.object(desktop, "read_plan", delayed), patch.object(runner, "exchange", side_effect=busy) as probe:
            job = self.job()
            job.start(self.path, digest, self.out, live=True, bindings=selected)
            try:
                self.assertTrue(entered.wait(4))
                selected[0] = "worker_01=changed"
            finally:
                release.set()
            events = self.drain(job)
            probe.assert_called_once()
            self.assertIn("private_worker", probe.call_args.args[0])
        self.assertNotIn("private_worker", str(events))
        result = events[-1]["summary"]
        self.assertEqual((result["guard_exit"], result["valid"], result["cleanup_ok"]), (75, 0, True))
        self.assertEqual(ClaimStore(self.ledger).snapshot(), [])

    @unittest.skipUnless(os.name == "posix", "Web worker supervision requires POSIX")
    def test_cancel_during_multi_forwards_waits_and_stops_later_waves(self):
        digest = self.save("multi", parallel=1)

        def probe(argv, request, stop, receive):
            receive(dict(event="verified", at=100, clients=1, wasm_sha256=request["wasm_sha256"]))
            receive(dict(event="multi", at=101, clients=1, switch_ms=250))
            receive(dict(event="starting", at=102, index=0, available_mib=16384))
            receive(dict(event="waiting", at=103, index=0, stage="preload"))
            if stop.wait(4):
                receive(dict(event="complete", clean=True, results=[], error="operator interrupted"))
            return 1

        with patch.object(runner, "exchange", side_effect=probe) as exchange, patch.object(runner, "_POLL_S", .01):
            job = self.job()
            job.start(self.path, digest, self.out, live=True, bindings=["worker_01=fake"])
            seen = []
            deadline = time.monotonic() + 3
            while time.monotonic() < deadline:
                seen.extend(job.poll())
                if any(e.get("waiting") == {"preload": 1} for e in seen):
                    break
                time.sleep(.003)
            job.cancel()
            final = self.drain(job)[-1]
            exchange.assert_called_once()
        self.assertTrue(any(e["event"] == "wave_progress" and e["waiting"] == {"preload": 1} for e in seen))
        self.assertTrue(final["summary"]["interrupted"])
        self.assertTrue(final["summary"]["cleanup_ok"])
        self.assertEqual(ClaimStore(self.ledger).snapshot(), [])
        self.assertIn("interrupted", panel.result_review(Path(final["report"])).issue)

    @unittest.skipUnless(os.name == "posix", "Web worker supervision requires POSIX")
    def test_missing_terminal_leaves_shared_quarantine_for_the_next_job(self):
        digest = self.save("login")
        action = dict(live=True, bindings=["worker_01=standin"])
        with patch.object(runner, "exchange", return_value=0) as probe:
            first = self.attempt(digest, **action)[-1]["summary"]
            self.assertFalse(first["cleanup_ok"])
            lease, = ClaimStore(self.ledger).snapshot()
            self.assertEqual(lease["state"], "quarantined")
            self.out = self.root / "separate"
            second = self.attempt(digest, **action)[-1]["summary"]
            self.assertFalse(second["passed"])
            self.assertEqual(second["peak_reserved"], 0)
            probe.assert_called_once()
        self.assertEqual(ClaimStore(self.ledger).snapshot(), [lease])


if __name__ == "__main__":
    unittest.main()
