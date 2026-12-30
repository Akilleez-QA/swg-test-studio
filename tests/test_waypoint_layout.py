"""Check the optional layout harness without compiling any checkout code."""
from pathlib import Path
import subprocess
import tempfile
import unittest
from unittest.mock import patch

from swg_test_studio import waypoint_capacity as capacity, waypoint_layout as layout


class WaypointLayoutTests(unittest.TestCase):
    def test_extracts_nested_method_with_original_line_and_bytes(self):
        definition = b"\tvoid paint()\r\n\t{\r\n\t\tif (ok)\r\n\t\t{\r\n\t\t}\r\n\t}\r\n"
        source = b"// intro\r\n" + definition + b"\tvoid next() {}\r\n"
        result = layout.section(source, Path("demo.cpp"), rb"void paint\(\)")
        self.assertEqual(result, b'#line 2 "demo.cpp"\n' + definition)

    def test_rejects_missing_duplicate_and_incomplete_sections(self):
        definition = b"\tstruct T\n\t{\n\t};\n"
        truncated = b"\tstruct T\n\t{\n\t//--------------------\n\tstruct Next\n\t{\n\t};\n"
        for source in (b"", definition * 2, definition.replace(b"};", b"}"), truncated):
            with self.subTest(source=source), self.assertRaises(ValueError):
                layout.section(source, Path("demo.h"), rb"struct T", rb"\};")

    @patch.object(capacity, "run")
    def test_layout_follows_a_successful_base_check_and_propagates_its_status(self, run):
        options = ["--client-checkout", "client tools", "--first-open", "--sanitize"]
        run.side_effect = [0, 1]
        self.assertEqual(capacity.main(options), 1)
        base, first = run.call_args_list
        self.assertEqual(base.args, (Path("client tools"), True))
        self.assertEqual(first.args, base.args)
        self.assertTrue(first.kwargs["layout"])
        run.reset_mock()
        run.side_effect = [1]
        self.assertEqual(capacity.main(options), 1)
        run.assert_called_once()

    @patch.object(capacity, "compiler", return_value="clang++")
    @patch.object(capacity.subprocess, "run")
    def test_stages_ui_library_and_registry_block_only_for_first_open(self, run, compiler):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder).resolve()
            ui = root / layout.UI
            ui.mkdir(parents=True)
            (ui / "UIPacking.h").write_bytes(b"struct Rational\n{\n};\nstruct SizeInfo\n{\n};\n")
            for owner, filename, methods in (
                ("SizeInfo", "UIPacking", "resetInfo performPacking"),
                ("UIWidget", "UIWidget", "SetMinimumSize SetMaximumSize SetSize SetWidth SetScrollExtent "
                 "ResetPackSizeInfo PackSelfSize"),
                ("UIPage", "UIPage", "SetPageAttribute OnSizeChanged SetScrollExtent SetPackDirty SetSizeToParentSize "
                 "ApplyPacking ApplyPackingToChildWidgets Pack PackIfDirty ForcePackChildren"),
            ):
                content = "".join(f"void {owner}::{name}()\n{{\n}}\n" for name in methods.split())
                (ui / (filename + ".cpp")).write_text(content)
            panel = root / capacity.PANEL
            panel.parent.mkdir(parents=True)
            panel.write_text("void SwgCuiDataStorage::populate()\n{\n}\n//-------------------------\n"
                             "\tif (m_buttonGuildWaypoint || m_buttonCityWaypoint)\n\t{\n"
                             "\t\tpage.ForcePackChildren();\n\t}\nvoid unrelated() {}\n")

            def simulate(args, *, cwd, **options):
                self.assertEqual((cwd / "capacity.cpp").read_text(), layout.HARNESS)
                self.assertIn(b"ForcePackChildren();", (cwd / "Registry.inc").read_bytes())
                self.assertNotIn(b"unrelated", (cwd / "Registry.inc").read_bytes())
                self.assertIn(b"SwgCuiDataStorage::populate()", (cwd / "Meter.inc").read_bytes())
                self.assertIn(b"UIPage::ForcePackChildren()", (cwd / "Page.inc").read_bytes())
                self.assertIn(b"UIWidget::SetMinimumSize()", (cwd / "Widget.inc").read_bytes())
                self.assertIn(b"SizeInfo::performPacking()", (cwd / "Packing.inc").read_bytes())
                self.assertIn(b"struct Rational", (cwd / "Sizes.inc").read_bytes())
                return subprocess.CompletedProcess(args, 0)

            run.side_effect = simulate
            self.assertEqual(capacity.run(root, layout=True), 0)
            self.assertEqual(run.call_count, 2)
            self.assertFalse(run.call_args.kwargs["cwd"].exists())
            (ui / "UIPage.cpp").unlink()
            with self.assertRaisesRegex(ValueError, "UIPage.cpp"):
                capacity.run(root, layout=True)
            self.assertEqual(run.call_count, 2)
