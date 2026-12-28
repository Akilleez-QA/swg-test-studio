"""Offline end-to-end checks. All progress events are synthetic, including CLI runs."""
from contextlib import redirect_stdout
from functools import partial
from hashlib import sha256
from io import StringIO
import json
import os
from pathlib import Path
import signal
import subprocess
import sys
import tempfile
import threading
import unittest
from unittest.mock import patch
import xml.etree.ElementTree as ET

from swg_test_studio.cli import main
from swg_test_studio.results import open_saved_report, result_steps
from swg_test_studio.web_fleet import panel, plan, runner
from swg_test_studio.web_fleet.claims import ClaimStore
from swg_test_studio.web_fleet.process import ProtocolError
from swg_test_studio.web_fleet.proof import Outcome, Proof


BUILD = "0123456789abcdef" * 4


def example(kind="login", hosts=1, **changes):
    data = plan.template()
    data.update(kind=kind, clients=hosts * 2, parallel=hosts * 2, hold_s=1,
                stagger_ms=0, timeout_s=15, hosts=[])
    for i in range(hosts):
        host = dict(id=f"node_{i}", slots=2, cpu_cores=8, cpu_per_client=1.25,
                    available_mib=16384, reserve_mib=4096 + 512 * i, rss_per_client_mib=1024)
        if kind != "simulation":
            data["wasm_sha256"] = BUILD
            host["port"] = 27000 + i
        data["hosts"].append(host)
    return dict(data, **changes)


def read(path):
    return json.loads(path.read_text(encoding="utf-8"))


class Sandbox(unittest.TestCase):
    def setUp(self):
        pin = patch.dict("os.environ", SWG_WEB_TEST_SERVER="10.23.0.7:45001")
        pin.start()
        self.addCleanup(pin.stop)
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name).resolve()
        self.workspace = self.root / "lab"
        self.file = self.root / "fixture.json"
        self.out = self.root / "report"
        # In-process tests must never launch a transport, even on an unexpected path.
        guard = patch.object(runner, "exchange", side_effect=AssertionError("Unexpected launch"))
        self.exchange = guard.start()
        self.addCleanup(guard.stop)
        self.addCleanup(self.exchange.assert_not_called)

    def save(self, data):
        self.file.write_text(json.dumps(data), encoding="utf-8")
        return self.file

    def cli(self, status, *args):
        buf = StringIO()
        with redirect_stdout(buf):
            code = main(["--workspace", str(self.workspace), "web-fleet", *map(str, args)])
        self.assertEqual(code, status, buf.getvalue())
        return [json.loads(line) for line in buf.getvalue().splitlines()]

    def cases(self, root):
        sources = open_saved_report(root / "batch-result.json")
        return [step for source in sources.values() for step in result_steps(source)]


