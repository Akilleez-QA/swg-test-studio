"""Synthetic imports only. No game data, filenames or editor runtime required."""

import hashlib
import json
import unittest
from copy import deepcopy

from swg_test_studio.decor_import import import_scene, survey_issues
from swg_test_studio.decor_plan import piece as studio_piece


def piece(key, x, z, **updates):
    row = {
        "key": key,
        "label": key,
        "model": "block",
        "theme": "Test",
        "fixed": False,
        "pose": [x, 0, z, 0],
        "box": [-0.2, 0, -0.2, 0.2, 0.6, 0.2],
    }
    row.update(updates)
    return row


def guide(key, level=0):
    return {
        "key": key,
        "bands": [{"level": level, "bounds": [-8, -8, 8, 8], "runs": [[z, -8, 8] for z in range(-8, 8)]}],
        "access": {"mode": "floor", "reason": "Measured", "locks": [], "areas": []},
    }


def seal(doc):
    body = {k: v for k, v in doc.items() if k != "revision"}
    # Browser exponent and decimal spelling for our two explicit test values.
    text = json.dumps(body, ensure_ascii=False, separators=(",", ":"))
    text = text.replace("1e-07", "1e-7").replace("1e-06", "0.000001")
    doc["revision"] = hashlib.sha256(text.encode("utf-8")).hexdigest()
    return doc


def example():
    furniture = [
        piece("one", -1, 0),
        piece("two", 1, 0),
        piece("solid", 0, 1, fixed=True, model="fixture"),
        piece("desk", 0, -1, model="table"),
        piece("accent", 0, -1, model="cup", pose=[0, 0.6, -1, 0], support="desk"),
    ]
    rooms = [{"key": "a", "title": "West", "items": furniture}, {"key": "b", "title": "East", "items": []}]
    access = {
        "format": "scene-support-1",
        "axes": "XZ",
        "unit": "m",
        "step": 0.25,
        "origin": [0, 0],
        "sourceSha256": "a" * 64,
        "pending": [],
        "sites": [{"key": "home", "rooms": [guide("b"), guide("a")]}],
    }
    stops = [
        {
            "site": "home",
            "title": "Inspect",
            "targets": [{"item": "accent", "room": "a", "name": "Cup", "why": "Check contact."}],
        }
    ]
    return seal(
        {
            "format": "scene-3",
            "title": "A house · 測試",
            "sites": [{"key": "home", "title": "House", "rooms": rooms}],
            "guide": access,
            "stops": stops,
        }
    )


def draft(doc, moves=None, extra=None):
    return {
        "format": "placement-proposal-3",
        "revision": doc["revision"],
        "changes": moves or [],
        "additions": extra or [],
    }


def move(item, after):
    return {"building": "home", "room": "a", "key": item["key"], "before": item["pose"][:], "after": after}


def add(x, z, *, y=0, template="one"):
    return {"building": "home", "room": "b", "template": template, "after": [x, y, z, 90]}


