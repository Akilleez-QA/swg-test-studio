"""Exercise Studio's worker pipes and frame receipts with offline Python peers only."""
from concurrent.futures import ThreadPoolExecutor
import json
import math
import os
import sys
import threading
import time
import unittest
from unittest.mock import patch

from swg_test_studio.web_fleet import process
from swg_test_studio.web_fleet.process import ProtocolError, exchange
from swg_test_studio.web_fleet.proof import Proof, peak


REQUEST = dict(port=48001, server="10.23.0.7:45001", wasm_sha256="f" * 64,
               clients=2, seconds=4, stagger_ms=1000, timeout_s=30)


def _events(mode="login", request=REQUEST):
    """Two synthetic clients. The second finishes first but receipts stay in slot order."""
    rows = [dict(event="verified", at=100, wasm_sha256=request["wasm_sha256"], clients=2)]
    if mode == "multi":
        rows.append(dict(event="multi", at=100.5, clients=2, switch_ms=250))
    results = []
    for i in range(2):
        rows.append(dict(event="starting", at=101 + i, index=i, available_mib=3000 - i))
        rows.append(dict(event="waiting", index=i, at=101.25 + i, stage="gateway"))
        results.append(dict(index=i, passed=True, started=101 + i, ended=109.5 - i * .25,
                            first_frame=102 + i, last_frame=109, frames=75 + i))
    for i in range(2):
        rows.append(dict(event="presenting", index=i, at=104 + i))
    rows.append(dict(event="hold", at=105, presenting=2))
    rows.extend(dict(event="client", **item) for item in reversed(results))
    rows.append(dict(event="complete", clean=True, results=results))
    return rows


class _Replay:
    """Independent coordinator clock for prerecorded synthetic intervals."""

    def __init__(self, mode, request, limit=710):
        self.now = 700
        self.limit = limit
        self.stagger = request["stagger_ms"] / 1000
        self.proof = Proof(mode, request, clock=lambda: self.now)

    def receive(self, event):
        ev = event["event"]
        if ev == "presenting":
            arrival = 704.1 if event["index"] == 0 else 705.2
        elif ev == "client":
            arrival = 703.25 if event["ended"] == 103 else 709.75
        elif ev == "complete":
            arrival = 710
        else:
            arrival = {"verified": 700.1, "multi": 700.6, "hold": 705.25,
                       "starting": 701.1, "waiting": 701.3}.get(ev, 700)
            if ev in ("starting", "waiting"):
                arrival += self.stagger * event["index"]
        self.now = min(self.limit, max(self.now, arrival))
        self.proof.receive(event)


def _reduce(events, code=0, mode="login", limit=710):
    replay = _Replay(mode, REQUEST, limit)
    for event in events:
        replay.receive(event)
    return replay.proof.outcome(code)


def _turns(mode="multi"):
    events = _events(mode)
    if mode == "multi":
        events[1]["switch_ms"] = 40
    for i, client in enumerate(events[-1]["results"]):
        # The last turn may still be in progress when the hold completes.
        turns = dict(turns=35, productive=30 + i, expired=1, preempted=1, loading=2,
                     max_gap_ms=10000, max_turn_ms=160)
        client["foreground"] = turns
        events[-2 - i]["foreground"] = turns.copy()
    return events


