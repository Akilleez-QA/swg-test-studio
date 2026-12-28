"""Exercise the desktop review flow without Tk, a display or a client."""
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import MagicMock, patch

from swg_test_studio.results import REPORT_LIMIT, result_steps
from swg_test_studio.web_fleet import panel, plan, reports, world


def studio():
    app = MagicMock()
    app.guarded.side_effect = lambda call: call()
    app.removal_scope.return_value = "workspace"
    app.checked_tests = {"workspace": {"example:login_relogin"}}
    app.checkable_rows = {"example:login_relogin": ("group", "login_relogin")}
    app.selected_row.return_value = {"id": "driver_guards"}
    return app


def widgets():
    tk = MagicMock()
    buttons = {}

    def button(parent, *, text, **options):
        btn = MagicMock()
        btn.configure.side_effect = options.update
        buttons[text] = options
        return btn

    tk.ttk.Button.side_effect = button
    query = tk.StringVar.return_value

    def change(text):
        query.get.return_value = text
        query.trace_add.call_args.args[1]()

    query.set.side_effect = change
    return tk, buttons, change


class FleetPanelTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name) / "results"
        self.summary = self.root / "fleet-summary.json"
        self.batch = self.root / "batch-result.json"

    def report(self, *, interrupted=False, **summary):
        row = {"id": "probe_run", "suite": "idle_check", "passed": True,
               "cases": [{"id": "keep_alive", "passed": True}]}
        reports.write_reports(self.root, [row], max_workers=3, interrupted=interrupted)
        self.summary.write_text(json.dumps(summary), encoding="utf-8")
        return panel.result_review(self.summary)

    def test_library_uses_check_scope_without_changing_it(self):
        app = studio()
        self.assertEqual(panel.library_review(app).rows, [("login_relogin", "Checked")])
        app.removal_scope.return_value = "other"
        self.assertEqual(panel.library_review(app).rows, [("driver_guards", "Selected")])
        app.selected_row.return_value = None
        self.assertFalse(panel.library_review(app).rows)
        self.assertEqual(app.checked_tests, {"workspace": {"example:login_relogin"}})

    def test_plan_uses_validated_projection_and_displays_zero_capacity(self):
        data = dict(plan.template(), id="hold_test", kind="multi", clients=240, wasm_sha256="a" * 64)
        data["hosts"][0].update(id="rig", port=24001, slots=4, available_mib=0)
        data["hosts"][1].update(port=24002, cpu_cores=0)
        path = self.root.parent / "plan.json"
        path.write_text(json.dumps(data), encoding="utf-8")
        preview = panel.plan_review(path)
        self.assertEqual(preview.title, "MULTI login  ·  Plan blocked")
        self.assertIn("take turns", preview.notes)
        self.assertIn("240 clients", preview.summary)
        self.assertIn("Up to 0 at once", preview.summary)
        self.assertIn("cpu limit", preview.notes)
        self.assertIn("memory limit", preview.notes)
        self.assertEqual(preview.rows[0], ("rig", "multi", 4, 0, "memory"))
        self.assertIsNone(preview.batch)
        for extra in ("command", "token"):
            path.write_text(json.dumps({**data, extra: "private"}), encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "Unknown or missing web plan fields"):
                panel.plan_review(path)

    def test_changed_report_cannot_silently_replace_reviewed_one(self):
        view = self.report(kind="multi", valid=1, total=1, cleanup_ok=True)
        self.assertIn("MULTI login", view.title)
        self.assertIn("Responsive panel peak", view.summary)
        self.summary.write_text('{"kind":"multi","cleanup_ok":false}', encoding="utf-8")
        app = studio()
        with self.assertRaisesRegex(ValueError, "Import the current report"):
            panel.open_results(app, view)
        app.show_result_window.assert_not_called()

    def test_selected_run_opens_first_and_batch_failure_remains_accessible(self):
        rows = [{"id": name, "suite": "idle_test", "passed": True,
                 "cases": [{"id": "probe", "passed": True}]} for name in ("alpha", "beta")]
        reports.write_reports(self.root, rows, max_workers=2)
        self.summary.write_text('{"passed":false,"kind":"login"}', encoding="utf-8")
        app = studio()
        panel.open_results(app, panel.result_review(self.summary), "beta")
        sources, = app.show_result_window.call_args.args
        self.assertEqual(list(sources), ["beta", "Web batch", "alpha"])
        self.assertEqual(result_steps(sources["Web batch"])[0].status, "Failed")

    def test_report_both_entry_points_and_stock_step_reader(self):
        view = self.report(kind="login", total=1, valid=1, peak_clients=1, peak_world=0, cleanup_ok=True)
        self.assertEqual(panel.result_review(self.batch), view)
        self.assertIn("Login page", view.title)
        self.assertIn("World input peak 0", view.summary)
        self.assertIn("Cleanup confirmed", view.summary)
        app = studio()
        panel.open_results(app, view)
        app.tabs.select.assert_called_once_with(3)
        sources, = app.show_result_window.call_args.args
        self.assertEqual(list(sources), ["probe_run"])
        step, = result_steps(sources["probe_run"])
        self.assertEqual((step.name, step.status), ("keep_alive", "Passed"))
        app.job.assert_not_called()

    def test_aggregate_failure_survives_passing_cases(self):
        view = self.report(kind="world-input", interrupted=True, total=4, valid=3,
                           peak_clients=3, peak_world=1, cleanup_ok=False)
        self.assertIn("Needs review", view.title)
        self.assertIn("3 of 4 valid", view.summary)
        self.assertIn("World input peak 1", view.summary)
        self.assertIn("world entry", view.notes)
        app = studio()
        panel.open_results(app, view)
        sources, = app.show_result_window.call_args.args
        context = app.show_result_window.call_args.kwargs["context"]
        self.assertIn("World input", context)
        self.assertIn("Cleanup failed", context)
        issue, = result_steps(sources["Web batch"])
        self.assertEqual(issue.status, "Failed")
        for phrase in ("interrupted", "Cleanup failed", "invalid"):
            self.assertIn(phrase, issue.reason)
        self.assertEqual(result_steps(sources["probe_run"])[0].status, "Passed")

    def test_no_live_or_cleanup_claim_from_simulation_or_missing_data(self):
        simulated = self.report(kind="simulation", peak_clients=512, peak_world=100)
        self.assertIn("Simulated peak 512", simulated.summary)
        self.assertNotIn("World input peak", simulated.summary)
        self.assertIn("Cleanup unknown", simulated.summary)
        app = studio()
        panel.open_results(app, simulated)
        self.assertIn("Simulation", app.show_result_window.call_args.kwargs["context"])
        self.summary.write_text('{"kind":"import"}', encoding="utf-8")
        imported = panel.result_review(self.batch)
        self.assertIn("Recorded", imported.notes)
        self.assertIn("Browser exit unknown", imported.summary)
        self.assertIn("cleanup remain unverified", imported.notes)
        self.assertIn("Client peak —", imported.summary)
        self.assertNotIn("Passed", imported.title)

    def test_import_does_not_claim_full_cleanup_for_browser_exit(self):
        imported = self.report(kind="import", cleanup_ok=True)
        self.assertIn("Browser exit confirmed", imported.summary)
        self.assertNotIn("Cleanup confirmed", imported.summary)
        self.assertIn("Profile", imported.notes)
        self.summary.write_text(json.dumps({"kind": "import", "cleanup_ok": False,
                                            "browser_exit_unknown": 2, "browser_exit_abnormal": 1}),
                                encoding="utf-8")
        imported = panel.result_review(self.batch)
        self.assertIn("Browser exit unconfirmed", imported.summary)
        self.assertIn("1 abnormal, 2 unknown", imported.issue)

    def test_invalid_or_oversized_summaries_are_rejected(self):
        self.report()
        for invalid in ('[]', '{"kind":"live"}', '{"cleanup_ok":"true"}', '{"total":1,"valid":2}',
                        '{"peak_clients":false}', '{"peak_world":-2}', '{"valid":1,"valid":1}',
                        '{"peak_world":5,"peak_clients":3}', ' ' * REPORT_LIMIT + '{}'):
            with self.subTest(example=invalid[:60]), self.assertRaises(ValueError):
                self.summary.write_text(invalid, encoding="utf-8")
                panel.result_review(self.batch)
        self.summary.unlink()
        with self.assertRaises(ValueError):
            panel.result_review(self.batch)
        with self.assertRaises(ValueError):
            panel.result_review(self.root / "other.json")

    def test_summary_must_belong_to_batch_and_describe_consistent_observations(self):
        self.report()
        for invalid in (dict(id="different_suite"), dict(cohorts=2), dict(kind="import", total=2),
                        dict(schema_version=True), dict(kind="login", peak_world=1),
                        dict(valid=0, peak_clients=1), dict(total=3, valid=2, invalid=0),
                        dict(interrupted="false")):
            with self.subTest(data=invalid), self.assertRaises(ValueError):
                self.summary.write_text(json.dumps(invalid), encoding="utf-8")
                panel.result_review(self.batch)
        self.summary.write_text('{"interrupted":true}', encoding="utf-8")
        self.assertIn("interrupted", panel.result_review(self.batch).issue)

    def test_invalid_ids_and_collisions_are_rejected(self):
        self.report()
        run = {"id": "run_001", "suite": "valid", "passed": True}
        for runs in ([], [run, run], [dict(run, id="../external")], [dict(run, passed="false")],
                     [dict(run, skipped="false")]):
            with self.subTest(runs=runs), self.assertRaises(ValueError):
                self.batch.write_text(json.dumps({"runs": runs}), encoding="utf-8")
                panel.result_review(self.batch)

    def test_launch_requires_review_and_plan_mutation_invalidates_preview(self):
        path = self.root.parent / "custom.json"
        raw = json.dumps(plan.template()).encode()
        path.write_bytes(raw)
        self.assertEqual(plan.read_plan(path), plan.parse_plan(raw))
        fake, buttons, _ = widgets()
        fake.filedialog.askopenfilename.return_value = str(path)
        launcher, designer, app = MagicMock(), MagicMock(), studio()
        package = "swg_test_studio.web_fleet."
        with patch.dict(sys.modules, {"tkinter": fake, package+"launcher": launcher,
                                      package+"designer": designer}), patch("subprocess.Popen") as start:
            panel.open_panel(app)
            review = buttons["Review and run…"]
            self.assertEqual(review["state"], "disabled")
            review["command"]()
            launcher.open_launcher.assert_not_called()
            buttons["Create or edit plan…"]["command"]()
            designer.open_designer.call_args.args[2](path)
            self.assertEqual(review["state"], "normal")
            path.write_bytes(raw+b" ")
            with self.assertRaisesRegex(ValueError, "changed"):
                review["command"]()
            launcher.open_launcher.assert_not_called()
            review["command"]()
            self.assertEqual(launcher.open_launcher.call_args.args[2], path)
            buttons["Library selection"]["command"]()
            self.assertEqual(review["state"], "disabled")
            start.assert_not_called()

    def test_headless_buttons_import_cancel_open_and_return_to_library(self):
        self.report(kind="import")
        tk, buttons, change = widgets()
        tk.filedialog.askopenfilename.side_effect = ["", str(self.summary), str(self.root / "wrong.json")]
        app = studio()
        with patch.dict(sys.modules, {"tkinter": tk}), patch("subprocess.Popen") as launch:
            panel.open_panel(app)
            view = buttons["Open in Run & Results…"]
            self.assertEqual(view["state"], "disabled")
            buttons["Inspect plan…"]["command"]()
            self.assertEqual(view["state"], "disabled")
            buttons["Import result…"]["command"]()
            self.assertEqual(view["state"], "normal")
            listing = tk.ttk.Treeview.return_value
            listing.insert.reset_mock()
            change("absent")
            listing.insert.assert_not_called()
            listing.set_children.assert_called_once_with("")
            self.assertEqual(view["state"], "disabled")
            view["command"]()
            app.show_result_window.assert_not_called()
            change("PROBE")
            self.assertEqual(view["state"], "normal")
            listing.selection_set.assert_called_with("probe_run")
            listing.set_children.assert_called_with("", "probe_run")
            listing.insert.assert_not_called()
            listing.selection.return_value = ("probe_run",)
            app.show_result_window.assert_not_called()
            view["command"]()
            app.show_result_window.assert_called_once()
            with self.assertRaises(ValueError):
                buttons["Import result…"]["command"]()
            change("")
            self.assertEqual(view["state"], "disabled")
            buttons["Library selection"]["command"]()
            self.assertEqual(view["state"], "disabled")
            launch.assert_not_called()
            app.job.assert_not_called()

    def test_large_read_does_not_reopen_closed_or_replaced_view(self):
        tk, buttons, _ = widgets()
        app = studio()
        self.root.mkdir()
        rows = [{"id": f"run_{i}", "suite": "idle_test", "passed": True} for i in range(4096)]
        self.batch.write_text(json.dumps({"runs": rows}), encoding="utf-8")
        self.summary.write_text('{"kind":"simulation"}', encoding="utf-8")
        tk.filedialog.askopenfilename.return_value = str(self.batch)
        with patch.dict(sys.modules, {"tkinter": tk}), patch("concurrent.futures.ThreadPoolExecutor") as pool:
            panel.open_panel(app)
            buttons["Import result…"]["command"]()
            view = buttons["Open in Run & Results…"]
            view["command"]()
            self.assertEqual(view["state"], "disabled")
            pending = pool.return_value.submit.return_value
            pending.done.side_effect = [False, True]
            app.root.after.call_args.args[1]()
            self.assertEqual(app.root.after.call_count, 2)
            buttons["Library selection"]["command"]()
            app.root.after.call_args.args[1]()
            pending.result.assert_not_called()
            buttons["Import result…"]["command"]()
            view["command"]()
            tk.Toplevel.return_value.winfo_exists.return_value = False
            app.root.after.call_args.args[1]()
            self.assertEqual(app.root.after.call_count, 3)
            pending.result.assert_not_called()
            app.show_result_window.assert_not_called()


