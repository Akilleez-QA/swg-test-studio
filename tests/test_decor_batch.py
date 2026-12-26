"""Exercise layout searches against synthetic floor guides, then replay the output."""
import contextlib
import json
import tempfile
import unittest
from copy import deepcopy
from io import StringIO
from pathlib import Path

from swg_test_studio import cli
from swg_test_studio import decor_batch as batch
from swg_test_studio import decor_plan as model


def display():
    kit = model.blank("Counter study", site="catalog", room="display", floor=.5)
    kit["items"] = [
        {"key": "cup", "label": "Cup", "template": "object/demo/cup.iff",
         "box": [-.1, -.1, -.1, .1, .2, .1], "pose": [1.4, 1.4, .2, 10],
         "group": "Counter", "support": "base", "fixed": False, "variant": "cup_03"},
        {"key": "base", "label": "Stand", "template": "object/demo/base.iff",
         "box": [-.5, -.2, -.25, 1.5, .6, .75], "pose": [.5, .7, 0, 0],
         "group": "Counter", "fixed": False},
    ]
    return kit


def measured():
    room = model.blank("Museum", site="hall", room="gallery", width=6, depth=6)
    bands = [{"level": y, "bounds": [-12, -12, 12, 12], "runs": [[i, -12, 12] for i in range(-12, 12)]}
             for y in (0, 2.25)]
    room["survey"] = {
        "bands": bands,
        "access": {"mode": "routes", "reason": "Protected walk", "locks": [0], "areas": [],
                   "corridors": [{"name": "Path", "a": [-3, 0], "b": [3, 0], "pad": .2, "clearance": .25}]},
    }
    return room


def request(**fields):
    return {"target": "hall/gallery", "design": "catalog/display", **fields}


def layout(*rows):
    return {"format": batch.LAYOUT, "placements": list(rows)}


