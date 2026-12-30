"""Synthetic fixtures only. Never compile checkout code in test discovery."""
from contextlib import redirect_stderr
from io import StringIO
from pathlib import Path
import subprocess
import tempfile
import unittest
from unittest.mock import patch

from swg_test_studio import client_routing as routing


METHOD = (b"void SwgCuiChatWindow::onSystemMessageReceived(Sample value)\n"
          b"{\n    if (value)\n    {\n        record(value);\n    }\n}\n\n")
DIVIDER = b"//--------------------------\n"


class ReceiverTests(unittest.TestCase):
    def test_only_the_receiver_is_extracted_with_original_line_endings(self):
        for newline in (b"\n", b"\r\n"):
            source = b"// unrelated \xff\n" + METHOD + DIVIDER + b"void other() {}\n"
            actual = routing.receiver(source.replace(b"\n", newline))
            self.assertEqual(actual, METHOD.replace(b"\n", newline))

    def test_rejects_missing_duplicate_partial_or_ambiguous_sections(self):
        for source in (b"", DIVIDER, METHOD, (METHOD + DIVIDER) * 2,
                       METHOD.split(b"{")[0].strip() + b";\n" + DIVIDER,
                       METHOD.split(b"\n}")[0] + b"\n" + DIVIDER,
                       METHOD + b"void later()\n{\n}\n" + DIVIDER,
                       METHOD.replace(b"record(value);", DIVIDER) + DIVIDER):
            with self.subTest(source=source), self.assertRaises(ValueError):
                routing.receiver(source)


class ClientRoutingTests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory(prefix="client tools ")
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name)
        for name, data in ((routing.CHAT, METHOD + DIVIDER), (routing.HEADER, b"// synthetic header")):
            path = self.root / name
            path.parent.mkdir(parents=True)
            path.write_bytes(data)

    def check(self):
        with redirect_stderr(StringIO()):
            return routing.main(["--client-checkout", str(self.root)])

    @patch.object(routing, "compiler")
    def test_requires_explicit_checkout_and_both_files_before_compiling(self, compiler):
        with redirect_stderr(StringIO()), self.assertRaises(SystemExit) as error:
            routing.main([])
        self.assertEqual(error.exception.code, 2)
        (self.root / routing.HEADER).unlink()
        self.assertEqual(self.check(), 2)
        compiler.assert_not_called()

    @patch.object(routing.shutil, "which", return_value=None)
    @patch.dict("os.environ", {"CXX": "missing --flag"})
    def test_compiler_override_is_one_executable_without_fallback(self, which):
        self.assertEqual(self.check(), 2)
        which.assert_called_once_with("missing --flag")

    @patch.object(routing, "compiler", return_value="tool chain/c++")
    @patch.object(routing.subprocess, "run")
    def test_stages_only_required_inputs_and_propagates_a_regression(self, run, compiler):
        def simulate(args, *, cwd, **options):
            self.assertFalse(cwd.is_relative_to(self.root))
            self.assertEqual((cwd / "receiver.inc").read_bytes(), METHOD)
            self.assertEqual((cwd / routing.HEADER.name).read_bytes(), b"// synthetic header")
            self.assertEqual((cwd / "Unicode.h").read_bytes(), b"")
            self.assertEqual((cwd / "routing.cpp").read_text(), routing.HARNESS)
            self.assertFalse(options.get("shell"))
            return subprocess.CompletedProcess(args, int(args[0] != compiler.return_value))

        run.side_effect = simulate
        self.assertEqual(self.check(), 1)
        compile_step, test_step = run.call_args_list
        self.assertEqual(compile_step.args[0][0], compiler.return_value)
        self.assertTrue(compile_step.kwargs["check"])
        self.assertEqual(compile_step.kwargs["cwd"], test_step.kwargs["cwd"])
        self.assertFalse(test_step.kwargs["cwd"].exists())

    @patch.object(routing, "compiler", return_value="cl.exe")
    @patch.object(routing.subprocess, "run", side_effect=subprocess.CalledProcessError(1, "cl"))
    def test_compilation_failure_never_starts_a_test(self, run, compiler):
        self.assertEqual(self.check(), 2)
        run.assert_called_once()
        self.assertIn("/EHsc", run.call_args.args[0])
        self.assertFalse(run.call_args.kwargs["cwd"].exists())


if __name__ == "__main__":
    unittest.main()
