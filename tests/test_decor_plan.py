import copy
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from swg_test_studio import decor_examples as examples
from swg_test_studio import decor_plan as plan


class Plans(unittest.TestCase):
    def setUp(self):
        self.room = examples.example()

    def test_book(self):
        second = plan.blank(room="workshop")
        draft = plan.Draft([self.room, second])
        with TemporaryDirectory() as folder:
            target = Path(folder, "test.json")
            plan.write_data(target, draft.document())
            with self.assertRaises(FileExistsError):
                plan.write_data(target, second)
            loaded = plan.rooms(plan.read_data(target))
            self.assertEqual(loaded, [self.room, second])
            self.assertEqual(plan.digest(loaded[0]), plan.digest(self.room))
            self.assertEqual(plan.report(loaded[0])["errors"], 0)
            with self.assertRaisesRegex(ValueError, "Repeated"):
                plan.rooms({"format": plan.BOOK, "rooms": [second, second]})

    def test_group_retains_original_precision_and_input_is_detached(self):
        self.room["items"][4]["pose"][1] = .00016981
        before = copy.deepcopy(self.room)
        draft = plan.Draft([self.room])
        target = list(draft.plan["items"][0]["pose"])
        draft.edit(lambda p: plan.relocate(p, "p1", target, group=True))
        self.assertFalse(draft.past)
        target[0] += .5
        draft.edit(lambda p: plan.relocate(p, "p1", target, group=True))
        self.assertEqual(draft.plan["items"][4]["pose"][1:], before["items"][4]["pose"][1:])
        self.assertEqual(self.room, before)
        draft.undo()
        self.assertFalse(draft.dirty)
        draft.plan["items"][0]["label"] = "New name"
        self.assertEqual(self.room, before)

    def test_editor_only_copy_needs_source_room(self):
        item = copy.deepcopy(self.room["items"][0])
        item["original"] = item["pose"][:]
        target = plan.blank()
        with self.assertRaisesRegex(ValueError, "surveyed room"):
            plan.insert(target, [item])
        self.assertEqual(target["items"], [])

    def test_bad_json(self):
        with TemporaryDirectory() as folder:
            target = Path(folder, "bad")
            for data in ('{"a":0, "a":1}', '{"x":NaN}', '{"x":Infinity}', "[" * 5000):
                target.write_text(data, encoding="utf-8")
                with self.assertRaises(ValueError):
                    plan.read_data(target)

    def test_loaded_values(self):
        changes = [("key", "*"), ("template", "object/../a.iff"), ("pose", [0, 1, 2, float("nan")]),
                   ("pose", [True, 1, 2, 3]), ("label", "\r"), ("fixed", 1), ("box", [0] * 6),
                   ("script", "bad")]
        for name, value in changes:
            with self.subTest(name=name):
                bad = copy.deepcopy(self.room)
                bad["items"][0][name] = value
                with self.assertRaises(ValueError):
                    plan.validate(bad)
        self.room["items"].append(self.room["items"][0])
        with self.assertRaises(ValueError):
            plan.validate(self.room)

    def test_relocate_undo(self):
        draft = plan.Draft([self.room])
        draft.selected = "p1"
        draft.edit(lambda p: plan.relocate(p, "p1", [0, 0, 0, 90], group=True))
        self.assertEqual(plan.find(draft.plan, "p2")["pose"], [.1, .78, .42, 90])
        self.assertTrue(draft.dirty)
        draft.undo()
        self.assertFalse(draft.dirty)
        draft.undo(redo=True)
        draft.mark_saved()
        self.assertFalse(draft.dirty)
        draft.undo()
        self.assertTrue(draft.dirty)

    def test_locked_edit_atomic(self):
        self.room["items"][1]["fixed"] = True
        draft = plan.Draft([self.room])
        with self.assertRaises(ValueError):
            draft.edit(lambda p: plan.relocate(p, "p1", [0, 0, 0, 90], group=True))
        self.assertFalse(draft.dirty)
        self.assertFalse(draft.past)

    def test_box_pivot_and_provenance(self):
        row = {"template": "object/tangible/loot/study.iff", "key": "variant_a", "label": "Study",
               "box": [-.4, -.2, 0, .45, .2, .22], "flags": "scripted"}
        p = plan.piece(row, 0, 1, .35)
        self.assertAlmostEqual(p["pose"][1], .55)
        self.assertEqual(p["variant"], "variant_a")
        row["box"] = None
        self.assertTrue(plan.piece(row, 0, 1, .35)["approximate"])

    def test_insert_support(self):
        p = plan.blank()
        keys = plan.insert(p, self.room["items"][:3])
        self.assertEqual(p["items"][1]["support"], keys)
        with self.assertRaises(ValueError):
            plan.insert(p, self.room["items"][1:3])
        self.assertEqual(len(p["items"]), 3)

    def test_multiple_rooms_undo(self):
        draft = plan.Draft([self.room, plan.blank(room="r2")])
        draft.edit(lambda p: plan.relocate(p, "p1", [-1, 0, 0, 0]))
        draft.index = 1
        draft.edit(lambda p: plan.insert(p, self.room["items"][:3]))
        draft.undo()
        self.assertEqual(draft.index, 1)
        draft.undo()
        self.assertEqual(draft.index, 0)
        self.assertFalse(draft.dirty)