class PlanningTests(Sandbox):
    def test_private_server_required_only_for_launch_before_bindings_or_claims(self):
        with patch.dict(os.environ, {}, clear=True):
            parsed = plan.read_plan(self.save(example()))
            self.assertFalse(parsed.summary()["blocked"])
            group, = next(parsed.waves())
            with self.assertRaisesRegex(ValueError, "SWG_WEB_TEST_SERVER"):
                parsed.request(group)
            with patch.object(runner, "command", side_effect=AssertionError("Unexpected launch")):
                with self.assertRaisesRegex(ValueError, "SWG_WEB_TEST_SERVER"):
                    runner.run(parsed, self.out, None, bindings=["node_0=local"])
            self.assertFalse(self.out.exists())
            os.environ["SWG_WEB_TEST_SERVER"] = "10.23.0.9:45001"
            self.assertEqual(parsed.request(group)["server"], "10.23.0.9:45001")
            os.environ["SWG_PULL_BOARD"] = "assigned"
            with self.assertRaisesRegex(ValueError, "Shared board"):
                parsed.request(group)

    def test_inert_documents_exact_fields_and_unambiguous_json(self):
        data = example()
        raw = json.dumps(data).encode()
        for invalid in (b"[]", b"\xff", b"{", b"[" * 2000 + b"]" * 2000,
                        b" " * (plan.MAX_BYTES + 1), b'{"kind":"login",' + raw[1:],
                        raw.replace(b'"slots": 2', b'"slots": 1, "slots": 2'),
                        raw.replace(b"1.25", b"NaN"), raw.replace(b"1.25", b"1e999")):
            with self.subTest(prefix=invalid[:20]), self.assertRaises(ValueError):
                self.file.write_bytes(invalid)
                plan.read_plan(self.file)
        self.file.write_bytes(raw.ljust(plan.MAX_BYTES))
        self.assertEqual(plan.read_plan(self.file).sha256, sha256(self.file.read_bytes()).hexdigest())
        for bad in (self.root, self.root / "missing"):
            with self.assertRaises(ValueError):
                plan.read_plan(bad)
        for extra in ({"target": "local"}, {"command": "unused"}, {"server": "other"},
                      {"credentials": {}}, {"argv": []}):
            for where in ("host", "plan"):
                sample = example()
                (sample["hosts"][0] if where == "host" else sample).update(extra)
                with self.subTest(where=where, extra=extra), self.assertRaises(ValueError):
                    plan.read_plan(self.save(sample))

    def test_plan_cannot_be_a_link(self):
        alias = self.root / "preview.json"
        try:
            alias.symlink_to(self.save(example()))
        except OSError:
            self.skipTest("Links unavailable on this filesystem")
        with self.assertRaises(ValueError):
            plan.read_plan(alias)

    def test_plan_and_worker_bounds_do_not_coerce_values(self):
        for field, values in {
            "schema": ("unknown",), "kind": ("world", "simulation", None), "id": ("../job", "AaA"),
            "clients": (0, 16385, False), "parallel": (0, 16385, 3.0), "hold_s": (0, 1501),
            "stagger_ms": (-1, 60001), "timeout_s": (1, 1741), "wasm_sha256": ("a" * 8, "B" * 64),
            "hosts": ([], {}, example()["hosts"] * 2, example()["hosts"] * 129),
        }.items():
            for value in values:
                with self.subTest(field=field, value=str(value)[:55]), self.assertRaises(ValueError):
                    plan.read_plan(self.save(dict(example(), **{field: value})))
        for field, values in {
            "id": ("a-b", "", False), "slots": (0, 129, 1.0), "port": (1023, 65536, True),
            "cpu_cores": (-1, "4"), "available_mib": (-1, None), "cpu_per_client": (0, True),
            "reserve_mib": (-1, 2048.5, 2**31), "rss_per_client_mib": (0, 1.5, 2**31),
        }.items():
            for value in values:
                data = example()
                data["hosts"][0][field] = value
                with self.subTest(field=field, value=value), self.assertRaises(ValueError):
                    plan.read_plan(self.save(data))

    def test_demand_is_floored_and_stagger_is_per_host(self):
        data = example("multi", 3, clients=5, parallel=5, stagger_ms=999, timeout_s=2)
        a, b, c = data["hosts"]
        a.update(slots=8, cpu_cores=4.4999, cpu_per_client=1.5)
        b.update(slots=8, available_mib=b["reserve_mib"] + 4095)
        c.update(slots=1)
        parsed = plan.read_plan(self.save(data))
        self.assertEqual([(h.capacity, h.limiting) for h in parsed.hosts],
                         [(2, "cpu"), (2, "memory"), (1, "slots")])
        batch, = parsed.waves()
        self.assertEqual([g.clients for g in batch], [2, 2, 1])
        self.assertEqual(parsed.request(batch[1]), dict(
            port=b["port"], wasm_sha256=BUILD, server="10.23.0.7:45001", seconds=1, clients=2,
            stagger_ms=999, timeout_s=2, reserve_mib=4608, rss_per_client_mib=1024))
        with self.assertRaisesRegex(ValueError, "startup"):
            plan.read_plan(self.save(dict(data, stagger_ms=1000)))
        # A single launch on any given worker needs no spacing.
        serial = plan.read_plan(self.save(dict(data, parallel=1, stagger_ms=60000)))
        self.assertEqual(serial.summary()["planned_waves"], 5)

    def test_a_single_exhausted_host_blocks_all_dispatch_and_matches_desktop(self):
        for changes, reason in ((dict(cpu_cores=1.24), "cpu"), (dict(available_mib=4096), "memory"),
                                (dict(reserve_mib=2047), "2048")):
            data = example("multi", 2)
            data["hosts"][0].update(changes)
            self.save(data)
            with self.subTest(changes=changes):
                preview, = self.cli(1, "plan", "--file", self.file)
                self.assertIn(reason, preview["blocked"][0])
                self.assertEqual((preview["parallel_ceiling"], preview["planned_waves"],
                                  preview["cohorts"]), (0, 0, 0))
                view = panel.plan_review(self.file)
                self.assertIn(preview["blocked"][0], view.notes)
                self.assertIn(preview["sha256"], view.notes)
                with self.assertRaisesRegex(ValueError, "Blocked"):
                    list(plan.read_plan(self.file).waves())
                error, = self.cli(1, "run", "--file", self.file, "--output", self.out,
                                  "--target", "node_0=first", "--target", "node_1=second")
                self.assertIn(reason, error["error"])
                self.assertFalse(self.out.exists())

    def test_rotation_ragged_tail_and_unique_client_numbering(self):
        data = example("simulation", 3, clients=17, parallel=5)
        for h, slots in zip(data["hosts"], [1, 2, 4]):
            h["slots"] = slots
        parsed = plan.read_plan(self.save(data))
        waves = list(parsed.waves())
        self.assertEqual(waves, list(parsed.waves()))
        self.assertEqual([[g.host.id for g in wave] for wave in waves],
                         [["node_0", "node_1", "node_2"], ["node_1", "node_2", "node_0"],
                          ["node_2", "node_0", "node_1"], ["node_0", "node_1"]])
        self.assertEqual([[g.clients for g in wave] for wave in waves],
                         [[1, 2, 2], [2, 2, 1], [2, 1, 2], [1, 1]])
        self.assertEqual([i for wave in waves for g in wave for i in range(g.first, g.first + g.clients)],
                         list(range(1, 18)))
        with self.assertRaises(ValueError):
            parsed.request(waves[0][0])

    def test_full_schema_ceiling_is_planning_only(self):
        data = example("simulation", 128, clients=16384, parallel=16384)
        for host in data["hosts"]:
            host.update(slots=128, cpu_cores=160, available_mib=262144)
        parsed = plan.read_plan(self.save(data))
        wave, = parsed.waves()
        self.assertEqual(len(wave), 128)
        self.assertEqual([g.clients for g in wave], [128] * 128)
        self.assertEqual(wave[-1].first, 16257)
        self.assertEqual(parsed.summary()["parallel_ceiling"], 16384)
        self.assertFalse(self.workspace.exists())