class ImportTest(unittest.TestCase):
    def setUp(self):
        self.doc = example()
        self.items = self.doc["sites"][0]["rooms"][0]["items"]
        self.east, self.west = self.doc["guide"]["sites"][0]["rooms"]

    def test_rooms_guards_and_independence(self):
        old = deepcopy(self.doc)
        a, b = import_scene(self.doc)
        self.assertEqual([(p["site"], p["room"]) for p in (a, b)], [("home", "a"), ("home", "b")])
        self.assertEqual(b["outline"], [[-2, -2], [2, -2], [2, 2], [-2, 2]])
        self.assertEqual(b["items"], [])
        self.assertEqual([o["fixed"] for o in a["items"]], [False, False, True, True, True])
        self.assertEqual(a["items"][-1]["support"], "desk")
        self.assertTrue(all(i["pose"] == i["original"] and not i["template"] for i in a["items"]))
        self.assertEqual(survey_issues(a), [])
        a["items"][0]["pose"][0] = 22
        a["items"][1]["box"][0] = -9
        a["survey"]["bands"][0]["runs"].pop()
        self.assertEqual(a["items"][0]["original"][0], -1)
        self.assertEqual(self.doc, old)

    def test_compact_revision_and_heading_seam(self):
        self.items[0]["pose"] = [-1, 0, 1e-6, 180.000005]
        self.east["access"].update(
            mode="routes",
            areas=[{"name": "Walkway", "bounds": [-1, -1, 1, 1], "pad": 0, "clearance": 0, "epsilon": 1e-7}],
        )
        seal(self.doc)
        self.assertEqual(import_scene(self.doc)[0]["items"][0]["original"][3], -179.999995)
        self.doc["title"] = "Edited"
        with self.assertRaisesRegex(ValueError, "revision"):
            import_scene(self.doc)

    def test_swap_then_copy_preserves_source_key_semantics(self):
        a, b = self.items[:2]
        prop = draft(
            self.doc,
            [move(b, [-1, 0, 0, -90]), move(a, [1, 0, 0, 270])],
            [add(1, 1), add(-1, -1, template="desk")],
        )
        baseline = deepcopy((self.doc, prop))
        west, east = import_scene(self.doc, prop)
        self.assertEqual(west["items"][0]["pose"], [1, 0, 0, -90])
        self.assertEqual(west["items"][0]["original"], [-1, 0, 0, 0])
        self.assertEqual([o["model"] for o in east["items"]], ["block", "table"])
        self.assertEqual(len({o["key"] for o in east["items"]}), 2)
        self.assertTrue(
            all(o["template"] == "" and "original" not in o and not o["fixed"] for o in east["items"])
        )
        self.assertEqual((self.doc, prop), baseline)

    def test_duplicate_models_held_objects_and_missing_library_entries(self):
        for key in ("two", "solid", "accent", "missing"):
            with self.subTest(source=key), self.assertRaises(ValueError):
                import_scene(self.doc, draft(self.doc, extra=[add(1, 1, template=key)]))
        for obj in self.items[2:]:
            with self.subTest(item=obj["key"]), self.assertRaisesRegex(ValueError, "protected"):
                import_scene(self.doc, draft(self.doc, [move(obj, [1, obj["pose"][1], 1, 0])]))

    def test_stale_redundant_misplaced_or_impossible_edits(self):
        first = self.items[0]
        valid = move(first, [-1, 0, 1, 0])
        invalid = [
            draft(self.doc),
            draft(self.doc, [valid, valid]),
            dict(draft(self.doc, [valid]), revision="f" * 64),
            draft(self.doc, [dict(valid, before=[0] * 4)]),
            draft(self.doc, [dict(valid, room="b")]),
            draft(self.doc, [dict(valid, building="elsewhere")]),
            draft(self.doc, extra=[add(0, 0), add(0, 0)]),
            draft(self.doc, extra=[add(0, 0, y=0.001)]),
            draft(self.doc, extra=[dict(add(0, 0), after=[0, 0, 0, 45])]),
        ]
        for pose in (
            [-1, 0, 0, 0],
            [-1, 0, 0, 360],
            [1, 0, 0, 0],
            [0, 0, 1, 0],
            [-2, 0, 0, 0],
            [-1, 0.1, 0, 0],
            [-1, 0, 0, 45],
            [True, 0, 0, 0],
        ):
            invalid.append(draft(self.doc, [move(first, pose)]))
        for index, proposal in enumerate(invalid):
            with self.subTest(case=index), self.assertRaises(ValueError):
                import_scene(self.doc, proposal)

    def test_no_guide_no_tiles_and_restricted_levels(self):
        plain = deepcopy(self.doc)
        plain.pop("guide")
        a, b = import_scene(seal(plain))
        self.assertNotIn("survey", a)
        self.assertEqual(b["outline"], [[-5, -5], [5, -5], [5, 5], [-5, 5]])
        self.assertIn("estimate", a["note"])
        self.assertEqual(survey_issues(a)[0]["severity"], "warning")
        self.assertEqual(survey_issues({"revision": ""}), [])
        self.east.update(status="no-flat-tiles", bands=[])
        self.east["access"]["mode"] = "hold"
        self.west["access"].update(mode="hold", locks=[0])
        a, b = import_scene(seal(self.doc))
        self.assertTrue(all(o["fixed"] for o in a["items"]))
        self.assertEqual(b["survey"]["bands"], [])
        self.assertEqual([survey_issues(p)[0]["severity"] for p in (a, b)], ["warning", "warning"])
        with self.assertRaises(ValueError):
            import_scene(self.doc, draft(self.doc, extra=[add(1, 1)]))

    def test_no_guide_is_inspection_only(self):
        del self.doc["guide"]
        seal(self.doc)
        west, east = import_scene(self.doc)
        self.assertTrue(all(o["fixed"] for o in west["items"]))
        self.assertEqual([i["severity"] for i in survey_issues(west)], ["warning"])
        for proposal in (draft(self.doc, [move(self.items[0], [-1, 0, 1, 0])]), draft(self.doc, extra=[add(0, 0)])):
            with self.subTest(proposal=proposal), self.assertRaisesRegex(ValueError, "guide"):
                import_scene(self.doc, proposal)
        west["items"][0]["pose"][2] = 1
        east["items"].append(piece("new", 0, 0))
        for room, key in ((west, "one"), (east, "new")):
            self.assertEqual([i["keys"] for i in survey_issues(room) if i["severity"] == "error"], [[key]])

    def test_bad_nested_data(self):
        cases = [
            (self.east, "key", "a"),
            (self.east["bands"][0], "bounds", [-9, -8, 8, 8]),
            (self.east["bands"][0], "runs", [[0, -8, 1], [0, 0, 8]]),
            (self.east["access"], "locks", [1]),
            (self.east["access"], "mode", "other"),
            (self.doc["guide"], "origin", [True, 0]),
            (self.doc["guide"], "unit", "cm"),
            (self.items[-1], "support", "missing"),
            (self.items[-1], "support", "solid"),
            (self.items[-1], "pose", [0, 1, -1, 0]),
            (self.items[-1], "pose", [1, 0.6, -1, 0]),
            (self.items[1], "key", "one"),
            (self.items[0], "model", "bad\0model"),
            (self.items[0], "fixed", 0),
            (self.items[0], "pose", [float("nan"), 0, 0, 0]),
            (self.items[0], "box", [0] * 6),
            (self.doc["stops"][0]["targets"][0], "room", "b"),
        ]
        for i, (obj, key, value) in enumerate(cases):
            old = obj[key]
            obj[key] = value
            with self.subTest(case=i), self.assertRaises(ValueError):
                import_scene(seal(self.doc))
            obj[key] = old

    def test_survey_only_looks_at_changed_destinations(self):
        self.west["access"].update(
            mode="routes",
            areas=[{"name": "Door", "bounds": [-0.8, -0.2, 0.8, 0.2], "pad": 0.2, "clearance": 0}],
        )
        west, _ = import_scene(seal(self.doc))
        self.assertEqual(survey_issues(west), [])
        obj = west["items"][0]
        obj["pose"][0] = -1.2
        self.assertEqual(survey_issues(west), [])  # Touching the padded boundary.
        obj["pose"][0] = -1.19
        self.assertEqual(survey_issues(west)[0]["keys"], ["one"])
        obj["pose"][0] = -1.25
        west["survey"]["access"]["areas"][0]["clearance"] = 0.05
        self.assertEqual(survey_issues(west)[0]["severity"], "error")

    def test_coverage_tread_and_route(self):
        band = self.east["bands"][0]
        band["bounds"][2] = 0
        for run in band["runs"]:
            run[2] = 0
        self.east["bands"].append(guide("b", 0.002)["bands"][0])
        seal(self.doc)
        with self.assertRaisesRegex(ValueError, "floor patch"):
            import_scene(self.doc, draft(self.doc, extra=[add(-0.1, 0)]))
        import_scene(self.doc, draft(self.doc, extra=[add(-0.1, 0, y=0.002)]))
        self.east["access"].update(
            mode="routes",
            locks=[0],
            corridors=[{"name": "Walk", "a": [-2, -1], "b": [2, 1], "pad": 0.1, "clearance": 0.3}],
        )
        seal(self.doc)
        with self.assertRaisesRegex(ValueError, "reserved"):
            import_scene(self.doc, draft(self.doc, extra=[add(-1, 1)]))
        with self.assertRaisesRegex(ValueError, "routes"):
            import_scene(self.doc, draft(self.doc, extra=[add(0, 0, y=0.002)]))
        import_scene(self.doc, draft(self.doc, extra=[add(-1, 1, y=0.002)]))

    def test_invalid_saved_surveys(self):
        a = import_scene(self.doc)[0]
        for value in (False, 1e308, -401, float("inf"), float("nan"), None, {}, [], 0.1):
            a["survey"]["bands"][0]["bounds"][0] = value
            with self.subTest(value=value), self.assertRaises(ValueError):
                survey_issues(a)

    def test_original_cannot_borrow_or_enter_a_locked_adjacent_tread(self):
        # The original floor spans the whole room. A slightly higher locked
        # floor also covers its eastern half. The saved pivot is 1 mm below it.
        upper = guide("a", 0.004)["bands"][0]
        upper["bounds"][0] = 0
        for run in upper["runs"]:
            run[1] = 0
        self.west["bands"].append(upper)
        self.west["access"].update(
            mode="routes",
            locks=[0.004],
            areas=[{"name": "Reserved", "bounds": [-2, -2, -1.9, -1.9], "clearance": 0, "pad": 0}],
        )
        self.items[0]["pose"][1] = 0.003
        seal(self.doc)
        move_east = move(self.items[0], [1, 0.003, 1, 0])
        with self.assertRaisesRegex(ValueError, "reserved"):
            import_scene(self.doc, draft(self.doc, [move_east]))
        # Reverse the coverage. An unlocked adjacent band cannot rescue a
        # destination outside the originally measured floor.
        self.west["access"]["locks"] = []
        self.west["bands"][0]["bounds"][2] = 0
        for run in self.west["bands"][0]["runs"]:
            run[2] = 0
        seal(self.doc)
        with self.assertRaisesRegex(ValueError, "floor patch"):
            import_scene(self.doc, draft(self.doc, [move_east]))

    def test_footprint_respects_gaps_and_off_center_yaw(self):
        # The item is inside the bounding box and its origin is on a tile,
        # but its off-axis end reaches into a hole in the guide.
        band = self.east["bands"][0]
        band["runs"][8:9] = [[0, -8, 1], [0, 2, 8]]
        self.items[0]["box"] = [-0.09, 0, -0.1, 0.09, 0.5, 0.48]
        seal(self.doc)
        with self.assertRaisesRegex(ValueError, "floor patch"):
            import_scene(self.doc, draft(self.doc, extra=[add(0, 0)]))
        proposal = draft(self.doc, extra=[dict(add(0, 0), after=[0, 0, 0, -90])])
        import_scene(self.doc, proposal)

    def test_new_studio_bottom_and_raised_support(self):
        _, room = import_scene(self.doc)
        base = piece("base", 0, 0, pose=[0, 0.3, 0, 0], box=[-0.3, -0.3, -0.3, 0.3, 0.5, 0.3])
        top = piece("top", 0, 0, pose=[0, 0.8, 0, 0], support="base")
        room["items"] = [base, top]
        self.assertEqual(survey_issues(room), [])
        base["pose"][1] += 0.01
        self.assertEqual([x["keys"] for x in survey_issues(room)], [["base"], ["top"]])
        base["support"] = "top"
        self.assertEqual(len(survey_issues(room)), 2)

    def _lock_lower_level(self):
        self.east["bands"].append(guide("b", 0.5)["bands"][0])
        self.east["access"].update(
            mode="routes",
            locks=[0],
            areas=[{"name": "Door", "bounds": [-2, -2, -1.9, -1.9], "pad": 0, "clearance": 0}],
        )
        seal(self.doc)

    def test_studio_uses_bottom_even_when_pivot_matches_another_level(self):
        self._lock_lower_level()
        _, room = import_scene(self.doc)
        for floor, offset in ((0, -0.5), (0.5, 0.5)):
            with self.subTest(floor=floor):
                catalog = {"label": "Block", "box": [-0.2, offset, -0.2, 0.2, 1, 0.2]}
                item = studio_piece(catalog, 0, 0, floor)
                self.assertNotIn("editorCopy", item)
                self.assertEqual(item["pose"][1], 0.5 - floor)
                room["items"] = [item]
                if floor == 0:
                    self.assertIn("reserved", survey_issues(room)[0]["message"])
                else:
                    self.assertEqual(survey_issues(room), [])

    def test_proposal_copies_alone_use_exact_editor_pivot_level(self):
        self.items[0]["box"][1] = -0.5
        self._lock_lower_level()
        a, b = import_scene(self.doc, draft(self.doc, extra=[add(0, 0, y=0.5)]))
        self.assertTrue(all("editorCopy" not in o for o in a["items"]))
        copy = b["items"][0]
        self.assertIs(copy["editorCopy"], True)
        self.assertEqual(copy["template"], "")
        self.assertEqual(survey_issues(b), [])
        copy["pose"][1] += 0.000001
        self.assertIn("floor height", survey_issues(b)[0]["message"])
        self.items[0]["box"][1] = 0.5
        seal(self.doc)
        with self.assertRaisesRegex(ValueError, "reserved"):
            import_scene(self.doc, draft(self.doc, extra=[add(0, 0)]))

    def test_degenerate_corridor_and_decimal_clearance(self):
        self.east["access"].update(
            mode="routes", corridors=[{"name": "Door", "a": [0, 0], "b": [0, 0], "pad": 0.1, "clearance": 0.2}]
        )
        seal(self.doc)
        with self.assertRaisesRegex(ValueError, "routes"):
            import_scene(self.doc, draft(self.doc, extra=[add(0.5, 0)]))
        import_scene(self.doc, draft(self.doc, extra=[add(0.500001, 0)]))

    def test_validates_bounds_before_using_them(self):
        plan = import_scene(self.doc)[0]
        access = plan["survey"]["access"]
        access.update(
            mode="routes",
            areas=[{"name": "Reserved", "bounds": [-0.1, -0.1, 0.1, 0.1], "pad": 0, "clearance": 0}],
        )
        for field, value in (
            ("bounds", [False, 0, 1, 1]),
            ("bounds", [-101, 0, 0, 1]),
            ("pad", float("inf")),
            ("epsilon", 1e-6),
            ("clearance", -1),
            ("name", "bad\0name"),
        ):
            old = deepcopy(access)
            access["areas"][0][field] = value
            with self.subTest(field=field), self.assertRaises(ValueError):
                survey_issues(plan)
            access.update(old)

    def test_duplicate_buildings_items_and_untrusted_inserts(self):
        self.doc["sites"].append(deepcopy(self.doc["sites"][0]))
        with self.assertRaises(ValueError):
            import_scene(seal(self.doc))
        self.doc["sites"].pop()
        self.items[1]["key"] = "proposal_1"
        seal(self.doc)
        first = draft(self.doc, extra=[add(0, 0)])
        a, b = import_scene(self.doc, first)
        self.assertEqual(b["items"][0]["key"], "proposal_2")
        self.assertIsNot(a["items"][0]["box"], b["items"][0]["box"])
        first["additions"][0]["fixed"] = True
        with self.assertRaises(ValueError):
            import_scene(self.doc, first)
