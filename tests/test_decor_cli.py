import contextlib
import json
import os
from unittest.mock import patch
import unittest
from io import StringIO
from pathlib import Path
from tempfile import TemporaryDirectory

from swg_test_studio import cli
from swg_test_studio import decor_plan as plan


class DecoratingCommands(unittest.TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.room = self.root / "first.json"
        self.book = self.root / "book.json"
        self.out = self.root / "out.json"
        self.kit = self.root / "kit.tsv"
        self.kit.write_text("template\tlabel\tquantity\nobject/demo/stand.iff\tDisplay stand\t2\n", encoding="utf-8")
        plan.write_data(self.book, {"format": plan.BOOK, "rooms": [plan.blank(), plan.blank(room="room2")]})

    def cmd(self, *args, success=True):
        stream = StringIO()
        with contextlib.redirect_stdout(stream):
            exitcode = cli.main(["decorate", *map(str, args)])
        self.assertEqual(exitcode, 0 if success else 1, stream.getvalue())
        return json.loads(stream.getvalue())

    def test_shared_board_allows_offline_files_but_protects_board_and_blocks_gui(self):
        board = self.root / "board"
        board.mkdir()
        with patch.dict(os.environ, {"SWG_PULL_BOARD": str(board)}):
            self.cmd("example", "--out", self.room)
            self.cmd("review", self.room)
            self.cmd("new", "--out", board / "room.json", success=False)
            self.cmd("materials", self.room, "--kit", board / "kit.tsv", success=False)
            self.cmd("batch", self.book, "--designs", self.room,
                     "--save-layout", board / "layout.json", success=False)
            with patch("swg_test_studio.decor_cli.run") as launch:
                self.cmd("gui", success=False)
                launch.assert_not_called()
            self.assertEqual(list(board.iterdir()), [])

    def test_bring_assembly_from_book(self):
        from swg_test_studio.decor_examples import example
        source = self.root / "source.json"
        plan.write_data(source, {"format": plan.BOOK, "rooms": [example(), plan.blank(room="next")]})
        plan.write_data(self.room, plan.blank(floor=1.5))
        self.cmd("add", self.room, source, "--out", self.out, success=False)
        self.assertFalse(self.out.exists())
        response = self.cmd("add", self.room, source, "--room", "studio/room1", "--group", "Work table",
                            "--x", 1, "--turn", 90, "--out", self.out)
        self.assertEqual((response["pieces"], response["errors"]), (5, 0))
        mapped = plan.read_data(self.out)["items"]
        self.assertEqual(len({p["group"] for p in mapped}), 1)
        self.assertAlmostEqual(min(p["pose"][1] for p in mapped), 1.5)
        self.assertEqual(plan.read_data(self.room)["items"], [])

    def test_example_and_review(self):
        data = self.cmd("example", "--out", self.room)
        self.assertEqual(data["pieces"], 14)
        self.assertEqual(data["canonical_sha256"], plan.digest(plan.read_data(self.room)))
        self.cmd("new", "--out", self.room, success=False)
        data = self.cmd("review", self.room, "--out", self.out)
        self.assertEqual(data["errors"], 0)
        self.assertEqual(data["warnings"], 14)
        self.assertEqual(plan.read_data(self.out)["reports"][0]["sha256"], plan.digest(plan.read_data(self.room)))

    def test_search_and_lineup(self):
        result = self.cmd("search", "stand", "--catalog", self.kit)
        self.assertEqual(result["matches"], 1)
        self.assertEqual(result["items"][0]["quantity"], 2)
        self.cmd("new", "--out", self.room)
        data = self.cmd("lineup", self.room, "--catalog", self.kit, "--out", self.out)
        self.assertEqual(data["pieces"], 2)
        self.assertEqual(data["warnings"], 2)
        self.cmd("repeat", self.out, "d1", "--dx", "14", "--out", self.root / "more.json")
        review = self.cmd("review", self.root / "more.json", success=False)
        self.assertGreaterEqual(review["errors"], 1)
        self.assertEqual(review["pieces"], 3)

    def test_materials_cli_and_round_trip(self):
        design = plan.blank()
        for i in range(2):
            item = plan.piece({"label": "Display", "template": "object/demo/display.iff",
                               "model": "display.apt", "profile": "kit"}, i, 0, 0)
            plan.insert(design, [item])
        plan.write_data(self.room, design)
        output = self.root / "additions.tsv"
        self.assertEqual(self.cmd("materials", self.room)["added"], 2)
        self.assertEqual(self.cmd("materials", self.room, "--kit", output)["pieces"], 2)
        self.assertEqual(self.cmd("search", "--catalog", output)["items"][0]["quantity"], 2)
        self.cmd("materials", self.room, "--kit", output, success=False)
        self.cmd("materials", self.room, "--out", self.out)
        self.assertEqual(plan.read_data(self.out)["rows"][0]["profile"], "kit")

    def test_export_single_and_bad_inputs(self):
        self.cmd("export", self.book, "--room", "", "--out", self.out, success=False)
        self.assertFalse(self.out.exists())
        plan.write_data(self.room, None)
        self.cmd("export", self.book, "--proposal", self.room, "--out", self.out, success=False)
        self.assertFalse(self.out.exists())
        result = self.cmd("export", self.book, "--room", "studio/room2", "--out", self.out)
        self.assertEqual(result["rooms"], 1)
        self.assertEqual(plan.read_data(self.out)["room"], "room2")
        self.cmd("repeat", self.book, "p1", "--out", self.out, success=False)

    def test_origin_requires_revision_and_redo_survives_noop(self):
        draft = plan.Draft([plan.blank()])
        p = plan.piece({"label": "Holder", "box": [-1, 0, -1, 1, 1, 1]}, 0, 0, 0)
        draft.edit(lambda data: plan.insert(data, [p]))
        saved = draft.document()
        draft.undo()
        draft.edit(lambda data: None)
        draft.undo(redo=True)
        self.assertEqual(draft.document(), saved)
        saved["items"][0]["original"] = p["pose"]
        with self.assertRaisesRegex(ValueError, "revision"):
            plan.rooms(saved)
        self.assertNotEqual(draft.document(), saved)
