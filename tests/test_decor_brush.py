import copy
import unittest

from swg_test_studio import decor_brush as brush
from swg_test_studio import decor_plan as model


def part(key, x, y, z, yaw=0, **extra):
    pose = [x, y, z, yaw]
    return {"key": key, "label": key, "template": "object/demo.iff", "fixed": False,
            "pose": pose, "box": [-0.2, 0, -0.2, 0.2, 1, 0.2], "original": pose[:], **extra}


def workshop():
    room = model.blank(width=40, depth=40)
    room['revision'] = 'a' * 64
    room["items"] = [
        part("stand", 1, 0, 1, 15),
        part("board", 1, 1, 1, 15, support="stand"),
        part("vase", 1, 2, 1, 20, support="board", group="Shelf"),
        part("lamp", 1, 2, 1, 30, support="board"),
        part("tool", 2, 0, 1, 35, group="Shelf"),
        part("d1", 4, 0, 4, group="Shelf copy 1"),
    ]
    return room


def row(name, bounds, quantity=1):
    return {"label": name, "box": bounds, "quantity": quantity, "template": "object/test.iff"}


class StampTests(unittest.TestCase):
    def test_named_group_pivots_and_dependencies_at_each_turn(self):
        plan = workshop()
        old = copy.deepcopy(plan["items"])
        key = brush.stamp(plan, "vase", group=True, count=3, columns=2, dx=3, dz=4, turn=90)
        copies = plan["items"][len(old):]
        self.assertEqual(key, copies[0]["key"])
        self.assertEqual(key, "d2")
        self.assertEqual(len(copies), 12)
        groups = set()
        for n, (pivot, tool) in enumerate((
            ([4, 2, 1, 110], [4, 0, 0, 125]),
            ([7, 2, 1, -160], [6, 0, 1, -145]),
            ([4, 2, 5, -70], [4, 0, 6, -55]),
        )):
            block = {p["label"]: p for p in copies[n * 4:n * 4 + 4]}
            self.assertEqual(set(block), {"vase", "board", "stand", "tool"})
            self.assertEqual(block["vase"]["pose"], pivot)
            self.assertEqual(block["tool"]["pose"], tool)
            self.assertEqual(block["vase"]["support"], block["board"]["key"])
            self.assertEqual(block["board"]["support"], block["stand"]["key"])
            self.assertEqual(len({p["group"] for p in block.values()}), 1)
            groups.add(block["stand"]["group"])
        self.assertEqual(len(groups), 3)
        self.assertFalse(groups.intersection({"Shelf", "Shelf copy 1"}))
        self.assertTrue(all("original" not in p for p in copies))
        copies[0]["box"][0] = -0.4
        self.assertEqual(copies[4]["box"][0], -0.2)
        self.assertEqual(plan["items"][:len(old)], old)
        model.validate(plan)

    def test_selected_table_includes_the_whole_stack(self):
        plan = workshop()
        brush.stamp(plan, "stand")
        copies = plan["items"][6:]
        self.assertEqual([p["label"] for p in copies], ["stand", "board", "vase", "lamp"])
        self.assertEqual(copies[3]["support"], copies[1]["key"])

    def test_child_alone_brings_ancestors_but_no_siblings(self):
        plan = workshop()
        key = brush.stamp(plan, "vase", dx=-2)
        self.assertEqual(model.find(plan, key)["pose"], [-1, 2, 1, 20])
        self.assertEqual([p["label"] for p in plan["items"][6:]], ["vase", "stand", "board"])

    def test_unnamed_group_does_not_collect_unrelated_pieces(self):
        plan = model.blank()
        plan["revision"] = "b" * 64
        plan["items"] = [part("anchor", 0, 0.123456789, 0), part("neighbor", 3, 0, 2)]
        key = brush.stamp(plan, "anchor", group=True)
        self.assertEqual(len(plan["items"]), 3)
        self.assertEqual(model.find(plan, key)["pose"], [1, 0.123456789, 0, 0])

    def test_turn_preserves_off_center_anchor_and_box(self):
        plan = model.blank()
        plan["revision"] = "c" * 64
        fixture = part("fixture", 0.12345678, -0.0075012, 1.02345678)
        fixture["box"] = [-0.06, 0.0075, 0.1, 1, 0.33, 0.2]
        plan["items"].append(fixture)
        key = brush.stamp(plan, "fixture", dx=1, turn=-90)
        result = model.find(plan, key)
        self.assertEqual(result["pose"], [fixture["pose"][0]+1, -0.0075012, 1.02345678, -90])
        self.assertEqual(result["box"], fixture["box"])

    def test_freeze_missing_support_and_cycles_are_atomic(self):
        for change in ({"fixed": True}, {"support": "missing"}, {"support": "vase"}):
            plan = workshop()
            plan["items"][0].update(change)
            old = copy.deepcopy(plan)
            with self.subTest(change=change), self.assertRaises(ValueError):
                brush.stamp(plan, "vase")
            self.assertEqual(plan, old)

    def test_late_failure_capacity_and_bad_input_do_not_add_anything(self):
        plan = workshop()
        old = copy.deepcopy(plan)
        for options in ({"count": 2, "columns": 2, "dx": 60}, {"dx": float("nan")},
                        {"count": 250}, {"count": False}, {"columns": 0}, {"group": 1},
                        {"turn": float("inf")}, {"dz": None}):
            with self.subTest(options=options), self.assertRaises(ValueError):
                brush.stamp(plan, "vase", **options)
            self.assertEqual(plan, old)