class ExecutionTests(Sandbox):
    def launch_receipt(self, kind, starts=(101, 105, 107), free=(8192, 6827, 5462), stagger=2000):
        """Use a real per-host request and a deterministic synthetic coordinator clock."""
        data = example(kind, clients=3, parallel=3, stagger_ms=stagger)
        data["hosts"][0]["slots"] = 3
        parsed = plan.read_plan(self.save(data))
        (group,), = parsed.waves()
        now = [0]
        proof = Proof(kind, parsed.request(group), clock=lambda: now[0])
        proof.receive(dict(event="verified", at=100, clients=3, wasm_sha256=BUILD))
        if kind == "multi":
            proof.receive(dict(event="multi", at=100.5, clients=3, switch_ms=250))
        rows = []
        for i, start in enumerate(starts):
            proof.receive(dict(event="starting", index=i, at=start, available_mib=free[i]))
            now[0] = start + .375 - 100
            proof.receive(dict(event="presenting", index=i, at=start + .25))
            rows.append(dict(index=i, started=start, first_frame=start + .125, last_frame=110,
                             ended=110, frames=70, passed=True))
        proof.receive(dict(event="hold", at=109, presenting=3))
        now[0] = 10.125
        for row in rows:
            proof.receive(dict(event="client", **row))
        proof.receive(dict(event="complete", clean=True, results=rows))
        return proof.outcome(0)

    def test_launch_queue_cannot_catch_up_by_bursting_after_a_delay(self):
        for kind in ("login", "multi"):
            with self.subTest(mode=kind):
                self.assertEqual(len(self.launch_receipt(kind).valid), 3)
                # A one-millisecond timer variation is within the worker tolerance.
                self.assertEqual(len(self.launch_receipt(kind, starts=(101, 105.001, 107)).valid), 3)
                # Six seconds from the first launch would be enough for three slots.
                # Only 1.5 seconds have passed since the actual second launch.
                with self.assertRaises(ProtocolError):
                    self.launch_receipt(kind, starts=(101, 105.5, 107))
                with self.assertRaises(ProtocolError):
                    self.launch_receipt(kind, starts=(101, 107.25, 107), stagger=0)

    def test_reservation_covers_all_unstarted_slots_at_each_launch(self):
        # Reserve 4096 MiB. Round up the remaining slots' 1024 MiB / 0.75 forecast.
        for kind in ("login", "multi"):
            for index in range(3):
                free = [8192, 6827, 5462]
                free[index] -= 1
                with self.subTest(mode=kind, slot=index), self.assertRaises(ProtocolError):
                    self.launch_receipt(kind, free=free)

    def test_template_rehearses_real_reservations_without_client_evidence(self):
        data, = self.cli(0, "template")
        preview, = self.cli(0, "plan", "--file", self.save(data))
        self.assertEqual(preview["sha256"], sha256(self.file.read_bytes()).hexdigest())
        self.assertFalse(self.workspace.exists())
        with patch.object(runner, "command") as command:
            events = self.cli(0, "rehearse", "--file", self.file, "--output", self.out)
            command.assert_not_called()
        self.assertEqual([e["event"] for e in events], ["wave", "wave_done"] * 3 + ["fleet_result"])
        summary = events[-1]["summary"]
        self.assertEqual(read(self.out / "fleet-summary.json"), summary)
        self.assertEqual(summary["plan_sha256"], preview["sha256"])
        self.assertEqual((summary["total"], summary["valid"], summary["peak_reserved"]), (48, 48, 16))
        self.assertEqual((summary["peak_clients"], summary["peak_world"]), (0, 0))
        self.assertIsNone(summary["p95_start_ms"])
        self.assertIsNone(summary["wasm_sha256"])
        cases = self.cases(self.out)
        self.assertEqual([step.name for step in cases], [f"client_{i:05d}" for i in range(1, 49)])
        self.assertTrue(all(s.status == "Passed" for s in cases))
        view = panel.result_review(self.out / "fleet-summary.json")
        self.assertIn("Peak reserved 16", view.summary)
        self.assertIn("Simulation", view.title)
        self.assertEqual(self.cli(0, "claims"), [{"claims": []}])
        error, = self.cli(1, "compare", self.out, "--p95-ms", 100)
        self.assertIn("measured", error["error"])

    def test_mismatched_modes_stale_preview_and_duplicate_bindings_never_dispatch(self):
        self.save(example(hosts=2))
        preview, = self.cli(0, "plan", "--file", self.file)
        self.file.write_bytes(self.file.read_bytes() + b"\n")
        args = ("--file", self.file, "--output", self.out)
        one = ("--target", "node_0=first")
        for action in (("rehearse",), ("run", *one),
                       ("run", *one, "--target", "node_1=first"),
                       ("run", *one, "--target", "node_1=second", "--plan-sha256", preview["sha256"])):
            with self.subTest(args=action):
                error, = self.cli(1, *action, *args)
                self.assertEqual(error["event"], "error")
                if "--plan-sha256" in action:
                    self.assertIn("changed", error["error"])
        self.save(example("simulation"))
        self.cli(1, "run", *one, *args)
        self.assertFalse(self.out.exists())
        self.assertEqual(self.cli(0, "claims"), [{"claims": []}])

    def test_contention_blocks_both_workers_and_preserves_the_original_lease(self):
        store = ClaimStore(self.workspace / "web-fleet" / "claims.sqlite3")
        units = {"worker:second": 1}
        token = store.acquire("another_job", units, units)
        self.save(example(hosts=2, clients=8))
        events = self.cli(1, "run", "--file", self.file, "--output", self.out,
                          "--target", "node_0=first", "--target", "node_1=second")
        self.assertEqual([e["event"] for e in events], ["wave_done", "fleet_result"])
        summary = events[-1]["summary"]
        self.assertEqual((summary["valid"], summary["invalid"], summary["peak_reserved"]), (0, 8, 0))
        self.assertTrue(summary["cleanup_ok"])
        self.assertFalse(any(row["reserved"] for row in read(self.out / "waves/wave_00001.json")["receipts"]))
        self.assertFalse((self.out / "waves/wave_00002.json").exists())
        cases = self.cases(self.out)
        self.assertIn("Contended", cases[0].reason)
        self.assertIn("Earlier wave", cases[-1].reason)
        self.assertEqual(self.cli(1, "recover", "--owner", "another_job", "--reason", "still active"),
                         [{"recovered": 0}])
        lease, = store.snapshot()
        self.assertEqual(lease["resources"], units)
        self.assertTrue(store.release(token))

    def test_both_workers_are_in_flight_under_one_reservation(self):
        parsed = plan.read_plan(self.save(example("simulation", 2)))
        store = ClaimStore(self.root / "claims")
        rendezvous = threading.Barrier(2, timeout=5)
        original = runner._rehearse

        def meet(*args):
            lease, = store.snapshot()
            self.assertEqual(lease["state"], "active")
            self.assertEqual(lease["resources"], {"dry:node_0": 1, "dry:node_1": 1, "dry:@slots": 4})
            rendezvous.wait()
            return original(*args)

        with patch.object(runner, "_rehearse", meet):
            summary = runner.run(parsed, self.out, store, bindings=[])
        self.assertTrue(summary["passed"])
        self.assertEqual(store.snapshot(), [])

    def test_failed_heartbeat_stops_the_run_and_retains_the_reservation(self):
        parsed = plan.read_plan(self.save(example("simulation", clients=4)))
        store = ClaimStore(self.root / "claims")
        cancel = threading.Event()
        wait = runner.wait

        def advance(futures, timeout=None):
            # Trigger one heartbeat immediately. Use the normal join on shutdown.
            return (set(), futures) if timeout is not None else wait(futures)

        with (patch.object(runner, "wait", advance), patch.object(store, "renew", return_value=False),
              self.assertRaisesRegex(RuntimeError, "ownership lost")):
            runner.run(parsed, self.out, store, bindings=[], cancel=cancel)
        self.assertTrue(cancel.is_set())
        self.assertFalse((self.out / "batch-result.json").exists())
        lease, = store.snapshot()
        self.assertEqual(lease["state"], "quarantined")
        self.assertEqual(lease["resources"]["dry:@slots"], 2)

    def test_interrupt_restores_handlers_and_preserves_completed_wave(self):
        cancel = threading.Event()
        parsed = plan.read_plan(self.save(example("simulation", clients=4)))
        store = ClaimStore(self.root / "claims")
        handlers = {num: signal.getsignal(num) for num in (signal.SIGINT, signal.SIGTERM)}

        def interrupt(event):
            if event["event"] == "wave_done":
                cancel.set()

        summary = runner.run(parsed, self.out, store, bindings=[], cancel=cancel, emit=interrupt)
        self.assertEqual(handlers, {num: signal.getsignal(num) for num in handlers})
        self.assertTrue(summary["interrupted"])
        self.assertEqual((summary["valid"], summary["invalid"]), (2, 2))
        self.assertFalse(summary["passed"])
        self.assertEqual([s.status for s in self.cases(self.out)], ["Passed"] * 2 + ["Failed"] * 2)
        self.assertEqual(store.snapshot(), [])
        original = (self.out / "fleet-summary.json").read_bytes()
        with self.assertRaises(FileExistsError):
            runner.run(parsed, self.out, store, bindings=[])
        self.assertEqual(original, (self.out / "fleet-summary.json").read_bytes())

    def test_prelaunch_cancellation_returns_130_without_a_reservation(self):
        cancel = threading.Event()
        cancel.set()
        self.save(example("simulation"))
        with patch.object(runner, "run", partial(runner.run, cancel=cancel)):
            final, = self.cli(130, "rehearse", "--file", self.file, "--output", self.out)
        self.assertTrue(final["summary"]["interrupted"])
        self.assertEqual(final["summary"]["peak_reserved"], 0)
        self.assertTrue(read(self.out / "batch-result.json")["interrupted"])
        self.assertFalse(list((self.out / "waves").iterdir()))
        self.assertEqual(self.cli(0, "claims"), [{"claims": []}])

    def test_cross_worker_peak_counts_only_proven_overlap_within_one_wave(self):
        parsed = plan.read_plan(self.save(example(hosts=2, clients=8)))
        first, second = parsed.waves()

        def observed(group, receipt, end):
            rows = [dict(index=i, first_s=1, last_s=8, start_ms=50 + i,
                         receipt=receipt, earliest_end=end) for i in range(group.clients)]
            return runner.Completed(group, Outcome(True, valid=rows), True)

        completed = [observed(first[0], 1, 3), observed(first[1], 3, 4), observed(second[0], 1, 4)]
        # Local intervals overlap, coordinator intervals touch, and a separate wave
        # has coincident test timestamps. None can raise the measured peak above two.
        self.assertEqual(runner._statistics(parsed, completed)["peak_clients"], 2)
        completed.append(observed(second[1], 3, 5))
        self.assertEqual(runner._statistics(parsed, completed)["peak_clients"], 4)
        completed[-1].result.clean = False
        self.assertEqual(runner._statistics(parsed, completed)["peak_clients"], 2)

    def test_incomplete_import_produces_a_failed_review_without_claims(self):
        empty = self.root / "missing_events"
        empty.mkdir()
        result, = self.cli(1, "import", empty, "--expected-sha", BUILD, "--output", self.out)
        self.assertEqual(result["summary"]["kind"], "import")
        self.assertFalse(result["summary"]["cleanup_ok"])
        self.assertEqual(self.cases(self.out)[0].status, "Failed")
        self.assertFalse(self.workspace.exists())
        self.assertFalse(list(empty.iterdir()))