class ReceiptTests(unittest.TestCase):
    def test_optional_multi_counters_are_copied_per_slot_without_changing_frame_evidence(self):
        rows = _turns()
        result = _reduce(rows, mode="multi")
        old = _reduce(_events("multi"), mode="multi")
        for i, sample in enumerate(result.valid):
            foreground = sample["foreground"]
            self.assertEqual(foreground, rows[-1]["results"][i]["foreground"])
            self.assertEqual(foreground["productive"], 30 + i)
            self.assertEqual({k: v for k, v in sample.items() if k != "foreground"}, old.valid[i])
            rows[-1]["results"][i]["foreground"]["turns"] = 500
            self.assertEqual(foreground["turns"], 35)

    def test_failed_turns_never_count_and_diagnostics_cannot_override_cleanup(self):
        rows = _turns()
        failed = rows[-1]["results"][1]
        failed.update(passed=False, error="engine stall or observation gap")
        failed["foreground"].update(productive=0, max_gap_ms=10001)
        rows[-3].update(failed)
        result = _reduce(rows, 1, "multi")
        self.assertEqual(result.errors, {1: "engine stall or observation gap"})
        self.assertEqual([sample["index"] for sample in result.valid], [0])
        self.assertEqual(result.failed_foreground, {1: failed["foreground"]})
        with self.assertRaises(ProtocolError):
            _reduce(rows, 0, "multi")
        rows[-1]["clean"] = False
        unclean = _reduce(rows, 1, "multi")
        self.assertFalse(unclean.valid)
        self.assertFalse(unclean.failed_foreground)

    def test_multi_turns_are_bounded_and_match_both_records_exactly(self):
        with self.assertRaises(ProtocolError):
            _reduce(_turns("login"))
        for change in (dict(turns=33), dict(loading=-1), dict(expired=1.0),
                       dict(preempted=True), dict(turns=2_000_001), dict(max_turn_ms="0"),
                       dict(productive=0), dict(max_gap_ms=10001), dict(title="secret")):
            rows = _turns()
            rows[-1]["results"][0]["foreground"].update(change)
            rows[-2]["foreground"].update(change)
            with self.subTest(change=change), self.assertRaises(ProtocolError):
                _reduce(rows, mode="multi")
        for final in (False, True):
            for malformed in (None, [], {}, {"turns": 30}, {"preempted": True},
                              {"expired": 1.0}, {"max_turn_ms": 161}):
                rows = _turns()
                target = rows[-1]["results"][0] if final else rows[-2]
                if malformed:
                    target["foreground"].update(malformed)
                else:
                    target["foreground"] = malformed
                with self.subTest(final=final, change=malformed), self.assertRaises(ProtocolError):
                    _reduce(rows, mode="multi")

    def test_verified_intervals_are_half_open_and_not_rebased_to_remote_wall_time(self):
        result = _reduce(_events())
        self.assertEqual(result.minimum_mib, 2999)
        self.assertEqual([s["index"] for s in result.valid], [0, 1])
        self.assertEqual([s["receipt"] for s in result.valid], [704.1, 705.2])
        for sample in result.valid:
            self.assertEqual(sample["earliest_end"], 709)
            self.assertEqual(sample["hold_s"], 4)
            self.assertEqual(sample["start_ms"], 3000)
        intervals = [(s["receipt"], s["earliest_end"]) for s in result.valid]
        self.assertEqual(peak(intervals), 2)
        self.assertEqual(peak([(0, 7), (7, 8), (5, 5), (12, 5)]), 1)
        self.assertEqual(peak([]), 0)

    def test_early_failure_is_not_a_member_of_the_common_hold(self):
        rows = _events()
        failed = rows[-1]["results"][0]
        failed.update(passed=False, ended=103, first_frame=None, last_frame=None, frames=0,
                      error="unexpected private path /not-for-reporting")
        rows[5] = dict(event="client", **failed)  # replaces the first presenting event
        del rows[-2]  # remove its later success
        rows[7]["presenting"] = 1
        result = _reduce(rows, 1)
        self.assertTrue(result.clean)
        self.assertEqual(result.errors, {0: "Web probe failed"})
        self.assertEqual([s["index"] for s in result.valid], [1])
        self.assertNotIn("not-for-reporting", str(result))

    def test_no_launch_when_memory_admission_stops_all_waiting_clients(self):
        rows = _events()[:1]
        denied = [dict(index=i, passed=False, started=None, ended=101, first_frame=None,
                       last_frame=None, frames=0, error="memory reserve reached") for i in range(2)]
        # The Node worker settles the final slot immediately before emitting its client event.
        rows.extend((dict(event="client", **denied[0]), dict(event="hold", presenting=0, at=101),
                     dict(event="client", **denied[1]), dict(event="complete", results=denied, clean=True)))
        result = _reduce(rows, code=1)
        self.assertFalse(result.valid)
        self.assertTrue(result.clean)
        self.assertIsNone(result.minimum_mib)
        self.assertEqual(result.errors, dict.fromkeys(range(2), "memory reserve reached"))

    def test_only_known_disk_reasons_survive_report_import(self):
        for reason in ("disk telemetry unavailable", "invalid disk budget", "disk reserve reached",
                       "disk runway exhausted", "disk reserve reached PRIVATE"):
            result = _reduce([dict(event="complete", results=[], clean=True, error=reason)], code=1)
            self.assertFalse(result.valid)
            self.assertTrue(result.clean)
            self.assertEqual(result.error, "Web probe failed" if "PRIVATE" in reason else reason)

    def test_higher_operator_reserve_applies_to_every_slot(self):
        rows = _events()
        for reserve in (2999, 3000):
            with self.subTest(reserve=reserve):
                replay = _Replay("login", dict(REQUEST, reserve_mib=reserve))
                for row in rows[:3]:
                    replay.receive(row)
                if reserve == 3000:
                    with self.assertRaises(ProtocolError):
                        replay.receive(rows[3])
                else:
                    for row in rows[3:]:
                        replay.receive(row)
                    self.assertEqual(replay.proof.outcome(0).minimum_mib, reserve)

    def test_late_failure_cannot_turn_into_a_pass(self):
        rows = _events()
        failed = rows[-1]["results"][1]
        failed.update(passed=False, last_frame=106, error="engine stall or observation gap")
        rows[-3].update(failed)
        result = _reduce(rows, 1)
        self.assertEqual(result.errors, {1: "engine stall or observation gap"})
        self.assertEqual([s["index"] for s in result.valid], [0])
        with self.assertRaises(ProtocolError):
            _reduce(rows, 0)

    def test_claimed_interval_cannot_exceed_observed_worker_lifetime(self):
        for mode in ("login", "multi"):
            with self.subTest(mode=mode), self.assertRaises(ProtocolError):
                _reduce(_events(mode), mode=mode, limit=708)

    def test_global_failure_and_cleanup_override_apparently_healthy_sessions(self):
        for change in (dict(clean=False), dict(error="cohort timeout"), dict(error="private /path")):
            rows = _events()
            rows[-1].update(change)
            result = _reduce(rows, 1)
            self.assertFalse(result.valid)
            self.assertTrue(result.error)
            self.assertNotIn("/path", result.error)
            self.assertEqual(result.clean, change.get("clean", True))
            with self.assertRaises(ProtocolError):
                _reduce(rows)

    def test_reject_missing_duplicate_or_unexpected_events(self):
        for index in (0, 1, 3, 5, 6, 7, 8, 9, 10):
            rows = _events()
            with self.subTest(missing=index), self.assertRaises(ProtocolError):
                _reduce(rows[:index] + rows[index + 1:])
            with self.subTest(duplicate=index), self.assertRaises(ProtocolError):
                _reduce(rows[:index] + [rows[index]] + rows[index:])
        for change in (
            (0, dict(clients=2.0)), (0, dict(wasm_sha256="0" * 64)), (1, dict(available_mib=2047)),
            (1, dict(index=False)), (1, dict(at=99)), (2, dict(event="other")),
            (3, dict(index=0)), (5, dict(index=2)), (5, dict(at=102)), (6, dict(at=106)),
            (7, dict(presenting=1)), (7, dict(at=104.5)), (8, dict(frames=9)),
            (10, dict(clean=1)), (10, dict(results=[])),
        ):
            rows = _events()
            index, fields = change
            rows[index].update(fields)
            with self.subTest(index=index, fields=fields), self.assertRaises(ProtocolError):
                _reduce(rows)
        for mode, events in (("login", _events("multi")), ("multi", _events("login"))):
            with self.subTest(mode=mode), self.assertRaises(ProtocolError):
                _reduce(events, mode=mode)

    def test_no_success_before_common_hold(self):
        rows = _events()
        rows[7], rows[8] = rows[8], rows[7]
        rows[8]["presenting"] = 1
        with self.assertRaises(ProtocolError):
            _reduce(rows)

    def test_multi_marker_must_precede_launch_and_identify_fair_rotation(self):
        rows = _events("multi")
        rows.insert(-1, rows.pop(1))
        with self.subTest(change="late"), self.assertRaises(ProtocolError):
            _reduce(rows, mode="multi")
        for invalid in (dict(clients=2.0), dict(at=0), dict(at=101.001), dict(at=120), dict(switch_ms=False),
                        dict(switch_ms=39), dict(switch_ms=251)):
            rows = _events("multi")
            rows[1].update(invalid)
            with self.subTest(change=invalid), self.assertRaises(ProtocolError):
                _reduce(rows, mode="multi")
        for key in ("clients", "at", "switch_ms"):
            rows = _events("multi")
            del rows[1][key]
            with self.subTest(missing=key), self.assertRaises(ProtocolError):
                _reduce(rows, mode="multi")

    def test_multi_setup_can_share_a_clock_tick_with_launch(self):
        rows = _events("multi")
        rows[1]["at"] = rows[2]["at"]
        result = _reduce(rows, mode="multi")
        self.assertEqual(result.valid, _reduce(_events("multi"), mode="multi").valid)

    def test_client_and_final_progress_types_must_both_be_valid(self):
        for mode in ("login", "multi"):
            for final in (False, True):
                rows = _events(mode)
                client = rows[-1]["results"][0] if final else rows[-2]
                client["frames"] = float(client["frames"])
                with self.subTest(mode=mode, final=final, change="frames"), self.assertRaises(ProtocolError):
                    _reduce(rows, mode=mode)

        # Replay valid times near the clock origin so True compares equal to startup at 1.
        rows = _events()
        for row in [*rows, *rows[-1]["results"]]:
            for key in ("at", "started", "first_frame", "last_frame", "ended"):
                if key in row:
                    row[key] = max(.5, row[key] - 100)
        self.assertEqual(len(_reduce(rows).valid), 2)
        rows[-2]["started"] = True
        with self.assertRaises(ProtocolError):
            _reduce(rows)

    def test_matching_client_and_final_rows_still_require_valid_progress(self):
        for changes in (
            dict(frames=1), dict(frames=2**53), dict(frames=True), dict(frames=2.0),
            dict(started=102), dict(first_frame=100.5), dict(first_frame=104),
            dict(last_frame=108.999), dict(ended=108), dict(ended=133), dict(ended=math.inf),
            dict(ended=math.nan), dict(passed=1), dict(error="inconsistent"),
        ):
            rows = _events()
            rows[-2].update(changes)
            rows[-1]["results"][0].update(changes)
            with self.subTest(changes=changes), self.assertRaises(ProtocolError):
                _reduce(rows)
        for code in (1, 75, 78, 255, -9):
            with self.subTest(code=code), self.assertRaises(ProtocolError):
                _reduce(_events(), code=code)


