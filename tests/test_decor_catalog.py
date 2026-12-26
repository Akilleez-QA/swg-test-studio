"""Synthetic catalogs only. No installed game or running Studio is required."""

import csv
import json
import tempfile
import unittest
from pathlib import Path

from swg_test_studio.decor_catalog import load_catalog, search, valid_template

ITEM = "object/sample/kit_02.iff"
OTHER = "object/tools/measuring-stick.iff"
MODEL = "appearance/sample.apt"
EXTENTS = ["xmin", "ymin", "zmin", "xmax", "ymax", "zmax"]
BOX = [-0.9, -0.1, 0.2, -0.3, 1, 0.8]


class CatalogTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.folder = Path(temp.name)

    def table(self, columns, rows, name="kit.tsv"):
        path = self.folder / name
        with path.open("w", encoding="utf-8-sig", newline="") as stream:
            writer = csv.writer(stream, delimiter="\t")
            writer.writerow(columns)
            writer.writerows(rows)
        return path

    def bounds(self, rows):
        return self.table(["appearance", "profile", "mode", "flags", *EXTENTS],
                          rows, "bounds.tsv")

    def test_preserve_kit_profile_or_report_new_measurement(self):
        kit = self.table(["template", "model", "profile"], [[ITEM, MODEL, "28"]])
        self.assertEqual(load_catalog(kit)[0]["profile"], "28")
        row, = load_catalog(kit, self.bounds([[MODEL, "35", "rigid", "", *BOX]]), profile="35")
        self.assertEqual(row["profile"], "35")
        self.assertEqual(row["box"], BOX)
        self.assertIn("remeasured-from-28", row["flags"])

    def test_template_is_a_key_not_a_filesystem_path_or_command(self):
        for name in (ITEM, OTHER, "object/kit/2d/4_test-set.iff"):
            self.assertTrue(valid_template(name))
        for bad in (None, 1, "", "object//x.iff", "object/../x.iff", "object/./x.iff",
                    "object/folder/x.tpf", "object/x name.iff", ITEM.upper(), "/" + ITEM,
                    ITEM + "\n", ITEM + "\0", ITEM + ";go", ITEM + "?a", ITEM + "#1",
                    "object/test/%2e%2e/x.iff", "object/test\\x.iff", "https://example.invalid"):
            with self.subTest(bad=bad):
                self.assertFalse(valid_template(bad))

    def test_native_inventory_and_alias_search(self):
        path = self.table(
            ["template", "label", "family", "subfamily", "objectName", "masterKeys",
             "draftKeys", "stfLabel", "flags", "availability", "shortlist", "movable"],
            [[OTHER, "Café Gauge", "tool_parts", "science", "@n:gauge", "v_a|dust_pin",
              "workbench_v2", "Scale", "review", "draft-only", 1, 1]],
        )
        rows = load_catalog(path)
        self.assertEqual(search(rows, "scale CAFE v2 science gauge PIN measuring_stick",
                                family="Tool Parts"), rows)
        self.assertEqual(search(rows, "café", family="tool"), [])
        self.assertEqual(search(rows, "scale unknown"), [])
        self.assertEqual(rows[0]["quantity"], 1)
        self.assertIsNone(rows[0]["box"])
        self.assertIn("review", rows[0]["flags"])
        self.assertNotIn("shortlist", rows[0])
        self.assertNotIn("movable", rows[0])
        self.assertEqual(json.loads(json.dumps(rows, allow_nan=False)), rows)

    def test_atlas_uses_compiled_root_and_profile_without_fallback(self):
        path = self.table(
            ["label", "roles", "studies", "template", "appearance", "compiledRoot", "review"],
            [["One", "Display", "Window study", ITEM, "other.apt", MODEL, "alias"],
             ["Two", "", "", OTHER, MODEL, "", ""]], "items.tsv")
        bounds = self.bounds([[MODEL, 28, "rigid", "", 0, 0, 0, 1, 2, 3],
                              [MODEL, 35, "rigid", "offset", *BOX]])
        rows = load_catalog(path, bounds)
        self.assertEqual(rows[0]["box"], BOX)
        self.assertEqual(rows[0]["model"], MODEL)
        self.assertEqual(rows[0]["family"], "sample")
        self.assertIn("alias", rows[0]["flags"])
        self.assertIn("offset", rows[0]["flags"])
        self.assertEqual(search(rows, "window display"), rows[:1])
        self.assertIsNone(rows[1]["box"])
        self.assertEqual(rows[1]["model"], "")
        self.assertEqual(load_catalog(path, bounds, "28")[0]["box"], [0, 0, 0, 1, 2, 3])
        self.assertIsNone(load_catalog(path, bounds, "0")[0]["box"])

    def test_variant_rows_share_neither_identity_nor_mutable_geometry(self):
        path = self.table(
            ["path", "name", "key", "names", "model", "quantity", "tags"],
            [[ITEM, 'Sample "A"', "v01", "amber", MODEL, 1, "top shelf"],
             [ITEM, 'Sample "A"', "v02", "blue", MODEL, 500, "bottom shelf"]])
        rows = load_catalog(path, self.bounds([[MODEL, 35, "rigid", "", *BOX]]))
        self.assertEqual([r["key"] for r in rows], ["v01", "v02"])
        self.assertEqual([r["quantity"] for r in rows], [1, 500])
        self.assertEqual(search(rows, "blue v02 bottom"), rows[1:])
        self.assertEqual(search(rows, "amber bottom"), [])
        rows[0]["box"][0] = -5
        self.assertEqual(rows[1]["box"], BOX)

    def test_aliases_preserve_keys_and_inherit_only_exact_base_geometry(self):
        path = self.table(["template", "label", "model", "masterKeys", "quantity"],
                          [[ITEM, "Token", MODEL, "token_red|token_blue", 4],
                           [OTHER, "Tape", MODEL, "", 1]])
        aliases = self.table(["key", "template", "label", "scripts", "quantity", "flags"],
                             [["token_red", ITEM, "Paint", "example.function", 2, "private"],
                              ["token_blue", ITEM, "Paint", "", "", ""],
                              ["unknown", "object/test/missing.iff", "Absent", "", "", ""]],
                             "variants.tsv")
        bounds = self.bounds([[MODEL, 35, "rigid", "", *BOX]])
        rows = load_catalog(path, bounds, aliases=aliases)
        self.assertEqual([row["key"] for row in rows], ["", "", "token_red", "token_blue"])
        self.assertEqual([row["quantity"] for row in rows], [4, 1, 2, 1])
        self.assertEqual(search(rows, "token red"), rows[2:3])
        self.assertEqual(search(rows, "blue paint"), rows[3:])
        self.assertFalse(search(rows, "absent"))
        self.assertEqual(rows[2]["template"], ITEM)
        self.assertEqual(rows[2]["box"], BOX)
        self.assertEqual(rows[2]["availability"], "alias-reference")
        self.assertIn("variant-scripted", rows[2]["flags"])
        self.assertIn("private", rows[2]["flags"])
        self.assertIn("review-required", rows[3]["flags"])
        rows[2]["box"][0] = 0
        self.assertEqual(rows[0]["box"], BOX)
        self.assertEqual(rows[3]["box"], BOX)

    def test_alternate_alias_columns_and_nonprinting_text(self):
        path = self.table(["template", "label"], [[ITEM, "An\x12example"]])
        aliases = self.table(["template", "key", "sourceLabel", "tradeTableRefs"],
                             [[ITEM, "a", "Colour\x12sample", "review"]], "names.tsv")
        base, variant = load_catalog(path, aliases=aliases)
        self.assertEqual((base["label"], variant["label"]), ("An example", "Colour sample"))
        self.assertIn("label-cleaned", base["flags"])
        self.assertIn("variant-trade-review", variant["flags"])

    def test_invalid_alias_joins_fail_closed(self):
        path = self.table(["template"], [[ITEM]])
        for rows in ([[ITEM, "same"], [OTHER, "same"]], [[ITEM, ""]], [["bad", "other"]]):
            data = self.table(["template", "key"], rows, "aliases.tsv")
            with self.subTest(rows=rows), self.assertRaises(ValueError):
                load_catalog(path, aliases=data)
        path = self.table(["template"], [[ITEM], [ITEM]])
        data = self.table(["template", "key"], [[ITEM, "once"]], "aliases.tsv")
        with self.assertRaisesRegex(ValueError, "Ambiguous"):
            load_catalog(path, aliases=data)

    def test_limits_and_blank_query_do_not_remove_other_families(self):
        rows = load_catalog(self.table(["template"], [[ITEM]] * 201 + [[OTHER]]))
        self.assertEqual(len(search(rows, "")), 200)
        self.assertEqual(search(rows, " ", limit=None), rows)
        self.assertEqual(search(rows, "", family="tools", limit=1), rows[-1:])
        self.assertEqual(search(rows, "", limit=0), [])
        for limit in (True, "1", 1.0, -1):
            with self.assertRaises(ValueError):
                search(rows, "", limit=limit)

    def test_unusable_or_flat_measurements_are_not_solid_boxes(self):
        path = self.table(["template", "appearance"], [[ITEM, MODEL]])
        for mode in ("partial", "bind-pose", "rigid-plus-effect", "unmeasured", "future"):
            with self.subTest(mode=mode):
                values = [""] * 6 if mode == "unmeasured" else BOX
                bounds = self.bounds([[MODEL, "35", mode, "check", *values]])
                row = load_catalog(path, bounds)[0]
                self.assertIsNone(row["box"])
                self.assertEqual(row["mode"], mode)
                self.assertIn("check", row["flags"])
        bounds = self.bounds([[MODEL, 35, "rigid", "", 0, 0, 0, 1, 0, 2]])
        self.assertIn("flat-bounds", load_catalog(path, bounds)[0]["flags"])
        self.assertIsNone(load_catalog(path, bounds)[0]["box"])

    def test_bad_or_ambiguous_measurements_fail(self):
        path = self.table(["template", "model"], [[ITEM, MODEL]])
        entry = [MODEL, 35, "rigid", "", *BOX]
        with self.assertRaises(ValueError):
            load_catalog(path, self.bounds([entry, entry]))
        for number in ("NaN", "Infinity", "-Infinity", "invalid", "", 1, -101):
            bad = [MODEL, 35, "rigid", "", number, *BOX[1:]]
            with self.subTest(number=number), self.assertRaises(ValueError):
                load_catalog(path, self.bounds([bad]))

    def test_kit_quantities_are_integral_bounded_and_default_to_one(self):
        for bad in ("-1", "0", "501", "1.0", "NaN", "2e2", "all"):
            with self.subTest(bad=bad), self.assertRaisesRegex(ValueError, "Quantity"):
                load_catalog(self.table(["template", "quantity"], [[ITEM, bad]]))
        rows = load_catalog(self.table(["template", "quantity"], [[ITEM, ""]]))
        self.assertEqual(rows[0]["quantity"], 1)

    def test_bad_tables_fail_without_partial_import(self):
        for fields, lines in [(["label"], [["test"]]), (["template", "Template"], [[ITEM, ITEM]]),
                              (["template"], [[ITEM], ["../escape"]]),
                              (["template", "label"], [[ITEM, "ok"], [OTHER]]),
                              (["template"], [[ITEM, "extra"]]),
                              (["template", "name"], [[ITEM, "x\0"]])]:
            with self.subTest(fields=fields, lines=lines), self.assertRaises(ValueError):
                load_catalog(self.table(fields, lines))
        for data in (b"", b'template\n"bad', b"template\n\xff"):
            path = self.folder / "bad.tsv"
            path.write_bytes(data)
            with self.assertRaises(ValueError):
                load_catalog(path)
