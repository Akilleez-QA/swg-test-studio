"""Synthetic geometry and input tests. No server, application start or player data."""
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

from swg_test_studio.decor_canvas import DecorCanvas, View, _route_outline, hit_test


def prop(key, pose, fixed=False):
    return {"key": key, "label": key.title(), "pose": pose, "box": [-.6, 0, -.2, .6, .9, .2],
                "template": "", "fixed": fixed}


def room():
    return {"format": "decoration-1", "title": "Study", "site": "house", "room": "study", "floor": 0,
                "revision": "", "outline": [[-5, -3], [5, -3], [5, 3], [-5, 3]],
                "keepouts": [[[-5, -3], [-4, -3], [-4, -1], [-5, -1]]],
                "items": [prop("desk", [.013, 0, .027, 45]), prop("panel", [3, 0, 2, 90], True)]}


class PlanMathTests(unittest.TestCase):
    def test_projection_and_cursor_zoom(self):
        view = View(720, 420)
        view.fit([(-7, 0), (5, 10)])
        self.assertEqual(view.screen(-1, 5), (360, 210))
        self.assertLess(view.screen(2, 6)[1], 210)
        anchor = view.local(122, 91)
        for factor in (.5, 1.3, 500, 1e-5, 1.2):
            view.zoom(factor, 122, 91)
            self.assertLess(math.dist(view.screen(*anchor), (122, 91)), 1e-7)
            self.assertLess(math.dist(view.local(*view.screen(.1, -.5)), (.1, -.5)), 1e-7)
            self.assertTrue(47.9 <= view.grid_step() * view.scale <= 121)
        for factor in (0, -1, math.nan, math.inf):
            with self.assertRaises(ValueError):
                view.zoom(factor, 0, 0)

    def test_reserved_area_includes_pad_then_radial_clearance(self):
        rect = {"bounds": [-.5, -.5, .5, .5], "pad": .25, "clearance": .1}
        points = _route_outline(rect, 120)
        self.assertAlmostEqual(max(x for x, z in points), .85)
        self.assertAlmostEqual(min(z for x, z in points), -.85)
        # The extreme diagonal is rounded. A square expansion would give 1.70.
        self.assertAlmostEqual(max(x + z for x, z in points), 1.5 + math.sqrt(2) * .1, delta=.004)

    def test_diagonal_corridor_keeps_square_pad_and_endcaps(self):
        path = {"a": [-2, -1], "b": [2, 1], "pad": .25, "clearance": .1}
        for radius in (0, .1):
            points = _route_outline(dict(path, clearance=radius), 80)
            self.assertAlmostEqual(max(x - 2*z for x, z in points), .75 + math.sqrt(5) * radius)
            self.assertAlmostEqual(max(z for x, z in points), 1.25 + radius)
        circle = _route_outline(dict(path, b=path["a"]), 100)
        self.assertAlmostEqual(max(x for x, z in circle), -1.65)

    def test_rotation_offset_and_topmost_item(self):
        chair, panel = room()["items"]
        self.assertIs(hit_test([chair], .32, -.28), chair)
        self.assertIsNone(hit_test([chair], .32, .32))  # Inside the AABB, outside the rotated seat
        panel["box"] = [1, 0, -.5, 2, 1, .5]
        self.assertIsNone(hit_test([panel], 3, 2))
        self.assertIs(hit_test([panel], 3, 1), panel)
        self.assertIs(hit_test([panel], 3, .5), panel)
        cap = prop("cap", [3, 1, .5, 0])
        self.assertIs(hit_test([panel, cap], 3, .5), cap)
        self.assertIs(hit_test([panel, cap], 3, .75, tolerance=.1), panel)


