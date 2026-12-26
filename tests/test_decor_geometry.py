import copy
import math
import unittest

from swg_test_studio.decor_geometry import footprint, issues


def box(key, x=0, y=0, z=0, yaw=0, bounds=(-0.5, 0, -0.5, 0.5, 1, 0.5), **options):
    return {"key": key, "label": key, "template": "", "pose": [x, y, z, yaw],
            "box": list(bounds), "fixed": False, **options}


def room(*items, **options):
    return {"format": "decoration-1", "title": "Workshop", "site": "demo", "room": "r1",
            "revision": "", "floor": 0, "outline": [[-5, -5], [5, -5], [5, 5], [-5, 5]],
            "keepouts": [], "items": list(items), **options}


def concerns(plan):
    return [(row["severity"], row["keys"]) for row in issues(plan)]


class FootprintTests(unittest.TestCase):
    def test_offset_pivot_clockwise_from_positive_z(self):
        part = box("part", 10, -7, 20, 90, bounds=(1, -2, 3, 4, 5, 6))
        for yaw in (90, 450, -270):
            part["pose"][3] = yaw
            with self.subTest(yaw=yaw):
                result = footprint(part)
                self.assertEqual(len(result), 4)
                for point, expected in zip(result, [(13, 19), (13, 16), (16, 16), (16, 19)]):
                    self.assertAlmostEqual(point[0], expected[0])
                    self.assertAlmostEqual(point[1], expected[1])

    def test_tiny_negative_yaw_near_a_full_turn(self):
        item = box("frame", yaw=-1e-16)
        result = footprint(item)
        self.assertEqual(len(result), 4)
        self.assertAlmostEqual(result[0][0], -0.5)

    def test_bad_geometry_rejected(self):
        for bounds in ([1, 0, -1, 0, 1, 1], [0, 3, 0, 1, 2, 1], [0, 0, 2, 1, 1, 2],
                       [0, 0, 0, 1], [0, 0, 0, math.inf, 1, 1]):
            with self.subTest(bounds=bounds), self.assertRaises(ValueError):
                footprint(box("a", bounds=bounds))
        for yaw in (math.nan, -math.inf, False, "90", None, 10 ** 400):
            with self.subTest(yaw=yaw), self.assertRaises(ValueError):
                issues(room(box("a", yaw=yaw)))


class RegionTests(unittest.TestCase):
    def test_corner_inclusion_misses_a_narrow_notch(self):
        # All four corners and the centre are inside. Only a strip at the top crosses.
        outline = [[-2, -2], [2, -2], [2, 2], [0.4, 2], [0.4, 0.25],
                   [0.3, 0.25], [0.3, 2], [-2, 2]]
        for ring in (outline, outline[::-1], outline + [outline[0]]):
            self.assertEqual(concerns(room(box("a"), outline=ring)), [("error", ["a"])])
            self.assertFalse(issues(room(box("a", x=-1), outline=ring)))

    def test_rotated_corner_hits_wall_and_tangent_is_valid(self):
        self.assertFalse(issues(room(box("flush", x=4.5, yaw=90))))
        self.assertEqual(concerns(room(box("tilted", x=4.5, yaw=45))), [("error", ["tilted"])])

    def test_keepout_enclosed_by_footprint_and_keepout_edge(self):
        inside = [[0.1, 0.1], [0.2, 0.1], [0.2, 0.2]]
        edge = [[0.5, -1], [1, -1], [1, 1], [0.5, 1]]
        self.assertEqual(concerns(room(box("a"), keepouts=[inside, edge])), [("error", ["a"])])
        self.assertFalse(issues(room(box("a"), keepouts=[edge])))
        self.assertEqual(concerns(room(box("a", yaw=45), keepouts=[edge])), [("error", ["a"])])

    def test_exact_cardinal_edges_do_not_enter_neighboring_cells(self):
        a = box("corner", yaw=90, bounds=(-1, 0, 0, 0, 1, 2))
        self.assertEqual(footprint(a), [[0, 1], [0, 0], [2, 0], [2, 1]])
        self.assertEqual(issues(room(a, outline=[[0, 0], [2, 0], [2, 1], [0, 1]])), [])

    def test_large_and_concave_keepouts(self):
        l_shape = [[-2, -2], [2, -2], [2, 0], [0, 0], [0, 2], [-2, 2]]
        plan = room(box("inside", x=-1, z=1), box("clear", x=1, z=1), keepouts=[l_shape])
        self.assertEqual(concerns(plan), [("error", ["inside"])])

    def test_invalid_rings_even_in_empty_room(self):
        for points in ([], [[0, 0], [1, 1]],
                       [[0, 0], [1, 1], [1, 1], [0, 1]],
                       [[0, 0], [1, 0], [2, 0]],
                       [[0, 0], [2, 2], [0, 2], [2, 0]],
                       [[0, 0], [2, 0], [1, 0], [1, 1]],
                       [[0, 0], [2, 0], [2, 2], [1, 0], [0, 2]],
                       [[0, 0], [1, 0], [0, math.nan]]):
            with self.subTest(points=points):
                with self.assertRaises(ValueError):
                    issues(room(outline=points))
                with self.assertRaises(ValueError):
                    issues(room(keepouts=[points]))


