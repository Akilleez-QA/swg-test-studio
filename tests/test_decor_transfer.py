"""Synthetic plans only. Cross-room transfers never require a running Studio."""
import math
import unittest
from copy import deepcopy

from swg_test_studio import decor_plan as model
from swg_test_studio.decor_geometry import footprint
from swg_test_studio.decor_transfer import transfer


def piece(key, pose, **extra):
    return {"key": key, "label": key, "template": "object/demo.iff", "fixed": False,
                "pose": pose, "box": [-.1, 0, -.1, .1, .2, .1]} | extra


def workshop():
    room = model.blank("Workshop", width=20, depth=20, floor=2.125123456789)
    floor = room["floor"]
    desk = piece("d1", [3, floor + .125, 2, 90], group="Bench",
                 box=[0, -.125, -.5, 2, .875, .5])
    light = piece("lamp", [3, floor + 1.123456789, 1, 7], group="Bench", support="d1",
                  box=[-.12, -.123456789, -.12, .12, .35, .12])
    seat = piece("seat", [6, floor, -1, 0], box=[-.5, 0, -.5, .5, .6, .5])
    room["items"] = [desk, light, seat]
    return room


class TransferTests(unittest.TestCase):
    def reject(self, destination, source, **options):
        old = deepcopy([destination, source])
        with self.assertRaises(ValueError):
            transfer(destination, source, **({"x": 0, "z": 0} | options))
        self.assertEqual([destination, source], old)

    def test_bounds_center_includes_rotated_off_center_pivots(self):
        source = workshop()
        old = deepcopy(source)
        destination = model.blank("Target", 40, 40, floor=-7.76543219876)
        key = transfer(destination, source, x=1, z=-2, turn=90)
        # The desk spans [2.5, 3.5] x [0, 2]. The seat puts the assembly
        # centre at (4.5, .25), distinct from the centre of its pivots.
        desk, lamp, seat = destination["items"]
        self.assertEqual(desk["key"], key)
        self.assertEqual(desk["pose"], [2.75, destination["floor"] + .125, -.5, -180])
        self.assertEqual(seat["pose"], [-.25, destination["floor"], -3.5, 90])
        self.assertAlmostEqual(lamp["pose"][1], destination["floor"] + 1.123456789, places=12)
        self.assertEqual(lamp["support"], key)
        self.assertEqual({p["group"] for p in destination["items"]}, {"Workshop copy 1"})
        self.assertEqual(model.check(destination), [])
        desk["box"][0] = -.9
        lamp["pose"][1] = 77
        self.assertEqual(source, old)

    def test_oblique_turn_preserves_original_center_and_every_corner(self):
        source = workshop()
        destination = model.blank()
        transfer(destination, source, x=-1.2, z=.3, turn=-33)
        c, s = math.cos(math.radians(-33)), math.sin(math.radians(-33))
        for before, after in zip(source["items"], destination["items"]):
            for (x, z), result in zip(footprint(before), footprint(after)):
                dx, dz = x - 4.5, z - .25
                expected = (-1.2 + dx*c + dz*s, .3 + dz*c - dx*s)
                self.assertLess(math.dist(expected, result), 1e-10)

    def test_group_selection_exact_and_foreign_fixed_piece_ignored(self):
        source = workshop()
        source["items"][2].update(group="bench", fixed=True)
        dest = model.blank()
        transfer(dest, source, x=0, z=0, group="Bench")
        desk, lamp = dest["items"]
        self.assertEqual(desk["pose"], [0, .125, 1, 90])
        self.assertEqual(lamp["pose"][::2], [0, 0])
        self.assertEqual(desk["group"], "Bench copy 1")
        self.assertEqual(lamp["group"], desk["group"])
        self.reject(dest, source, group="bench")
        self.reject(dest, source)

    def test_repeat_remaps_forward_support_chains_and_isolates_motion(self):
        source = workshop()
        source["items"].insert(0, piece("tip", [3, source["floor"] + 1.473456789, 1, 90],
                                         group="Bench", support="lamp"))
        dest = model.blank()
        dest["items"] = [piece("d1", [-2, 0, 0, 0], group="Bench copy 1")]
        anchor = transfer(dest, source, x=1, z=1, group="Bench")
        transfer(dest, source, x=3, z=1, group="Bench")
        first = dest["items"][1:4]
        second = dest["items"][4:]
        self.assertEqual(anchor, first[0]["key"])
        self.assertEqual({p["group"] for p in first}, {"Bench copy 2"})
        self.assertEqual({p["group"] for p in second}, {"Bench copy 3"})
        for tip, desk, lamp in (first, second):
            self.assertEqual(tip["support"], lamp["key"])
            self.assertEqual(lamp["support"], desk["key"])
        old = deepcopy(dest)
        x, y, z, yaw = first[0]["pose"]
        model.relocate(dest, anchor, [x, y, z - 2, yaw], group=True)
        for item, prev in zip(dest["items"], old["items"]):
            if item in first:
                self.assertEqual(item["pose"][2], prev["pose"][2] - 2)
                self.assertEqual(item["pose"][1], prev["pose"][1])
            else:
                self.assertEqual(item, prev)

    def test_estimate_variant_and_blockout_keep_review_warnings(self):
        source = workshop()
        desk, _, seat = source["items"]
        desk["template"] = ""
        seat.update(approximate=True, variant="demo_4", flags="review", note="Check pivot")
        dest = model.blank(width=40, depth=40)
        transfer(dest, source, x=0, z=0)
        self.assertEqual(dest["items"][0]["template"], "")
        self.assertEqual(dest["items"][2]["note"], "Check pivot")
        self.assertEqual(dest["items"][2]["flags"], "review")
        self.assertEqual(dest["items"][2]["variant"], "demo_4")
        self.assertTrue(dest["items"][2]["approximate"])
        self.assertEqual([issue["severity"] for issue in model.check(dest)], ["warning"] * 3)

    def test_originals_and_editor_copies_stay_local_even_on_matching_revision(self):
        for marker in ("fixed", "original", "editorCopy"):
            with self.subTest(marker=marker):
                source, dest = workshop(), model.blank()
                source["revision"] = dest["revision"] = "a" * 64
                item = source["items"][2]
                if marker == "original":
                    item["original"] = list(item["pose"])
                elif marker == "editorCopy":
                    item.update(template="", editorCopy=True)
                else:
                    item["fixed"] = True
                self.reject(dest, source)

    def test_existing_survey_reference_and_guide_survive_draft_edit(self):
        dest = model.blank(width=10, depth=10)
        dest["revision"] = "b" * 64
        dest["survey"] = {"bands": [{"level": 0, "bounds": [-20, -20, 20, 20],
                                          "runs": [[z, -20, 20] for z in range(-20, 20)]}],
                              "access": {"mode": "floor", "reason": "Sample", "locks": [], "areas": []}}
        dest["items"] = [piece("d1", [-4, 0, -4, 0], original=[-4, 0, -4, 0], fixed=True)]
        draft = model.Draft([dest])
        draft.edit(lambda p: transfer(p, workshop(), x=0, z=0))
        self.assertEqual(draft.selected, "d2")
        self.assertEqual(model.check(draft.plan), [])
        self.assertEqual(draft.plan["items"][0], dest["items"][0])
        self.assertEqual(draft.plan["survey"], dest["survey"])
        self.assertTrue(all("original" not in p for p in draft.plan["items"][1:]))
        updated = draft.document()
        draft.undo()
        self.assertEqual(draft.plan, dest)
        draft.undo(redo=True)
        self.assertEqual(draft.document(), updated)

    def test_reject_missing_support_outside_group_cycle_and_unresolved_destination(self):
        for support in ("missing", "seat", "lamp", "d1"):
            source = workshop()
            source["items"][0]["support"] = support
            with self.subTest(support=support):
                self.reject(model.blank(), source, group="Bench")
        dest = model.blank()
        dest["items"].append(piece("orphan", [0, 1, 0, 0], support="d1"))
        self.reject(dest, workshop())

    def test_bad_parameters_empty_selection_and_aliased_lists_are_atomic(self):
        source, dest = workshop(), model.blank()
        for opts in ({"x": math.nan}, {"z": math.inf}, {"x": True}, {"turn": -361},
                     {"turn": "90"}, {"group": 1}, {"group": " "}, {"group": "Bench "}):
            with self.subTest(opts=opts):
                self.reject(dest, source, **opts)
        self.reject(dest, model.blank())
        self.reject(source, source)
        self.reject(dict(dest, items=source["items"]), source)
        self.reject(dest, dict(source, items=[source["items"][0]] * 2))

    def test_late_coordinate_or_height_failure_never_partially_inserts(self):
        self.reject(model.blank(), workshop(), x=99)
        self.reject(model.blank(floor=99), workshop())

    def test_capacity_boundary_and_long_group_name(self):
        source = workshop()
        name = "A" * 512
        source["items"][2]["group"] = name
        dest = model.blank()
        dest["items"] = [piece(f"d{i}", [0, 0, 0, 0]) for i in range(1, model.MAX_ITEMS)]
        self.reject(dest, source)
        key = transfer(dest, source, x=0, z=1, group=name)
        self.assertEqual(len(dest["items"]), model.MAX_ITEMS)
        self.assertLessEqual(len(model.find(dest, key)["group"]), 512)
        self.reject(dest, source, group=name)
