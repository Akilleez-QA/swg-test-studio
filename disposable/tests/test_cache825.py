"""Synthetic request expansion only, with no connection to a queue or client."""
import json
import unittest

from cache825 import requirements


class CacheRequests(unittest.TestCase):
    def test_creation_and_exchange_reconstruct_single_bound_route(self):
        for route, recipe, stem, center in (
            ("Imperial", "cache68imperial", "quest/legacy_button_", [-304, -6940]),
            ("Rebel", "cache68rebel", "quest/legacy_button_reb_", [-260, -6930]),
        ):
            with self.subTest(route=route):
                case = "Synthetic-" + route
                plan = requirements(case, {}, route=route)
                for spec in ({"tester": "W7"}, {"tester": "W7", "recipe": recipe},
                             {"route": route}, json.loads(json.dumps(plan))):
                    self.assertEqual(requirements(case, spec, route=route), plan)
                self.assertEqual((plan["tickets"], plan["actors"], plan["scene"]),
                                 (["SWG-68"], 1, "tatooine"))
                self.assertIs(plan["ordinary"], True)
                self.assertIs(plan["fresh"], True)
                setup, proof = plan["setup"], plan["proof"]
                self.assertIsNone(setup["profession"])
                self.assertEqual(setup["spawn"]["arrival_xz"], center)
                self.assertEqual(setup["spawn"]["arrival_radius_m"], 20)
                self.assertIs(setup["spawn"]["outside_arrival"], True)
                self.assertEqual(setup["journal"]["completed"], stem + "valarian")
                self.assertEqual(setup["journal"]["normal_grant"], stem + "darklighter")
                self.assertEqual(proof["abandon"]["quest"], stem + "darklighter")
                self.assertEqual(proof["reply"]["directed_chat"], "s_20")

    def test_only_first_terminal_changes_and_played_time_is_after_it(self):
        p = requirements("Synthetic", {}, route="Imperial")["proof"]
        launch, retained = p["launch_masks"], p["retained"]
        terminal = 1 << p["terminal"]["task"]
        self.assertEqual(terminal, 1 << 8)
        self.assertEqual(launch["active"], sum(1 << n for n in (3, 8, 9, 10, 11, 12)))
        self.assertEqual(launch["done"], 7)
        self.assertEqual(retained["active"], launch["active"] - terminal)
        self.assertEqual(retained["done"], launch["done"] + terminal)
        self.assertEqual(retained["unfinished_terminals"], [9, 10, 11, 12])
        self.assertTrue(p["played_time"]["start_after_progress"])
        self.assertEqual(p["played_time"]["minimum_delta_s"], 901)
        self.assertEqual(p["played_time"]["play3_minimum_delta_s"], 930)
        self.assertEqual(p["pending"], ["old_saved_callback"])

    def test_no_substitution_or_premature_verdict(self):
        for spec in (
            {"case": "Other"}, {"tester": "W1"}, {"route": "Rebel"},
            {"recipe": "cache68rebel"}, {"tickets": ["SWG-68", "SWG-77"]},
            {"actors": 2}, {"actors": True}, {"slot": "eta"}, {"fresh": False},
            {"setup": {"faction": "Imperial"}}, {"setup": {"level": 90}},
            {"setup": {"journal": {"completed": "quest/legacy_button_valarian_v2"}}},
            {"setup": {"journal": {"grant_count": 2}}},
            {"setup": {"spawn": {"outside_arrival": False}}},
            {"proof": {"launch": ["s_43"]}}, {"proof": {"terminal": {"task": 9}}},
            {"proof": {"retained": {"unfinished_terminals": [9, 10, 11]}}},
            {"proof": {"played_time": {"minimum_delta_s": 900}}},
            {"proof": {"played_time": {"play3_minimum_delta_s": 901}}},
            {"proof": {"played_time": {"wall_clock": True}}},
            {"proof": {"abandon": {"quest": "quest/legacy_button_reb_darklighter"}}},
            {"proof": {"reply": {"directed_chat": "s_41"}}},
            {"proof": {"pending": []}}, {"measured": True},
        ):
            with self.subTest(spec=spec), self.assertRaises(ValueError):
                requirements("Synthetic", spec, route="Imperial")

    def test_no_default_or_combined_route_and_no_request_aliasing(self):
        for route in (None, "", "imperial", "both", ["Imperial", "Rebel"]):
            with self.subTest(route=route), self.assertRaises(ValueError):
                requirements("Synthetic", {}, route=route)
        first = requirements("Synthetic", {}, route="Rebel")
        first["proof"]["launch"].clear()
        self.assertEqual(requirements("Synthetic", {}, route="Rebel")["proof"]["launch"][0], "s_41")


if __name__ == "__main__":
    unittest.main()