# The coordinator runs the actual CLI entry point with only the worker executable
# replaced. Neither Node nor SSH is on this subprocess's search path.
_ENTRY = """
import runpy, sys
from swg_test_studio.web_fleet import runner
peer = sys.argv.pop(1)
runner.command = lambda kind, target: [sys.executable, "-I", "-S", "-B", peer, kind, target]
runpy.run_path("swg-tests.py", run_name="__main__")
"""

_PEER = """
import json, signal, sys, time
signal.alarm(8)
kind, target = sys.argv[1:]
line = sys.stdin.readline()
assert line.endswith(chr(10)) and not sys.stdin.read()
req = json.loads(line)
assert req["clients"] == 2 and req["seconds"] == 1
assert req["rss_per_client_mib"] == 1024
assert req["reserve_mib"] == 4096 + 512 * (req["port"] - 27000)
if target in ("local", "private_worker"):
    assert req["port"] == (27000 if target == "local" else 27001)
def send(**row):
    print(json.dumps(row), flush=True)
if target in ("busy", "denied"):
    code = 75 if target == "busy" else 78
    reason = "worker already busy" if code == 75 else "worker admission refused"
    send(event="complete", results=[], clean=True, error=reason, guard_exit=code)
    sys.exit(code)
if target == "vanished":
    sys.exit(0)
if target == "unclean":
    send(event="complete", results=[], clean=False, error="private diagnostic")
    sys.exit(1)
if target == "mismatch":
    send(event="complete", results=[], clean=True, error="WASM build mismatch")
    sys.exit(1)
t = 100 if target == "local" else 900000
send(event="verified", clients=2, at=t, wasm_sha256=req["wasm_sha256"])
if kind == "multi":
    send(event="multi", clients=2, at=t + 1/64, switch_ms=40 if target == "partial" else 125)
results = []
for i in range(2):
    start = t + 1/32 + i/64
    send(event="starting", index=i, at=start, available_mib=16000 - i - req["port"] % 100 * 100)
    results.append(dict(index=i, started=start, first_frame=start + 1/32, frames=80,
                        last_frame=t + 1.125, ended=t + 1.125, passed=True))
for row in results:
    send(event="presenting", index=row["index"], at=row["started"] + 1/16)
send(event="hold", at=t + 1/8, presenting=2)
time.sleep(1.125)
if target == "partial":
    results[1].update(passed=False, error="private diagnostic")
    if kind == "multi":
        for i, row in enumerate(results):
            row["foreground"] = dict(turns=8, productive=5-i, expired=i, preempted=1, loading=2,
                                     max_gap_ms=321+i, max_turn_ms=191)
for row in reversed(results):
    send(event="client", **row)
send(event="complete", clean=True, results=results)
sys.exit(1 if target == "partial" else 0)
"""


