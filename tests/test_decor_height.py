"""Synthetic height views. The mapped workflow is opt-in on isolated Tk only."""
import math
import os
import unittest
from copy import deepcopy
from types import SimpleNamespace
from unittest.mock import Mock

try:
    import tkinter as tk
except ImportError:
    raise unittest.SkipTest("Tk is optional in the CLI-only image")

from swg_test_studio import decor_height as height
from swg_test_studio import decor_plan as model


def piece(key, x, y, z, **attrs):
    return {"key": key, "label": key.title(), "template": "", "fixed": False,
                "pose": [x, y, z, 0], "box": [-.16, 0, -.16, .16, .44, .16]} | attrs


def example():
    room = model.blank("Study", width=14, depth=12)
    room["items"] = [piece("table", 0, 0, 0, box=[-2, 0, -3, 2, 1, 3]),
                     piece("lamp", 0, 1, 2.8, support="table"),
                     piece("post", 4, .15, -3, fixed=True)]
    return room


class ProjectionTests(unittest.TestCase):
    def test_axes_tilt_fit_and_cursor_anchoring(self):
        v = height._Camera(800, 540)
        v.orient(0, 30)
        self.assertEqual(v.project(1, 0, 0), (1, 0))
        self.assertAlmostEqual(v.project(0, 0, 1)[1], -.5)
        self.assertAlmostEqual(v.project(0, 1, 0)[1], -math.sqrt(.75))
        v.orient(90, 50)
        self.assertAlmostEqual(v.project(0, 0, 1)[0], 1)
        self.assertGreater(v.project(1, 0, 0)[1], 0)
        pts = [v.project(x, y, z) for x, y, z in ((-10, 50, 8), (45, -10, 1), (2, .25, -7))]
        v.fit(pts)
        for x, y in map(v.screen, pts):
            self.assertTrue(0 < x < v.width and 0 < y < v.height)
        pixel = v.screen(pts[1])
        for factor in (.001, 10000, 1e5):
            v.zoom(factor, *pixel)
            self.assertLess(math.dist(v.screen(pts[1]), pixel), 1e-7)
        for factor in (-1, 0, math.nan, math.inf):
            with self.assertRaises(ValueError):
                v.zoom(factor, 0, 0)

    def test_local_bounds_yaw_pivot_and_projected_height(self):
        v = height._Camera()
        obj = piece("panel", 0, 0, 0, pose=[2, 4, 8, 90], box=[1, -1, -2, 4, .5, 1])
        body = height._Prism(v, obj)
        self.assertEqual((body.low, body.high), (3, 4.5))
        self.assertEqual(body.bottom[0], v.project(0, 3, 7))
        self.assertEqual(body.top[2], v.project(3, 4.5, 4))
        for a, b in zip(body.bottom, body.top):
            self.assertEqual(a[0], b[0])
            self.assertAlmostEqual(a[1]-b[1], 1.5*v.up)
        self.assertEqual([face for _, face in body.faces()][-1], 0)
        self.assertEqual(len(list(body.faces())), 3)

    def test_support_draws_before_rear_edge_lamp_despite_lamp_depth(self):
        v = height._Camera()
        v.orient(0, 32)
        table, lamp, _ = [height._Prism(v, item) for item in example()["items"]]
        self.assertLess(lamp.depth, table.depth)
        self.assertEqual(list(height._paint_order([lamp, table])), [table, lamp])
        back = height._Prism(v, piece("back", 0, 0, 3))
        front = height._Prism(v, piece("front", 0, 0, -3))
        self.assertEqual(list(height._paint_order([front, back])), [back, front])

    def test_tall_backdrop_cannot_hide_the_seat_in_front(self):
        v = height._Camera()
        v.orient(0, 32)
        back = height._Prism(v, piece("wall", 0, 0, .3, box=[-4, 0, -.05, 4, 4, .05]))
        front = height._Prism(v, piece("seat", 0, 0, 0))
        self.assertEqual(list(height._paint_order([front, back])), [back, front])

    def test_overlapping_stack_graph_is_bounded_and_complete(self):
        v = height._Camera()
        boxes = [height._Prism(v, piece(f"c{i}", 0, i*.1, 0, box=[-1, 0, -1, 1, .05, 1]))
                 for i in range(model.MAX_ITEMS)]
        self.assertEqual(list(height._paint_order(boxes[::-1])), boxes)

    def test_clip_faces_crossing_both_edges_and_wholly_outside(self):
        surround = [(-1e6, -1e6), (1e6, -1e6), (1e6, 1e6), (-1e6, 1e6)]
        clipped = height._clip(surround, 600, 320)
        self.assertEqual(len(clipped), 4)
        self.assertLess(math.dist(height._bounds(clipped), (-3, -3, 603, 323)), 1e-7)
        self.assertFalse(height._clip([(610, -1), (650, -1), (620, 1)], 600, 320))
        self.assertFalse(height._clip([(-101, 6), (-101, -101), (6, -101)], 600, 320))
        line = height._clip([(-1e5, 41), (1e5, 41)], 600, 320)
        self.assertLess(math.dist(height._bounds(line), (-3, 41, 603, 41)), 1e-7)

    def test_survey_merges_adjacent_bands_without_filling_voids(self):
        plan = example()
        plan["survey"] = {"access": {"locks": [2]},
                              "bands": [{"level": 0, "runs": [[0, -4, 0], [0, 1, 5], [1, -4, 0], [3, -4, 0]]},
                                     {"level": 2, "runs": [[7, 0, 1]]}]}
        before = deepcopy(plan)
        floor = list(height._floor(plan))
        self.assertEqual(len(floor), 4)
        self.assertEqual(height._bounds(floor[0][1]), (-1, 0, 0, .5))
        self.assertEqual(height._bounds(floor[1][1]), (-1, .75, 0, 1))
        self.assertEqual(floor[-1][0], 2)
        self.assertNotEqual(floor[0][2], floor[-1][2])
        self.assertEqual(plan, before)
        plan["survey"]["bands"].clear()
        self.assertFalse(list(height._floor(plan)))

    def test_grid_stops_at_both_inner_walls_of_a_recess(self):
        outline = [[0, 0], [4, 0], [4, 4], [3, 4], [3, 1], [1, 1], [1, 4], [0, 4]]
        rows = list(height._grid(outline, 40))
        self.assertIn(((0, 2), (1, 2)), rows)
        self.assertIn(((3, 2), (4, 2)), rows)
        self.assertNotIn(((0, 2), (4, 2)), rows)

    def test_signed_support_gap_and_missing_support(self):
        base, lamp, _ = example()["items"]
        self.assertEqual(height._support(lamp, {}, 0), "Support missing")
        parts = {"table": base}
        self.assertEqual(height._support(lamp, parts, 0), "Level with Table")
        lamp["pose"][1] += .025
        self.assertEqual(height._support(lamp, parts, 0), "0.025 m above Table")
        lamp["pose"][1] -= .06
        self.assertEqual(height._support(lamp, parts, 0), "0.035 m below Table")


