"""Simulated clients and private file locks only. No live fixture required."""
import contextlib
import io
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import threading
import unittest
from unittest.mock import patch

from swg_test_studio import coordinator as coord
from swg_test_studio.backend import environment_template
from swg_test_studio.batch import run_one
from swg_test_studio.cli import main
from swg_test_studio.server_tools import SOURCE_ROOT_ENV, load_tool
from swg_test_studio.store import Library, read_json, write_json


def entry(name, suite="login_relogin", **details):
    return dict(id=name, suite=suite, **details)


class CoordinatorTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        self.library = Library(self.root)
        self.env = dict(environment_template(), bindings={
            "alpha": "first", "beta": "second", "gamma": "third", "delta": "fourth"})
        self.results = {}
        self.events = []
        self.cancel = threading.Event()

    def dispatch(self, entries, run, clients=4):
        queue = coord.prepare(self.env, clients, entries, self.library)
        return coord.dispatch(queue, run, self.results, self.events.append, self.cancel.is_set)

    def test_four_overlap_then_only_cleaned_client_takes_next_compatible_run(self):
        full = threading.Barrier(4, timeout=5)
        reused = threading.Event()
        entries = [entry("job_" + str(i)) for i in range(4)]
        entries.extend([entry("pinned", bindings={"actor": "alpha"}), entry("next_job")])

        def run(job):
            name = job["id"]
            if name.startswith("job_"):
                full.wait()
                if name != "job_2":
                    self.assertTrue(reused.wait(5))
            if name == "next_job":
                self.assertEqual(job["env"]["bindings"], {"actor": "third"})
                reused.set()
            return {"passed": True}

        self.assertTrue(self.dispatch(entries, run))
        self.assertTrue(all(row["passed"] for row in self.results.values()), self.results)
        starts = [e for e in self.events if e["event"] == "batch_job_started"]
        self.assertEqual(len(starts), 6)
        self.assertEqual({e["clients"]["actor"] for e in starts[:4]}, set(self.env["bindings"]))
        self.assertEqual([e["id"] for e in starts[4:]], ["next_job", "pinned"])
        self.assertEqual(self.results["pinned"]["clients"], {"actor": "alpha"})

    def test_group_all_or_none_resource_conflicts_and_world_barrier(self):
        together = threading.Barrier(2, timeout=5)
        entries = [entry("first", resources=["terminal"]), entry("waiting", resources=["terminal"]),
                   entry("group", "ord_group_sequence", bindings={"member": "beta"}),
                   entry("backfill"), entry("world", resources=["db_reset"]), entry("later")]
        clients = [{"id": "alpha"}, {"id": "beta"}, {"id": "gamma", "roles": ["pilot"]}]

        def run(job):
            if job["id"] in ("first", "group"):
                together.wait()
            return {"passed": True}

        self.dispatch(entries, run, clients)
        self.assertTrue(all(row["passed"] for row in self.results.values()), self.results)
        self.assertEqual(self.results["group"]["clients"], {"pilot": "gamma", "member": "beta"})
        self.assertTrue(self.results["world"]["exclusive"])
        busy, resources = set(), set()
        for e in self.events:
            held = set(e["clients"].values())
            if e["event"] == "batch_job_started":
                self.assertTrue(busy.isdisjoint(held))
                self.assertTrue(resources.isdisjoint(e["resources"]))
                if e["exclusive"]:
                    self.assertFalse(busy)
                busy.update(held)
                resources.update(e["resources"])
            else:
                busy.difference_update(held)
                resources.difference_update(e["resources"])
        self.assertEqual([e["id"] for e in self.events[-4:]], ["world", "world", "later", "later"])
        self.assertFalse(busy)

    def test_failure_skips_dependents_cancellation_drains_and_cleanup_error_stops(self):
        def run(job):
            if job["id"] == "independent":
                self.cancel.set()
            return {"passed": job["id"] != "failed"}

        entries = [entry("failed"), entry("dependent", depends_on=["failed"]), entry("independent"), entry("last")]
        self.assertFalse(self.dispatch(entries, run, 1))
        self.assertTrue(self.results["dependent"]["skipped"])
        self.assertTrue(self.results["independent"]["passed"])
        self.assertTrue(self.results["last"]["skipped"])
        self.cancel.clear()
        self.results.clear()
        def cleanup_error(job):
            raise RuntimeError("Unverified unload")

        self.dispatch(entries, cleanup_error, 1)
        self.assertTrue(self.results["failed"]["cleanup_failed"])
        self.assertTrue(self.results["independent"]["skipped"])

    def test_worker_requires_matching_bindings_and_release_before_reuse(self):
        job = {"suite": self.library.get("login_relogin"), "env": dict(self.env, bindings={"actor": "first"})}

        def worker(argv, **options):
            self.assertTrue(options["start_new_session"])
            self.assertEqual(options["pass_fds"], (7, 8))
            self.assertEqual(argv[-3:], ["--studio-locks", "7", "8"])
            report = self.root / job["id"] / "runs/op/result.json"
            write_json(report, {"passed": True, "suite": "login_relogin",
                                "coordinated_bindings": {"actor": key}, "cases": [{"cleanup_verified": clean}]})
            report.with_name("junit.xml").write_text("<testsuite/>", encoding="utf-8")
            return subprocess.CompletedProcess(argv, 0)

        with patch("swg_test_studio.batch.subprocess.run", side_effect=worker):
            for name, key, clean in [("valid", "first", True), ("alias", "second", True), ("dirty", "first", False)]:
                job["id"] = name
                row = run_one(self.root, job, locks=(7, 8))
                self.assertEqual(row["passed"], name == "valid", row)
                self.assertEqual(row["cleanup_failed"], name != "valid")

    def test_ten_registry_pool_keeps_original_per_suite_roster(self):
        env = dict(self.env,bindings={f"slot{i}":f"tester{i}" for i in "abcdefghij"})
        queue = coord.prepare(env,10,[entry("one")],self.library)
        self.assertEqual(queue.preview()["max_workers"],10)
        self.assertEqual(len(coord.assignment(queue.jobs[0],queue.clients,set())),1)
        env["bindings"]["extra"] = "eleventh"
        with self.assertRaises(ValueError):
            coord.prepare(env,11,[entry("one")],self.library)

    def test_offline_cli_preview_defaults_and_invalid_rosters(self):
        path = self.root / "queue.json"
        template = coord.queue_template()
        del template["clients"]
        write_json(path, template)
        write_json(self.root / template["environment"], self.env)
        with contextlib.redirect_stdout(io.StringIO()) as output:
            self.assertEqual(main(["--workspace", str(self.root), "plan-queue", "--file", str(path)]), 0)
        self.assertEqual(json.loads(output.getvalue())["max_workers"], 4)
        for clients, job in [(5, entry("one")), (1, entry("pair", "ship_and_group")),
                             ([{"id": "alpha", "kind": "windows"}], entry("one")),
                             (2, entry("one", depends_on=["later"])), (2, entry("one", "create_character")),
                             (2, entry("one", "driver_guards")), (2, entry("one", environment="other.json"))]:
            with self.subTest(clients=clients, job=job), self.assertRaises(ValueError):
                coord.prepare(self.env, clients, [job], self.library)

    @unittest.skipUnless(os.name == "posix", "Linux/WSL driver locks")
    def test_inherited_driver_lease_excludes_ordinary_runs_wrong_fds_and_duplicate_clients(self):
        folder = self.root / "project/client"
        deployment = self.root / "source/StarWarsGalaxies"
        registry = folder / "protocol-driver/alpha.json"
        write_json(registry, {})
        with patch.dict(os.environ, {SOURCE_ROOT_ENV: str(self.root)}), patch.dict(sys.modules), \
                patch.object(sys, "path", sys.path.copy()):
            driver = load_tool("zones/protocol_driver.py")
            with driver.coordinator_lock(deployment, folder) as locks:
                with self.assertRaisesRegex(RuntimeError, "management operation"), driver.operation_lock(deployment):
                    self.fail("ordinary management acquired the checkout")
                with self.assertRaises(BlockingIOError), driver.coordinator_lock(self.root / "other", folder):
                    self.fail("second coordinator acquired the project")
                with (deployment / "management.lock").open("a") as fake, self.assertRaises(BlockingIOError), \
                        driver.replay_lock(deployment, folder, (fake.fileno(), locks[1])):
                    self.fail("independent descriptor accepted")
                with driver.replay_lock(deployment, folder, locks, ["alpha"]):
                    with self.assertRaises(BlockingIOError), driver.replay_lock(deployment, folder, locks, ["alpha"]):
                        self.fail("client assigned twice")
                # Exercise the actual lower-level subprocess boundary with a simulated peer.
                code = """from swg_test_studio.server_tools import load_tool
from pathlib import Path
import sys
driver = load_tool('zones/protocol_driver.py')
with driver.replay_lock(Path(sys.argv[1]), Path(sys.argv[2]), map(int,sys.argv[3:]), ['alpha']):
    print('verified')
"""
                legacy = load_tool("zones/protocol_test_sets.py")
                with tempfile.TemporaryFile() as log:
                    status = legacy.execute([sys.executable, "-c", code, str(deployment), str(folder),
                                             *map(str, locks)], log, timeout=10, pass_fds=locks)
                    log.seek(0)
                    self.assertEqual(status, (0, False), log.read().decode())
            with driver.replay_lock(deployment, folder):
                pass