# Python starts isolated, with no site packages, no bytecode files, and no network activity.
# The peer verifies one JSON line and EOF before returning any simulated progress events.
_SETUP = r"""
import json, os, signal, sys
signal.alarm(5)
line = sys.stdin.buffer.readline()
assert line.endswith(b"\n") and not sys.stdin.buffer.read()
request = json.loads(line)
"""
_REPLAY = r"""
assert sys.argv[1] == "literal space $HOME * ;"
assert "NODE_OPTIONS" not in os.environ and "NODE_PATH" not in os.environ
assert os.getsid(0) == os.getpid()
events = json.loads(sys.argv[2])
assert events[0]["wasm_sha256"] == request["wasm_sha256"]
print("private stderr", file=sys.stderr, flush=True)
stream = b"".join((json.dumps(event) + "\n").encode() for event in events)
for pos in range(0, len(stream), 37):
    os.write(1, stream[pos:pos+37])
"""
_IDLE = r"""
def stop(sig, frame):
    print(json.dumps(dict(event="complete", clean=True, results=[], error="operator interrupted")), flush=True)
    sys.exit(1)
signal.signal(signal.SIGTERM, stop)
print(json.dumps(dict(event="verified", at=100, clients=2, wasm_sha256=request["wasm_sha256"])), flush=True)
signal.pause()
"""


