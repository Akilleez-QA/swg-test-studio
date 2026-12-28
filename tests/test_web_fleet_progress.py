"""Coordinator progress from synthetic worker events only."""
from concurrent.futures import Future
import json
from pathlib import Path
import tempfile
import threading
from types import SimpleNamespace
import unittest
from unittest.mock import patch

from swg_test_studio.web_fleet import plan, runner
from swg_test_studio.web_fleet.claims import ClaimStore


class ProgressTests(unittest.TestCase):
    def setUp(self):
        pin = patch.dict("os.environ", SWG_WEB_TEST_SERVER="10.23.0.7:45001")
        pin.start()
        self.addCleanup(pin.stop)
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name).resolve()
        self.store = ClaimStore(self.root / "claims")
        self.targets = ["worker_01=private_a", "worker_02=private_b"]

    def fixture(self, kind):
        data = plan.template()
        data.update(kind=kind, clients=4, parallel=4, stagger_ms=0, wasm_sha256="a" * 64)
        for i, host in enumerate(data["hosts"]):
            host.update(port=27000 + i, slots=2)
        path = self.root / "plan.json"
        path.write_text(json.dumps(data), encoding="utf-8")
        return plan.read_plan(path)

    def check_partition(self, event):
        count = sum(event[key] for key in ("queued", "presenting", "holding", "reported", "finished"))
        self.assertEqual(count + sum(event["waiting"].values()), 4)
        self.assertLessEqual(event["verified_workers"], event["workers"])
        self.assertLessEqual(event["finished_workers"], event["workers"])
        self.assertNotIn("passed", event)

    def test_current_phase_replaces_prior_wait_and_stops_at_worker_exit(self):
        wave, = self.fixture("login").waves()
        a, b = wave
        pending = {a: Future(), b: Future()}
        status = runner._WaveProgress("login", wave)

        def sample(t):
            row = status.sample(pending, False, status.start + t)
            self.check_partition(row)
            return row

        self.assertEqual(sample(5)["queued"], 4)
        status.observe(a, dict(event="verified"))
        status.observe(a, dict(event="starting", index=0))
        status.observe(a, dict(event="starting", index=1))
        status.observe(a, dict(event="waiting", index=1, stage="binary"))
        self.assertEqual(sample(10)["waiting"], {"starting": 1, "binary": 1})
        status.observe(a, dict(event="waiting", index=1, stage="preload"))
        status.observe(a, dict(event="presenting", index=0))
        current = sample(15)
        self.assertEqual(current["waiting"], {"preload": 1})
        self.assertEqual(current["presenting"], 1)
        status.observe(a, dict(event="client", index=1, passed=False, error="private text"))
        status.observe(a, dict(event="hold"))
        held = sample(20)
        self.assertEqual((held["reported"], held["holding"], held["waiting"]), (1, 1, {}))
        pending[a].set_result(None)
        finished = sample(25)
        self.assertEqual((finished["finished_workers"], finished["finished"]), (1, 2))
        self.assertEqual(finished["holding"], 0)
        pending[b].set_result(None)
        self.assertIsNone(status.sample(pending, False, status.start + 30))

    def test_invalid_receipts_are_rejected_before_updating_counts(self):
        parsed = self.fixture("multi")
        wave, = parsed.waves()
        status = runner._WaveProgress(parsed.kind, wave)
        pending = {group: Future() for group in wave}

        def reject(argv, request, stop, accept):
            accept(dict(event="verified", clients=2, at=100, wasm_sha256="b" * 64))

        with patch.object(runner, "exchange", reject):
            outcome = runner._run_probe(parsed, wave[0], [], threading.Event(), status)
        self.assertFalse(outcome.clean)
        update = status.sample(pending, False, status.start + 5)
        self.assertEqual((update["verified_workers"], update["queued"]), (0, 4))

    def test_stage_text_cannot_inject_counts_or_identifiers(self):
        wave, = self.fixture("login").waves()
        pending = {group: Future() for group in wave}
        for value in ("holding", "reported", "queued", "finished", "private URL", [], {}, None, 42):
            with self.subTest(value=value):
                status = runner._WaveProgress("login", wave)
                status.observe(wave[0], dict(event="waiting", index=0, stage=value))
                row = status.sample(pending, False, status.start + 5)
                self.assertEqual(row["waiting"], {"other": 1})
                self.check_partition(row)
                self.assertNotIn("private", json.dumps(row))

    def test_stalled_preflight_has_sparse_reminders_and_keeps_its_lease(self):
        parsed = self.fixture("login")
        events, renewed = [], []
        finish = threading.Event()
        now = [0]
        wait = runner.wait
        renew = self.store.renew

        def slow_peer(argv, request, stop, accept):
            if finish.wait(4):
                accept(dict(event="complete", clean=True, error="cohort timeout", results=[]))
            return 1

        def advance(futures, timeout=None):
            if timeout is None:
                finish.set()
                return wait(futures)
            now[0] += timeout
            if now[0] < 40:
                return set(), futures
            finish.set()
            return wait(futures, timeout=4)

        def heartbeat(token, **kwargs):
            renewed.append(now[0])
            return renew(token, **kwargs)

        with (patch.object(runner, "exchange", slow_peer), patch.object(runner, "wait", advance),
              patch.object(runner, "time", SimpleNamespace(monotonic=lambda: now[0])),
              patch.object(self.store, "renew", heartbeat)):
            result = runner.run(parsed, self.root / "results", self.store,
                                bindings=self.targets, emit=events.append)
        self.assertEqual(renewed, [15, 30])
        self.assertEqual([e["event"] for e in events], ["wave", "wave_progress", "wave_progress", "wave_done"])
        self.assertEqual([(e["elapsed_s"], e["unchanged_s"]) for e in events[1:3]], [(5, 0), (35, 30)])
        self.assertTrue(result["cleanup_ok"])
        self.assertFalse(result["passed"])
        self.assertEqual(self.store.snapshot(), [])

    def test_two_peers_progress_live_while_outcome_and_output_remain_separate(self):
        for kind in ("login", "multi"):
            with self.subTest(kind=kind):
                self.exercise_peers(kind)

    def exercise_peers(self, kind):
        parsed = self.fixture(kind)
        output = self.root / kind
        events, threads = [], []
        waiting, holding = threading.Event(), threading.Event()
        closed = [threading.Event(), threading.Event()]

        def peer(argv, request, stop, accept):
            worker = request["port"] - 27000
            accept(dict(event="verified", clients=2, wasm_sha256=parsed.wasm_sha256, at=100))
            if kind == "multi":
                accept(dict(event="multi", clients=2, at=101, switch_ms=250))
            accept(dict(event="starting", index=0, at=102, available_mib=16384))
            stage = "preload" if worker == 0 else "private console contents"
            accept(dict(event="waiting", index=0, at=103, stage=stage))
            if not waiting.wait(4):
                return 1
            accept(dict(event="starting", index=1, at=104, available_mib=16384))
            for i in range(2):
                accept(dict(event="presenting", index=i, at=105))
            accept(dict(event="hold", presenting=2, at=106))
            if not holding.wait(4):
                return 1
            accept(dict(event="complete", clean=True, error="client reported failure", results=[]))
            closed[worker].set()
            return 1

        def emit(row):
            events.append(row)
            threads.append(threading.get_ident())
            if row.get("waiting") == {"preload": 1, "other": 1}:
                waiting.set()
            if row.get("holding") == 4:
                holding.set()
                # Output can pause without preventing workers from consuming their final event.
                for done in closed:
                    self.assertTrue(done.wait(4))

        with patch.object(runner, "exchange", peer), patch.object(runner, "_POLL_S", .01):
            result = runner.run(parsed, output, self.store, bindings=self.targets, emit=emit)
        self.assertEqual(set(threads), {threading.get_ident()})
        self.assertTrue(waiting.is_set() and holding.is_set())
        self.assertEqual((events[0]["event"], events[-1]["event"]), ("wave", "wave_done"))
        progress = events[1:-1]
        for row in progress:
            self.assertEqual((row["event"], row["wave"], row["kind"]), ("wave_progress", 1, kind))
            self.check_partition(row)
        self.assertEqual(progress[-1]["verified_workers"], 2)
        for sensitive in ("private", "worker_01", "worker_02", parsed.wasm_sha256, plan.test_server()):
            self.assertNotIn(sensitive, json.dumps(progress))
        self.assertEqual((result["passed"], result["valid"], result["peak_clients"]), (False, 0, 0))
        self.assertTrue(result["cleanup_ok"])
        self.assertEqual(self.store.snapshot(), [])
        self.assertFalse(any(b"wave_progress" in p.read_bytes() for p in output.rglob("*.json")))


if __name__ == "__main__":
    unittest.main()