class CanvasInputTests(unittest.TestCase):
    """Exercise real handlers with a recording surface, including synchronous owner redraws."""

    def setUp(self):
        self.plan = room()
        self.saved = deepcopy(self.plan)
        self.actions = []
        self.widget = w = DecorCanvas.__new__(DecorCanvas)
        w.canvas, w._footer, w._font = Mock(), Mock(), Mock()
        w._font.measure.side_effect = lambda s: len(s) * 8
        w._font.metrics.return_value = 16
        w._drag = w.plan = w.selected = w._pending = None
        w._picking, w._fitted = False, True
        w.snap, w.view = .05, View(800, 500)
        w.after_idle = Mock(return_value="redraw")
        w.on_select = self.select
        w.on_move = lambda *args: self.actions.append(args)
        w.show_plan(self.plan)
        w.view.scale = 100

    def select(self, key):
        self.actions.append(key)
        self.widget.show_plan(self.plan, key)

    def event(self, x, y, num=1):
        return SimpleNamespace(x=x, y=y, num=num, delta=0)

    def test_coalesced_drag_keeps_snap_relative_and_only_calls_on_release(self):
        w = self.widget
        w._press(self.event(406, 251))
        w._motion(self.event(426, 241))
        self.assertEqual(self.actions, ["desk"])
        w._release(self.event(434, 238))
        self.assertEqual(self.actions, ["desk", ("desk", .313, .177)])
        self.assertEqual(self.plan, self.saved)

    def test_jitter_fixed_cancel_and_escape_never_move(self):
        w = self.widget
        for mode in ("jitter", "cancel", "outside", "redraw", "resize"):
            w._press(self.event(400, 250))
            release = self.event(640, 380)
            if mode == "jitter":
                release = self.event(402, 251)
            elif mode == "cancel":
                w._motion(release)
                w._cancel()
            elif mode == "outside":
                release = self.event(800, 250)
            elif mode == "redraw":
                w.show_plan(self.plan, "desk")
            elif mode == "resize":
                w._resize(SimpleNamespace(width=800, height=500))
            w._release(release)
        w._press(self.event(*w.view.screen(3, 2)))
        w._motion(self.event(500, 300))
        w._release(self.event(500, 300))
        self.assertEqual(self.actions, ["desk"] * 5 + ["panel"])
        self.assertEqual(self.plan, self.saved)

    def test_reentrant_equal_room_or_piece_replacement_does_not_arm_a_drag(self):
        w = self.widget
        for change in ("room", "plan", "item"):
            original = deepcopy(self.plan)
            w.show_plan(original, fit=True)
            def swap(key, original=original, change=change):
                if change == "item":
                    original["items"] = deepcopy(original["items"])
                    replacement = original
                else:
                    replacement = deepcopy(original)
                    if change == "room":
                        replacement["room"] = "second"
                w.show_plan(replacement, key)
            w.on_select = swap
            w._press(self.event(400, 250))
            w._release(self.event(475, 251))
            self.assertEqual(self.actions, [])

    def test_stacked_prop_with_low_pivot_is_on_top_and_selectable(self):
        # The lamp begins at the tabletop and its pivot is below the room floor.
        desk = self.plan["items"][0]
        lamp = dict(prop("lamp", [0, -.1, 0, 0]), support="desk",
                    box=[-.1, 1, -.1, .1, 1.3, .1])
        self.plan["items"] = [lamp, desk]
        w = self.widget
        w.show_plan(self.plan)
        w._press(self.event(400, 250))
        w._release(self.event(400, 250))
        self.assertEqual(self.actions, ["lamp"])

    def test_pan_zoom_and_empty_click(self):
        w = self.widget
        w._press(self.event(400, 250, 2))
        w._motion(self.event(450, 225, 2))
        w._wheel(self.event(0, 0, 4))
        self.assertEqual(w.view.local(450, 225), (0, 0))
        w._cancel()
        self.assertEqual(w.view.local(400, 250), (0, 0))
        w._press(self.event(110, 250))
        w._release(self.event(210, 300))
        self.assertEqual(w.view.local(500, 300), (0, 0))
        self.assertEqual(self.actions, [])
        w._press(self.event(110, 250))
        w._release(self.event(110, 250))
        self.assertEqual(self.actions, [None])
        w._wheel(self.event(500, 300, 4))
        self.assertEqual(w.view.local(500, 300), (0, 0))
        self.assertEqual(w.view.scale, 120)

    def test_room_change_refits_and_list_selection_reveals(self):
        w = self.widget
        w.zoom(5)
        w.show_plan(self.plan, "panel")
        self.assertEqual(w.view.screen(3, 2), (400, 250))
        w.show_plan(dict(self.plan, room="new"))
        self.assertEqual(w.view.screen(0, 0), (400, 250))
        self.assertLess(w.view.scale, 100)

    def test_cancelled_pan_undoes_motion_and_offscreen_release(self):
        w = self.widget
        w._press(self.event(50, 90))
        w._motion(self.event(-25, -30))
        w._release(self.event(-25, -30))
        self.assertEqual(w.view.local(400, 250), (0, 0))
        self.assertEqual(self.actions, [])

    def test_preview_survives_delayed_paint_but_never_leaving(self):
        w = self.widget
        w._press(self.event(400, 250))
        w._motion(self.event(417, 231))
        w.canvas.reset_mock()
        w._draw()
        self.assertIn(("preview",), [c.kwargs.get("tags") for c in w.canvas.create_polygon.call_args_list])
        w._leave(self.event(-1, 231))
        w.canvas.reset_mock()
        w._draw()
        self.assertNotIn(("preview",), [c.kwargs.get("tags") for c in w.canvas.create_polygon.call_args_list])
        w._release(self.event(-1, 231))
        self.assertEqual(self.actions, ["desk"])

    def test_unsnapped_drag_and_nondefault_interval(self):
        w = self.widget
        for snap in (0, .25):
            w.snap = snap
            w._press(self.event(400, 250))
            w._release(self.event(384, 268))
        self.assertEqual(self.actions, ["desk", ("desk", -.147, -.153), "desk", ("desk", -.237, -.223)])

    def test_only_rotated_surveyed_selection_and_drag_show_the_solver_box(self):
        w = self.widget

        def boxes():
            return [c for c in w.canvas.create_rectangle.call_args_list
                    if "survey-box" in c.kwargs.get("tags", ())]

        w.show_plan(self.plan, "desk")
        w._draw()
        self.assertFalse(boxes())
        self.plan["survey"] = {"bands": [], "access": {"mode": "floor"}}
        w.show_plan(self.plan, "panel")
        w._draw()
        self.assertFalse(boxes())  # An exact quarter turn already shows the same box.
        w.show_plan(self.plan, fit=True)
        w.view.scale = 100
        w._press(self.event(400, 250))
        w._draw()
        selected, = boxes()
        radius = (.6 + .2) / math.sqrt(2) * w.view.scale
        u, v = w.view.screen(.013, .027)
        self.assertLess(math.dist(selected.args, (u-radius, v-radius, u+radius, v+radius)), 1e-7)
        w._motion(self.event(431, 270))
        preview = boxes()[-1]
        self.assertIn("preview", preview.kwargs["tags"])
        self.assertLess(math.dist(preview.args, (u+30-radius, v+20-radius, u+30+radius, v+20+radius)), 1e-7)
        w._cancel()
        self.assertEqual(self.actions, ["desk"])

    def test_survey_uses_quarter_metre_runs_and_draws_routes(self):
        w = self.widget
        access = {"mode": "routes", "locks": [], "areas": [{"bounds": [-2, -1, 0, 1], "pad": .25, "clearance": .1}],
                      "corridors": [{"a": [-1, -2], "b": [3, 2], "pad": .1, "clearance": .4}]}
        plan = dict(self.plan, survey={"access": access, "bands": [{"level": 0, "runs": [[1, 0, 4]]}]})
        w.show_plan(plan, "desk")
        w._draw()
        polygons = w.canvas.create_polygon.call_args_list
        routes = [c for c in polygons if c.kwargs["tags"] == "keepout"]
        self.assertEqual(len(routes), 2)
        self.assertAlmostEqual(max(w.view.local(*p)[0] for p in routes[1].args[0]), .35)
        self.assertTrue(any(c.kwargs.get("tags") == "corridor" for c in polygons))
        self.assertTrue(any(c.kwargs.get("tags") == "corridor"
                            for c in w.canvas.create_line.call_args_list))
        tile, = [c for c in w.canvas.create_rectangle.call_args_list if c.kwargs["tags"] == "survey"]
        self.assertEqual(tile.args, (400, 225, 500, 200))
        self.assertEqual(len([c for c in polygons if "selected" in c.kwargs["tags"]]), 1)
        self.assertEqual(self.actions, [])


