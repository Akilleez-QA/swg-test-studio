"""Offline authoring, format fidelity and desktop interaction tests."""
from concurrent.futures import ThreadPoolExecutor
from hashlib import sha256
import json
import os
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import MagicMock, patch

from swg_test_studio.web_fleet import designer, plan


def sample(mode="login"):
    doc = dict(plan.template(), id="three_rounds", kind=mode, clients=33, parallel=15,
               timeout_s=200, hold_s=40, stagger_ms=750)
    if mode != "simulation":
        doc["wasm_sha256"] = "0123456789abcdef" * 4
    for i, host in enumerate(doc["hosts"]):
        host.update(cpu_cores=9.75, cpu_per_client=1.125, available_mib=24111.5,
                    reserve_mib=4096 + 128 * i, rss_per_client_mib=1200 + 128 * i)
        if mode != "simulation":
            host["port"] = 31000 + i
    return doc


class DesignerTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name).resolve()
        self.path = self.root / "input.json"

    def write(self, data):
        self.path.write_text(json.dumps(data), encoding="utf-8")
        return self.path

    def test_all_modes_round_trip_every_budget_with_cli_digest(self):
        for mode in ("simulation", "login", "multi"):
            with self.subTest(mode=mode):
                original = sample(mode)
                source = self.write(original)
                before = source.read_bytes()
                draft = designer.Draft.load(source)
                target = self.root / "plans" / (mode + ".json")
                parsed, expected = draft.compile()
                saved = draft.save_new(target)
                self.assertEqual(saved, parsed)
                self.assertEqual(saved, plan.read_plan(target))
                self.assertEqual(target.read_bytes(), expected)
                self.assertEqual(json.loads(expected), original)
                self.assertEqual(sha256(expected).hexdigest(), parsed.sha256)
                self.assertEqual(before, source.read_bytes())
                if os.name == "posix":
                    self.assertEqual(target.stat().st_mode & 0o777, 0o600)

    def test_live_parser_is_shared_and_never_needs_a_disk_preview(self):
        draft = designer.Draft.from_data(plan.template())
        with patch.object(plan, "parse_plan", wraps=plan.parse_plan) as parse:
            parsed, raw = draft.compile()
            parse.assert_called_once_with(raw)
        self.assertEqual(json.loads(raw), plan.template())
        self.assertEqual(list(self.root.iterdir()), [])
        title, timing = designer.preview(parsed)
        self.assertIn("16 at once", title)
        self.assertIn("3 waves", title)
        self.assertIn("6 host groups", title)
        self.assertIn("12.6 s spacing", timing)
        self.assertIn("137.4 s left", timing)

    def test_spacing_uses_real_assignment_and_respects_strict_deadline(self):
        draft = designer.Draft.from_data(sample())
        draft.fields.update(parallel="3", clients="4", hold_s="10", timeout_s="11", stagger_ms="999")
        parsed, _ = draft.compile()
        title, timing = designer.preview(parsed)
        self.assertIn("2 waves", title)
        self.assertIn("Largest group 2", timing)
        self.assertIn("0.001 s left", timing)
        draft.fields["stagger_ms"] = "1000"
        with self.assertRaisesRegex(ValueError, "startup"):
            draft.save_new(self.path)
        self.assertFalse(self.path.exists())

    def test_full_fleet_has_distinct_editable_hosts_and_no_silent_truncation(self):
        draft = designer.Draft.single()
        draft.fields.update(clients="16384", parallel="16384", stagger_ms="1000", timeout_s="300")
        draft.hosts[0].update(id="worker_02", slots="128", cpu_cores="128",
                              available_mib="131072", rss_per_client_mib="256")
        self.assertEqual(draft.add(0, count=127), 1)
        self.assertEqual(len({h["id"] for h in draft.hosts}), 128)
        parsed, _ = draft.compile()
        self.assertEqual(parsed.width, 16384)
        self.assertIn("16,384 at once", designer.preview(parsed)[0])
        with self.assertRaises(ValueError):
            draft.add()
        draft.hosts[1]["cpu_cores"] = "1"
        self.assertEqual(draft.hosts[0]["cpu_cores"], "128")
        self.assertEqual(draft.remove(127), 126)
        self.assertEqual(draft.add(), 127)
        self.assertEqual(len({h["id"] for h in draft.hosts}), 128)
        with self.assertRaises(ValueError):
            designer.Draft.single().remove(0)

    def test_simulation_never_inherits_worker_build_or_port_fields(self):
        doc = sample("multi")
        draft = designer.Draft.from_data(doc)
        draft.fields["kind"] = "simulation"
        parsed, raw = draft.compile()
        self.assertNotIn(b"wasm_sha256", raw)
        self.assertNotIn(b"port", raw)
        self.assertEqual(parsed.kind, "simulation")
        draft.fields["kind"] = "multi"
        self.assertEqual(json.loads(draft.compile()[1]), doc)

    def test_invalid_and_non_declarative_inputs_never_become_plans(self):
        for key in ("command", "token", "credentials", "target", "argv"):
            for local in (True, False):
                data = sample()
                (data["hosts"][0] if local else data)[key] = "private-value"
                with self.subTest(key=key, local=local), self.assertRaises(ValueError) as error:
                    designer.Draft.load(self.write(data))
                self.assertNotIn("private-value", str(error.exception))
        for raw in (b'{"id":1,"id":2}', b" " * (plan.MAX_BYTES + 1), b'\xff'):
            self.path.write_bytes(raw)
            with self.assertRaises(ValueError):
                designer.Draft.load(self.path)
        bad = self.root / "bad.json"
        for key, text in (("slots", "true"), ("port", "0"), ("cpu_cores", "NaN"),
                          ("cpu_per_client", "0"), ("available_mib", "1e999"), ("reserve_mib", "1.5"),
                          ("rss_per_client_mib", ""), ("id", "worker_01")):
            draft = designer.Draft.from_data(sample())
            draft.hosts[1][key] = text
            with self.subTest(key=key), self.assertRaises(ValueError):
                draft.save_new(bad)
            self.assertFalse(bad.exists())

    def test_blocked_plan_is_editable_but_cannot_be_saved_until_repaired(self):
        doc = sample()
        doc["hosts"][0]["available_mib"] = 1
        draft = designer.Draft.load(self.write(doc))
        title, reason = designer.preview(draft.compile()[0])
        self.assertIn("Blocked", title)
        self.assertIn("memory", reason)
        copy = self.root / "repaired.json"
        with self.assertRaisesRegex(ValueError, "memory"):
            draft.save_new(copy)
        self.assertFalse(copy.exists())
        draft.hosts[0]["available_mib"] = "20000"
        self.assertFalse(draft.save_new(copy).blocked)
        self.assertTrue(plan.read_plan(self.path).blocked)

    def test_exclusive_creation_survives_concurrent_saves(self):
        draft = designer.Draft.single()
        def attempt(_):
            try:
                draft.save_new(self.path)
                return 1
            except FileExistsError:
                return 0
        with ThreadPoolExecutor(max_workers=8) as pool:
            self.assertEqual(sum(pool.map(attempt, range(16))), 1)
        before = self.path.read_bytes()
        draft.fields["clients"] = "55"
        with self.assertRaises(FileExistsError):
            draft.save_new(self.path)
        self.assertEqual(self.path.read_bytes(), before)

    def test_linked_input_destination_and_directory_are_rejected(self):
        self.write(sample())
        alias = self.root / "alias.json"
        parent = self.root / "linked"
        try:
            alias.symlink_to(self.path)
            parent.symlink_to(self.root, target_is_directory=True)
        except OSError:
            self.skipTest("No symlink support")
        with self.assertRaises(ValueError):
            designer.Draft.load(alias)
        for target in (alias, parent / "other.json"):
            with self.assertRaises(ValueError):
                designer.Draft.single().save_new(target)
        self.assertFalse((self.root / "other.json").exists())


