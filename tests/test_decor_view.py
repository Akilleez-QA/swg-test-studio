"""Mapped Studio workflows. Run with DECOR_CANVAS_TK=1 on an isolated Xvfb."""
import os
import time
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from swg_test_studio import decor_plan as plan


@unittest.skipUnless(os.environ.get("DECOR_CANVAS_TK") == "1", "Set DECOR_CANVAS_TK=1 under Xvfb")
class DecoratorWindowTests(unittest.TestCase):
    def setUp(self):
        from swg_test_studio import decor_view as ui

        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.folder = Path(temp.name)
        self.root = ui.tk.Tk()
        self.errors = errors = []
        self.root.report_callback_exception = lambda kind, value, trace: errors.append(value)
        self.addCleanup(self.assertEqual, self.errors, [])
        self.addCleanup(self.root.destroy)
        if "clam" in ui.ttk.Style(self.root).theme_names():
            ui.ttk.Style(self.root).theme_use("clam")
        self.dialog = self.mock(ui, "dialog")
        self.files = self.mock(ui, "filedialog")
        self.messages = self.mock(ui, "messagebox")
        self.messages.askyesno.return_value = False
        self.ui = ui
        self.app = ui.Decorator(self.root, plans=[plan.blank("Workshop", 14, 10, room="west"),
                                                 plan.blank("Annex", floor=-2, room="east")])
        self.root.update()
        self.assertTrue(self.app.map.canvas.winfo_ismapped())
        self.assertTrue(self.app.results.winfo_ismapped())

    def mock(self, module, name):
        handle = patch.object(module, name)
        self.addCleanup(handle.stop)
        return handle.start()

    @staticmethod
    def widgets(parent, kind):
        todo = [parent]
        while todo:
            node = todo.pop()
            if isinstance(node, kind):
                yield node
            todo.extend(node.winfo_children())

    def click(self, text):
        kinds = (self.ui.ttk.Button, self.ui.ttk.Checkbutton)
        button, = [node for node in self.widgets(self.root, kinds) if node.cget("text") == text]
        self.assertTrue(button.winfo_ismapped(), text)
        self.assertFalse(button.instate(["disabled"]), text)
        button.invoke()
        self.root.update()
        self.assertEqual(self.errors, [])

    def wait_for(self, field, owner=None):
        if owner is None:
            owner = self.app
        # Pump real Tk events, including the worker's mailbox poll, with a
        # bounded watchdog. Never block the queue by joining the worker here.
        tick = self.ui.tk.BooleanVar(self.root)
        until = time.monotonic() + 5
        while getattr(owner, field) is not None and time.monotonic() < until:
            self.root.after(10, tick.set, True)
            self.root.wait_variable(tick)
        self.root.update()
        self.assertIsNone(getattr(owner, field))
        self.assertEqual(self.errors, [])

    def load_kit(self):
        catalog, bounds = self.folder / "kit.tsv", self.folder / "bounds.tsv"
        catalog.write_text("template\tlabel\tappearance\ttags\tquantity\n"
                           "object/demo/table.iff\tDesk\tbench.apt\tworkshop\t1\n"
                           "object/demo/light.iff\tLamp\tlamp.apt\tworkshop\t1\n"
                           "object/demo/store.iff\tCrate\tcrate.apt\tstorage\t2\n", encoding="utf-8")
        bounds.write_text("appearance\tprofile\tmode\txmin\tymin\tzmin\txmax\tymax\tzmax\n"
                          "bench.apt\t28\trigid\t-4\t0\t-3\t4\t5\t3\n"
                          "bench.apt\t35\trigid\t-1\t-.1\t-.5\t1\t.9\t.5\n"
                          "lamp.apt\t35\trigid\t0\t-.05\t-.1\t.2\t.35\t.1\n"
                          "crate.apt\t35\trigid\t-.3\t0\t-.3\t.3\t.5\t.3\n", encoding="utf-8")
        self.dialog.return_value = {"catalog": str(catalog), "bounds": str(bounds), "profile": "35", "aliases": ""}
        self.click("Import TSV…")
        self.wait_for("pending_load")
        self.messages.showerror.assert_not_called()
        self.assertEqual(len(self.app.rows), 3)
        self.assertEqual(self.app.current_row()["box"], [-1, -.1, -.5, 1, .9, .5])
        self.assertFalse(self.app.load_button.instate(["disabled"]))

    def switch(self, index):
        self.app.location.current(index)
        self.app.location.event_generate("<<ComboboxSelected>>")
        self.root.update()
        self.assertEqual(self.errors, [])

    def pick(self, key):
        self.app.tabs.select(1)
        self.root.update()
        self.app.contents.selection_set(key)
        self.root.update()

    def apply(self, **values):
        for name, value in values.items():
            self.app.values[name].set(str(value))
        self.click("Apply")

    def test_close_during_fit_unhooks_tcl_callbacks_and_cancels_poll(self):
        from threading import Event

        from swg_test_studio import decor_batch_view

        ended = Event()

        def waiting(_messages, stop, *_):
            if stop.wait(3):
                ended.set()

        box = self.app.batch()
        box.designs.set("some-library.json")
        variables = (box.designs, box.layout)
        self.assertTrue(all(var.trace_info() for var in variables))
        with patch.object(decor_batch_view, "_fit", waiting):
            box.preview.invoke()
            poll = box.pending
            self.assertIsNotNone(poll)
            box.destroy()
            self.assertTrue(ended.wait(3))
        self.assertNotIn(poll, self.root.tk.call("after", "info"))
        self.assertTrue(all(not var.trace_info() for var in variables))
        self.root.update()
        self.assertEqual(self.errors, [])

    def test_parent_teardown_releases_editor_callbacks(self):
        import gc
        import weakref

        parent = self.ui.tk.Toplevel(self.root)
        editor = self.ui.Decorator(parent)
        source = self.folder / "table.tsv"
        source.write_text("template\tlabel\nobject/demo/table.iff\tDesk\n", encoding="utf-8")
        editor.load(source)
        self.wait_for("pending_load", editor)
        self.assertEqual(editor.rows[0]["label"], "Desk")
        dialog = editor.batch()
        self.root.update()
        query = editor.query
        path = dialog.designs
        refs = [weakref.ref(obj) for obj in (editor, editor.parts, dialog)]
        parent.destroy()
        self.assertFalse(query.trace_info())
        self.assertFalse(path.trace_info())
        del editor, dialog
        gc.collect()
        self.assertTrue(all(ref() is None for ref in refs))

    def test_fit_designs_previews_and_saves_both_rooms_then_replays(self):
        from swg_test_studio import decor_batch_view as preview
        from swg_test_studio.decor_examples import example

        source, layout, out = [self.folder / name for name in ("library", "layout", "fitted")]
        plan.write_data(source, example())
        original = plan.digest(self.app.draft.plans)
        files = self.mock(preview, "filedialog")
        self.click("Fit designs…")
        box, = [w for w in self.root.winfo_children() if isinstance(w, preview.FitDesigns)]
        self.assertTrue(box.preview.instate(["disabled"]))
        box.designs.set(str(source))
        box.scope.current(1)
        box.scope.event_generate("<<ComboboxSelected>>")
        box.preview.invoke()
        self.wait_for("pending", box)
        self.assertEqual(box.report["added"], 28, box.status.get())
        self.assertEqual(len(box.tree.get_children()), 2)
        box.tree.selection_set("1")
        self.root.update()
        self.assertEqual(box.map.plan["floor"], -2)
        self.assertEqual(len(box.map._highlights), 14)
        self.assertIsNone(box.map.on_move)
        inspector = box.inspect()
        self.root.update()
        self.assertTrue(inspector.winfo_ismapped())
        inspector.destroy()

        files.asksaveasfilename.side_effect = [str(layout), str(out), str(source)]
        box.save_layout.invoke()
        box.save_book.invoke()
        box.save_book.invoke()
        self.assertIn("Could not save", box.status.get())
        self.assertEqual(plan.read_data(source), example())
        self.assertEqual(plan.read_data(out), box.result)
        box.scope.current(2)
        box.scope.event_generate("<<ComboboxSelected>>")
        self.assertTrue(box.save_book.instate(["disabled"]))
        box.layout.set(str(layout))
        box.preview.invoke()
        self.wait_for("pending", box)
        self.assertEqual(plan.read_data(out), box.result)
        self.assertEqual(plan.digest(self.app.draft.plans), original)
        box.destroy()

    def test_batch_cancellation_failure_and_no_fit_do_not_enable_save(self):
        from swg_test_studio.decor_examples import example

        source = self.folder / "library"
        box = self.app.batch()
        box.designs.set(str(source))
        box.preview.invoke()
        self.wait_for("pending", box)
        self.assertIn("regular file", box.status.get())
        plan.write_data(source, example())
        box.preview.invoke()
        box.preview.invoke()
        self.wait_for("pending", box)
        self.assertIn("cancelled", box.status.get())
        self.assertTrue(box.save_book.instate(["disabled"]))
        box.destroy()

        self.app.install([plan.blank(width=1, depth=1)])
        box = self.app.batch()
        box.designs.set(str(source))
        box.preview.invoke()
        self.wait_for("pending", box)
        self.assertIn("No clear space", box.detail.get())
        self.assertTrue(box.save_layout.instate(["disabled"]))
        self.assertTrue(box.save_book.instate(["disabled"]))
        box.destroy()

    def test_height_and_whole_book_materials_follow_the_current_room(self):
        app = self.app
        self.load_kit()
        self.dialog.return_value = {"x": "-3", "z": "-1", "gap": ".4", "columns": "2"}
        self.click("Line up…")
        self.click("Height view")
        inspector = app.height_window
        self.assertTrue(inspector.winfo_ismapped())
        self.click("Height view")
        self.assertIs(inspector, app.height_window)
        app.tabs.select(2)
        self.root.update()
        self.assertEqual(len(app.parts.rows), 3)
        self.assertIn("4 additions", app.parts.summary.get())
        self.switch(1)
        self.assertFalse(inspector.winfo_exists())
        self.assertTrue(app.parts.kit.instate(["disabled"]))
        self.assertEqual(app.parts.rows, [])
        app.parts.scope.current(1)
        app.parts.scope.event_generate("<<ComboboxSelected>>")
        self.root.update()
        self.assertIn("2 rooms", app.parts.summary.get())
        kit = self.folder / "exported.tsv"
        output = self.folder / "parts.json"
        # This separate view imports filedialog directly.
        with patch("swg_test_studio.decor_parts_view.filedialog.asksaveasfilename",
                   side_effect=[str(kit), str(output)]):
            self.click("Save kit…")
            self.click("Parts JSON…")
        rows = self.ui.catalog.load_catalog(kit, self.folder / "bounds.tsv")
        self.assertEqual({r["label"]: r["quantity"] for r in rows}, {"Desk": 1, "Crate": 2, "Lamp": 1})
        self.assertTrue(all(r["profile"] == "35" and r["box"] for r in rows))
        self.assertEqual(plan.read_data(output)["added"], 4)
        self.assertTrue(app.draft.dirty)
        self.messages.showerror.assert_not_called()

    def test_measured_lineup_group_position_repeat_undo_save_and_open(self):
        app = self.app
        self.load_kit()
        app.query.set("workshop")
        self.wait_for("search_job")
        self.assertEqual(len(app.results.get_children()), 2)
        self.dialog.return_value = {"x": "-3", "z": "-1", "gap": ".4", "columns": "2"}
        self.click("Line up…")
        table, lamp = app.draft.plan["items"]
        self.assertEqual([table["label"], lamp["label"]], ["Desk", "Lamp"])
        self.assertEqual(table["pose"], [-3, .1, -1, 0])
        self.assertAlmostEqual(lamp["pose"][0], -1.6)
        self.assertEqual(app.draft.selected, table["key"])
        self.apply(group="Bench")
        self.pick(lamp["key"])
        self.apply(x=-2.8, y=1.05, z=-1, group="Bench", support=table["key"])
        self.assertEqual(app.findings, [])
        self.pick(table["key"])
        self.click("Move and copy assembly")
        self.apply(x=-2, z=1, yaw=90)
        base, top = app.draft.plan["items"]
        self.assertEqual(base["pose"], [-2, .1, 1, 90])
        self.assertEqual(top["pose"], [-2, 1.05, .8, 90])
        self.assertEqual(app.findings, [])
        original = app.draft.document()
        self.dialog.return_value = {"count": "1", "columns": "1", "dx": "4", "dz": "1", "turn": "-90"}
        self.click("Repeat…")
        self.assertEqual(app.findings, [])
        copied, child = app.draft.plan["items"][2:]
        self.assertEqual(copied["pose"], [2, .1, 1, 0])
        self.assertEqual(child["pose"], [2.2, 1.05, 1, 0])
        self.assertEqual(child["support"], copied["key"])
        self.assertNotEqual(copied["group"], "Bench")
        self.assertEqual(copied["group"], child["group"])
        document = app.draft.document()
        self.click("Undo")
        self.assertEqual(app.draft.document(), original)
        self.click("Redo")
        self.assertEqual(app.draft.document(), document)
        path = self.folder / "book.json"
        self.files.asksaveasfilename.return_value = str(path)
        self.click("Save as…")
        self.assertFalse(app.draft.dirty)
        self.assertEqual(plan.read_data(path), document)
        self.switch(1)
        self.files.askopenfilename.return_value = str(path)
        self.click("Open…")
        self.assertEqual(app.draft.document(), document)
        self.assertEqual((app.draft.index, app.location.current()), (0, 0))
        self.assertEqual(len(app.contents.get_children()), 4)
        self.assertEqual(app.findings, [])
        self.assertTrue(app.undo_button.instate(["disabled"]))
        self.messages.showerror.assert_not_called()

    def test_pending_edit_blocks_navigation_and_save_until_cancelled(self):
        app = self.app
        self.load_kit()
        self.click("Add piece")
        app.results.selection_set("1")
        self.root.update()
        self.click("Add piece")
        first, second = app.draft.plan["items"]
        original = app.draft.document()
        app.values["x"].set("unfinished")
        self.switch(1)
        self.assertEqual((app.location.current(), app.draft.index), (0, 0))
        self.pick(first["key"])
        self.assertEqual(app.contents.selection(), (second["key"],))
        self.assertEqual(app.draft.selected, second["key"])
        self.assertEqual(app.map.selected, second["key"])
        self.click("Save as…")
        self.click("Undo")
        self.assertEqual(app.values["x"].get(), "unfinished")
        self.files.asksaveasfilename.assert_not_called()
        self.click("Apply")
        self.messages.showerror.assert_called_once()
        self.assertEqual(app.draft.document(), original)
        self.click("Cancel")
        self.assertEqual(float(app.values["x"].get()), second["pose"][0])
        self.switch(1)
        self.assertEqual((app.location.current(), app.draft.index), (1, 1))
        self.assertIsNone(app.draft.selected)
        self.assertFalse(app.contents.get_children())

    def test_room_export_keeps_book_dirty_and_cross_room_undo_tracks_location(self):
        app = self.app
        self.load_kit()
        self.click("Add piece")
        self.switch(1)
        self.click("Add piece")
        self.assertEqual(app.draft.plan["items"][0]["pose"][1], -1.9)
        export = self.folder / "east.json"
        self.files.asksaveasfilename.return_value = str(export)
        self.click("Export room")
        self.assertEqual(plan.read_data(export), app.draft.plan)
        self.assertTrue(app.draft.dirty)
        self.switch(0)
        self.click("Undo")
        self.assertEqual((app.location.current(), app.draft.index), (1, 1))
        self.assertFalse(app.draft.plan["items"])
        self.assertEqual(len(app.draft.plans[0]["items"]), 1)
        self.click("Save as…")
        self.messages.showerror.assert_called_once()
        self.assertTrue(app.draft.dirty)
        self.assertEqual(len(plan.read_data(export)["items"]), 1)
        self.files.askopenfilename.return_value = str(export)
        self.click("Open…")
        self.messages.askyesno.assert_called_once()
        self.assertEqual(len(app.draft.plans), 2)

    def test_invalid_import_preserves_search_measurements_and_room(self):
        app = self.app
        self.load_kit()
        app.query.set("storage")
        self.wait_for("search_job")
        self.dialog.return_value = {"x": "-1", "z": "1", "columns": "2", "gap": ".1"}
        self.click("Line up…")
        self.assertEqual(len(app.draft.plan["items"]), 2)
        before, paths = app.draft.document(), dict(app.paths)
        broken = self.folder / "bad.tsv"
        broken.write_text("template\n../../invalid.iff\n", encoding="utf-8")
        self.dialog.return_value = {"catalog": str(broken), "bounds": "", "profile": "35", "aliases": ""}
        self.click("Import TSV…")
        self.wait_for("pending_load")
        self.messages.showerror.assert_called_once()
        self.assertEqual(app.paths, paths)
        self.assertEqual(app.query.get(), "storage")
        self.assertEqual(app.current_row()["label"], "Crate")
        self.assertEqual(app.current_row()["box"], [-.3, 0, -.3, .3, .5, .3])
        self.assertEqual(app.draft.document(), before)
        self.assertFalse(app.load_button.instate(["disabled"]))

    def test_design_library_and_support_action(self):
        from swg_test_studio.decor_examples import example
        path = self.folder / "library.json"
        plan.write_data(path, {"format": plan.BOOK, "rooms": [plan.blank(room="r2"), example()]})
        self.files.askopenfilename.return_value = str(path)
        self.dialog.side_effect = [{"room": "2  ·  Market workshop"},
                                   {"group": "4  ·  Work table", "x": "0", "z": "0", "angle": "90"},
                                   {"base": "Floor"}]
        self.click("Add design…")
        self.assertTrue(self.app.grouped.get())
        items = self.app.draft.plan["items"]
        self.assertEqual(len(items), 5)
        self.assertIn("support", items[1])
        self.app.select(items[1]["key"])
        self.click("Set down…")
        self.assertNotIn("support", self.app.draft.plan["items"][1])
        self.click("Undo")
        self.assertIn("support", self.app.draft.plan["items"][1])
        self.click("Undo")
        self.assertFalse(self.app.draft.dirty)

    def test_single_piece_brush_uses_dragged_position_turn_and_independent_rows(self):
        app = self.app
        self.load_kit()
        app.results.selection_set("1")
        self.root.update()
        self.click("Add piece")
        lamp, = app.draft.plan["items"]
        self.assertEqual(lamp["label"], "Lamp")
        self.assertFalse(app.grouped.get())

        canvas = app.map.canvas
        view = app.map.view
        u, v = map(round, view.screen(.1, 0))
        x, z = u - round(2 * view.scale), v + round(view.scale)
        canvas.event_generate("<ButtonPress-1>", x=u, y=v)
        canvas.event_generate("<B1-Motion>", x=x, y=z)
        self.root.update()
        self.assertTrue(canvas.find_withtag("preview"))
        self.assertEqual(lamp["pose"], [0, .05, 0, 0])
        canvas.event_generate("<ButtonRelease-1>", x=x, y=z)
        self.root.update()
        self.assertFalse(canvas.find_withtag("preview"))
        self.assertEqual(app.draft.plan["items"][0]["pose"], [-2, .05, -1, 0])
        self.dialog.return_value = {"count": "3", "columns": "2", "dx": "2", "dz": "1.5", "turn": "90"}
        self.click("Repeat…")
        self.assertEqual([p["pose"] for p in app.draft.plan["items"]],
                         [[-2, .05, -1, 0], [0, .05, -1, 90], [2, .05, -1, -180], [0, .05, .5, -90]])
        self.assertEqual(len(set(app.contents.get_children())), 4)
        self.assertEqual(app.findings, [])
        self.click("Undo")
        self.assertEqual(len(app.draft.plan["items"]), 1)
        self.click("Undo")
        self.assertEqual(app.draft.plan["items"][0]["pose"], [0, .05, 0, 0])
        self.messages.showerror.assert_not_called()

    def test_one_row_brush_filters_out_the_rest_and_preserves_support_on_replace(self):
        app = self.app
        self.load_kit()
        app.query.set("bench")
        self.wait_for("search_job")
        self.assertEqual(len(app.shown), 1)
        self.dialog.return_value = {"x": "-1", "z": "1", "columns": "1", "gap": ".2"}
        self.click("Line up…")
        desk, = app.draft.plan["items"]
        self.assertEqual(desk["pose"], [-1, .1, 1, 0])
        app.query.set("lamp")
        self.wait_for("search_job")
        self.click("Add piece")
        self.apply(x=-1, y=1.05, z=1, group="Field", support=desk["key"])
        before = app.draft.document()
        app.query.set("storage")
        self.wait_for("search_job")
        self.messages.askokcancel.return_value = False
        self.click("Use catalog item")
        self.assertEqual(app.draft.document(), before)
        self.messages.askokcancel.return_value = True
        self.click("Use catalog item")
        desk, crate = app.draft.plan["items"]
        self.assertEqual((crate["support"], crate["group"]), (desk["key"], "Field"))
        self.assertEqual(crate["template"], "object/demo/store.iff")
        self.assertEqual(crate["pose"], [-1, 1, 1, 0])
        self.assertEqual(app.findings, [])
        self.click("Undo")
        self.assertEqual(app.draft.document(), before)
        self.messages.showerror.assert_not_called()

    def test_keyboard_open_and_save_report_errors_without_losing_edits(self):
        self.load_kit()
        self.click("Add piece")
        expected = self.app.draft.document()
        path = self.folder / "invalid.json"
        path.write_text("{broken", encoding="utf-8")
        self.files.askopenfilename.return_value = str(path)
        self.files.asksaveasfilename.return_value = str(path)
        self.root.focus_force()
        self.root.update()
        for shortcut in ("<Control-o>", "<Control-s>"):
            with self.subTest(shortcut=shortcut):
                self.messages.showerror.reset_mock()
                self.root.event_generate(shortcut)
                self.root.update()
                self.messages.showerror.assert_called_once()
                self.assertEqual(path.read_text(encoding="utf-8"), "{broken")
                self.assertEqual(self.app.draft.document(), expected)
                self.assertTrue(self.app.draft.dirty)
        self.files.askopenfilename.assert_called_once()
        self.files.asksaveasfilename.assert_called_once()

    def test_review_filters_keep_room_indices_and_do_not_prune_the_report(self):
        self.load_kit()
        self.switch(1)
        self.click("Add piece")
        self.switch(0)
        self.click("Review")
        box = self.root.grab_current()
        tree, = self.widgets(box, self.ui.ttk.Treeview)
        mode, = self.widgets(box, self.ui.ttk.Combobox)
        search, = [w for w in self.widgets(box, self.ui.ttk.Entry) if w is not mode]
        search.insert(0, "ANNEX desk table.iff")
        self.assertEqual(tree.selection(), ("1",))
        search.insert("end", " absent")
        self.assertFalse(tree.get_children())
        self.assertFalse(tree.selection())
        search.delete(0, "end")
        mode.current(2)
        mode.event_generate("<<ComboboxSelected>>")
        self.assertFalse(tree.get_children())
        mode.current(1)
        mode.event_generate("<<ComboboxSelected>>")
        self.assertEqual(tree.get_children(), ("1",))
        out = self.folder / "filtered.json"
        self.files.asksaveasfilename.return_value = str(out)
        self.click("Save full review…")
        self.assertEqual(len(plan.read_data(out)["reports"]), 2)
        self.click("Review")
        search, = [w for w in self.widgets(self.root.grab_current(), self.ui.ttk.Entry)
                   if not isinstance(w, self.ui.ttk.Combobox)]
        search.insert(0, "studio/east")
        self.click("Open selected room")
        self.assertEqual(self.app.draft.index, 1)
        self.assertTrue(self.app.draft.dirty)

    def test_gui_room_opens_at_named_destination_and_keeps_full_book(self):
        source = self.folder / "both.json"
        plan.write_data(source, self.app.draft.document())
        ui = self.ui
        with patch.object(ui.tk, "Tk") as start:
            with self.assertRaisesRegex(ValueError, "Unknown building/room"):
                ui.launch(source, room="studio/unknown")
            start.assert_not_called()
        opened = []
        original = ui.Decorator

        def capture(*args, **kwargs):
            editor = original(*args, **kwargs)
            self.addCleanup(editor.root.destroy)
            opened.append(editor)
            return editor

        with patch.object(ui, "Decorator", capture), patch.object(ui.tk.Tk, "mainloop"):
            ui.launch(source, room="studio/east")
        editor, = opened
        self.assertEqual(editor.draft.index, 1)
        self.assertEqual(editor.draft.document(), self.app.draft.document())
        self.assertFalse(editor.draft.dirty)

    def test_review_switches_room_and_saves_report_without_marking_design_saved(self):
        self.load_kit()
        self.click("Add piece")
        self.click("Review")
        box = self.root.grab_current()
        self.assertIsInstance(box, self.ui.tk.Toplevel)
        self.assertTrue(box.winfo_ismapped())

        tree, = self.widgets(box, self.ui.ttk.Treeview)
        self.assertEqual(len(tree.get_children()), 2)
        tree.selection_set(tree.get_children()[1])
        self.click("Open selected room")
        self.assertIsNone(self.root.grab_current())
        self.assertEqual((self.app.location.current(), self.app.draft.index), (1, 1))
        out = self.folder / "review.json"
        self.files.asksaveasfilename.return_value = str(out)
        self.click("Review")
        self.click("Save full review…")
        self.assertIsNone(self.root.grab_current())
        self.assertEqual(plan.read_data(out),
                         {"scope": "local-design", "reports": [plan.report(p) for p in self.app.draft.plans]})
        self.assertTrue(self.app.draft.dirty)
        self.messages.showerror.assert_not_called()