class LayoutTests(unittest.TestCase):
    def test_search_preserves_source_and_existing_items_and_replays(self):
        room, design = measured(), display()
        room["revision"] = "a" * 64
        fixed = {**design["items"][1], "key": "d1", "pose": [0, 2.45, -2, 0], "fixed": True}
        room["items"].append({**fixed, "original": fixed["pose"][:]})
        untouched = deepcopy([room, design])
        after, report = batch.propose([room], [design])
        self.assertEqual([room, design], untouched)
        self.assertEqual((report["sites"], report["added"], report["modified"]), (1, 2, 1))
        self.assertEqual(len(report["layout"]["placements"]), 1)
        self.assertEqual(report["warnings"], 1)  # A named variant still needs review.
        built = after["rooms"][0]
        kept, cup, stand = built["items"]
        self.assertEqual(kept, room["items"][0])
        self.assertNotEqual(cup["key"], kept["key"])
        self.assertEqual(cup["support"], stand["key"])
        self.assertEqual(cup["variant"], "cup_03")
        self.assertAlmostEqual(stand["pose"][1], 2.45)
        self.assertAlmostEqual(cup["pose"][1], 3.15)
        self.assertEqual(built["floor"], 0)
        self.assertEqual(model.report(built)["errors"], 0)
        replay, _ = batch.propose([room], [design], report["layout"])
        self.assertEqual(after, replay)
        self.assertEqual(model.digest(replay), report["canonical_sha256"])

    def test_pinned_layout_detects_changes_to_either_book(self):
        room, design = measured(), display()
        _, report = batch.propose([room], [design])
        for base, kit in (({**room, "title": "Changed"}, design), (room, {**design, "title": "Changed"})):
            with self.assertRaisesRegex(ValueError, "different"):
                batch.propose([base], [kit], report["layout"])

    def test_per_site_or_per_room_and_whole_house_filter(self):
        a = model.blank(site="a")
        b = model.blank(site="a", room="annex")
        c = model.blank(site="c", width=.2, depth=.2)
        d = model.blank(site="d")
        second = {**display(), "room": "two"}
        plans = [a, b, c, d]
        moved = []
        book, report = batch.propose(plans, [display(), second], progress=lambda *v: moved.append(v))
        self.assertEqual(moved, [(0, 3, "a"), (1, 3, "c"), (2, 3, "d")])
        self.assertEqual(report["added"], 4)
        self.assertEqual(report["skipped"][0]["target"], "c")
        self.assertEqual(book["rooms"][1], b)
        self.assertEqual(book["rooms"][2], c)
        self.assertEqual(book["rooms"][3]["items"][0]["variant"], "cup_03")
        book, report = batch.propose(plans, [display(), second], per_room=True)
        self.assertEqual(report["modified"], 3)
        self.assertEqual(report["sites"], 2)
        self.assertEqual(report["layout"]["placements"][1]["design"], "catalog/two")
        one, report = batch.propose(plans, [display()], layout(request(target="d")))
        self.assertEqual([a, b, c], one["rooms"][:3])
        self.assertEqual(report["layout"]["placements"][0]["target"], "d/room1")

    def test_partial_selection_and_exact_placement_preserve_group(self):
        design = display()
        extra = {**design["items"][1], "key": "spare", "group": "Side", "fixed": True}
        design["items"].append(extra)
        room = measured()
        row = request(group="Counter", x=0, z=1.8, turn=90, floor=2.25)
        after, report = batch.propose([room], [design], layout(row))
        self.assertEqual(report["layout"]["placements"], [row])
        cup, stand = after["rooms"][0]["items"]
        self.assertEqual(stand["pose"][3], 90)
        self.assertEqual(cup["pose"][3], 100)
        self.assertEqual(cup["group"], stand["group"])
        with self.assertRaisesRegex(ValueError, "Protected"):
            batch.propose([room], [design])
        design["items"][0]["group"] = "Loose"
        with self.assertRaisesRegex(ValueError, "support"):
            batch.propose([room], [design], layout(request(group="Loose")))

    def test_no_first_item_left_after_second_conflict(self):
        room, design = measured(), display()
        row = request(x=0, z=1.6)
        with self.assertRaisesRegex(ValueError, "Placement 2"):
            batch.propose([room], [design], layout(row, row))
        self.assertEqual(room["items"], [])

    def test_missing_measurements_held_rooms_and_sparse_floors_stay_untouched(self):
        room = measured()
        room["revision"] = "a" * 64
        room["survey"]["access"].update(mode="hold", locks=[0, 2.25], corridors=[])
        closed = deepcopy(room)
        del closed["survey"]
        sparse = measured()
        for band in sparse["survey"]["bands"]:
            band["runs"] = [r for r in band["runs"] if r[0] % 2 == 0 or r[0] == 11]
        for sample in (room, closed, sparse):
            result, report = batch.propose([sample], [display()])
            self.assertEqual(result["rooms"], [sample])
            self.assertEqual(report["added"], 0)
            self.assertEqual(len(report["skipped"]), 1)

    def test_no_lane_intrusion_or_locked_levels_even_for_explicit_coordinates(self):
        for args in ({"x": 0, "z": 0}, {"x": 0, "z": 2, "floor": 0}, {"x": 3, "z": 2}):
            with self.assertRaisesRegex(ValueError, "could not fit"):
                batch.propose([measured()], [display()], layout(request(**args)))

    def test_disallow_reserved_polygons_and_floating_bases(self):
        room = model.blank()
        room["keepouts"] = [room["outline"]]
        _, report = batch.propose([room], [display()])
        self.assertEqual(report["added"], 0)
        kit = display()
        kit["items"][1]["pose"][1] += 1
        with self.assertRaisesRegex(ValueError, "floor"):
            batch.propose([model.blank()], [kit])

    def test_cancel_mid_search_and_output_limit_leave_no_partial_changes(self):
        from unittest.mock import patch

        room = model.blank()
        room["keepouts"] = [room["outline"]]
        attempts = iter([False] * 5 + [True])
        with self.assertRaises(InterruptedError):
            batch.propose([room], [display()], cancelled=lambda: next(attempts))
        room["keepouts"] = []
        size = len(model.canonical({"format": model.BOOK, "rooms": [room]}))
        with patch.object(model, "MAX_BYTES", size + 2), self.assertRaisesRegex(ValueError, "Split"):
            batch.propose([room], [display()])
        self.assertEqual(room, model.blank())

    def test_invalid_rows_fail_before_planning(self):
        for row in (None, {}, request(group=""), request(x=1), request(x=float("nan"), z=2),
                    request(design=[]), request(target="no"), request(yaw=4), request(turn=True),
                    request(target="hall", x=0, z=0), request(floor=None), request(action="anything")):
            with self.subTest(row=row), self.assertRaises(ValueError):
                batch.propose([measured()], [display()], layout(row))
        with self.assertRaises(ValueError):
            batch.propose([measured()], [display()], layout(request()), per_room=True)

    def test_cli_preview_save_replay_and_refuse_existing_destinations(self):
        with tempfile.TemporaryDirectory() as folder:
            room, src, out, selections = [Path(folder) / name for name in ("floor", "shelf", "out", "places")]
            model.write_data(room, measured())
            model.write_data(src, display())

            def run(*args, ok=True):
                stream = StringIO()
                with contextlib.redirect_stdout(stream):
                    code = cli.main(["decorate", "batch", str(room), "--designs", str(src), *map(str, args)])
                self.assertEqual(code, 0 if ok else 1, stream.getvalue())
                return json.loads(stream.getvalue())

            preview = run()
            self.assertNotIn("out", preview)
            self.assertFalse(out.exists())
            run("--save-layout", selections)
            self.assertEqual(model.read_data(selections), preview["layout"])
            run("--layout", selections, "--out", out)
            self.assertEqual(model.digest(model.read_data(out)), preview["canonical_sha256"])
            run("--out", room, ok=False)
            self.assertEqual(model.read_data(room), measured())