class Variable:
    def __init__(self, *, master):
        self.value = ""

    def trace_add(self, mode, callback):
        self.changed = callback
        return "test-trace"

    def trace_remove(self, mode, token):
        self.changed = None

    def get(self):
        return self.value

    def set(self, value):
        self.value = value
        self.changed()


class DialogTests(unittest.TestCase):
    """Run the real dialog callbacks on private widget doubles, including traces."""
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name).resolve()
        self.app = MagicMock()
        self.app.library.workspace = self.root
        self.app.guarded.side_effect = lambda action: action()
        self.callback = MagicMock()
        self.tk = MagicMock()
        self.window = self.tk.Toplevel.return_value
        self.table = self.tk.ttk.Treeview.return_value
        self.buttons = {}
        self.inputs = {}
        self.timers = {}

        def control(_, **opts):
            widget = MagicMock()
            widget.configure.side_effect = opts.update
            if "text" in opts:
                self.buttons[opts["text"]] = opts
            else:
                self.inputs[opts["textvariable"]] = opts
            return widget

        def enqueue(delay, action):
            timer = object()
            self.timers[timer] = action
            return timer

        self.tk.StringVar.side_effect = Variable
        self.tk.ttk.Entry.side_effect = control
        self.tk.ttk.Combobox.side_effect = control
        self.tk.ttk.Button.side_effect = control
        self.window.after.side_effect = enqueue
        self.window.after_cancel.side_effect = self.timers.pop
        self.tk.messagebox.askyesno.return_value = True
        with patch.dict(sys.modules, {"tkinter": self.tk}):
            result = designer.open_designer(self.app, self.app.root, self.callback)
        self.assertIs(result, self.window)
        seed = designer.Draft.single()
        variables = iter(self.inputs)
        self.fields = {key: next(variables) for key in seed.fields}
        self.host = {key: next(variables) for key in seed.hosts[0]}
        self.save = self.buttons["Save new copy…"]

    def settle(self):
        self.assertEqual(len(self.timers), 1)
        self.timers.popitem()[1]()

    def select(self, number):
        self.table.selection.return_value = (str(number),)
        self.table.bind.call_args.args[1](None)

    def press(self, name):
        self.buttons[name]["command"]()

    def test_open_edit_switch_hosts_and_save_callback_once(self):
        doc = sample("multi")
        source = self.root / "loaded.json"
        source.write_text(json.dumps(doc), encoding="utf-8")
        original = source.read_bytes()
        self.assertEqual(self.inputs[self.host["port"]]["state"], "disabled")
        self.tk.filedialog.askopenfilename.return_value = str(source)
        self.press("Open plan…")
        self.assertEqual(self.fields["kind"].get(), "multi")
        self.assertEqual(self.inputs[self.host["port"]]["state"], "normal")
        self.host["port"].set("")
        self.host["slots"].set("11")
        self.assertEqual(self.save["state"], "disabled")
        self.settle()
        self.assertEqual(self.save["state"], "disabled")
        self.select(1)
        self.assertEqual(self.host["port"].get(), "31001")
        self.host["cpu_per_client"].set("1.5")
        self.select(0)
        self.assertEqual(self.host["slots"].get(), "11")
        self.assertEqual(self.host["port"].get(), "")
        self.host["port"].set("42001")
        self.fields["kind"].set("simulation")
        self.assertEqual(self.inputs[self.fields["wasm_sha256"]]["state"], "disabled")
        self.fields["kind"].set("login")
        self.settle()
        self.assertEqual(self.save["state"], "normal")
        target = self.root / "copy.json"
        self.tk.filedialog.asksaveasfilename.side_effect = ["", str(source), str(target)]
        with patch("subprocess.Popen") as launch:
            self.press("Save new copy…")
            self.press("Save new copy…")
            self.tk.messagebox.showerror.assert_called_once()
            self.callback.assert_not_called()
            self.window.destroy.assert_not_called()
            self.press("Save new copy…")
            launch.assert_not_called()
        self.app.job.assert_not_called()
        self.callback.assert_called_once_with(target)
        self.window.destroy.assert_called_once()
        self.assertEqual(original, source.read_bytes())
        saved = json.loads(target.read_bytes())
        self.assertEqual(saved["kind"], "login")
        self.assertEqual(saved["hosts"][0]["port"], 42001)
        self.assertEqual(saved["hosts"][1]["cpu_per_client"], 1.5)
        self.assertEqual(saved["wasm_sha256"], doc["wasm_sha256"])

    def test_template_add_bulk_copy_remove_and_cancel_preserve_state(self):
        self.assertEqual(self.buttons["Remove"]["state"], "disabled")
        self.press("Use template")
        self.assertEqual(self.fields["clients"].get(), "48")
        self.press("Add host")
        self.assertEqual(self.host["id"].get(), "worker_03")
        self.host["cpu_cores"].set("2.75")
        self.tk.simpledialog.askinteger.return_value = 125
        self.press("Duplicate…")
        self.assertEqual(self.host["id"].get(), "worker_04")
        self.assertEqual(self.host["cpu_cores"].get(), "2.75")
        self.assertEqual(self.buttons["Add host"]["state"], "disabled")
        self.assertEqual(self.buttons["Duplicate…"]["state"], "disabled")
        self.assertFalse(self.timers)
        self.press("Remove")
        self.assertEqual(self.buttons["Add host"]["state"], "normal")
        self.tk.messagebox.askyesno.return_value = False
        self.press("New single host")
        self.press("Cancel")
        self.window.destroy.assert_not_called()
        self.assertEqual(self.fields["clients"].get(), "48")
        self.tk.messagebox.askyesno.return_value = True
        self.press("New single host")
        self.assertEqual(self.fields["clients"].get(), "1")
        self.fields["clients"].set("2")
        self.press("Cancel")
        self.assertFalse(self.timers)
        self.window.destroy.assert_called_once()
        self.callback.assert_not_called()

    def test_parent_destroy_releases_deferred_callbacks_and_variable_traces(self):
        self.host["slots"].set("8")
        self.assertTrue(self.timers)
        handlers = {call.args[0]: call.args[1] for call in self.window.bind.call_args_list}
        handlers["<Destroy>"](MagicMock(widget=self.window))
        self.assertFalse(self.timers)
        self.assertTrue(all(v.changed is None for v in self.inputs))
