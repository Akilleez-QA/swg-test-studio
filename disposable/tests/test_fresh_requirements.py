"""Synthetic C766 requests. No board, provisioning, identity or client."""
import json
import unittest

from fresh_requirements import requirements

MEDIC = "Controller-P03-727"
JEDI = "Controller-P02-89"
PALACE = "Controller-P01-77"
SCOUT = "W3-1002-scout"


class FreshRequirements(unittest.TestCase):
    def reject(self, case, *requests):
        for spec in requests:
            with self.subTest(spec=spec), self.assertRaises(ValueError):
                requirements(case, spec)

    def test_ordinary_single_actor_and_explicit_tester(self):
        for case, tester in ((MEDIC, "W3"), (JEDI, "W2"), (PALACE, "W8"), (SCOUT, "W7")):
            with self.subTest(case=case):
                plan = requirements(case, {})
                self.assertEqual((plan["case"], plan["scope"], plan["tester"]), (case, "C766AUTO", tester))
                self.assertEqual((plan["actors"], plan["scene"], plan["proof"]["count"]), (1, "tatooine", 1))
                self.assertIs(plan["ordinary"], True)
                self.assertIs(plan["fresh"], True)
                signed = json.loads(json.dumps(plan))
                self.assertEqual(requirements(case, signed), plan)
                other = "W7" if tester != "W7" else "W3"
                self.assertEqual(requirements(case, {"tester": other}), dict(plan, tester=other))
                self.reject(case, {"actors": True}, {"actors": 1.0}, {"actors": 2},
                            {"ordinary": 1}, {"fresh": False}, {"slot": "beta"},
                            {"profile": {}}, {"actor": "123"}, {"tester": "W1"},
                            {"scene": "naboo"}, {"proof": {"count": 2}})

    def test_fixed_recipes(self):
        for case, recipe in [(MEDIC, "medic727"), (JEDI, "jedi89"),
                             (PALACE, "palace77"), (SCOUT, "scout1002")]:
            self.assertEqual(requirements(case, {"recipe": recipe}), requirements(case, {}))
            self.reject(case, {"recipe": "other"}, {"recipe": recipe + "|W1"})

    def test_rank_one_shared_conversion(self):
        plan = requirements(MEDIC, {"setup": {"profession": "medic_1a", "level": 26}})
        s, p = plan["setup"], plan["proof"]
        self.assertEqual(plan["tickets"], ["SWG-727", "SWG-931"])
        self.assertEqual(s["cumulative_combat_xp"], 446500)
        self.assertEqual(s["expertise"], [f"expertise_me_{name}_{i}" for name, n in (
            ("hot_duration", 4), ("heal_damage", 4), ("enhance_duration", 3),
            ("enhancement_specialist", 1), ("reckless_stimulation", 1)) for i in range(1, n+1)])
        self.assertEqual(s["pools"]["action_deficit"] - p["action_delta"], 200)
        self.assertEqual((s["pools"]["health_regen"], s["pools"]["action_regen"]), (0, 0))
        self.assertEqual((p["rank"], p["command"], p["health_delta"], p["action_delta"]),
                         (1, "me_reckless_stimulation_1", -1100, 1000))
        self.reject(MEDIC, {"setup": {"expertise": s["expertise"][::-1]}},
                    {"setup": {"pools": {"action_deficit": 1000}}},
                    {"proof": {"rank": True}}, {"proof": {"command": "me_reckless_stimulation_2"}})

    def test_same_hostile_is_not_a_second_player_or_threat_proof(self):
        plan = requirements(JEDI, {})
        self.assertEqual(plan["tickets"], ["SWG-89", "SWG-90"])
        self.assertEqual(plan["setup"]["npc"]["count"], 1)
        self.assertEqual(plan["setup"]["commands"], ["fs_dm_1", "fs_flurry_1"])
        self.assertEqual(plan["proof"]["windows"], [
            ["fs_flurry_1", 0, 0, 0], ["fs_dm_1", 2, 2, 1], ["fs_flurry_1", 2, 2, 1]])
        self.assertIn("critical_interval", plan["proof"]["per_roll"])
        self.assertIn("pre_multiplier_damage", plan["proof"]["per_hit"])
        self.assertEqual(len(plan["proof"]["pending"]), 2)
        self.reject(JEDI, {"setup": {"npc": {"count": 2}}}, {"proof": {"same_weapon": False}},
                    {"proof": {"windows": plan["proof"]["windows"][1:]}}, {"proof": {"pending": []}}, {"proof": {"action": "fs_saber_reflect"}})

    def test_exterior_and_six_real_passages(self):
        plan = requirements(PALACE, {})
        self.assertIsNone(plan["setup"]["profession"])
        self.assertEqual(plan["setup"]["spawn"]["parent"], "0")
        self.assertNotIn("level", plan["setup"])
        passages = plan["proof"]["required_passages"]
        self.assertEqual([r["cell"] for r in passages], [2, 16, 22, 36, 19, 34])
        self.reject(PALACE, {"setup": {"spawn": {"parent": "1177467"}}},
                    {"setup": {"eligibility": {"space_access_jabba": 0}}},
                    {"proof": {"required_passages": passages[::-1]}},
                    {"proof": {"required_passages": [{}] * 6}})

    def test_gloves_only_and_independent_instances(self):
        plan = requirements(SCOUT, {})
        self.assertEqual(plan["setup"]["item"]["key"], "armor_scouttrooper_gloves_camo_04_01")
        self.assertEqual(plan["proof"]["confirmed_responses"], 1)
        plan["proof"]["regular_slots"].append("other")
        self.assertEqual(requirements(SCOUT, {})["proof"]["regular_slots"], ["gloves"])
        self.reject(SCOUT, plan, {"proof": {"cancel": True}}, {"setup": {"pvp_type": 2}},
                    {"setup": {"item": {"quantity": 2}}})

    def test_reject_separate_observations_and_untyped_fields(self):
        for case in ("Controller-P03-90", "Controller-P06-931", "unknown", None, []):
            self.reject(case, {})
        self.reject(MEDIC, None, [], {"tickets": ["SWG-727"]}, {"setup": {"grant": True}},
                    {"case": JEDI}, {"scope": "C741POOL"}, {"setup": {"level": 26.0}})
