"""Headless desktop checks. Real reservations only in a temporary rehearsal workspace."""
from hashlib import sha256
import json
from pathlib import Path
from types import SimpleNamespace
import tempfile
import time
import unittest
from unittest.mock import MagicMock, patch

from swg_test_studio.web_fleet import launcher, panel, plan, runner


class _Variable:
    def __init__(self, master, value=""):
        self.value = value
        self.notify = lambda: None

    def get(self):
        return self.value

    def set(self, value):
        self.value = value
        self.notify()

    def trace_add(self, mode, callback):
        self.notify = callback
        return "registered"

    def trace_remove(self, mode, key):
        if mode != "write" or key != "registered":
            raise ValueError("Mismatched callback")
        self.notify = lambda: None


def _data(kind="login"):
    data = dict(plan.template(), kind=kind)
    if kind != "simulation":
        data["wasm_sha256"] = "ab" * 32
        for i, host in enumerate(data["hosts"]):
            host["port"] = 22000 + i
    return data


class LauncherTests(unittest.TestCase):
    def setUp(self):
        pin = patch.dict("os.environ", SWG_WEB_TEST_SERVER="10.23.0.7:45001")
        pin.start()
        self.addCleanup(pin.stop)
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name).resolve()
        self.path = self.root / "plan.json"
        self.workspace = self.root / "studio"
        self.studio = MagicMock()
        self.studio.library.workspace = self.workspace
        self.studio.guarded.side_effect = lambda action: action()
        self.results = []
        self.parent, self.tk = MagicMock(), MagicMock()
        self.tk.StringVar = self.tk.BooleanVar = _Variable
        self.tk.ttk.Button.side_effect = lambda *a, **kw: MagicMock()
        self.tk.ttk.Label.side_effect = lambda *a, **kw: MagicMock()
        tree = self.tk.ttk.Treeview.return_value
        tree.selection_set.side_effect = lambda key: setattr(tree.selection, "return_value", (key,))
        self.enterContextCompat(patch.dict("sys.modules", {"tkinter": self.tk}))
        # A regression in any case below must not contact a worker.
        self.command = self.enterContextCompat(patch.object(runner, "command", side_effect=AssertionError))
        self.exchange = self.enterContextCompat(patch.object(runner, "exchange", side_effect=AssertionError))

    def enterContextCompat(self, context):
        # Test Studio also supports Python 3.10.
        value = context.start()
        self.addCleanup(context.stop)
        return value

    def window(self, kind="login", data=None):
        self.path.write_text(json.dumps(data or _data(kind)), encoding="utf-8")
        return launcher._Launcher(self.studio, self.parent, self.path, self.results.append)

    def bind(self, dialog, values=("local", "qa_peer")):
        for host, target in zip(dialog.plan.hosts, values):
            dialog.rows.selection_set(host.id)
            dialog._select()
            dialog.alias.set(target)

    @staticmethod
    def accept(dialog):
        dialog.checked.set(True)
        dialog._review()

    def finish(self, dialog):
        deadline = time.monotonic() + 6
        while dialog.job is not None and time.monotonic() < deadline:
            dialog._poll()
            time.sleep(0.005)
        self.assertIsNone(dialog.job, "Desktop worker did not publish a terminal event")
        self.command.assert_not_called()
        self.exchange.assert_not_called()

    def test_open_is_inert_and_shows_exact_bytes_and_budgets(self):
        data = _data()
        self.path.write_bytes(json.dumps(data).encode("utf-8") + b" \n")
        with patch.object(launcher, "DesktopJob") as job:
            window = launcher.open_launcher(self.studio, self.parent, self.path, self.results.append)
        self.assertIs(window, self.tk.Toplevel.return_value)
        job.assert_not_called()
        self.assertFalse(self.workspace.exists())
        fields = [c.args[1] for c in self.tk.ttk.Entry.return_value.insert.call_args_list]
        self.assertEqual(fields, [str(self.path), sha256(self.path.read_bytes()).hexdigest(), data["wasm_sha256"]])
        row = self.tk.ttk.Treeview.return_value.insert.call_args_list[0].kwargs["values"]
        self.assertEqual(row[:5], ("worker_01", "Unassigned", 22000, 8, 8))
        self.assertEqual(row[-5:], (8, 1, 24576, 4096, 1536))

    def test_blocked_unknown_and_linked_plans_are_rejected_before_window(self):
        data = _data()
        data["hosts"][0]["available_mib"] = 0
        with self.assertRaisesRegex(ValueError, "no available capacity"):
            self.window(data=data)
        with self.assertRaisesRegex(ValueError, "Unknown or missing"):
            self.window(data=dict(_data(), extra="should never be rendered"))
        with self.assertRaisesRegex(ValueError, "256 KiB"):
            self.path.write_bytes(b" " * (plan.MAX_BYTES + 1))
            launcher._preview(self.path)
        self.tk.Toplevel.assert_not_called()
        link = self.root / "symlink"
        try:
            link.symlink_to(self.path)
        except OSError:
            self.skipTest("Symlink unavailable")
        with self.assertRaisesRegex(ValueError, "regular"):
            launcher._preview(link)

    def test_live_requires_distinct_explicit_targets_and_review_of_latest_values(self):
        with patch.object(launcher, "DesktopJob") as job:
            dialog = self.window("multi")
            for aliases in (("", ""), ("local", ""), ("local", "local"), ("local", "user@host"),
                            ("local", "--extra"), ("local", "qa peer"), ("local", "other=qa")):
                self.bind(dialog, aliases)
                dialog._start()
                job.assert_not_called()
            self.bind(dialog)
            dialog._start()
            self.accept(dialog)
            self.assertTrue(dialog.checked.get())
            dialog.alias.set("another_peer")
            self.assertFalse(dialog.checked.get())
            dialog._start()
            self.accept(dialog)
            dialog.folder.set(str(self.root / "new"))
            self.assertFalse(dialog.checked.get())
            dialog._start()
            job.assert_not_called()
            self.accept(dialog)
            dialog.rows.selection_set("worker_01")
            dialog._select()
            self.assertTrue(dialog.checked.get())
            dialog._start()
            dialog._start()
            job.assert_called_once_with(self.workspace)
            job.return_value.start.assert_called_once_with(
                self.path, sha256(self.path.read_bytes()).hexdigest(), self.root / "new",
                bindings=("worker_01=local", "worker_02=another_peer"), live=True)
            dialog.window.after.assert_called_once_with(100, dialog._poll)

    def test_invalid_output_and_malformed_rehearsal_targets_do_not_start(self):
        dialog = self.window("simulation")
        with patch.object(launcher, "DesktopJob") as job:
            for bad in ("", "relative", str(self.root / ".." / "other"), "/tmp/bad\npath"):
                dialog.folder.set(bad)
                dialog._start()
            dialog.folder.set(str(self.root / "new"))
            dialog.targets["worker_01"] = "local"
            dialog._start()
            job.assert_not_called()

    def test_keyboard_binding_for_128_hosts_never_launches_a_worker(self):
        data = _data()
        data["hosts"] = [dict(data["hosts"][0], id=f"worker_{i:03d}", port=22000+i) for i in range(128)]
        with patch.object(launcher, "DesktopJob") as job:
            dialog = self.window(data=data)
            for i in range(128):
                self.assertEqual(dialog.selected, f"worker_{i:03d}")
                dialog.alias.set(f"alias_{i:03d}")
                self.assertEqual(dialog._next_target(None), "break")
            self.assertEqual(dialog.selected, "worker_000")
            self.assertEqual(dialog.alias.get(), "alias_000")
            self.accept(dialog)
            self.assertEqual(len(dialog.reviewed[2]), 128)
            self.assertEqual(dialog.reviewed[2][-1], "worker_127=alias_127")
            self.assertEqual(dialog._next_target(None), "break")
            self.assertTrue(dialog.checked.get())
            job.assert_not_called()

    def test_real_rehearsal_opens_the_published_summary_once(self):
        dialog = self.window("simulation")
        output = Path(dialog.folder.get())
        self.assertFalse(output.exists())
        dialog._start()
        self.finish(dialog)
        self.assertEqual(self.results, [output / "fleet-summary.json"])
        review = panel.result_review(self.results[0])
        self.assertIn("Peak reserved 16", review.summary)
        self.assertIn("No clients launched", dialog.status.configure.call_args.kwargs["text"])
        dialog._start()
        self.assertIsNone(dialog.job)
        self.assertEqual(len(self.results), 1)

    def test_replacing_the_file_after_approval_stops_before_worker_and_output(self):
        dialog = self.window("login")
        self.bind(dialog)
        self.accept(dialog)
        self.path.write_bytes(self.path.read_bytes() + b" ")
        dialog._start()
        self.finish(dialog)
        self.assertFalse(dialog.checked.get())
        self.assertIn("changed", dialog.status.configure.call_args.kwargs["text"].lower())
        self.assertFalse(Path(dialog.folder.get()).exists())
        self.assertFalse(self.results)

    def test_provisional_counts_do_not_claim_verified_clients(self):
        with patch.object(launcher, "DesktopJob") as job:
            dialog = self.window()
            self.bind(dialog)
            self.accept(dialog)
            dialog._start()
            job.return_value.poll.return_value = [
                {"event": "wave", "wave": 1, "reserved": 16},
                {"event": "wave_progress", "wave": 1, "elapsed_s": 12, "queued": 6,
                 "waiting": {"meter": 2, "gateway": 1}, "presenting": 3, "holding": 2,
                 "reported": 1, "finished": 1}]
            dialog._poll()
            text = dialog.status.configure.call_args.kwargs["text"]
            for part in ("Provisional", "6 queued", "3 starting", "2 awaiting frame meter", "2 holding",
                         "1 awaiting closure"):
                self.assertIn(part, text)
            self.assertFalse(self.results)
            job.return_value.poll.return_value = [{"event": "wave_done", "wave": 1, "passed": True, "completed": 16}]
            dialog._poll()
            dialog.progress.configure.assert_called_with(value=1)
            self.assertFalse(self.results)

    def test_close_and_cancel_wait_for_report_and_preserve_late_verdict(self):
        with patch.object(launcher, "DesktopJob") as job:
            dialog = self.window()
            self.bind(dialog)
            self.accept(dialog)
            dialog._start()
            dialog._stop()
            dialog._close()
            dialog._close()
            job.return_value.cancel.assert_called_once()
            dialog.window.destroy.assert_not_called()
            summary = dict(kind="login", passed=False, interrupted=True, valid=0, total=16,
                           cleanup_ok=False, peak_clients=0)
            job.return_value.poll.return_value = [{"event": "fleet_result", "summary": summary,
                                                   "report": str(self.root / "batch-result.json")}]
            dialog._poll()
            self.assertEqual(self.results, [self.root / "fleet-summary.json"])
            text = dialog.status.configure.call_args.kwargs["text"]
            self.assertIn("Interrupted", text)
            self.assertIn("Cleanup unconfirmed", text)
            dialog.window.destroy.assert_called_once()
            summary.update(interrupted=False, passed=True, cleanup_ok=True, valid=16, peak_clients=16)
            self.assertIn("Login client peak 16", launcher._verdict(summary))

    def test_parent_destruction_cancels_once_and_disarms_timer(self):
        with patch.object(launcher, "DesktopJob") as job:
            dialog = self.window()
            self.bind(dialog)
            self.accept(dialog)
            dialog._start()
            dialog._destroyed(SimpleNamespace(widget=dialog.status))
            job.return_value.cancel.assert_not_called()
            for _ in range(2):
                dialog._destroyed(SimpleNamespace(widget=dialog.window))
            job.return_value.cancel.assert_called_once()
            dialog.window.after_cancel.assert_called_once_with(dialog.window.after.return_value)
            self.assertIsNone(dialog.reviewed)
            self.assertFalse(dialog.targets)
            self.assertIsNone(getattr(dialog.alias.notify, "__self__", None))
            self.assertIsNone(getattr(dialog.folder.notify, "__self__", None))
            dialog._poll()
            job.return_value.poll.assert_not_called()
            self.assertFalse(self.results)

    def test_bound_worker_guard_and_panel_closed_before_callback(self):
        dialog = self.window("multi")
        self.parent.winfo_exists.return_value = False
        summary = dict(kind="multi", passed=False, interrupted=False, valid=0, total=16, guard_exit=78,
                       cleanup_ok=True, peak_clients=0)
        dialog._finish({"event": "fleet_result", "summary": summary, "report": str(self.root / "batch-result.json")})
        self.assertIn("Launch blocked", dialog.status.configure.call_args.kwargs["text"])
        self.assertIn("Responsive panel peak 0", launcher._verdict(summary))
        self.assertFalse(self.results)
        summary.update(guard_exit=75)
        self.assertIn("Launch deferred", launcher._verdict(summary))


if __name__ == "__main__":
    unittest.main()
