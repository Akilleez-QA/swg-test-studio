"""Offline worker teardown receipts, strict projection and supervisor deadlines."""
from contextlib import ExitStack
import json
import os
from pathlib import Path
import subprocess
import tempfile
import threading
import unittest
from unittest.mock import call, patch

from swg_test_studio.web_fleet import plan, process, runner
from swg_test_studio.web_fleet.claims import ClaimStore
from swg_test_studio.web_fleet.process import ProtocolError
from swg_test_studio.web_fleet.proof import Proof


def cleanup(**fields):
    # A pipe can close before its response arrives. Chrome may reap the last
    # context itself. Neither observation is a substitute for confirmed exit.
    return dict({"status": "closed", "contexts": 2, "disposed": 1, "close_requested": True,
                 "close_ack": False, "wait_ms": 3850, "elapsed_ms": 5720,
                 "profile_removed": True}, **fields)


def failure(data, clean=False, code=1, **fields):
    proof = Proof("login", {"clients": 2})
    proof.receive(dict(event="complete", clean=clean, cleanup=data, results=[],
                       error="do not copy this worker text", **fields))
    return proof.outcome(code)


class CleanupTests(unittest.TestCase):
    def test_known_failures_cannot_release_the_claim(self):
        for status in ("forced_term", "forced_kill", "signal", "early_exit", "nonzero_exit",
                       "unconfirmed", "profile_failed"):
            with self.subTest(status=status):
                data = cleanup(status=status, profile_removed=status != "profile_failed")
                outcome = failure(data)
                self.assertEqual(outcome.cleanup, data)
                self.assertFalse(outcome.clean)
                self.assertFalse(outcome.valid)
                self.assertEqual(outcome.error, "Cleanup unconfirmed")
                data["status"] = "changed"
                self.assertEqual(outcome.cleanup["status"], status)
                with self.assertRaises(ProtocolError):
                    failure(outcome.cleanup, clean=True)

    def test_reject_private_partial_mistyped_or_contradictory_data(self):
        invalid = [None, [], {}, *({k: v for k, v in cleanup().items() if k != absent}
                                   for absent in cleanup())]
        for key, values in {
            "status": ("early_exit", "worker /private/path", None, {}),
            "contexts": (1.0, True, 3, -1, 0), "disposed": (-1, False, 3),
            "close_ack": (1, "true"), "close_requested": (1, False),
            "wait_ms": (-1, False, 1.0, 5721), "elapsed_ms": (1, True, 60001),
            "profile_removed": (False, 1), "path": ("unexpected/private",),
        }.items():
            invalid.extend(cleanup(**{key: value}) for value in values)
        for data in invalid:
            with self.subTest(data=data), self.assertRaises(ProtocolError):
                failure(data, clean=True)
        for data in (cleanup(), cleanup(status="profile_failed"),
                     cleanup(status="early_exit", close_ack=True, close_requested=False)):
            with self.subTest(data=data), self.assertRaises(ProtocolError):
                failure(data)

    def test_guard_requires_matching_status_code_and_no_contexts(self):
        data = cleanup(status="guard_refusal", close_requested=False, contexts=0, disposed=0)
        for code in (75, 78):
            result = failure(data, clean=True, code=code, guard_exit=code)
            self.assertTrue(result.clean)
            self.assertEqual(result.guard_exit, code)
            self.assertEqual(result.cleanup, data)
            for invalid in (cleanup(), dict(data, contexts=1), dict(data, profile_removed=False)):
                with self.assertRaises(ProtocolError):
                    failure(invalid, clean=True, code=code, guard_exit=code)
            with self.assertRaises(ProtocolError):
                failure(data, clean=True, code=code, guard_exit=float(code))
        with self.assertRaises(ProtocolError):
            failure(data, clean=True)

    @patch.dict("os.environ", SWG_WEB_TEST_SERVER="10.23.0.7:45001")
    def wave(self, kind, metadata, *, failed=False):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder).resolve()
            config = plan.template()
            config.update(kind=kind, clients=2, parallel=2, hold_s=1, stagger_ms=0,
                          hosts=[dict(config["hosts"][0], port=27000)], wasm_sha256="a" * 64)
            path = root / "plan.json"
            path.write_text(json.dumps(config), encoding="utf-8")
            parsed = plan.read_plan(path)
            store = ClaimStore(root / "claims")
            output = root / "report"
            clock = [0]

            def peer(argv, request, stop, receive):
                receive(dict(event="verified", at=200, clients=2, wasm_sha256=request["wasm_sha256"]))
                if kind == "multi":
                    receive(dict(event="multi", at=201, clients=2, switch_ms=125))
                for i in range(2):
                    receive(dict(event="starting", index=i, at=202, available_mib=16384))
                    receive(dict(event="presenting", index=i, at=204))
                receive(dict(event="hold", at=205, presenting=2))
                results = [dict(index=i, passed=True, started=202, first_frame=203,
                                last_frame=206, ended=207, frames=31) for i in range(2)]
                for row in results:
                    receive(dict(event="client", **row))
                clock[0] = 8
                receive(dict(event="complete", clean=not failed, results=results, **metadata))
                return int(failed)

            with patch.object(runner, "exchange", side_effect=peer), \
                    patch.object(runner, "command", return_value=[]), \
                    patch.object(runner, "Proof", lambda k, r: Proof(k, r, clock=lambda: clock[0])):
                summary = runner.run(parsed, output, store, bindings=["worker_01=local"])
            journal = json.loads((output / "waves/wave_00001.json").read_text(encoding="utf-8"))
            receipt, = journal["receipts"]
            for artifact in output.rglob("*"):
                if artifact.is_file():
                    self.assertNotIn(b"private", artifact.read_bytes())
            if not summary["cleanup_ok"]:
                lease, = store.snapshot()
                self.assertEqual((lease["state"], lease["owner"]), ("quarantined", journal["owner"]))
                self.assertEqual((summary["valid"], summary["peak_clients"]), (0, 0))
                self.assertFalse(receipt["samples"])
            else:
                self.assertFalse(store.snapshot())
            return summary, receipt

    def test_successful_legacy_and_new_receipts(self):
        for kind, contexts in (("login", 2), ("multi", 1)):
            data = cleanup(contexts=contexts)
            with self.subTest(kind=kind):
                summary, receipt = self.wave(kind, {"cleanup": data})
                self.assertTrue(summary["passed"])
                self.assertEqual(receipt["cleanup"], data)
                self.assertEqual(receipt["valid"], 2)
                summary, receipt = self.wave(kind, {})
                self.assertTrue(summary["passed"])
                self.assertNotIn("cleanup", receipt)

    def test_unclean_exit_keeps_diagnostics_and_discards_earlier_successes(self):
        data = cleanup(status="forced_term")
        summary, receipt = self.wave("login", {"cleanup": data, "error": "private"}, failed=True)
        self.assertFalse(summary["cleanup_ok"])
        self.assertEqual(receipt["cleanup"], data)
        self.assertEqual(receipt["error"], "Cleanup unconfirmed")
        summary, receipt = self.wave("login", {}, failed=True)
        self.assertFalse(summary["cleanup_ok"])
        self.assertNotIn("cleanup", receipt)

    def test_invalid_metadata_quarantines_and_never_copies_host_output(self):
        for kind, data in (("login", cleanup(status="forced_term")), ("login", cleanup(contexts=1)),
                           ("multi", cleanup()), ("login", cleanup(status="private")),
                           ("login", cleanup(extra="private"))):
            with self.subTest(kind=kind, data=data):
                summary, receipt = self.wave(kind, {"cleanup": data})
                self.assertFalse(summary["cleanup_ok"])
                self.assertNotIn("cleanup", receipt)


