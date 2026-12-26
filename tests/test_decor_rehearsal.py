"""Studio operator workflow using temporary documents and synthetic fixture replies."""
import contextlib
import json
import os
import tempfile
import unittest
from io import StringIO
from pathlib import Path
from unittest.mock import patch

from swg_test_studio import backend, cli, decor_catalog, decor_plan
from swg_test_studio import decor_rehearsal as operator

if __package__:
    from .test_decor_runner import (
        BUILDING,
        CHAIR,
        ROLE,
        ROOM,
        SCENARIO,
        TABLE,
        Fixture,
        edit,
    )
else:
    from test_decor_runner import (
        BUILDING,
        CHAIR,
        ROLE,
        ROOM,
        SCENARIO,
        TABLE,
        Fixture,
        edit,
    )


class RehearsalTests(unittest.TestCase):
    def setUp(self):
        root = tempfile.TemporaryDirectory()
        self.addCleanup(root.cleanup)
        self.home = Path(root.name)
        self.catalog, self.bounds = self.home / "approved.tsv", self.home / "boxes.tsv"
        self.catalog.write_text("template\tlabel\tmodel\n" + TABLE + "\tBase\ttable.apt\n" + CHAIR +
                                "\tDisplay\tstudy.apt\n", encoding="utf-8")
        self.bounds.write_text("appearance\tprofile\tmode\txmin\tymin\tzmin\txmax\tymax\tzmax\n"
                               "table.apt\t35\trigid\t-1\t0\t-1\t1\t.8\t1\n"
                               "study.apt\t35\trigid\t-.1\t-.1\t-.1\t.1\t.1\t.1\n", encoding="utf-8")
        table, display = decor_catalog.load_catalog(self.catalog, self.bounds)
        self.room = decor_plan.blank()
        self.room["items"] = [dict(decor_plan.piece(display, 1e-8, .01, .8, -90), key="display", support="table"),
                              dict(decor_plan.piece(table, 0, 0, 0, 180), key="table")]
        self.file = self.home / "room.json"
        decor_plan.write_data(self.file, self.room)
        self.env = backend.environment_template()
        self.env["bindings"] = {ROLE: "testowner"}
        self.path = self.home / "env.json"
        decor_plan.write_data(self.path, self.env)
        self.receipt = self.home / "result.jsonl"
        self.base = ["--workspace", self.home, "decorate", "rehearse", self.file,
                     "--catalog", self.catalog, "--bounds", self.bounds, "--building", BUILDING,
                     "--cell", ROOM, "--role", ROLE, "--scenario", SCENARIO]
        self.bound = ["--environment", self.path]
        self.fixture = Fixture()
        adapter = patch.object(operator.agent_fixture, "run_live", side_effect=self.transport)
        self.calls = adapter.start()
        self.addCleanup(adapter.stop)

    def transport(self, options, env, actor, bindings, *, accept):
        self.assertEqual(env, self.env)
        self.assertEqual(actor, "testowner")
        self.assertEqual(bindings, self.env["bindings"])
        self.assertEqual(accept, ("ok", "partial"))
        print("raw private metadata")
        return {"reply": self.fixture(options)}

    def command(self, *rest, ok=True):
        stream = StringIO()
        with contextlib.redirect_stdout(stream):
            code = cli.main(list(map(str, [*self.base, *rest])))
        self.assertEqual(code, 0 if ok else 1, stream.getvalue())
        self.assertNotIn("testowner", stream.getvalue())
        self.assertNotIn("raw private", stream.getvalue())
        return json.loads(stream.getvalue())

    def apply(self, token, ok=True):
        return self.command(*self.bound, "--apply", token, "--receipt", self.receipt, ok=ok)

    @unittest.skipUnless(os.environ.get("DECOR_CANVAS_TK") == "1", "Requires the isolated Tk display")
    def test_operator_window_reviews_and_invalidates_target(self):
        from swg_test_studio import decor_dialog as ui
        root = ui.tk.Tk()
        self.addCleanup(root.destroy)
        root.update()
        ui.ttk.Style(root).theme_use("clam")
        panel = ui.operator(root, self.room, {"bounds": self.bounds}, workspace=self.home)
        root.update()
        self.assertTrue(panel.go.instate(["disabled"]))
        for name, value in (("role", ROLE), ("cell", ROOM), ("building", BUILDING),
                            ("catalog", self.catalog), ("environment", self.path), ("scenario", SCENARIO)):
            panel.fields[name].set(str(value))
        panel.preview.invoke()
        self.assertTrue(panel.busy)
        panel.close()
        self.assertTrue(panel.window.winfo_exists())
        done = ui.tk.BooleanVar(root)
        def check():
            if not panel.busy:
                done.set(True)
            else:
                root.after(30, check)
        root.after(30, check)
        watchdog = root.after(8000, done.set, False)
        root.wait_variable(done)
        root.after_cancel(watchdog)
        self.assertTrue(done.get())
        self.assertTrue(panel.review, panel.message.get())
        self.assertEqual(len(panel.rows.get_children()), 2)
        if os.name != "nt":
            self.assertFalse(panel.go.instate(["disabled"]))
            with patch.object(ui.filedialog, "asksaveasfilename", return_value=str(self.receipt)), \
                    patch.object(ui.messagebox, "askyesno", return_value=False):
                panel.go.invoke()
            self.assertFalse(self.receipt.exists())
        panel.fields["cell"].set("elsewhere")
        self.assertTrue(panel.go.instate(["disabled"]))
        self.assertIsNone(panel.review)
        panel.close()
        for variable in panel.fields.values():
            self.assertFalse(variable.trace_info())
        self.calls.assert_not_called()

    def test_offline_preview_is_stable_and_sorted_without_rpc(self):
        unbound = self.command()
        self.assertFalse(unbound["bound"])
        preview = self.command(*self.bound)
        self.assertEqual(preview, self.command(*self.bound))
        self.assertTrue(preview["bound"])
        self.assertEqual(preview["keys"], ["table", "display"])
        self.assertEqual(preview["request"]["placements"], [
            [TABLE, "0", "0", "0", "180"], [CHAIR, "0", "0.9", "0.01", "-90"]])
        self.assertNotEqual(preview["review_sha256"], unbound["review_sha256"])
        self.apply(unbound["review_sha256"], ok=False)
        self.assertFalse(self.receipt.exists())
        self.calls.assert_not_called()

    @unittest.skipIf(os.name == "nt", "Fixture execution uses the WSL workspace lock")
    def test_review_create_readback_restore_and_private_receipt(self):
        preview = self.command(*self.bound)
        result = self.apply(preview["review_sha256"])
        self.assertTrue(result["ok"] and result["restored"])
        self.assertEqual((result["created"], result["checked"]), (2, 2))
        self.assertEqual(self.fixture.ops.count("scenarioEnd"), 1)
        self.assertEqual(self.receipt.stat().st_mode & 0o077, 0)
        events = list(map(json.loads, self.receipt.read_text().splitlines()))
        self.assertEqual(events[0]["event"], "started")
        self.assertEqual(events[1], result)
        self.assertNotIn("testowner", self.receipt.read_text())
        self.calls.reset_mock()
        self.apply(preview["review_sha256"], ok=False)
        self.calls.assert_not_called()

    @unittest.skipIf(os.name == "nt", "Fixture execution uses the WSL workspace lock")
    def test_drift_at_any_input_stops_before_transport(self):
        token = self.command(*self.bound)["review_sha256"]
        for path, old, new in [(self.file, "Display", "Other"), (self.bounds, ".8", ".7"),
                               (self.catalog, "study.apt", "missing.apt"), (self.path, "testowner", "altered")]:
            contents = path.read_text()
            self.assertIn(old, contents)
            path.write_text(contents.replace(old, new))
            self.apply(token, ok=False)
            path.write_text(contents)
        self.base += ["--cell", "r2"]
        self.apply(token, ok=False)
        self.calls.assert_not_called()
        self.assertFalse(self.receipt.exists())

    @unittest.skipIf(os.name == "nt", "Fixture execution uses the WSL workspace lock")
    def test_invalid_pose_never_returns_success(self):
        self.fixture = edit("scenarioPose", 1, x="3")
        result = self.apply(self.command(*self.bound)["review_sha256"], ok=False)
        self.assertFalse(result["ok"])
        self.assertEqual(result["stage"], "scenarioPose")
        self.assertTrue(result["restored"])
        self.assertEqual(self.fixture.ops.count("scenarioEnd"), 1)
        self.assertEqual(json.loads(self.receipt.read_text().splitlines()[-1]), result)

    @unittest.skipIf(os.name == "nt", "Fixture execution uses the WSL workspace lock")
    def test_recording_in_another_workspace_blocks_apply_before_any_calls(self):
        token = self.command(*self.bound)["review_sha256"]
        original = Path.glob
        control = Path(self.env["folder"]) / "fixture/teststudio"

        def pending(folder, pattern):
            if folder == control and pattern == "*.control":
                return iter([folder / "active.control"])
            return original(folder, pattern)

        with patch.object(Path, "glob", pending):
            result = self.apply(token, ok=False)
        self.assertIn("active fixture recording", result["error"])
        self.assertFalse(self.receipt.exists())
        self.calls.assert_not_called()

    @unittest.skipIf(os.name == "nt", "Fixture execution uses the WSL workspace lock")
    def test_an_occupied_workspace_never_starts_a_rehearsal(self):
        token = self.command(*self.bound)["review_sha256"]
        with backend.studio_lock(self.home):
            self.apply(token, ok=False)
        self.assertFalse(self.receipt.exists())
        self.calls.assert_not_called()

    def test_no_implicit_waivers(self):
        token = self.command(*self.bound)["review_sha256"]
        self.command("--apply", token, "--receipt", self.receipt, ok=False)
        self.command(*self.bound, "--apply", token, ok=False)
        self.command("--receipt", self.receipt, ok=False)
        self.command("--profile", "28", ok=False)
        self.command("--role", "other", *self.bound, ok=False)
        self.command("--building", "x", ok=False)
        for change in ({"fixed": True}, {"model": "mismatch"}, {"approximate": True}, {"flags": "scripted"},
                       {"profile": "28"}, {"variant": "unavailable"}, {"template": ""}, {"support": "absent"}):
            self.room["items"][0].update(change)
            self.file.write_text(json.dumps(self.room))
            self.command(ok=False)
            self.room["items"][0] = dict(decor_plan.piece(decor_catalog.load_catalog(
                self.catalog, self.bounds)[1], 1e-8, .01, .8, -90), key="display", support="table")
        self.calls.assert_not_called()

    def test_catalog_ambiguity_or_script_is_not_authority(self):
        text = self.catalog.read_text()
        self.catalog.write_text(text + text.splitlines(keepends=True)[1])
        self.command(ok=False)
        self.catalog.write_text(text.replace("model\n", "model\tscripts\n").replace(".apt\n", ".apt\ttrigger\n"))
        self.command(ok=False)
        self.calls.assert_not_called()

    def test_imported_survey_and_book_cannot_run(self):
        self.room.update(revision="a"*64)
        self.file.write_text(json.dumps(self.room))
        self.command(ok=False)
        self.file.write_text(json.dumps({"format": decor_plan.BOOK,
                                        "rooms": [self.room, decor_plan.blank(room="second")]}))
        self.command(ok=False)
        self.calls.assert_not_called()
