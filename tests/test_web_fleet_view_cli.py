"""Offline CLI, portable report and desktop checks for view coverage."""
from contextlib import redirect_stderr, redirect_stdout
from io import StringIO
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import MagicMock, patch
import xml.etree.ElementTree as ET

from swg_test_studio.cli import main
from swg_test_studio.results import result_steps
from swg_test_studio.web_fleet import panel


BUILD = "0123456789abcdef" * 4


def recording(goal="selected", size=3, *, shared=True, turns=(1, 3)):
    actors = list(range(1, size + 1))
    visits = []
    for i, actor in enumerate(turns):
        start = 2000 + (i * 150 if shared else i)
        visits.append(dict(actor=actor, window=[start, start + 140],
                           samples=[[start, 0], [start + 140, 1]]))
    return dict(
        schema="swg-coverage-v1", sha256=BUILD, goal=goal, visits=visits,
        clients=[dict(actor=i, surface=1 if shared else i, ready_ms=1000, logout_ms=92000,
                      roster_ms=93000, closed_ms=94000, clean=True, offline_ms=[95000, 96000])
                 for i in actors],
        ticks=[dict(process=1, game=i, window=[t, t + 100], actors=actors)
               for i, t in enumerate((1500, 90000), 1)])


class ViewCliTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name).resolve()
        self.workspace = self.root / "unused"
        self.record = self.root / "view sequence.json"
        self.output = self.root / "portable review"
        self.batch = self.output / "batch-result.json"
        self.summary = self.output / "fleet-summary.json"
        self.detail = self.output / "coverage_cohort" / "runs" / "web" / "result.json"
        for target in ("subprocess.Popen", "socket.create_connection", "socket.socket.connect"):
            guard = patch(target, side_effect=AssertionError("Unexpected live activity"))
            guard.start()
            self.addCleanup(guard.stop)

    def command(self, *args, status):
        argv = ["--workspace", str(self.workspace), "web-fleet", "import-coverage", *map(str, args)]
        out, err = StringIO(), StringIO()
        with redirect_stdout(out), redirect_stderr(err):
            if status == 2:
                with self.assertRaises(SystemExit) as caught:
                    main(argv)
                self.assertEqual(caught.exception.code, 2)
                self.assertFalse(out.getvalue())
                self.assertIn("usage", err.getvalue().lower())
                return
            code = main(argv)
        self.assertEqual(code, status, out.getvalue() + err.getvalue())
        self.assertFalse(err.getvalue())
        self.assertFalse(self.workspace.exists())
        event, = out.getvalue().splitlines()
        return json.loads(event)

    def publish(self, data, *, passed=True):
        raw = json.dumps(data).encode()
        self.record.write_bytes(raw)
        event = self.command(self.record, "--output", self.output, "--expected-sha", BUILD,
                             status=0 if passed else 1)
        self.assertEqual(self.record.read_bytes(), raw)
        self.assertEqual((event["event"], Path(event["report"])), ("fleet_result", self.batch))
        self.assertEqual(event["summary"], json.loads(self.summary.read_bytes()))
        self.assertIs(event["summary"]["passed"], passed)
        failures = ET.parse(self.output / "batch-junit.xml").getroot().get("failures")
        self.assertEqual(failures, "0" if passed else "1")
        view = panel.result_review(self.batch)
        self.assertEqual(view, panel.result_review(self.summary))
        self.assertIs(bool(view.issue), not passed)
        self.assertIn(BUILD, view.notes)
        self.assertNotIn("World input peak", view.summary)
        self.assertNotIn("Client peak", view.summary)
        return view

    def test_selected_goal_survives_relocation_and_opens_in_studio(self):
        self.publish(recording())
        moved = self.output.rename(self.root / "moved")
        view = panel.result_review(moved / self.summary.name)
        self.assertIn("Selected views", view.title)
        for count in ("Sampled residents 3/3", "Advanced 2/3", "Returned 0/3", "Foreground peak 1/3"):
            self.assertIn(count, view.summary)
        self.assertIn("Never selected  2", view.notes)
        self.assertIn("Trusted server checks 2/2", view.summary)
        app = MagicMock()
        panel.open_results(app, view)
        app.job.assert_not_called()
        sources, = app.show_result_window.call_args.args
        steps = result_steps(sources["coverage_cohort"])
        self.assertEqual([s.name for s in steps], ["actor_001", "actor_002", "actor_003", "coverage_goal"])
        self.assertTrue(all(s.status == "Passed" for s in steps))

    def test_revisits_on_one_surface_are_not_simultaneous(self):
        view = self.publish(recording("round_robin", 48, turns=list(range(1, 49)) * 2))
        self.assertIn("Revisit every view", view.title)
        self.assertIn("Returned 48/48", view.summary)
        self.assertIn("Foreground peak 1/48", view.summary)

    def test_full_group_on_independent_surfaces(self):
        view = self.publish(recording("simultaneous", 128, shared=False, turns=range(1, 129)))
        self.assertIn("All views drawing together", view.title)
        self.assertIn("Foreground peak 128/128", view.summary)
        self.assertIn("Surfaces 128", view.notes)

    def test_joint_failure_remains_visible_after_all_actor_checks_pass(self):
        view = self.publish(recording("simultaneous", 2, turns=(1, 2)), passed=False)
        self.assertIn("Needs review", view.title)
        self.assertIn("No shared interval", view.issue)
        self.assertIn("Individual checks 2/2", view.notes)
        self.assertIn("Trusted server checks 0/2", view.summary)
        app = MagicMock()
        panel.open_results(app, view, "coverage_cohort")
        sources, = app.show_result_window.call_args.args
        self.assertIn(view.issue, app.show_result_window.call_args.kwargs["context"])
        self.assertEqual(result_steps(sources["Web batch"])[0].status, "Failed")
        self.assertEqual([s.status for s in result_steps(sources["coverage_cohort"])],
                         ["Passed", "Passed", "Failed"])

    def test_missing_return_cleanup_or_server_presence(self):
        data = recording("round_robin")
        data["ticks"].pop()
        data["clients"][1]["offline_ms"].pop()
        view = self.publish(data, passed=False)
        for reason in ("Cleanup unconfirmed", "Incomplete server presence", "productive return"):
            self.assertIn(reason, view.issue)
        self.assertIn("Advanced 2/3", view.summary)

    def test_no_focus_is_a_failed_report(self):
        view = self.publish(recording(turns=()), passed=False)
        self.assertIn("Missing progress", view.issue)
        self.assertIn("Foreground peak 0/3", view.summary)

    def test_desktop_import_clears_stale_results_but_never_enables_launch(self):
        view = self.publish(recording())
        app, tk = MagicMock(), MagicMock()
        app.guarded.side_effect = lambda call: call()
        app.selected_row.return_value = None
        buttons = {}

        def button(parent, *, text, **options):
            control = MagicMock()
            control.configure.side_effect = options.update
            buttons[text] = options
            return control

        tk.ttk.Button.side_effect = button
        query = tk.StringVar.return_value
        query.get.return_value = ""
        query.set.side_effect = lambda _: query.trace_add.call_args.args[1]()
        tk.filedialog.askopenfilename.side_effect = [str(self.summary), str(self.record)]
        with patch.dict(sys.modules, {"tkinter": tk}):
            panel.open_panel(app)
            choose = buttons["Import result…"]["command"]
            open_result = buttons["Open in Run & Results…"]
            run = buttons["Review and run…"]
            choose()
            self.assertEqual(run["state"], "disabled")
            self.assertEqual(open_result["state"], "normal")
            self.assertIn(view.notes, tk.Text.return_value.insert.call_args.args)
            open_result["command"]()
            app.show_result_window.assert_called_once()
            with self.assertRaises(ValueError):
                choose()
            self.assertEqual(run["state"], "disabled")
            self.assertEqual(open_result["state"], "disabled")
            open_result["command"]()
            app.show_result_window.assert_called_once()
            app.job.assert_not_called()

    def test_bad_input_and_digest_are_redacted_and_publish_nothing(self):
        for raw, digest in ((b"{", BUILD), (b'{"private":1,"private":2}', BUILD),
                            (json.dumps(dict(recording(), secret="private")).encode(), BUILD),
                            (json.dumps(recording()).encode(), "b" * 64)):
            self.record.write_bytes(raw)
            event = self.command(self.record, "--output", self.output, "--expected-sha", digest, status=1)
            self.assertEqual(event["event"], "error")
            self.assertNotIn("private", event["error"])
            self.assertNotIn(str(self.record), event["error"])
            self.assertFalse(self.output.exists())

    def test_no_launch_flags_or_goal_override(self):
        for args in ((), (self.record,), (self.record, self.record, "--output", self.output),
                     (self.record, "--output", self.output, "--target", "worker=local"),
                     (self.record, "--output", self.output, "--goal", "selected")):
            self.command(*args, status=2)
        self.assertFalse(self.output.exists())

    def test_repeat_cannot_overwrite_existing_review(self):
        view = self.publish(recording())
        event = self.command(self.record, "--output", self.output, status=1)
        self.assertEqual(event["event"], "error")
        self.assertEqual(panel.result_review(self.batch), view)

    def test_inconsistent_summary_or_misclassified_cohort_is_refused(self):
        self.publish(recording())
        original = json.loads(self.summary.read_bytes())
        for change in (dict(goal="round_robin"), dict(kind="multi"), dict(kind="world"),
                       dict(peak_foreground=3), dict(advanced_actors=True), dict(trusted_checks=1),
                       dict(never_selected=[]), dict(cleanup_ok=False), dict(peak_world=3)):
            with self.subTest(change=change), self.assertRaises(ValueError):
                self.summary.write_text(json.dumps({**original, **change}), encoding="utf-8")
                panel.result_review(self.batch)

    def test_mismatched_files_cannot_replace_a_reviewed_result(self):
        view = self.publish(recording())
        app = MagicMock()
        attempt = self.detail.parent
        for target, change in ((self.batch, dict(interrupted=True)), (self.batch, dict(passed=False)),
                               (self.detail, dict(passed=False)), (self.detail, dict(cases=[])),
                               (self.detail, dict(operation="simulation"))):
            original = target.read_bytes()
            target.write_text(json.dumps({**json.loads(original), **change}), encoding="utf-8")
            with self.assertRaises(ValueError):
                panel.open_results(app, view)
            target.write_bytes(original)
        for name in ("manifest.json", "actor_002.log", "coverage_goal.log"):
            path = attempt / name
            original = path.read_bytes() if path.exists() else None
            path.write_bytes(b"{}")
            with self.assertRaises(ValueError):
                panel.open_results(app, view)
            if original is None:
                path.unlink()
            else:
                path.write_bytes(original)
        extra = attempt.parent / "another" / "result.json"
        extra.parent.mkdir()
        extra.write_bytes(self.detail.read_bytes())
        with self.assertRaises(ValueError):
            panel.open_results(app, view)
        app.show_result_window.assert_not_called()

    def test_symlinked_recording_directory_or_log_is_refused(self):
        self.publish(recording())
        alias = self.root / "redirected"
        try:
            alias.symlink_to(self.output, target_is_directory=True)
        except OSError:
            self.skipTest("Directory symlinks unavailable")
        with self.assertRaises(ValueError):
            panel.result_review(alias / self.batch.name)
        for source in (self.record, self.detail.with_name("actor_001.log")):
            original = source.rename(self.root / ("original_" + source.name))
            source.symlink_to(original)
        self.assertEqual(self.command(self.record, "--output", self.root / "new", status=1)["event"], "error")
        self.assertFalse((self.root / "new").exists())
        with self.assertRaises(ValueError):
            panel.result_review(self.summary)
