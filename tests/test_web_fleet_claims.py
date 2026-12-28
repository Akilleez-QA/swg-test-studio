"""Exercise the real coordinator ledger in isolated temporary workspaces."""
from concurrent.futures import ProcessPoolExecutor, ThreadPoolExecutor
from contextlib import closing
import json
import multiprocessing
import os
from pathlib import Path
import sqlite3
import tempfile
import unittest
from unittest.mock import patch

from swg_test_studio.web_fleet.claims import ClaimStore


def _synchronize_processes(barrier):
    barrier.wait(timeout=30)


def _process_attempt(args):
    path, index = args
    store = ClaimStore(path)
    resources = {"host:rig": 2, "galaxy:qa": 1, f"account:{index % 5}": 1}
    return store.acquire(f"client-{index}", resources, {**resources, "host:rig": 8, "galaxy:qa": 20})


def _abandon(path):
    # The process exits without telling a coordinator to free its account.
    ClaimStore(path).acquire("detached", {"account": 1}, {"account": 1}, ttl=5)


class ClaimStoreTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.path = Path(temporary.name) / "fleet data" / "leases#1.sqlite"
        self.store = ClaimStore(self.path)

    def test_shared_slots_and_exclusive_operations(self):
        limits = {"galaxy": 10, "host": 4, "alice": 1, "bob": 1, "scene": 1}
        player = {"galaxy": 1, "host": 2, "alice": 1, "scene": 1}
        first = self.store.acquire("one", player, limits)
        self.assertIsInstance(first, str)
        other = ClaimStore(self.path)
        self.assertIsNone(other.acquire("two", {"bob": 1, "scene": 1}, limits))
        self.assertIsNone(other.acquire("one", {"bob": 1}, limits))
        second = other.acquire("two", {"galaxy": 1, "host": 2, "bob": 1}, limits)
        self.assertIsInstance(second, str)
        self.assertNotEqual(first, second)
        reservations = self.store.snapshot()
        self.assertEqual([r["owner"] for r in reservations], ["one", "two"])
        self.assertEqual(reservations[0]["resources"], player)
        self.assertEqual(reservations[0]["limits"], {k: limits[k] for k in player})
        self.assertIsNone(other.acquire("overloaded", {"host": 1}, limits))
        self.assertTrue(self.store.release(first))
        self.assertIsNone(other.acquire("maintenance", {"galaxy": 10}, limits))
        self.assertTrue(other.release(second))
        maintenance = other.acquire("maintenance", {"galaxy": 10}, limits)
        self.assertTrue(maintenance)
        self.assertIsNone(self.store.acquire("client", player, limits))
        self.assertTrue(other.release(maintenance))
        self.assertEqual(other.snapshot(), [])

    def test_conflicting_capacities_rejected_until_idle(self):
        first = self.store.acquire("one", {"a": 1, "b": 2}, {"a": 1, "b": 5})
        other = ClaimStore(self.path)
        for alternate in (2, 6):
            with self.subTest(capacity=alternate), self.assertRaisesRegex(ValueError, "capacity"):
                other.acquire("two", {"a": 1, "b": 1}, {"a": 1, "b": alternate})
        self.assertTrue(self.store.release(first, clean=False))
        with self.assertRaisesRegex(ValueError, "capacity"):
            other.acquire("two", {"b": 1}, {"b": 6})
        self.assertEqual(other.recover("one", reason="Verified remote stop"), 1)
        self.assertTrue(other.acquire("two", {"b": 6}, {"b": 6}))

    def test_deadline_and_operator_recovery(self):
        with patch("swg_test_studio.web_fleet.claims.time.time", return_value=100.0) as clock:
            token = self.store.acquire("attempt", {"a": 1}, {"a": 1}, ttl=5)
            clock.return_value = 104.0
            self.assertTrue(self.store.renew(token, ttl=12))
            clock.return_value = 105.0
            other = ClaimStore(self.path)
            self.assertEqual(other.recover("attempt", reason="Too soon"), 0)
            sample = other.snapshot()[0]
            self.assertEqual(sample["acquired_at"], 100)
            self.assertEqual(sample["expires_at"], 116)
            self.assertEqual(sample["state"], "active")
            clock.return_value = 116.0
            self.assertFalse(self.store.renew(token))
            self.assertFalse(other.release(token))
            clock.return_value = 108.0  # A backward clock step cannot undo quarantine.
            sample = ClaimStore(self.path).snapshot()[0]
            self.assertEqual(sample["state"], "quarantined")
            self.assertEqual(sample["reason"], "expired")
            self.assertIsNone(other.acquire("next", {"a": 1}, {"a": 1}))
            with self.assertRaises(ValueError):
                other.recover("attempt", reason="  ")
            self.assertEqual(other.recover("attempt", reason="Checked stop and reset"), 1)
            self.assertEqual(self.store.recover("attempt", reason="Repeated"), 0)
            replacement = other.acquire("attempt", {"a": 1}, {"a": 1})
            self.assertTrue(replacement)
            self.assertFalse(self.store.release(token))
            self.assertFalse(self.store.release(token, clean=False))
            self.assertFalse(self.store.renew(token))
            self.assertTrue(other.release(replacement))
        with closing(sqlite3.connect(self.path)) as db:
            rows = db.execute("SELECT owner, reason, reservation FROM recoveries").fetchall()
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0][:2], ("attempt", "Checked stop and reset"))
        self.assertEqual(json.loads(rows[0][2]), sample)
        self.assertNotIn(token, rows[0][2])

    def test_uncertain_cleanup_holds_every_resource(self):
        units = {"account": 1, "scene": 1, "host": 3}
        token = self.store.acquire("uncertain", units, units)
        self.assertTrue(self.store.release(token, clean=False))
        self.assertFalse(self.store.renew(token))
        self.assertFalse(self.store.release(token))
        other = ClaimStore(self.path)
        lease = other.snapshot()[0]
        self.assertEqual((lease["state"], lease["reason"]), ("quarantined", "unclean"))
        for name in units:
            self.assertIsNone(other.acquire("next", {name: 1}, units))
        self.assertTrue(other.acquire("unrelated", {"other": 1}, {"other": 1}))
        self.assertEqual(other.recover("uncertain", reason="State restored"), 1)
        self.assertTrue(other.acquire("next", units, units))

    def test_process_exit_quarantines_after_restart(self):
        ctx = multiprocessing.get_context("spawn")
        process = ctx.Process(target=_abandon, args=(self.path,))
        process.start()
        process.join(timeout=30)
        if process.is_alive():
            process.terminate()
            process.join()
            self.fail("Worker did not exit")
        self.assertEqual(process.exitcode, 0)
        with patch("swg_test_studio.web_fleet.claims.time.time", return_value=1e11):
            restarted = ClaimStore(self.path)
            self.assertEqual(restarted.snapshot()[0]["reason"], "expired")
            self.assertIsNone(restarted.acquire("new", {"account": 1}, {"account": 1}))
            self.assertEqual(restarted.recover("detached", reason="Worker stopped"), 1)
            self.assertTrue(restarted.acquire("new", {"account": 1}, {"account": 1}))

    def test_atomic_rollback_even_mid_reservation(self):
        with closing(sqlite3.connect(self.path)) as db:
            db.execute("""CREATE TRIGGER abort_test BEFORE INSERT ON allocations
                          WHEN NEW.name = 'last' BEGIN SELECT RAISE(ABORT, 'power loss'); END""")
        with self.assertRaisesRegex(sqlite3.IntegrityError, "power loss"):
            self.store.acquire("attempt", {"first": 1, "last": 2}, {"first": 1, "last": 2})
        self.assertEqual(self.store.snapshot(), [])
        with closing(sqlite3.connect(self.path)) as db:
            for table in ("leases", "pools", "allocations"):
                self.assertEqual(db.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0], 0)
        self.assertTrue(self.store.acquire("attempt", {"first": 1}, {"first": 1}))

    def test_explicit_clean_and_token_fencing(self):
        first = self.store.acquire("first", {"a": 1}, {"a": 1})
        with self.assertRaises(ValueError):
            self.store.release(first, clean="false")
        self.assertFalse(self.store.release("x" * 64))
        self.assertFalse(self.store.renew("x" * 64))
        self.assertFalse(self.store.release(None))
        self.assertNotIn(first, json.dumps(self.store.snapshot()))
        self.assertNotIn(first.encode(), self.path.read_bytes())
        self.assertTrue(self.store.release(first))
        self.assertFalse(self.store.release(first))
        self.assertFalse(self.store.renew(first))

    def test_policy_validation(self):
        for bad in (True, 0, -1, 1.5, 2**63, None, "1"):
            with self.subTest(units=bad), self.assertRaises(ValueError):
                self.store.acquire("ok", {"a": bad}, {"a": 2})
            with self.subTest(limit=bad), self.assertRaises(ValueError):
                self.store.acquire("ok", {"a": 1}, {"a": bad})
        for bad in ("", " a", "a\n", "\x00", None):
            with self.subTest(owner=bad), self.assertRaises(ValueError):
                self.store.acquire(bad, {"a": 1}, {"a": 1})
            with self.subTest(resource=bad), self.assertRaises(ValueError):
                self.store.acquire("ok", {bad: 1}, {bad: 1})
        for wanted in ({}, {"a": 2}, {"b": 1}, [], None):
            with self.subTest(resources=wanted), self.assertRaises(ValueError):
                self.store.acquire("ok", wanted, {"a": 1})
        for bad in (True, 0, -1.5, 1e-100, 10**1000, "5", None, float("inf"), float("nan")):
            with self.subTest(ttl=bad), self.assertRaises(ValueError):
                self.store.acquire("ok", {"a": 1}, {"a": 1}, ttl=bad)
        self.assertEqual(self.store.snapshot(), [])

    def test_refuses_unrelated_database_and_replaced_file(self):
        other = self.path.with_name("other.db")
        with closing(sqlite3.connect(other)) as db:
            db.execute("CREATE TABLE other_data (id INTEGER)")
        with self.assertRaises(ValueError):
            ClaimStore(other)
        if os.name == "posix":
            self.assertEqual(self.path.stat().st_mode & 0o077, 0)
            link = self.path.with_name("alias")
            link.symlink_to(self.path)
            with self.assertRaises(ValueError):
                ClaimStore(link)
        self.path.rename(self.path.with_name("original"))
        with self.assertRaises(FileNotFoundError):
            self.store.snapshot()
        ClaimStore(self.path)
        with self.assertRaises(ValueError):
            self.store.acquire("test", {"a": 1}, {"a": 1})

    def test_multiple_processes_race_on_first_open(self):
        path = self.path.parent / "cold-start.db"
        ctx = multiprocessing.get_context("spawn")
        workers = 6
        barrier = ctx.Barrier(workers)
        with ProcessPoolExecutor(max_workers=workers, mp_context=ctx,
                                 initializer=_synchronize_processes, initargs=(barrier,)) as pool:
            results = list(pool.map(_process_attempt, [(path, i) for i in range(48)]))
        admitted = [token for token in results if token]
        self.assertEqual(len(admitted), 4)
        store = ClaimStore(path)
        snapshot = store.snapshot()
        self.assertEqual(len(snapshot), 4)
        self.assertEqual(len({r["owner"] for r in snapshot}), 4)
        accounts = [n for row in snapshot for n in row["resources"] if n.startswith("account:")]
        self.assertEqual(len(set(accounts)), 4)
        for token in admitted:
            self.assertTrue(store.release(token))
        self.assertEqual(store.snapshot(), [])

    def test_pressure_128_simultaneous_holders_and_release_races(self):
        def reserve(index):
            return self.store.acquire(f"worker-{index}", {"web": 1}, {"web": 128})

        with ThreadPoolExecutor(max_workers=16) as pool:
            tokens = [result for result in pool.map(reserve, range(320)) if result]
            self.assertEqual(len(set(tokens)), 128)
            self.assertEqual(len(self.store.snapshot()), 128)
            self.assertTrue(all(pool.map(self.store.renew, tokens)))
            releases = list(pool.map(self.store.release, tokens + tokens))
            self.assertEqual(sum(releases), 128)
        self.assertEqual(self.store.snapshot(), [])
        with closing(sqlite3.connect(self.path)) as db:
            self.assertEqual(db.execute("PRAGMA integrity_check").fetchone()[0], "ok")
            self.assertEqual(db.execute("PRAGMA foreign_key_check").fetchall(), [])
            self.assertEqual(db.execute("SELECT count(*) FROM pools").fetchone()[0], 0)

    def test_partitioned_gateways_and_maintenance_barrier(self):
        # SWG_WEB_FLEET_STRESS=1 exercises a 1,024-slot ledger in temporary
        # storage. All reservations in this test are simulated.
        size = 1024 if os.environ.get("SWG_WEB_FLEET_STRESS") == "1" else 64
        stores = [ClaimStore(self.path) for _ in range(8)]

        def attempt(index):
            gateway = index % len(stores)
            host = f"gateway:{gateway}"
            account = f"account:{index % size}"
            return stores[gateway].acquire(
                f"worker-{index}", {"galaxy": 1, host: 1, account: 1},
                {"galaxy": size, host: size // len(stores), account: 1})

        def finish(item):
            index, token = item
            return stores[(index + 3) % len(stores)].release(token, clean=index % 32 != 0)

        with ThreadPoolExecutor(max_workers=32) as pool:
            tokens = {i: t for i, t in enumerate(pool.map(attempt, range(2 * size))) if t}
            rows = self.store.snapshot()
            self.assertEqual(len(set(tokens.values())), size)
            self.assertEqual(len(rows), size)
            for host in range(len(stores)):
                self.assertEqual(sum(f"gateway:{host}" in r["resources"] for r in rows),
                                 size // len(stores))
            self.assertTrue(all(pool.map(self.store.renew, tokens.values())))
            self.assertTrue(all(pool.map(finish, tokens.items())))
        remaining = ClaimStore(self.path).snapshot()
        self.assertEqual(len(remaining), size // 32)
        self.assertTrue(all(row["state"] == "quarantined" for row in remaining))
        exclusive = {"galaxy": size}
        self.assertIsNone(self.store.acquire("maintenance", exclusive, exclusive))
        for row in remaining:
            self.assertEqual(self.store.recover(row["owner"], reason="Verified cleanup"), 1)
        token = self.store.acquire("maintenance", exclusive, exclusive)
        self.assertTrue(self.store.release(token))
        self.assertEqual(self.store.snapshot(), [])
        with closing(sqlite3.connect(self.path)) as db:
            self.assertEqual(db.execute("PRAGMA integrity_check").fetchone()[0], "ok")
            self.assertEqual(db.execute("PRAGMA foreign_key_check").fetchall(), [])

    def test_recovery_without_auditable_receipt_cannot_unlock(self):
        token = self.store.acquire("orphan", {"scene": 1}, {"scene": 1})
        self.assertTrue(self.store.release(token, clean=False))
        with closing(sqlite3.connect(self.path)) as db:
            db.execute("""CREATE TRIGGER reject_receipt BEFORE INSERT ON recoveries
                          BEGIN SELECT RAISE(ABORT, 'log unavailable'); END""")
        with self.assertRaisesRegex(sqlite3.IntegrityError, "log unavailable"):
            self.store.recover("orphan", reason="Verified reset")
        self.assertIsNone(self.store.acquire("next", {"scene": 1}, {"scene": 1}))
        self.assertEqual(ClaimStore(self.path).snapshot()[0]["state"], "quarantined")


if __name__ == "__main__":
    unittest.main()
