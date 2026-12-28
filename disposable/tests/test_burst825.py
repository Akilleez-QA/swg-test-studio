"""Synthetic recipe, input, capacity and identity checks only."""
from copy import deepcopy
from unittest import TestCase

import burst825 as b
import fresh_capacity as c
from swg_test_studio.pull_board import fingerprint, sha

CASE = "synthetic-original-400"
ATTEMPT = "7" * 32


class Burst(TestCase):
    def setUp(self):
        self.plan = b.requirements(CASE, {})
        self.policy = b.interaction(CASE, self.plan, b.SOURCE_SHA)

    def test_proof_is_one_pair_with_two_necessary_casts(self):
        p = self.plan
        self.assertEqual(p["tickets"], ["SWG-400"])
        self.assertEqual(p["actors"], 2)
        self.assertEqual(p["setup"]["roles"]["partner"]["commands"], [])
        self.assertEqual(p["proof"]["action"], "me_hot_ae_1")
        self.assertEqual(p["proof"]["count"], 1)
        inside, outside = p["proof"]["windows"]
        self.assertEqual(inside["recipients"], ["actor", "partner"])
        self.assertEqual(outside["recipients"], ["actor"])
        self.assertEqual(outside["exclude_through_end"], ["partner"])
        self.assertEqual(self.policy["owners"], {"actor":"W2", "partner":"W2"})
        self.assertEqual(self.policy["proof_sha"], fingerprint(p["proof"]))
        self.assertEqual(p, b.requirements(CASE, {"setup":{"roles":{"actor":{"level":34}}}}))
        other = b.requirements(CASE, {"tester":"W3"})
        self.assertEqual(set(b.interaction(CASE, other, b.SOURCE_SHA)["owners"].values()), {"W3"})

    def test_reject_extra_scope_mixed_roles_or_replay(self):
        rows = self.plan["proof"]["windows"]
        for bad in ({"case":"different"}, {"tester":"W1"}, {"actors":1}, {"actors":2.0},
                    {"scope":"other"}, {"tickets":["SWG-400","SWG-930"]},
                    {"setup":{"roles":{"partner":{"commands":["me_hot_1"]}}}},
                    {"setup":{"roles":{"actor":{"expertise":["expertise_me_hot_duration_1"]}}}},
                    {"proof":{"per_cast":["applied"]}}, {"proof":{"distinct_window_arms":False}},
                    {"proof":{"action":"me_hot_1"}}, {"proof":{"rank":True}},
                    {"proof":{"windows":rows[:1]}}, {"proof":{"windows":rows[::-1]}},
                    {"proof":{"windows":rows + rows[:1]}}, {"proof":{"selected":"actor"}},
                    {"proof":{"repeat_on_failure":True}}, {"private_path":"unused"}):
            with self.subTest(input=bad):
                self.assertRaises(ValueError, b.requirements, CASE, bad)
        self.assertRaises(ValueError, b.interaction, CASE, {}, b.SOURCE_SHA)
        self.assertRaises(ValueError, b.interaction, "other", self.plan, b.SOURCE_SHA)
        self.assertRaises(ValueError, b.interaction, CASE, self.plan, sha(b"unrelated"))

    def test_atomic_slots_and_joint_recheck(self):
        p, policy = self.plan, self.policy
        for free, locked in ((1, ()), (2, c.SLOTS[:-1])):
            self.assertRaises(ValueError, c.reserve, p, free, locked, interaction=policy)
        slots = c.reserve(p, 2, ["slot:qa01","qa03"], interaction=policy)
        self.assertEqual(slots, {"actor":"qa02", "partner":"qa04"})
        births, commitments = {}, {}
        for role, slot in slots.items():
            birth = dict(attempt=ATTEMPT, slot=slot, status="created", roster_confirmed=True,
                         actor="actor_"+fingerprint(["actor",role]),
                         account="account_"+fingerprint(["account",role]),
                         profile=fingerprint(["profile",role]), created_ms=1800000000000,
                         creation_receipt_sha=fingerprint(["birth",role]))
            commitments[role] = c.bind(p, slots, role, "W2", ATTEMPT, birth,
                                       births.values(), interaction=policy)
            births[role] = birth
        self.assertTrue(c.ready(p, slots, ATTEMPT, births, commitments, interaction=policy))
        for k in ("account","actor","profile","creation_receipt_sha"):
            both = deepcopy(births)
            both["partner"][k] = both["actor"][k]
            self.assertRaises(ValueError, c.ready, p, slots, ATTEMPT, both, commitments,
                              interaction=policy)
        changed = deepcopy(p)
        changed["proof"]["selected"] = "actor"
        self.assertRaises(ValueError, c.reserve, changed, 2, [], interaction=policy)