@unittest.skipUnless(os.environ.get("DECOR_CANVAS_TK") == "1", "Set DECOR_CANVAS_TK=1 under Xvfb")
class TkPlanTests(unittest.TestCase):
    def test_mapped_resize_and_pointer_events(self):
        root = tk.Tk()
        self.addCleanup(root.destroy)
        root.geometry("800x510")
        errors = []
        root.report_callback_exception = lambda kind, value, trace: errors.append(str(value))
        calls = []
        plan = room()
        w = DecorCanvas(root, on_select=lambda key: w.show_plan(plan, key),
                        on_move=lambda *args: calls.append(args))
        w.pack(fill="both", expand=True)
        w.show_plan(plan, fit=True)
        root.update()
        c = w.canvas
        self.assertEqual((w.view.width, w.view.height), (c.winfo_width(), c.winfo_height()))
        self.assertGreaterEqual(len(c.find_withtag("prop")), 2)
        self.assertTrue(c.find_withtag("scale"))
        x, y = map(round, w.view.screen(.013, .027))
        c.event_generate("<ButtonPress-1>", x=x, y=y)
        root.update()
        self.assertTrue(c.find_withtag("label"))
        c.event_generate("<B1-Motion>", x=x + 40, y=y)
        root.update()
        self.assertTrue(c.find_withtag("preview"))
        c.event_generate("<ButtonRelease-1>", x=x + 40, y=y)
        root.update()
        self.assertFalse(c.find_withtag("preview"))
        self.assertEqual(len(calls), 1)
        self.assertEqual(calls[0][0], "desk")
        self.assertEqual(errors, [])
