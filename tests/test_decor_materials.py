"""Synthetic shopping lists and a round trip through Studio's TSV loader."""
import csv
import json
import unittest
from copy import deepcopy
from pathlib import Path
from tempfile import TemporaryDirectory

from swg_test_studio import decor_plan as plan
from swg_test_studio.decor_catalog import load_catalog
from swg_test_studio.decor_materials import materials, write_kit


def chair(key, **extra):
    row = {"label": 'Café "seat"', "template": "object/demo/seat.iff", "model": "appearance/seat.apt",
           "profile": "35", "availability": "crafted", "box": [-.1, 0, -.1, .1, .2, .1]}
    return dict(plan.piece(row, 0, 0, 0), key=key, **extra)


class ShoppingLists(unittest.TestCase):
    def setUp(self):
        folder = TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.kit = Path(folder.name, "shopping.tsv")
        self.west, self.east = plan.blank(room="west"), plan.blank(room="east")

    def test_existing_moved_and_fixed_surveys_are_not_purchase_requests(self):
        self.west["revision"] = "a" * 64
        self.west["items"] = [chair("saved", original=[0, 0, 0, 0], fixed=True),
                              chair("moved", original=[1, 0, 0, 0]), chair("placed", note="private")]
        self.east["items"] = [chair("placed")]
        book = {"format": plan.BOOK, "rooms": [self.west, self.east]}
        before = deepcopy(book)
        report = materials(book)
        self.assertEqual(report, json.loads(json.dumps(report)))
        self.assertEqual([report[k] for k in ("rooms", "pieces", "existing", "moved", "added", "unresolved")],
                         [2, 4, 2, 1, 2, 0])
        self.assertEqual([r["quantity"] for r in report["rows"]], [2])
        self.assertEqual(materials(self.west)["rows"][0]["quantity"], 1)
        self.assertEqual(write_kit(self.kit, list(reversed(book["rooms"]))), report)
        self.assertEqual(book, before)
        data = self.kit.read_text(encoding="utf-8")
        self.assertEqual(data.splitlines()[0].split("\t"),
                         ["template", "key", "label", "model", "quantity", "profile", "availability", "flags", "tags"])
        for private in ("west", "saved", "moved", "placed", "private", "a" * 64):
            self.assertNotIn(private, data)
        self.assertEqual(load_catalog(self.kit)[0]["key"], "")
        with self.assertRaisesRegex(ValueError, "Repeated room"):
            materials([self.west, self.west])

    def test_variant_metadata_survives_a_sorted_round_trip(self):
        self.west["items"] = [
            chair("first", variant="custom_A", approximate=True, flags="scripted", profile="28"),
            chair("second", variant="custom_A", profile="35"),
            chair("third", variant="custom_B", availability="event"),
            chair("fourth", variant="custom_A", profile="35", flags="rare"),
            chair("fifth", variant="custom_A", profile="35", model="appearance/other.apt"),
            chair("sixth"),
        ]
        result = write_kit(self.kit, [self.west])
        self.assertTrue(result["warnings"])
        self.assertEqual(len(result["rows"]), 6)
        rows = load_catalog(self.kit)
        self.assertEqual([r["key"] for r in rows], ["", "custom_A", "custom_A", "custom_A", "custom_A", "custom_B"])
        for got, expected in zip(rows, result["rows"], strict=True):
            for field in ("template", "key", "label", "profile", "model", "availability", "quantity"):
                self.assertEqual(got[field], expected[field])
            for warning in expected["warnings"]:
                self.assertIn(warning, got["tags"])
            for flag in filter(None, expected["flags"].split("|")):
                self.assertIn(flag, got["flags"].split("|"))
        self.assertIn("approximate", rows[1]["flags"].split("|"))
        self.assertIn("catalog flags", next(r for r in rows if "rare" in r["flags"])["tags"])
        self.assertEqual(plan.piece(rows[1], 0, 0, 0)["variant"], "custom_A")
        self.west["items"].reverse()
        second = self.kit.with_name("second.tsv")
        write_kit(second, self.west)
        self.assertEqual(second.read_bytes(), self.kit.read_bytes())

    def test_large_totals_split_into_importable_rows(self):
        self.west["items"] = [chair(f"n{i}", pose=[i % 25 * .25 - 3, 0, i // 25 * .25 - 2, 0])
                              for i in range(500)]
        self.east["items"] = [chair("one"), chair("two")]
        result = write_kit(self.kit, [self.west, self.east])
        self.assertEqual(result["rows"][0]["quantity"], 502)
        self.assertEqual([r["quantity"] for r in load_catalog(self.kit)], [500, 2])

    def test_empty_existing_and_mixed_blockouts_never_write_partial_kits(self):
        self.west["revision"] = "b" * 64
        self.west["items"] = [chair("saved", original=[0, 0, 0, 0])]
        for only in (self.east, self.west):
            self.assertTrue(materials(only)["warnings"])
            with self.assertRaisesRegex(ValueError, "No added"):
                write_kit(self.kit, only)
            self.assertFalse(self.kit.exists())
        self.west["items"].append(chair("copy", template="", editorCopy=True))
        self.east["items"] = [chair("buy"), chair("mock", template="")]
        report = materials([self.west, self.east])
        self.assertEqual((report["added"], report["unresolved"]), (3, 2))
        self.assertEqual(sum(r["quantity"] for r in report["rows"]), 3)
        with self.assertRaisesRegex(ValueError, "template"):
            write_kit(self.kit, [self.west, self.east])
        self.assertFalse(self.kit.exists())

    def test_text_guards_and_no_overwrite(self):
        for key, value in (("label", "  =1+1"), ("label", "＋SUM(2)"), ("variant", "@SUM(2)"),
                           ("availability", "+A1"), ("availability", "- R1C2"), ("model", "-1+1"),
                           ("flags", "abc\0def"),
                           ("profile", "x" * 65), ("flags", "x" * 512)):
            with self.subTest(key=key, value=value):
                self.west["items"] = [chair("safe"), chair("last", **{key: value})]
                with self.assertRaises(ValueError):
                    write_kit(self.kit, self.west)
                self.assertFalse(self.kit.exists())
        self.west["items"] = [chair("id", label="+1 badge", variant="@item:badge")]
        write_kit(self.kit, self.west)
        original = self.kit.read_bytes()
        with self.kit.open(encoding="utf-8", newline="") as stream:
            row = next(csv.DictReader(stream, delimiter="\t"))
        self.assertEqual((row["label"], row["key"]), ("+1 badge", "@item:badge"))
        with self.assertRaises(FileExistsError):
            write_kit(self.kit, self.west)
        self.assertEqual(self.kit.read_bytes(), original)