class InspectorTests(unittest.TestCase):
    def setUp(self):
        self.plan = example()
        self.original = deepcopy(self.plan)
        self.w = w = height._Inspector.__new__(height._Inspector)
        w.plan = self.plan
        w.parts = {p["key"]: p for p in self.plan["items"]}
        w.mode = "room"
        w.view = height._Camera(700, 500)
        w.selected = "lamp"
        w.pending = w.drag = None
        w.on_select = Mock()
        w.after_idle = Mock(return_value="draw")
        for field in ("picker", "canvas", "name", "details", "relation", "reading", "focus_button"):
            setattr(w, field, Mock())
        w._project()

    def test_clipped_tiny_bounds_pick_and_manual_navigation(self):
        w = self.w
        w.parts["lamp"]["box"] = [-1e-5, 0, 0, 1e-5, 1e-6, 1e-6]
        before = deepcopy(w.plan)
        w._project()
        w._paint()
        w.canvas.create_oval.assert_called_once()
        w.zoom(20000)
        w._paint()
        for call in w.canvas.create_polygon.call_args_list:
            self.assertTrue(all(-4 < x < 704 and -4 < y < 504 for x, y in call.args[0]))
        w.turn(30)
        w._tilt()
        w.focus_piece()
        w.fit()
        self.assertEqual(w.plan, before)
        w.on_select.assert_not_called()

    def test_pan_is_distinct_from_picking_and_does_not_edit(self):
        w = self.w
        w.canvas.find_overlapping.return_value = (1, 2)
        w.canvas.gettags.side_effect = lambda i: ("part", "piece_post") if i == 1 else ("selection",)
        start = SimpleNamespace(x=100, y=200)
        w._press(start)
        w._motion(SimpleNamespace(x=140, y=202))
        w._release(start)
        w.on_select.assert_not_called()
        w._press(start)
        w._release(start)
        w.on_select.assert_called_once_with("post")
        w._choose("not-a-key")
        w.plan["items"] = deepcopy(w.plan["items"])
        w._choose("table")
        self.assertEqual(w.on_select.call_count, 1)
        self.assertEqual(self.plan, self.original)


@unittest.skipUnless(os.environ.get("DECOR_CANVAS_TK") == "1", "Set DECOR_CANVAS_TK=1 under Xvfb")
class MappedHeightTests(unittest.TestCase):
    def test_real_window_turn_pick_zoom_focus_and_close(self):
        root = tk.Tk()
        self.addCleanup(root.destroy)
        errors = []
        root.report_callback_exception = lambda kind, value, trace: errors.append(value)
        root.update()
        plan = example()
        before = deepcopy(plan)
        picks = []
        w = height.open_height(root, plan, "table", picks.append)
        root.update()
        self.assertTrue(w.canvas.winfo_ismapped())
        self.assertTrue(w.canvas.find_withtag("part"))
        self.assertTrue(w.canvas.find_withtag("floor"))
        self.assertFalse(picks)
        x, y = map(round, w.view.screen(w.view.project(0, 1.44, 2.8)))
        w.canvas.event_generate("<ButtonPress-1>", x=x, y=y)
        w.canvas.event_generate("<ButtonRelease-1>", x=x, y=y)
        root.update()
        self.assertEqual(picks, ["lamp"])
        w.focus_piece()
        w.turn(30)
        w.zoom(.8)
        root.update()
        self.assertTrue(w.canvas.find_withtag("selection"))
        w.fit()
        w.picker.selection_set("post")
        root.update()
        self.assertEqual(picks, ["lamp", "post"])
        self.assertEqual(plan, before)
        w.destroy()
        root.update()
        self.assertEqual(errors, [])