def _peer(program, *args):
    return [sys.executable, "-B", "-I", "-S", "-c", _SETUP + program, *args]


@unittest.skipUnless(os.name == "posix", "Coordinator workers require a POSIX host")
class PipeTests(unittest.TestCase):
    @staticmethod
    def run_peer(mode, pin):
        request = dict(REQUEST, wasm_sha256=pin, port=48002 if mode == "multi" else 48001)
        replay = _Replay(mode, request)
        cmd = _peer(_REPLAY, "literal space $HOME * ;", json.dumps(_events(mode, request)))
        code = exchange(cmd, request, threading.Event(), replay.receive)
        return replay.proof.outcome(code)

    def test_distinct_concurrent_pipes_preserve_arguments_and_worker_identity(self):
        jobs = [("login" if i % 2 else "multi", f"{i:064x}") for i in range(8)]
        with patch.dict(os.environ, NODE_OPTIONS="unused", NODE_PATH="unused"):
            with ThreadPoolExecutor(max_workers=4) as pool:
                results = list(pool.map(lambda args: self.run_peer(*args), jobs))
        self.assertEqual(len(results), len(jobs))
        for outcome in results:
            self.assertTrue(outcome.clean)
            self.assertFalse(outcome.error)
            self.assertEqual([s["frames"] for s in outcome.valid], [75, 76])

    def test_single_pipe_preserves_all_128_synthetic_slots_across_multiple_reads(self):
        n = 128
        request = dict(REQUEST, clients=n, stagger_ms=0)
        rows = [dict(event="verified", at=100, wasm_sha256=request["wasm_sha256"], clients=n)]
        rows.extend(dict(event="starting", index=i, at=101, available_mib=4096) for i in range(n))
        for at, stage in [(101.25, "document"), (101.375, "binary"), (101.5, "preload")]:
            rows.extend(dict(event="waiting", index=i, at=at, stage=stage) for i in range(n))
        rows.extend(dict(event="presenting", index=i, at=104) for i in range(n))
        receipts = [dict(index=i, passed=True, started=101, first_frame=102,
                         last_frame=109, ended=109.5, frames=i + 2) for i in range(n)]
        rows.append(dict(event="hold", at=105, presenting=n))
        rows.extend(dict(event="client", **item) for item in reversed(receipts))
        rows.append(dict(event="complete", clean=True, results=receipts))
        payload = json.dumps(rows)
        self.assertGreater(len(payload), 65536)
        replay = _Replay("login", request)
        cmd = _peer(_REPLAY, "literal space $HOME * ;", payload)
        code = exchange(cmd, request, threading.Event(), replay.receive)
        result = replay.proof.outcome(code)
        self.assertEqual([s["frames"] for s in result.valid], list(range(2, n + 2)))
        self.assertEqual(peak([(s["receipt"], s["earliest_end"]) for s in result.valid]), n)

    def test_early_admission_exits_need_no_client_rows_but_must_match_process_status(self):
        for code, message in ((75, "worker already busy"), (78, "worker admission refused")):
            final = dict(event="complete", clean=True, results=[], guard_exit=code, error=message)
            proof = Proof("login", REQUEST)
            peer = _peer("print(sys.argv[1]); sys.exit(int(sys.argv[2]))", json.dumps(final), str(code))
            status = exchange(peer, REQUEST, threading.Event(), proof.receive)
            result = proof.outcome(status)
            self.assertEqual(result.guard_exit, code)
            self.assertEqual(result.error, message)
            self.assertFalse(result.valid)
            self.assertTrue(result.clean)
            for wrong in (1, 78 if code == 75 else 75):
                with self.assertRaises(ProtocolError):
                    proof.outcome(wrong)

    def test_eof_incomplete_or_additional_frames_fail_even_on_zero_exit(self):
        terminal = b'{"event":"complete","clean":true,"results":[]}'
        for payload in (b"", b"\n", b'{"event":"verified"}\n', terminal,
                        terminal + b"\n" + terminal + b"\n", terminal + b"\npartial",
                        b'{"event":"x","event":"complete"}\n', b'{"a":NaN}\n',
                        b'[]\n', b'\xff\n', b'invalid\n'):
            with self.subTest(payload=payload), self.assertRaises(ValueError):
                exchange(_peer("os.write(1, bytes.fromhex(sys.argv[1]))", payload.hex()),
                         REQUEST, threading.Event(), lambda _: None)

    def test_prelaunch_cancellation_and_request_limit_start_nothing(self):
        stop = threading.Event()
        stop.set()
        with patch.object(process.subprocess, "Popen") as launch:
            self.assertIsNone(exchange([], REQUEST, stop, self.fail))
            for invalid in (dict(extra="x" * 4096), dict(timeout_s=math.nan)):
                with self.assertRaises(ValueError):
                    exchange([], REQUEST | invalid, threading.Event(), self.fail)
            launch.assert_not_called()

    def test_output_limits_apply_to_completed_and_unterminated_lines_and_whole_stream(self):
        with patch.object(process, "MAX_LINE", 18), patch.object(process, "MAX_STREAM", 48):
            for chunk in (b"x" * 19, b"x" * 19 + b"\n", b"{}\n" * 17):
                cmd = _peer("os.write(1, bytes.fromhex(sys.argv[1]))", chunk.hex())
                with self.subTest(chunk=chunk), self.assertRaises(ProtocolError):
                    exchange(cmd, REQUEST, threading.Event(), lambda _: None)

    def test_running_cancel_allows_worker_to_acknowledge_cleanup(self):
        stop = threading.Event()
        proof = Proof("login", REQUEST)

        def receive(event):
            proof.receive(event)
            if event["event"] == "verified":
                stop.set()

        code = exchange(_peer(_IDLE), REQUEST, stop, receive)
        result = proof.outcome(code)
        self.assertTrue(result.clean)
        self.assertEqual(result.error, "operator interrupted")
        self.assertFalse(result.valid)

    def test_deadline_remains_a_failure_after_graceful_shutdown(self):
        # Move the supervisor's clock alone after the worker has installed its handler.
        # The worker retains a five-second independent safety alarm.
        now = [time.monotonic()]

        def receive(event):
            if event["event"] == "verified":
                now[0] += REQUEST["timeout_s"] + 60

        with patch.object(process, "time", wraps=time) as timer:
            timer.monotonic.side_effect = lambda: now[0]
            with self.assertRaisesRegex(ProtocolError, "deadline"):
                exchange(_peer(_IDLE), REQUEST, threading.Event(), receive)


if __name__ == "__main__":
    unittest.main()