class ArrangeTests(unittest.TestCase):
    def test_mixed_row_sizes_pivots_quantity_and_bottom_alignment(self):
        plan = model.blank(width=20, depth=20, floor=-2)
        rows = [row("box", [-1, -0.1, -1, 1, 0.4, 1], 2),
                row("shelf", [0, 0.3, 0, 4, 0.9, 1]),
                row("bin", [-1, 0, 0, 0, 1, 2])]
        rows[0].update({"support": "old", "group": "previous", "model": "demo"})
        original = copy.deepcopy(rows)
        key = brush.arrange(plan, rows, x=-2, z=1, columns=2, gap=0.25)
        self.assertEqual(key, plan["items"][0]["key"])
        self.assertEqual([p["label"] for p in plan["items"]], ["box", "box", "shelf", "bin"])
        self.assertEqual([p["pose"] for p in plan["items"]], [
            [-2, -1.9, 1, 0], [1.25, -1.9, 1, 0],
            [-4, -2.3, 2.75, 0], [1.75, -2, 2.25, 0],
        ])
        for p in plan["items"]:
            self.assertAlmostEqual(p["pose"][1] + p["box"][1], -2)
            self.assertFalse({"support", "original", "group"}.intersection(p))
        self.assertEqual(plan["items"][0]["model"], "demo")
        plan["items"][0]["box"][0] = -2
        self.assertEqual(plan["items"][1]["box"][0], -1)
        self.assertEqual(original, rows)
        model.validate(plan)

    def test_variant_labels_survive_the_lineup_and_copy(self):
        plan = model.blank()
        selected = dict(row("Stand", [-0.1, 0, -0.2, 0.2, 1, 0.1]), key="record_4", flags="review", quantity=2)
        first = brush.arrange(plan, [selected], x=0, z=0, columns=2)
        brush.stamp(plan, first)
        self.assertEqual(len({p["key"] for p in plan["items"]}), 3)
        self.assertTrue(all(p["variant"] == "record_4" and p["flags"] == "review" for p in plan["items"]))

    def test_unknown_bounds_use_an_explicit_estimate(self):
        plan = model.blank()
        key = brush.arrange(plan, [{"label": "New specimen"}], x=0, z=0, columns=7)
        item = model.find(plan, key)
        self.assertTrue(item["approximate"])
        self.assertEqual(item["pose"], [0, 0, 0, 0])

    def test_malformed_basket_and_late_range_error_do_not_add_anything(self):
        plan = workshop()
        old = copy.deepcopy(plan)
        good = row("a", None)
        for rows in ([], [good, None], [{}], [good, row("b", [0])], [good, row("b", None, 500)],
                     [row("x", None, 0)], [row("x", None, True)], [row("x", None, "2")],
                     [good, row("b", [-1, 0, 0, 0, 1, 0])]):
            with self.subTest(rows=rows), self.assertRaises(ValueError):
                brush.arrange(plan, rows, x=0, z=0, columns=1)
            self.assertEqual(plan, old)
        for gap in (-1, float("inf"), 120):
            with self.subTest(gap=gap), self.assertRaises(ValueError):
                brush.arrange(plan, [good, good], x=0, z=0, columns=1, gap=gap)
            self.assertEqual(plan, old)

    def test_capacity_exactly_and_undo_as_one_edit(self):
        plan = model.blank(width=100, depth=100)
        brush.arrange(plan, [row("sample", None, model.MAX_ITEMS)], x=0, z=0, columns=25)
        self.assertEqual(len({p["key"] for p in plan["items"]}), model.MAX_ITEMS)
        with self.assertRaises(ValueError):
            brush.arrange(plan, [row("outside", None)], x=0, z=0, columns=1)
        draft = model.Draft([model.blank()])
        draft.edit(lambda p: brush.arrange(p, [row("a", None, 2)], x=0, z=0, columns=2))
        first = draft.selected
        self.assertEqual(len(draft.plan["items"]), 2)
        draft.undo()
        self.assertFalse(draft.plan["items"])
        draft.undo(redo=True)
        self.assertEqual(draft.selected, first)