class WorldPanelTests(unittest.TestCase):
    """Exercise the real offline importer and the existing Studio step reader."""

    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name).resolve()
        self.summary = self.root / "review" / "fleet-summary.json"
        self.batch = self.summary.with_name("batch-result.json")
        self.detail = self.batch.parent / "world_cohort" / "runs" / "web" / "result.json"

    @staticmethod
    def save(path, data):
        path.write_text(json.dumps(data), encoding="utf-8")

    def publish(self, observations=((1, 2), (1, 2)), *, dirty=False):
        clients = [dict(actor=i, samples=[[1000, 0], [3000, 30], [5000, 80]], hud=[1000, 5000],
                        logout_ms=5100, roster_ms=6200, closed_ms=6300,
                        clean=not dirty or i == 1, offline_ms=[6400, 6500]) for i in (1, 2)]
        ticks = [dict(process=1, game=i, window=[i * 1000 + 100, i * 1000 + 200], actors=list(group))
                 for i, group in enumerate(observations, 1)]
        source = self.root / "observations.json"
        self.save(source, dict(schema=world.SCHEMA, sha256="a" * 64, clients=clients, ticks=ticks))
        return world.import_world(source, self.batch.parent, expected_sha="a" * 64)

    def steps(self, review):
        app = studio()
        panel.open_results(app, review, "world_cohort")
        app.job.assert_not_called()
        sources, = app.show_result_window.call_args.args
        return [(s.name, s.status) for s in result_steps(sources["world_cohort"])]

    def test_pair_verdict_and_step_details_survive_relocation(self):
        self.publish()
        target = self.root / "moved report"
        self.batch.parent.rename(target)
        review = panel.result_review(target / self.batch.name)
        self.assertEqual(review, panel.result_review(target / self.summary.name))
        self.assertEqual(review.rows, [("world_cohort", "world_evidence", "Passed")])
        self.assertIn("Paired server observations 2/2", review.summary)
        self.assertIn("a" * 64, review.notes)
        self.assertFalse(review.issue)
        self.assertEqual(self.steps(review), [("actor_001", "Passed"), ("actor_002", "Passed"),
                                              ("joint_observations", "Passed")])

    def test_separate_valid_actors_never_become_a_joint_pass(self):
        self.publish(((1,), (1,), (2,), (2,)))
        view = panel.result_review(self.batch)
        self.assertIn("2 of 2 valid", view.summary)
        self.assertIn("Paired server observations 1/2", view.summary)
        self.assertIn("never verified together", view.issue)
        self.assertEqual(view.rows[0][2], "Failed")
        self.assertEqual(self.steps(view)[-1], ("joint_observations", "Failed"))

    def test_zero_observations_stay_failed_despite_responsive_huds_or_flipped_flags(self):
        summary = self.publish(())
        view = panel.result_review(self.batch)
        self.assertIn("Advancing HUD peak 2", view.summary)
        self.assertIn("Paired server observations 0/2", view.summary)
        self.assertIn("No actors", view.issue)
        self.assertEqual(view.rows[0][2], "Failed")
        self.assertTrue(all(result == "Failed" for _, result in self.steps(view)))
        self.save(self.summary, dict(summary, passed=True))
        for path, key in ((self.batch, "runs"), (self.detail, "cases")):
            data = json.loads(path.read_text(encoding="utf-8"))
            data["passed"] = True
            for row in data[key]:
                row["passed"] = True
                row.pop("error", None)
            self.save(path, data)
        with self.assertRaises(ValueError):
            panel.result_review(self.batch)

    def test_cleanup_failure_and_smaller_world_peak_remain_readable(self):
        self.publish(dirty=True)
        view = panel.result_review(self.summary)
        self.assertIn("Advancing HUD peak 2", view.summary)
        self.assertIn("Cleanup failed", view.issue)
        self.assertEqual(self.steps(view), [("actor_001", "Passed"), ("actor_002", "Failed"),
                                           ("joint_observations", "Failed")])

    def test_missing_or_inconsistent_world_summary_is_rejected(self):
        summary = self.publish()
        # The first world reports contained neither batch-identity field.
        self.save(self.summary, {k: v for k, v in summary.items() if k not in ("id", "cohorts")})
        self.assertFalse(panel.result_review(self.batch).issue)
        for key in summary:
            with self.subTest(missing=key), self.assertRaises(ValueError):
                self.save(self.summary, {k: v for k, v in summary.items() if k != key})
                panel.result_review(self.summary)
        for change in (dict(kind="import"), dict(sha="a" * 8), dict(sha=1), dict(passed=False),
                       dict(total=0, valid=0, invalid=0, peak_clients=0, peak_world=0, witness_ms=[]),
                       dict(peak_world=0, witness_ms=[]), dict(peak_world=1), dict(cleanup_ok=False),
                       dict(witness_ms=None), dict(witness_ms=[]), dict(witness_ms=[[1, 2]]),
                       dict(witness_ms=[[1, 2], [2, 4]]), dict(witness_ms=[[True, 2], [3, 4]]),
                       dict(witness_ms=[[1, 2], [3, 2**53]]), dict(witness_ms=[[1, 3], [2, 4]])):
            with self.subTest(change=change), self.assertRaises(ValueError):
                self.save(self.summary, {**summary, **change})
                panel.result_review(self.batch)

    def test_changed_or_ambiguous_result_cannot_be_opened_as_reviewed(self):
        self.publish()
        view = panel.result_review(self.summary)
        app = studio()
        report = json.loads(self.detail.read_text(encoding="utf-8"))
        first, second, joint = report["cases"]
        for change in (dict(passed=False), dict(suite="other_suite"), dict(operation="simulation"),
                       dict(cases=[first, second]), dict(cases=[first, first, joint]),
                       dict(cases=[dict(first, passed=False), second, joint]),
                       dict(cases=[first, second, dict(joint, passed=False)]),
                       dict(cases=[first, second, dict(joint, passed=1)]),
                       dict(cases=[first, second, dict(joint, error="failed")])):
            with self.subTest(change=change), self.assertRaises(ValueError):
                self.save(self.detail, {**report, **change})
                panel.open_results(app, view)
        self.detail.unlink()
        with self.assertRaises(ValueError):
            panel.open_results(app, view)
        self.save(self.detail, report)
        extra = self.detail.parent.parent / "other" / self.detail.name
        extra.parent.mkdir()
        self.save(extra, report)
        with self.assertRaises(ValueError):
            panel.open_results(app, view)
        app.show_result_window.assert_not_called()

    def test_world_batch_requires_one_matching_uninterrupted_cohort(self):
        self.publish()
        index = json.loads(self.batch.read_text(encoding="utf-8"))
        run, = index["runs"]
        for change in (dict(passed=False), dict(interrupted=True), dict(runs=[dict(run, id="another")]),
                       dict(runs=[dict(run, passed=False)]), dict(runs=[dict(run, skipped=True)]),
                       dict(runs=[dict(run, suite="web_import")]), dict(runs=[run, dict(run, id="extra")])):
            with self.subTest(change=change), self.assertRaises(ValueError):
                self.save(self.batch, {**index, **change})
                panel.result_review(self.batch)