@unittest.skipUnless(os.name == "posix", "POSIX supervisor")
class DeadlineTests(unittest.TestCase):
    """Advance the supervisor clock deterministically. No process is started."""
    def simulate(self, now, cancel=False, stuck=False):
        with ExitStack() as stack:
            self.child = stack.enter_context(patch.object(process.subprocess, "Popen")
                                            ).return_value.__enter__.return_value
            self.child.stdin.__enter__.return_value.write.side_effect = len
            self.child.poll.return_value = None
            self.child.wait.return_value = 1
            if stuck:
                self.child.wait.side_effect = subprocess.TimeoutExpired("peer", 0)
            stack.enter_context(patch.object(process.selectors, "DefaultSelector"))
            self.signal = stack.enter_context(patch.object(process, "_signal"))
            timer = stack.enter_context(patch.object(process, "time"))
            timer.monotonic.side_effect = [0, 1, 2, now, now]
            stop = threading.Event()
            lines = iter([b'{"event":"verified"}\n', b'{"event":"complete"}\n', b''])

            def read(*_):
                line = next(lines)
                if not line:
                    self.child.poll.return_value = 1
                return line

            stack.enter_context(patch.object(process.os, "read", side_effect=read))
            return process.exchange([], {"timeout_s": 60}, stop, lambda _: cancel and stop.set())

    def test_transport_and_shutdown_allowance_remain_bounded(self):
        self.assertEqual(self.simulate(94), 1)
        self.signal.assert_not_called()
        with self.assertRaisesRegex(ProtocolError, "deadline"):
            self.simulate(97)
        self.assertEqual(self.simulate(17, cancel=True), 1)
        self.signal.assert_called_once_with(self.child)
        with self.assertRaisesRegex(ProtocolError, "shutdown"):
            self.simulate(18, cancel=True, stuck=True)
        self.child.wait.assert_called_once_with(timeout=0)
        self.assertEqual(self.signal.call_args_list, [call(self.child), call(self.child, force=True)])


if __name__ == "__main__":
    unittest.main()