@unittest.skipUnless(os.name == "posix", "The worker supervisor needs POSIX pipes")
class WorkerCliTests(Sandbox):
    def submit(self, status, targets, *, kind="login", clients=None, folder="report"):
        count = len(targets)
        self.save(example(kind, count, clients=clients or 2 * count))
        digest = sha256(self.file.read_bytes()).hexdigest()
        peer = self.root / "offline peer.py"
        peer.write_text(_PEER, encoding="utf-8")
        root = self.root / folder
        argv = [sys.executable, "-B", "-E", "-s", "-S", "-c", _ENTRY, str(peer), "--workspace",
                str(self.workspace), "web-fleet", "run", "--file", str(self.file),
                "--plan-sha256", digest, "--output", str(root)]
        for index in reversed(range(count)):
            argv.extend(["--target", f"node_{index}={targets[index]}"])
        result = subprocess.run(argv, cwd=Path(__file__).resolve().parents[1],
                                env={"PATH": "", "HOME": str(self.root), "SWG_WEB_TEST_SERVER": plan.test_server()}, timeout=20,
                                stdin=subprocess.DEVNULL, capture_output=True, text=True)
        self.assertEqual(result.returncode, status, result.stderr + result.stdout)
        lines = [json.loads(line) for line in result.stdout.splitlines()]
        self.assertEqual(lines[-1]["event"], "fleet_result", lines)
        summary = read(root / "fleet-summary.json")
        self.assertEqual(summary, lines[-1]["summary"])
        self.assertEqual(summary["plan_sha256"], digest)
        self.assertEqual(summary["passed"], read(root / "batch-result.json")["passed"])
        self.assertEqual(summary["passed"], status == 0)
        return summary

    def test_two_multi_panels_per_host_with_independent_clocks(self):
        summary = self.submit(0, ["local", "private_worker"], kind="multi")
        self.assertEqual((summary["valid"], summary["peak_reserved"], summary["peak_world"]), (4, 4, 0))
        self.assertEqual(summary["min_launch_available_mib"], 15899)
        self.assertEqual(summary["p95_start_ms"], 62.5)
        rows = read(self.out / "waves/wave_00001.json")["receipts"]
        self.assertEqual([(r["worker"], r["first"], r["valid"]) for r in rows],
                         [("node_0", 1, 2), ("node_1", 3, 2)])
        # A delayed process can reduce the provable cross-host overlap.
        samples = [s for r in rows for s in r["samples"]]
        points = [s["received_s"] for s in samples]
        overlap = max(sum(s["received_s"] <= t < s["earliest_end_s"] for s in samples) for t in points)
        self.assertEqual(summary["peak_clients"], max(2, overlap))
        for step in self.cases(self.out):
            self.assertIn("Foreground rotation", step.log.read_text(encoding="utf-8"))
        self.assertIn("Responsive panel peak", panel.result_review(self.out / "batch-result.json").summary)
        self.assertNotIn("private_worker", "".join(p.read_text(encoding="utf-8")
                                                    for p in self.out.rglob("*") if p.is_file()))
        self.assertEqual(self.cli(0, "claims"), [{"claims": []}])

    def test_two_login_reports_support_repeated_tuning_and_budget_stop(self):
        one = self.submit(0, ["local"], folder="trial1")
        two = self.submit(0, ["local"], folder="trial2")
        self.assertNotEqual(one["run_id"], two["run_id"])
        args = ("compare", self.root / "trial1", self.root / "trial2/fleet-summary.json", "--p95-ms")
        choice, = self.cli(0, *args, "62.5")
        self.assertEqual(choice["recommended_width"], 2)
        self.assertAlmostEqual(choice["widths"][0]["verified_per_minute"],
                               240 / (one["elapsed_s"] + two["elapsed_s"]))
        stopped, = self.cli(1, *args, "62")
        self.assertIsNone(stopped["recommended_width"])
        self.assertEqual(stopped["stop_width"], 2)

    def test_turn_diagnostics_survive_a_failed_panel_without_changing_peak(self):
        summary = self.submit(1, ["partial"], kind="multi")
        self.assertEqual((summary["valid"], summary["invalid"], summary["peak_clients"]), (1, 1, 1))
        receipt, = read(self.out / "waves/wave_00001.json")["receipts"]
        sample, = receipt["samples"]
        self.assertEqual(sample["index"], 0)
        self.assertEqual(sample["foreground"]["productive"], 5)
        self.assertEqual(receipt["failed_foreground"]["1"]["productive"], 4)
        good, bad = self.cases(self.out)
        self.assertIn("Foreground progress on 5 of 8 turns", good.log.read_text(encoding="utf-8"))
        self.assertIn("Longest progress gap 322 ms", bad.log.read_text(encoding="utf-8"))
        self.assertEqual(bad.reason, "Web probe failed")
        self.assertEqual(self.cli(0, "claims"), [{"claims": []}])

    def test_clean_partial_failure_stops_future_waves_and_redacts_worker_messages(self):
        summary = self.submit(1, ["partial"], clients=4)
        self.assertTrue(summary["cleanup_ok"])
        self.assertEqual((summary["valid"], summary["invalid"], summary["peak_clients"]), (1, 3, 1))
        self.assertEqual([s.status for s in self.cases(self.out)], ["Passed"] + ["Failed"] * 3)
        self.assertEqual(self.cases(self.out)[1].reason, "Web probe failed")
        self.assertIn("Earlier wave", self.cases(self.out)[2].reason)
        self.assertNotIn("private diagnostic", "".join(p.read_text(encoding="utf-8")
                                                       for p in self.out.rglob("*") if p.is_file()))
        self.assertEqual(ET.parse(self.out / "batch-junit.xml").getroot().get("failures"), "2")
        self.assertEqual(self.cli(0, "claims"), [{"claims": []}])

    def test_admission_codes_reach_the_invoking_process_without_quarantine(self):
        for code, target in ((75, "busy"), (78, "denied")):
            with self.subTest(code=code):
                summary = self.submit(code, [target], clients=4, folder=target)
                self.assertEqual(summary["guard_exit"], code)
                self.assertTrue(summary["cleanup_ok"])
                self.assertEqual((summary["valid"], summary["peak_clients"]), (0, 0))
                self.assertEqual(self.cli(0, "claims"), [{"claims": []}])

    def test_mixed_worker_errors_cannot_hide_behind_a_retryable_deferral(self):
        for n, (targets, status, clean) in enumerate((
            (["busy", "denied"], 78, True), (["denied", "busy"], 78, True),
            (["mismatch", "busy"], 1, True), (["denied", "mismatch"], 1, True),
            (["busy", "vanished"], 1, False), (["unclean", "busy"], 1, False),
        )):
            with self.subTest(targets=targets):
                self.workspace = self.root / f"lab_{n}"
                summary = self.submit(status, targets, clients=8, folder=f"trial_{n}")
                self.assertEqual(summary["cleanup_ok"], clean)
                self.assertEqual(summary["guard_exit"], status if status in (75, 78) else None)
                self.assertEqual(summary["peak_reserved"], 4)
                self.assertEqual(summary["invalid"], 8)
                self.assertEqual(bool(self.cli(0, "claims")[0]["claims"]), not clean)

    def test_missing_or_unclean_terminal_quarantines_the_whole_wave_until_recovery(self):
        summary = self.submit(1, ["unclean", "vanished"])
        self.assertFalse(summary["cleanup_ok"])
        self.assertEqual(summary["valid"], 0)
        lease, = self.cli(0, "claims")[0]["claims"]
        self.assertEqual(lease["state"], "quarantined")
        self.assertEqual(lease["resources"], {"worker:unclean": 1, "worker:vanished": 1, "worker:@slots": 4})
        self.assertEqual(lease["owner"], read(self.out / "waves/wave_00001.json")["owner"])
        blocked = self.submit(1, ["vanished"], folder="next")
        self.assertEqual(blocked["peak_reserved"], 0)
        args = ("recover", "--owner", lease["owner"], "--reason", "Both synthetic peers exited")
        self.assertEqual(self.cli(0, *args), [{"recovered": 1}])
        self.assertEqual(self.cli(1, *args), [{"recovered": 0}])
        self.assertEqual(self.cli(0, "claims"), [{"claims": []}])


if __name__ == "__main__":
    unittest.main()
