"""Offline fixtures for the optional waypoint check. No JDK or checkout needed."""
from contextlib import redirect_stderr
from io import StringIO
from pathlib import Path
import subprocess
import tempfile
import unittest
from unittest.mock import patch

from swg_test_studio import waypoint_commands as wp


def table():
    # Model the shipped short rows with the final two defaults supplied by type.
    keys = ["commandName", "scriptHook", *wp.CONSTRAINTS]
    keys.remove("toolbarOnly")
    keys.remove("fromServerOnly")
    columns = keys + ["toolbarOnly", "fromServerOnly"]
    types = ["s"] * len(keys) + ["b[0]", "b[0]"]
    lines = [columns, types]
    for name, hook in wp.ROUTES.items():
        lines.append([name, hook, *(wp.CONSTRAINTS[key] for key in keys[2:])])
    return "\r\n".join("\t".join(row) for row in lines) + "\r\n"


class WaypointCommands(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name).resolve()
        self.directory = self.root / wp.SHARED
        self.directory.mkdir(parents=True)
        self.shared = self.directory / "command_tables_shared.tab"
        self.shared.write_bytes(("tableFilename\r\ns\r\n" + wp.REGISTRATION + "\r\n").encode())
        self.primary = self.directory / "command_table.tab"
        self.primary.write_bytes(table().encode())

    def test_short_rows_and_alternate_table(self):
        self.assertEqual(wp.command_hooks(self.directory), ["cmdGuildWaypoint", "cmdCityWaypoint"])
        other = self.root / "other.tab"
        other.write_bytes(table().replace("guildWaypoints", "oldHook").encode())
        with self.assertRaisesRegex(ValueError, "expected one registration"):
            wp.command_hooks(self.directory, other)

    def test_wrong_hook_duplicate_name_and_invalid_defaults(self):
        for changed in (
            table().replace("cmdGuildWaypoint", "cmdCityWaypoint"),
            table().replace("b[0]", "b[1]"),
            table().replace("disabled", "godLevel"),
            table().replace("scriptHook", "handler"),
            table().replace("immediate", "normal"),
            table() + "GUILDWAYPOINTS\tother\r\n",
            table().splitlines()[0],
        ):
            with self.subTest(changed=changed):
                self.primary.write_bytes(changed.encode())
                with self.assertRaises(ValueError):
                    wp.command_hooks(self.directory)

    def test_missing_or_duplicate_table_registration(self):
        for count in (0, 2):
            self.shared.write_text("tableFilename\ns\n" + (wp.REGISTRATION + "\n") * count)
            with self.assertRaises(ValueError):
                wp.command_hooks(self.directory)

    def test_object_attachment_is_real_and_unique(self):
        for filename, hook in (
            ("creature/player/base/base_player.tpf", "player.player_utility"),
            ("guild/guild.tpf", "guild.master_guild_object"),
            ("city/city.tpf", "guild.master_city_object"),
        ):
            path = self.root / filename
            path.parent.mkdir(parents=True)
            path.write_text(f'scripts = +["{hook}"]\n')
        wp.check_scripts(self.root)
        for changed in ("// " + path.read_text(), path.read_text() * 2):
            path.write_text(changed)
            with self.assertRaises(ValueError):
                wp.check_scripts(self.root)

    def test_extracts_single_complete_method(self):
        source = self.root / "Source.java"
        method = "    public int route()\n    {\n        return 1;\n    }"
        source.write_text(method + "\n    public int other() { return 0; }\n")
        self.assertEqual(wp.members(source, methods=("route",)), method)
        for changed in ("", method[:-1], method + "\n" + method):
            source.write_text(changed)
            with self.assertRaises(ValueError):
                wp.members(source, methods=("route",))

    def test_java_is_opt_in_and_runs_only_after_compilation(self):
        with (patch.object(wp, "check_scripts"), patch.object(wp, "fixture", return_value=""),
              patch.object(wp.subprocess, "run") as invoke):
            invoke.return_value.returncode = 1
            self.assertEqual(wp.run(self.root), 1)
            compile_call, run_call = invoke.call_args_list
            self.assertEqual(compile_call.args[0][0], "javac")
            self.assertTrue(compile_call.kwargs["check"])
            self.assertEqual(run_call.args[0][-3:],
                             ["WaypointCommandTest", "cmdGuildWaypoint", "cmdCityWaypoint"])
            self.assertFalse(Path(compile_call.kwargs["cwd"]).exists())
            for error in (OSError(), subprocess.CalledProcessError(1, "javac"),
                          subprocess.TimeoutExpired("javac", 60)):
                invoke.reset_mock()
                invoke.side_effect = error
                with redirect_stderr(StringIO()):
                    self.assertEqual(wp.main(["--dsrc-checkout", str(self.root)]), 2)
                self.assertEqual(invoke.call_count, 1)