class OverlapTests(unittest.TestCase):
    def test_rotated_separated_and_crossed_thin_boxes(self):
        bounds = [-2, 0, -0.1, 2, 1, 0.1]
        a = box("a", yaw=45, bounds=bounds)
        b = box("b", z=0.5, yaw=45, bounds=bounds)
        self.assertFalse(issues(room(a, b)))  # Bounding rectangles overlap.
        b["pose"][3] = -45
        self.assertEqual(concerns(room(a, b)), [("warning", ["a", "b"])])

    def test_shared_edges_vertical_touch_and_penetration(self):
        a = box("a")
        b = box("b", x=1)
        self.assertFalse(issues(room(a, b)))
        b["pose"] = [0, 1.3, 0, 0]
        b["box"][1] = -0.3
        self.assertFalse(issues(room(a, b, survey={})))
        b["pose"][1] -= 0.001
        self.assertEqual(concerns(room(a, b, survey={})), [("warning", ["a", "b"])])

    def test_overlap_is_reported_even_in_a_group(self):
        a = box("a", group="engine")
        b = box("b", group="engine")
        plan = room(a, b)
        saved = copy.deepcopy(plan)
        self.assertEqual(concerns(plan), [("warning", ["a", "b"])])
        self.assertEqual(issues(plan), issues(saved))
        self.assertEqual(plan, saved)

    def test_original_outliers_stay_quiet_until_edited(self):
        a = box("a", x=10, original=[10, 0, 0, 0], fixed=True)
        b = box("b", x=10, original=[10, 0, 0, 0])
        self.assertFalse(issues(room(a, b)))
        b["pose"][3] = 20
        self.assertEqual(concerns(room(a, b)), [("error", ["b"]), ("warning", ["a", "b"])])
        a["pose"][0] = 0
        self.assertEqual(concerns(room(a)), [("error", ["a"])])


class SupportTests(unittest.TestCase):
    def test_rotated_table_support_uses_bottom_and_top_offsets(self):
        table = box("table", yaw=90, bounds=(-1, 0, -0.3, 1, 0.743, 0.3))
        bowl = box("bowl", y=0.80, z=0.6, bounds=(-0.15, -0.06, -0.15, 0.15, 0.1, 0.15), support="table")
        self.assertFalse(issues(room(bowl, table)))
        bowl["pose"][1] -= 0.02
        self.assertEqual(concerns(room(bowl, table)), [("warning", ["bowl", "table"])])
        bowl["pose"][1] = 0.80
        bowl["pose"][0] = 0.2
        self.assertIn("overhang", issues(room(table, bowl))[0]["message"])

    def test_unmoved_child_is_checked_if_support_moves(self):
        base = box("stand", x=0.3, original=[0, 0, 0, 0])
        top = box("light", y=1, fixed=True, support="stand", original=[0, 1, 0, 0])
        self.assertEqual(concerns(room(base, top)), [("warning", ["light", "stand"])])

    def test_missing_support_does_not_hide_a_boundary_error(self):
        a = box("a", x=6, support="missing")
        problems = issues(room(a))
        self.assertEqual(len(problems), 2)
        self.assertTrue(any("outside" in row["message"] for row in problems))
        self.assertTrue(any("missing" in row["message"] for row in problems))

    def test_missing_and_cyclic_support(self):
        a, b = box("a", support="b"), box("b", support="a")
        self.assertEqual(concerns(room(a)), [("error", ["a"])])
        first = issues(room(a, b))[0]
        self.assertEqual((first["severity"], first["keys"]), ("error", ["a", "b"]))
        self.assertIn("cycle", first["message"])
        self.assertEqual(concerns(room(box("s", support="s"))), [("error", ["s"])])
        with self.assertRaises(ValueError):
            issues(room(a, a))

    def test_floor_offsets_and_separate_survey_height_review(self):
        a = box("low", y=-1.1)
        self.assertEqual(concerns(room(a, floor=-1)), [("warning", ["low"])])
        self.assertFalse(issues(room(a, floor=-1.1)))
        self.assertFalse(issues(room(a, floor=1, survey={})))
