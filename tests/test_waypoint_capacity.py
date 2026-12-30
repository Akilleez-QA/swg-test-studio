"""Synthetic inputs only. The real checkout check requires an explicit invocation."""
from contextlib import redirect_stderr
from io import StringIO
from pathlib import Path
import subprocess
import tempfile
import unittest
from unittest.mock import patch

from swg_test_studio import waypoint_capacity as capacity


PLAYER = b"int PlayerObject::getTotalWaypoints() const\n{\n\treturn 42;\n}\n\n"
PANEL = b"void SwgCuiDataStorage::populate()\n{\n\tif (ok)\n\t{\n\t\tupdate();\n\t}\n}\n\n"
DIVIDER = b"//-------------------------\n"


class WaypointCapacityTests(unittest.TestCase):
    def setUp(self):
        checkout = tempfile.TemporaryDirectory(prefix="client tools ")
        self.addCleanup(checkout.cleanup)
        self.root = Path(checkout.name).resolve()
        for path, content in (
            (capacity.GAME / "core/ConfigClientGame.h", b"// header"),
            (capacity.GAME / "core/ConfigClientGame.cpp", b"// config"),
            (capacity.PLAYER, b"// prior\n" + PLAYER + DIVIDER),
            (capacity.PANEL, PANEL + DIVIDER + b"void unrelated() {}\n"),
        ):
            source = self.root / path
            source.parent.mkdir(parents=True, exist_ok=True)
            source.write_bytes(content)

    def check(self, *args):
        with redirect_stderr(StringIO()):
            return capacity.main(["--client-checkout", str(self.root), *args])

    @patch.object(capacity, "compiler")
    def test_requires_explicit_checkout_and_unchanged_source_layout(self, compiler):
        with redirect_stderr(StringIO()), self.assertRaises(SystemExit) as result:
            capacity.main([])
        self.assertEqual(result.exception.code, 2)
        for data in (b"", PANEL, (PANEL + DIVIDER) * 2, PANEL.split(b"\n}")[0] + b"\n" + DIVIDER,
                     PANEL + b"void other() {}\n" + DIVIDER, PANEL.replace(b"update();", DIVIDER) + DIVIDER):
            with self.subTest(data=data):
                (self.root / capacity.PANEL).write_bytes(data)
                self.assertEqual(self.check(), 2)
        compiler.assert_not_called()

    @patch.object(capacity, "compiler", return_value="tool chain/c++")
    @patch.object(capacity.subprocess, "run")
    def test_checks_actual_inputs_in_disposable_directory_and_reports_mismatch(self, run, compiler):
        (self.root / capacity.PANEL).write_bytes((PANEL + DIVIDER).replace(b"\n", b"\r\n"))

        def simulate(args, *, cwd, **options):
            self.assertFalse(cwd.resolve().is_relative_to(self.root))
            self.assertEqual((cwd / "clientGame/ConfigClientGame.cpp").read_bytes(), b"// config")
            self.assertEqual((cwd / "clientGame/ConfigClientGame.h").read_bytes(), b"// header")
            self.assertEqual((cwd / "clientGame/PlayerObject.h").read_bytes(), b"")
            expected = (f'#line 2 "{capacity.PLAYER.as_posix()}"\n'.encode() + PLAYER
                        + f'#line 1 "{capacity.PANEL.as_posix()}"\n'.encode() + PANEL.replace(b"\n", b"\r\n"))
            self.assertEqual((cwd / "WaypointMethods.inc").read_bytes(), expected)
            self.assertEqual((cwd / "capacity.cpp").read_text(), capacity.HARNESS)
            self.assertFalse(options.get("shell"))
            self.assertGreater(options["timeout"], 0)
            return subprocess.CompletedProcess(args, int(args[0] != compiler.return_value))

        run.side_effect = simulate
        self.assertEqual(self.check("--sanitize"), 1)
        build, test = run.call_args_list
        self.assertIn("-fsanitize=address,undefined", build.args[0])
        self.assertTrue(build.kwargs["check"])
        self.assertEqual(build.kwargs["cwd"], test.kwargs["cwd"])
        self.assertFalse(test.kwargs["cwd"].exists())

    @patch.object(capacity, "compiler", return_value="cl.exe")
    @patch.object(capacity.subprocess, "run")
    def test_msvc_and_unsupported_sanitizer(self, run, compiler):
        self.assertEqual(self.check("--sanitize"), 2)
        run.assert_not_called()
        run.return_value = subprocess.CompletedProcess([], 0)
        self.assertEqual(self.check(), 0)
        self.assertIn("/EHsc", run.call_args_list[0].args[0])

    @patch.object(capacity, "compiler", return_value="c++")
    @patch.object(capacity.subprocess, "run")
    def test_compiler_and_execution_failures_are_distinct_from_a_regression(self, run, compiler):
        for result in ([subprocess.CalledProcessError(1, "c++")], [subprocess.TimeoutExpired("c++", 60)],
                       [None, subprocess.CompletedProcess([], -9)], [None, subprocess.TimeoutExpired("capacity", 10)]):
            with self.subTest(result=result):
                run.reset_mock()
                run.side_effect = result
                self.assertEqual(self.check(), 2)
                self.assertEqual(run.call_count, len(result))
                self.assertFalse(run.call_args.kwargs["cwd"].exists())


if __name__ == "__main__":
    unittest.main()
