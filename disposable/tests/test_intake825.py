"""Two synthetic original documents, one private temporary rehearsal board."""
from concurrent.futures import ThreadPoolExecutor
from copy import deepcopy
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

import intake825 as i
from swg_test_studio.pull_board import sha, transaction
from swg_test_studio.pull_rehearsal import Sandbox


class Intake(TestCase):
    def setUp(self):
        temp = self.enterContext(TemporaryDirectory())
        self.s = s = Sandbox(Path(temp), online=getattr(self, 'online', False))
        self.w1 = (s.root, "W1", s.keys / "W1")
        self.w7 = (s.root, "W7", s.keys / "W7")
        # Substitute the synthetic document pins on both sides. Real file
        # comparison, enrollment validation, transactions and audit stay intact.
        sources = {}
        for case, (relative, _) in i.SOURCES.items():
            path = s.root.parent / relative
            path.parent.mkdir(parents=True)
            data = ("Rehearsal only " + case).encode()
            path.write_bytes(data)
            sources[case] = (relative, sha(data))
        self.enterContext(patch.object(i, "SOURCES", sources))
        self.enterContext(patch.object(i.burst825, "SOURCE_SHA", self.digest(i.BURST)))
        cache = i.cache825._cache

        def exercise(route):
            result = cache(route)
            result["proof"]["sha256"] = self.digest(i.CACHE)
            return result

        self.enterContext(patch.object(i.cache825, "_cache", exercise))
        with transaction(*self.w1) as (_, state):
            state["fresh766"] = {"Controller-P03-727": dict(status="collected", history=[1])}
            state["holds"]["W3-existing"] = dict(world=False, locks=["slot:beta"])
            self.unchanged = {k: deepcopy(state[k]) for k in ("jobs", "fresh766", "holds", "members")}

    def digest(self, case):
        return i.SOURCES[case][1]

    def submit(self, case):
        return i.request(self.w1, case, self.digest(case))

    def test_original_sources_and_no_admission(self):
        burst, cache = map(self.submit, (i.BURST, i.CACHE))
        self.assertEqual(burst["recipes"], ["burst400"])
        self.assertEqual(cache["recipes"], ["cache68imperial", "cache68rebel"])
        with transaction(*self.w1) as (_, state):
            for key, before in self.unchanged.items():
                self.assertEqual(state[key], before)
            rows = state["fresh825"]
            self.assertEqual(set(rows), {i.BURST, i.CACHE})
            for row in rows.values():
                self.assertEqual(i.requested(self.s.root, state, row), row)
                self.assertEqual(row["stage"], "awaiting-support")
                self.assertFalse(set(row) & {"version", "attempt", "parent", "locks",
                                             "birth", "bindings", "deployment", "driver_owner"})
            (pair,) = rows[i.BURST]["sequence"]
            self.assertEqual(pair["interaction"]["owners"], {"actor": "W2", "partner": "W2"})
            self.assertEqual(pair["spec"]["actors"], 2)
            self.assertEqual(len(pair["spec"]["proof"]["windows"]), 2)
            first, second = rows[i.CACHE]["sequence"]
            self.assertIsNone(first["after"])
            self.assertEqual(second["after"], first["spec"]["recipe"])
            self.assertEqual([(x["spec"]["tester"], x["spec"]["actors"], x["spec"]["route"])
                              for x in (first, second)], [("W7", 1, "Imperial"), ("W7", 1, "Rebel")])
            self.assertEqual(i.q.pull.active(state), [])
        self.assertEqual(i.q.status(self.w1), [{"status": "collected"}])

    def test_concurrent_idempotence_one_audit_record(self):
        with ThreadPoolExecutor(max_workers=3) as pool:
            results = list(pool.map(self.submit, [i.CACHE] * 3))
        self.assertEqual(len({result["request_sha"] for result in results}), 1)
        with transaction(*self.w1) as (con, _):
            self.assertEqual(con.execute(
                "SELECT actor,job FROM audit WHERE action='fresh825-request'").fetchall(),
                [("W1", i.CACHE)])

    def test_staff_selector_source_and_capability(self):
        for ctx, case, pin in ((self.w7, i.CACHE, self.digest(i.CACHE)),
                               ((self.s.root, "W1", self.w7[-1]), i.CACHE, self.digest(i.CACHE)),
                               (self.w1, i.CACHE, self.digest(i.BURST)),
                               (self.w1, "Controller-P09-680", self.digest(i.CACHE))):
            self.assertRaises(ValueError, i.request, ctx, case, pin)
        with transaction(*self.w1) as (_, state):
            state["members"]["W7"]["capabilities"] = ["offline"]
        self.assertRaises(ValueError, self.submit, i.CACHE)
        with transaction(*self.w1) as (_, state):
            self.assertNotIn("fresh825", state)

    def test_registered_alias_earlier_request_and_collision(self):
        with transaction(*self.w1) as (_, state):
            state["jobs"]["W5-p09_400"] = dict(status="blocked", case="p09-400")
            state["fresh766"][i.CACHE] = dict(status="collected", history=[2])
        for case in i.SOURCES:
            self.assertRaises(ValueError, self.submit, case)
        with transaction(*self.w1) as (_, state):
            del state["jobs"]["W5-p09_400"]
            state["jobs"]["W5-other"] = dict(status="archived",
                                             source=dict(sha256=self.digest(i.BURST)))
            self.assertEqual(state["fresh766"][i.CACHE]["history"], [2])
        self.assertRaises(ValueError, self.submit, i.BURST)

    def test_no_replacement_after_content_or_sequence_change(self):
        self.submit(i.BURST)
        self.submit(i.CACHE)
        (self.s.root.parent / i.SOURCES[i.BURST][0]).write_text("different input")
        self.assertRaises(ValueError, self.submit, i.BURST)
        with transaction(*self.w1) as (_, state):
            state["fresh825"][i.CACHE]["sequence"][1]["after"] = None
        self.assertRaises(ValueError, self.submit, i.CACHE)
        with transaction(*self.w1) as (_, state):
            self.assertIsNone(state["fresh825"][i.CACHE]["sequence"][1]["after"])
