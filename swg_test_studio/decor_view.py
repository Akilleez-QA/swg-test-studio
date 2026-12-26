"""The developer-only Studio room editor. No client hooks or background grants."""
import tkinter as tk
from pathlib import Path
from queue import Empty, Queue
from threading import Thread
from tkinter import filedialog, messagebox, ttk

from . import decor_brush as brush
from . import decor_catalog as catalog
from . import decor_examples as examples
from . import decor_plan as model
from .decor_canvas import DecorCanvas
from .decor_forms import counted, dialog, style, table, watch


def _size(box):
    if box is None:
        return "No measurements"
    x, y, z = (v - u for u, v in zip(box, box[3:]))
    return f"{x:.2f} × {z:.2f} m   ·   {y:.2f} m tall"


def _room(p):
    return f"{p['site']}/{p['room']}   ·   {p['title']}"


def _bar(parent, **pack):
    row = ttk.Frame(parent)
    row.pack(fill="x", **pack)
    return row


class Decorator:
    def __init__(self, root, *, plans=None, server=None):
        self.root, self.server = root, server
        self.rehearsal = None
        self.pending_load = None
        self.search_job = None
        self.rows = examples.blocks()
        self.paths = {"catalog": "", "bounds": "", "profile": "35", "aliases": ""}
        self.shown = []
        self.values = {}
        self.picked = {}
        self.draft = model.Draft(plans or [examples.example()])
        root.title("Decorating  ·  SWG Test Studio")
        root.geometry(f"{min(1410, root.winfo_screenwidth()-40)}x{min(867, root.winfo_screenheight()-76)}")
        root.minsize(1020, 665)
        root.protocol("WM_DELETE_WINDOW", self.close)
        style(root)
        self._toolbar()
        main = ttk.Frame(root)
        main.pack(fill="both", expand=True, padx=12)
        main.rowconfigure(0, weight=1)
        main.columnconfigure(1, weight=1)
        left = ttk.Frame(main, width=272)
        right = ttk.Frame(main, width=267)
        left.grid(row=0, column=0, sticky="nsew", padx=(0, 10))
        right.grid(row=0, column=2, sticky="nsew", padx=(10, 0))
        left.pack_propagate(False)
        right.pack_propagate(False)
        self._palette(left)
        from .decor_parts_view import Parts
        self.parts = Parts(self)
        self.height_window = self.height_plan = None
        self.map = DecorCanvas(main, on_select=self.select, on_move=self.move)
        self.map.grid(row=0, column=1, sticky="nsew")
        self._inspector(right)
        self.status = tk.StringVar(root)
        ttk.Label(root, textvariable=self.status, anchor="w", style="RoomHint.TLabel", width=1).pack(
            fill="x", padx=14, pady=(6, 8))
        root.bind("<Control-s>", lambda e: self.run(self.save))
        root.bind("<Control-o>", lambda e: self.run(self.open))
        root.bind("<Control-g>", lambda _: self.run(self.review))
        root.bind("<Control-z>", lambda e: self.run(self.undo))
        root.bind("<Control-y>", lambda e: self.run(lambda: self.undo(True)))
        root.bind("<Destroy>", self._destroy, add=True)
        self.set_catalog(self.rows)
        self.redraw(fit=True)
        self.status.set("Start with these study blocks or open a room. Import a local catalog to work with actual templates.")

    def run(self, action):
        try:
            return action()
        except (OSError, ValueError, RuntimeError, OverflowError) as exc:
            messagebox.showerror("Decorating", str(exc), parent=self.root)
            return None

    def button(self, parent, title, action, *, accent=False, **pack):
        kind = "RoomTop.TButton" if parent is getattr(self, "banner", None) else "Room.TButton"
        b = ttk.Button(parent, text=title, width=0, command=lambda: self.run(action),
                       style="RoomAccent.TButton" if accent else kind)
        b.pack(side=pack.pop("side", "left"), **pack)
        return b

    def _toolbar(self):
        self.banner = row = tk.Frame(self.root, background="#142733")
        row.pack(fill="x")
        tk.Label(row, text="STUDIO", bg="#142733", fg="#7be3ce", padx=14, pady=12,
                 font=("Segoe UI", 10, "bold")).pack(side="left")
        tk.Label(row, text="Room designer", bg="#142733", fg="#ffffff",
                 font=("Segoe UI", 15, "bold")).pack(side="left", padx=(0, 18))
        self.button(row, "New…", self.new, padx=2)
        self.button(row, "Open…", self.open, padx=2)
        self.button(row, "Scene + edits…", lambda: self.open(True), padx=2)
        self.button(row, "Save as…", self.save, padx=2)
        self.button(row, "Export room", lambda: self.save(single=True), padx=2)
        if self.server:
            self.button(row, "Rehearsal…", self.rehearse, side="right", padx=(4, 10), accent=True)
        self.button(row, "Review", self.review, side="right", padx=(5, 10), accent=not self.server)
        self.redo_button = self.button(row, "Redo", lambda: self.undo(True), side="right", padx=2)
        self.undo_button = self.button(row, "Undo", self.undo, side="right", padx=2)
        row = _bar(self.root, padx=12, pady=(10, 9))
        self.button(row, "Add design…", self.bring, padx=(0, 4))
        self.button(row, "Fit designs…", self.batch, padx=(0, 4))
        self.button(row, "Height view", self.height, padx=(0, 6))
        self.location = ttk.Combobox(row, state="readonly", width=27)
        self.location.pack(side="left", fill="x", expand=True)
        self.location.bind("<<ComboboxSelected>>", lambda _: self.switch(self.location.current()))
        self.quantity = tk.StringVar(self.root)
        ttk.Label(row, textvariable=self.quantity).pack(side="left", padx=8)
        ttk.Label(row, text="Snap").pack(side="left")
        self.snap = ttk.Combobox(row, values=("Off", "1 cm", "5 cm", "10 cm", "25 cm"), width=7, state="readonly")
        self.snap.current(2)
        self.snap.pack(side="left", padx=6)
        self.snap.bind("<<ComboboxSelected>>", self.snap_change)
        for text, func in (("−", lambda: self.map.zoom(.8)), ("Fit", lambda: self.map.fit()),
                           ("+", lambda: self.map.zoom(1.25))):
            self.button(row, text, func, padx=1)

    def snap_change(self, _event=None):
        self.map.snap = (0, .01, .05, .1, .25)[self.snap.current()]

    def _palette(self, parent):
        self.tabs = ttk.Notebook(parent)
        self.tabs.pack(fill="both", expand=True)
        lookup = ttk.Frame(self.tabs, padding=7)
        contents = ttk.Frame(self.tabs, padding=7)
        self.tabs.add(lookup, text="Catalog")
        self.tabs.add(contents, text="In room")
        row = _bar(lookup)
        self.load_button = self.button(row, "Import TSV…", self.import_dialog, fill="x", expand=True)
        self.button(row, "Study blocks", self.reset_blocks, padx=(4, 0))
        ttk.Label(lookup, text="Find by name, tag or template", style="RoomHint.TLabel").pack(
            anchor="w", pady=(8, 0))
        self.query = tk.StringVar(self.root)
        entry = ttk.Entry(lookup, textvariable=self.query)
        entry.pack(fill="x", pady=(3, 4))
        entry.bind("<Return>", lambda _: self.filter())
        watch(self.root, self.query, self.schedule)
        self.family = ttk.Combobox(lookup, state="readonly", width=12)
        self.family.pack(fill="x")
        self.family.bind("<<ComboboxSelected>>", lambda _: self.filter())
        self.matches = tk.StringVar(self.root)
        ttk.Label(lookup, textvariable=self.matches, style="RoomHint.TLabel").pack(anchor="w", pady=5)
        self.results = table(lookup, (("Piece", 136), ("Size", 82)), height=5)
        self.results.bind("<<TreeviewSelect>>", self.describe)
        self.results.bind("<Double-1>", lambda e: self.run(self.place) if self.results.identify_row(e.y) else None)
        self.detail = tk.StringVar(self.root)
        tk.Label(lookup, textvariable=self.detail, justify="left", anchor="nw", wraplength=224,
                 width=1, height=5, bg="#e7efee", foreground="#203b40", padx=6, pady=5,
                 font="TkSmallCaptionFont").pack(fill="x", pady=6)
        row = _bar(lookup)
        self.button(row, "Add piece", self.place, accent=True, fill="x", expand=True)
        self.button(row, "Line up…", self.lineup, padx=(5, 0))
        self.button(lookup, "Inspect template…", self.template_info, side="bottom", fill="x", pady=(6, 0))
        self.contents = table(contents, (("Piece", 120), ("State", 79)))
        self.contents.bind("<<TreeviewSelect>>", self.pick_in_room)
        ttk.Label(contents, text="Protected objects remain in the plan as references.", wraplength=227,
                  style="RoomHint.TLabel").pack(anchor="w", pady=7)

    def _inspector(self, parent):
        ttk.Label(parent, text="SELECTED PIECE", style="RoomCap.TLabel").pack(anchor="w")
        self.name, self.dimension = tk.StringVar(self.root), tk.StringVar(self.root)
        ttk.Label(parent, textvariable=self.name, font=("Segoe UI", 12, "bold"), width=1).pack(fill="x", pady=(4, 0))
        ttk.Label(parent, textvariable=self.dimension, style="RoomHint.TLabel").pack(fill="x", pady=(1, 5))
        self.entries = []
        for pair in ((("x", "X  ·  right (m)"), ("z", "Z  ·  up (m)")), (("y", "Y  ·  height (m)"), ("yaw", "Yaw  ·  degrees")),
                     (("group", "Assembly"), ("support", "Support key"))):
            row = _bar(parent, pady=2)
            for k, title in pair:
                frame = ttk.Frame(row)
                frame.pack(side="left", fill="x", expand=True, padx=(0, 5))
                ttk.Label(frame, text=title, font="TkSmallCaptionFont").pack(anchor="w")
                self.values[k] = tk.StringVar(self.root)
                field = ttk.Entry(frame, textvariable=self.values[k], width=10)
                field.pack(fill="x")
                field.bind("<Return>", lambda _: self.run(self.apply))
                self.entries.append(field)
        self.grouped = tk.BooleanVar(self.root, False)
        ttk.Checkbutton(parent, text="Move and copy assembly", variable=self.grouped).pack(anchor="w", pady=(2, 4))
        row = _bar(parent)
        self.apply_button = self.button(row, "Apply", self.apply, accent=True, fill="x", expand=True)
        self.button(row, "Cancel", self.inspect, padx=3)
        self.turn_button = self.button(row, "↻ 90°", self.rotate)
        row = _bar(parent, pady=5)
        self.copy_button = self.button(row, "Repeat…", self.repeat, fill="x", expand=True)
        self.edit_button = self.button(row, "Details…", self.properties, padx=3)
        self.remove_button = self.button(row, "Remove", self.remove)
        row = _bar(parent, pady=2)
        self.bind_button = self.button(row, "Use catalog item", self.replace, fill="x", expand=True)
        self.rest_button = self.button(row, "Set down…", self.set_down, padx=(3, 0))
        row = _bar(parent, pady=(10, 5))
        self.check_title = tk.StringVar(self.root, "ROOM CHECKS")
        ttk.Label(row, textvariable=self.check_title, style="RoomCap.TLabel").pack(side="left")
        self.score = tk.StringVar(self.root)
        ttk.Label(row, textvariable=self.score).pack(side="right")
        self.issues = table(parent, (("Select to locate", 170), ("Key", 57)), height=3)
        self.issues.bind("<<TreeviewSelect>>", self.pick_issue)
        self.message = tk.StringVar(self.root)
        tk.Label(parent, textvariable=self.message, justify="left", anchor="nw", wraplength=249, width=1,
                 height=4, bg="#e5eeef", foreground="#22414c", padx=7, pady=6,
                 font="TkSmallCaptionFont").pack(fill="x", pady=(5, 0))

    def _destroy(self, event):
        if event.widget is self.root:
            # Break callbacks into the editor here. A later catalog worker can
            # otherwise collect its Tk variables on a non-UI thread.
            self.parts.editor = None
            for token in (self.pending_load, self.search_job):
                if token is not None:
                    self.root.after_cancel(token)

    def _pending(self):
        return self.picked and self.picked != {k: v.get() for k, v in self.values.items()}

    def ready(self):
        if self._pending():
            self.status.set("Apply or cancel the coordinate and assembly edits first.")
            self.root.bell()
            return False
        return True

    def replace_document(self):
        if self.rehearsal and self.rehearsal.window.winfo_exists():
            self.rehearsal.window.lift()
            return False
        return self.ready() and (not self.draft.dirty or messagebox.askyesno(
            "Unsaved changes", "Discard the unsaved changes to this design?", parent=self.root, default="no"))

    def close(self):
        if self.replace_document():
            self.root.destroy()

    def install(self, plans):
        self.draft = model.Draft(plans)
        self.grouped.set(False)
        self.redraw(fit=True)
        self.status.set(f"Opened {counted(len(plans), 'room')}. Files on disk are unchanged.")

    def new(self):
        if not self.ready():
            return
        fields = dialog(self.root, "New room", "Enter the inside dimensions in metres. The origin is at the centre.",
                        [("title", "Name", "New room"), ("width", "Width", 10),
                         ("depth", "Depth", 8), ("floor", "Floor height", 0)], "Create")
        if fields is not None:
            data = model.blank(fields["title"], float(fields["width"]), float(fields["depth"]),
                               floor=float(fields["floor"]))
            if self.replace_document():
                self.install([data])

    def open(self, proposal=False):
        if not self.ready():
            return
        if proposal:
            values = dialog(self.root, "Load scene with edits",
                            "Choose the developer editor’s original scene and a matching proposal. "
                            "Studio checks both revisions and the floor survey.",
                            [("base", "Scene", "", "json"), ("diff", "Proposal", "", "json")], "Open")
            if not values:
                return
            source = values["base"]
            extra = model.read_data(values["diff"])
            if not isinstance(extra, dict):
                raise ValueError("Choose an editor proposal object.")
        else:
            source = filedialog.askopenfilename(parent=self.root, title="Open room, book or editor scene",
                                                filetypes=[("Design JSON", "*.json")])
            if not source:
                return
            extra = None
        plans = model.rooms(model.read_data(source), extra)
        if self.replace_document():
            self.install(plans)

    def save(self, single=False):
        if not self.ready():
            return
        data = self.draft.plan if single else self.draft.document()
        name = f"{data['site']}-{data['room']}" if "room" in data else "design-book"
        path = filedialog.asksaveasfilename(parent=self.root, title="Save a new design revision",
                                           initialfile=name + ".json", defaultextension=".json",
                                           filetypes=[("Design JSON", "*.json")], confirmoverwrite=False)
        if path:
            model.write_data(path, data)
            if not single or len(self.draft.plans) == 1:
                self.draft.mark_saved()
            self.status.set(f"Saved {Path(path).name}   ·   Design {model.digest(data)[:12]}")

    def switch(self, index):
        if index == self.draft.index:
            return
        if not self.ready():
            self.location.current(self.draft.index)
            return
        self.draft.index, self.draft.selected = index, None
        self.redraw(fit=True)

    def reset_blocks(self):
        if self.pending_load is None:
            self.set_catalog(examples.blocks())

    def import_dialog(self):
        values = dialog(self.root, "Import local items",
                        "Choose a template list or a kit. Add local measurements for accurate size and pivot, "
                        "and an optional file of named variants. All three files stay on this computer.",
                        [("catalog", "Catalog or kit", self.paths["catalog"], "tsv"),
                         ("bounds", "Measurements", self.paths["bounds"], "tsv"),
                         ("profile", "Profile", self.paths["profile"]),
                         ("aliases", "Variants", self.paths["aliases"], "tsv")], "Import")
        if values is not None:
            self.load(**values)

    def load(self, catalog, bounds="", profile="35", aliases=""):
        if self.pending_load is not None:
            return
        if not catalog:
            raise ValueError("Choose a catalog TSV.")
        from .decor_catalog import load_catalog
        mailbox = Queue()
        self.status.set("Reading the local catalog… You can keep editing this room.")
        self.load_button.state(["disabled"])

        def worker():
            try:
                mailbox.put(load_catalog(catalog, bounds or None, profile, aliases=aliases or None))
            except Exception as exc:  # noqa: BLE001 - release the catalog loader after any worker failure
                mailbox.put(str(exc))

        paths = {"catalog": catalog, "bounds": bounds, "profile": profile, "aliases": aliases}
        Thread(target=worker, daemon=True).start()
        self.pending_load = self.root.after(45, self._poll_catalog, mailbox, paths)

    def _poll_catalog(self, mailbox, paths):
        try:
            result = mailbox.get_nowait()
        except Empty:
            self.pending_load = self.root.after(45, self._poll_catalog, mailbox, paths)
            return
        self.pending_load = None
        self.load_button.state(["!disabled"])
        if isinstance(result, str) or not result:
            self.status.set("Import failed. Your previous catalog is still available.")
            messagebox.showerror("Catalog", result or "No catalog rows found.", parent=self.root)
            return
        self.paths = paths
        self.set_catalog(result)
        self.status.set(f"{Path(paths['catalog']).name}   ·   {len(result):,} entries   ·   "
                        f"{sum(bool(r['box']) for r in result):,} measured   ·   Profile {paths['profile']}")

    def set_catalog(self, rows):
        self.rows = rows
        self.query.set("")
        self.family.configure(values=["All families", *sorted({r["family"] for r in rows})])
        self.family.current(0)
        self.filter()
        self.tabs.select(0)

    def schedule(self, *_args):
        if self.search_job is not None:
            self.root.after_cancel(self.search_job)
        self.search_job = self.root.after(135, self.filter)

    def filter(self):
        if self.search_job is not None:
            self.root.after_cancel(self.search_job)
            self.search_job = None
        family = self.family.get() if self.family.current() > 0 else ""
        self.shown = catalog.search(self.rows, self.query.get(), family=family, limit=None)
        self.results.delete(*self.results.get_children())
        self.detail.set("")
        for i, row in enumerate(self.shown[:250]):
            box = row["box"]
            qty = row.get("quantity", 1)
            label = row["label"] + (f"  ×{qty}" if qty > 1 else "")
            size = f"{box[3]-box[0]:.2f} m" if box else "Estimate"
            self.results.insert("", "end", iid=str(i), values=(label, size), tags=() if box else ("quiet",))
        count = len(self.shown)
        self.matches.set(f"First 250 of {count:,}  ·  narrow search" if count > 250 else f"{count:,} entries")
        if count:
            self.results.selection_set("0")
            self.describe()

    def current_row(self):
        selection = self.results.selection()
        if not selection or self.search_job is not None:
            raise ValueError("Select a catalog entry after filtering.")
        return self.shown[int(selection[0])]

    def describe(self, _event=None):
        if self.results.selection() and self.search_job is None:
            row = self.current_row()
            self.detail.set(_size(row["box"]) + "\n" + (row.get("key") or row["family"]) +
                            "\n" + (row["template"] or row["tags"]))

    def template_info(self):
        row = self.current_row()
        messagebox.showinfo(row["label"], "\n\n".join(x for x in (
            row["template"], row.get("key"), row.get("model"), _size(row["box"]),
            row.get("tags"), row.get("flags"), row.get("availability"),
            f"Profile {row['profile']} · unit scale" if row.get("profile") else "") if x), parent=self.root)

    def height(self):
        from .decor_height import open_height

        if not self.ready():
            return
        if self.height_window is not None and self.height_window.winfo_exists():
            self.height_window.lift()
            return
        plan = self.height_plan = self.draft.plan
        def select(key):
            if plan is self.draft.plan:
                self.select(key)

        self.height_window = open_height(self.root, plan, self.draft.selected, select)

    def redraw(self, fit=False):
        p = self.draft.plan
        if self.height_plan is not p and self.height_window is not None and self.height_window.winfo_exists():
            self.height_window.destroy()
        self.parts.refresh()
        self.location.configure(values=[_room(p) for p in self.draft.plans])
        self.location.current(self.draft.index)
        self.quantity.set(f"{counted(len(p['items']), 'piece')}   ·   Floor {p['floor']:.3f} m")
        self.undo_button.state(["!disabled" if self.draft.past else "disabled"])
        self.redo_button.state(["!disabled" if self.draft.future else "disabled"])
        self.contents.delete(*self.contents.get_children())
        for item in p["items"]:
            state = ("Locked" if item["fixed"] else "Original" if model.unchanged(item) else
                     "Moved" if "original" in item else "Added")
            self.contents.insert("", "end", iid=item["key"], values=(item["label"], state),
                                 tags=("quiet",) if item["fixed"] else ())
        self.findings = model.check(p)
        self.findings.sort(key=lambda issue: issue["severity"])
        self.issues.delete(*self.issues.get_children())
        self.check_title.set("ROOM CHECKS" if self.findings else "ROOM CONTENTS")
        self.issues.heading("c0", text="Select to locate" if self.findings else "Piece")
        if not self.findings:
            for item in p["items"]:
                self.issues.insert("", "end", iid="part:" + item["key"], values=(item["label"], item["key"]),
                                   tags=("quiet",) if item["fixed"] else ())
        for i, problem in enumerate(self.findings):
            mark = "× " if problem["severity"] == "error" else "· "
            self.issues.insert("", "end", iid=str(i), values=(mark + problem["message"],
                                                              ", ".join(problem["keys"])))
        errors = sum(f["severity"] == "error" for f in self.findings)
        self.score.set(f"{counted(errors, 'error')}  ·  {counted(len(self.findings)-errors, 'note')}")
        self.message.set(self.findings[0]["message"] if self.findings else
                         "Local geometry checks passed. Verify the final appearance in game.")
        self.selected_changed(fit)

    def select(self, key):
        if key != self.draft.selected:
            if self.ready():
                self.draft.selected = key
                self.selected_changed()
            else:
                self.sync_list()
                self.map.show_plan(self.draft.plan, self.draft.selected)

    def sync_list(self):
        if self.draft.selected:
            self.contents.selection_set(self.draft.selected)
            self.contents.see(self.draft.selected)
        else:
            self.contents.selection_remove(*self.contents.selection())

    def selected_changed(self, fit=False):
        self.sync_list()
        self.inspect()
        self.map.show_plan(self.draft.plan, self.draft.selected, fit=fit)

    def pick_in_room(self, _event):
        selection = self.contents.selection()
        if selection:
            self.select(selection[0])

    def pick_issue(self, _event):
        if self.issues.selection():
            index = self.issues.selection()[0]
            if index.startswith("part:"):
                self.select(index[5:])
                return
            issue = self.findings[int(index)]
            self.message.set(issue["message"])
            if issue["keys"]:
                self.select(issue["keys"][0])

    def inspect(self):
        key = self.draft.selected
        item = model.find(self.draft.plan, key) if key else None
        editable = item is not None and not item["fixed"]
        added = editable and "original" not in item
        self.name.set(item["label"] if item else "Choose a piece")
        self.dimension.set(_size(item["box"]) if item else "Select on the plan or in the room list.")
        for w in [*self.entries, self.apply_button, self.copy_button, self.turn_button]:
            w.state(["!disabled" if editable else "disabled"])
        for w in [self.remove_button, self.bind_button, self.rest_button]:
            w.state(["!disabled" if added else "disabled"])
        self.edit_button.state(["!disabled" if item else "disabled"])
        state = {}
        if item:
            state.update({k: str(v) for k, v in zip(("x", "y", "z", "yaw"), item["pose"])})
            state.update({k: item.get(k, "") for k in ("group", "support")})
            self.status.set("   ·   ".join(v for v in (item["key"], item.get("variant"),
                            item.get("template") or item.get("model"), "Protected" if item["fixed"] else "")
                            if v))
        self.picked = {k: state.get(k, "") for k in self.values}
        for k, field in self.values.items():
            field.set(self.picked[k])

    def edit(self, operation):
        if self.ready():
            self.draft.edit(operation)
            self.redraw()

    def move(self, key, x, z):
        def change(p):
            _, y, _, yaw = model.find(p, key)["pose"]
            return model.relocate(p, key, [x, y, z, yaw], self.grouped.get())
        self.run(lambda: self.edit(change))
        self.map.show_plan(self.draft.plan, self.draft.selected)

    def apply(self):
        def change(p):
            key = self.draft.selected
            item = model.find(p, key)
            target = [float(self.values[name].get()) for name in ("x", "y", "z", "yaw")]
            model.relocate(p, key, target, self.grouped.get())
            for name in ("group", "support"):
                value = self.values[name].get().strip()
                if value:
                    if name == "support":
                        model.find(p, value)
                    item[name] = value
                else:
                    item.pop(name, None)
            return key

        if self.draft.selected:
            self.draft.edit(change)
            self.redraw()

    def rotate(self):
        def change(p):
            key = self.draft.selected
            x, y, z, yaw = model.find(p, key)["pose"]
            return model.relocate(p, key, [x, y, z, model.angle(yaw+90)], self.grouped.get())
        self.edit(change)

    def undo(self, redo=False):
        if self.ready():
            self.draft.undo(redo)
            self.redraw()

    def remove(self):
        def change(p):
            item = model.find(p, self.draft.selected)
            if item["fixed"] or "original" in item:
                raise ValueError("Only new pieces can be removed.")
            if any(o.get("support") == item["key"] for o in p["items"]):
                raise ValueError("Move or remove the objects on this piece first.")
            p["items"].remove(item)
        self.edit(change)

    def properties(self):
        if not self.ready():
            return
        old = model.find(self.draft.plan, self.draft.selected)
        info = "\n".join(str(v) for v in [old["key"], old["label"], old.get("variant"),
                                          old.get("template"), old.get("model"), old.get("flags"),
                                          old.get("availability"),
                                          f"Profile {old['profile']} · unit scale" if old.get("profile") else "",
                                          old.get("note")] if v)
        if old["fixed"] or "original" in old:
            messagebox.showinfo("Original piece", info, parent=self.root)
            return
        size = ("X min", "Y min", "Z min", "X max", "Y max", "Z max")
        form = dialog(self.root, "Piece details", info,
                      [("label", "Name", old["label"]), ("note", "Notes", old.get("note", "")),
                       *[(key, key, value) for key, value in zip(size, old["box"])]])
        if form:
            def change(p):
                item = model.find(p, old["key"])
                item.update(label=form["label"], note=form["note"])
                box = [float(form[key]) for key in size]
                if item["box"] != box:
                    item.update(box=box, approximate=True)
                return item["key"]
            self.edit(change)

    def replace(self):
        if not self.ready():
            return
        row = self.current_row()
        key = self.draft.selected
        original = model.find(self.draft.plan, key)
        if "original" in original or original["fixed"]:
            raise ValueError("Select a new piece first.")
        if not messagebox.askokcancel("Change material",
                                      f"Replace {original['label']} with {row['label']}? "
                                      "This keeps the bottom height and the assembly.",
                                      parent=self.root):
            return

        def change(p):
            old = model.find(p, key)
            x, y, z, yaw = old["pose"]
            item = model.piece(row, x, z, y + old["box"][1], yaw)
            item.update({k: old[k] for k in ("group", "support", "key", "note") if k in old})
            p["items"][p["items"].index(old)] = item
            return key
        self.edit(change)

    def place(self):
        row = self.current_row()

        def change(p):
            view = self.map.view
            x, z = view.local(view.width / 2, view.height / 2)
            part = model.piece(row, round(x, 3), round(z, 3), p["floor"])
            return model.insert(p, [part])

        self.edit(change)

    def repeat(self):
        if not self.ready():
            return
        data = dialog(self.root, "Repeat selection", "Copy the selection and its supports. "
                      "The first copy starts one X step from the original. Each new row adds the Z step.",
                      [("count", "Copies", 1), ("columns", "Columns", 1), ("dx", "X step (m)", 1),
                       ("dz", "Z step (m)", 1), ("turn", "Turn per copy (°)", 0)], "Make copies")
        if data:
            self.edit(lambda p: brush.stamp(p, self.draft.selected, group=self.grouped.get(),
                                            count=int(data["count"]), columns=int(data["columns"]),
                                            dx=float(data["dx"]), dz=float(data["dz"]), turn=float(data["turn"])))

    def set_down(self):
        if not self.ready():
            return
        key = self.draft.selected
        item = model.find(self.draft.plan, key)
        options = {"Floor": None}
        if not item.get("editorCopy"):
            x, _, z, _ = item["pose"]
            nearby = sorted(self.draft.plan["items"],
                            key=lambda p: (p["pose"][0] - x)**2 + (p["pose"][2] - z)**2)
            for piece in nearby:
                if piece is not item:
                    options[f"{piece['key']}  ·  {piece['label'][:40].rstrip()}"] = piece["key"]
        default = next((name for name, ref in options.items() if ref == item.get("support")), "Floor")
        answer = dialog(self.root, "Set down", "Keep X and Z and move this stack vertically. "
                        "Surfaces are listed nearest first. Check for overhangs after placing.",
                        [("base", "Rest on", default, tuple(options))], "Set down")
        if answer:
            self.edit(lambda p: model.rest_on(p, key, options[answer["base"]]))

    def bring(self):
        from .decor_transfer import transfer

        if not self.ready():
            return
        path = filedialog.askopenfilename(parent=self.root, title="Add a room or assembly",
                                          filetypes=[("Design or book", "*.json"), ("All files", "*")])
        if not path:
            return
        designs = model.rooms(model.read_data(path))
        source = designs[0]
        if len(designs) > 1:
            options = {f"{i+1}  ·  {p['title'][:40].rstrip()}": p for i, p in enumerate(designs)}
            chosen = dialog(self.root, "Choose design", "Choose one room from the saved book.",
                            [("room", "Source", next(iter(options)), tuple(options))], "Continue")
            if not chosen:
                return
            source = options[chosen["room"]]
        groups = sorted({p["group"] for p in source["items"] if p.get("group")})
        options = {"Entire design": None}
        for i, group in enumerate(groups):
            options[f"{i+1}  ·  {group[:48].rstrip()}"] = group
        view = self.map.view
        x, z = view.local(view.width / 2, view.height / 2)
        answer = dialog(self.root, "Add design", f"{source['title']}  ·  {len(source['items'])} pieces. "
                        "Centre on these coordinates and keep the heights relative to the room floor.",
                        [("group", "Copy", "Entire design", tuple(options)),
                         ("x", "Centre X (m)", round(x, 3)), ("z", "Centre Z (m)", round(z, 3)),
                         ("angle", "Turn (°)", 0)], "Add design")
        if answer:
            self.edit(lambda p: transfer(p, source, x=float(answer["x"]), z=float(answer["z"]),
                                         turn=float(answer["angle"]), group=options[answer["group"]]))
            self.grouped.set(True)

    def batch(self):
        if self.ready():
            from .decor_batch_view import FitDesigns
            return FitDesigns(self)

    def lineup(self):
        if not self.ready():
            return
        self.filter()
        rows = tuple(self.shown)
        n = sum(row.get("quantity", 1) for row in rows)
        if not 1 <= n <= model.MAX_ITEMS - len(self.draft.plan["items"]):
            raise ValueError(f"Current results contain {n:,} pieces. Narrow your search to fit this room.")
        form = dialog(self.root, "Line up a kit",
                      f"Arrange all {n} matching pieces including quantities. "
                      "Enter the centre of the first footprint and the spacing between pieces.",
                      [("columns", "Columns", min(n, 5)), ("x", "First X (m)", -2),
                       ("z", "First Z (m)", -2), ("gap", "Gap (m)", .15)], "Arrange")
        if form:
            self.edit(lambda p: brush.arrange(p, rows, x=float(form["x"]), z=float(form["z"]),
                                             columns=int(form["columns"]), gap=float(form["gap"])))

    def review(self):
        if self.root.grab_current() is not None or not self.ready():
            return
        reports = [model.report(plan) for plan in self.draft.plans]
        box = tk.Toplevel(self.root)
        box.title("Design review")
        box.geometry("930x560")
        shell = ttk.Frame(box, padding=15)
        shell.pack(fill="both", expand=True)
        n = sum(r["pieces"] for r in reports)
        err = sum(r["errors"] for r in reports)
        notes = sum(r["warnings"] for r in reports)
        summary = "   ·   ".join(counted(count, noun) for count, noun in
                                ((len(reports), "room"), (n, "piece"), (err, "error"), (notes, "note")))
        ttk.Label(shell, text=summary, font=("Segoe UI", 14, "bold")).pack(anchor="w")
        ttk.Label(shell, text="Local checks only. Verify the selected templates, floor and clearance on the test server.",
                  style="RoomHint.TLabel").pack(anchor="w", pady=(4, 12))
        filters = _bar(shell, pady=(0, 10))
        ttk.Label(filters, text="Find room or item").pack(side="left", padx=(0, 7))
        query = tk.StringVar(box)
        entry = ttk.Entry(filters, textvariable=query)
        entry.pack(side="left", fill="x", expand=True)
        scope = ttk.Combobox(filters, state="readonly", width=18,
                             values=("All rooms", "Added or moved", "Errors or notes"))
        scope.current(0)
        scope.pack(side="left", padx=10)
        counter = ttk.Label(filters, width=16, anchor="e")
        counter.pack(side="right")
        tree = table(shell, [("Room", 320), ("Total", 64), ("Moved", 68), ("Added", 68), ("Errors", 68), ("Notes", 66)])
        # Keep the original indices as row IDs, even for a single result.
        texts = []
        for plan in self.draft.plans:
            fields = (str(item.get(k, "")) for item in plan["items"]
                      for k in ("key", "label", "template", "group", "model"))
            texts.append(" ".join((_room(plan), *fields)).casefold())

        def refresh(*_):
            terms = query.get().casefold().split()
            mode = scope.current()
            current = next(iter(tree.selection()), str(self.draft.index))
            tree.delete(*tree.get_children())
            for i, r in enumerate(reports):
                if mode == 1 and not (r["added"] or r["moved"]):
                    continue
                if mode == 2 and not (r["errors"] or r["warnings"]):
                    continue
                if all(word in texts[i] for word in terms):
                    tree.insert("", "end", iid=str(i), values=(_room(self.draft.plans[i]), r["pieces"],
                                                               r["moved"], r["added"], r["errors"], r["warnings"]))
            rows = tree.get_children()
            counter.configure(text=f"{len(rows):,} of {len(reports):,}")
            open_button.state(["!disabled" if rows else "disabled"])
            if rows:
                target = current if current in rows else rows[0]
                tree.selection_set(target)
                tree.focus(target)
                tree.see(target)

        row = _bar(shell, pady=(12, 0))

        def go():
            if tree.selection():
                index = int(tree.selection()[0])
                box.destroy()
                self.switch(index)

        def write():
            path = filedialog.asksaveasfilename(parent=box, title="Save a new review",
                                                initialfile="review.json", defaultextension=".json",
                                                confirmoverwrite=False)
            if path:
                model.write_data(path, {"scope": "local-design", "reports": reports})
                self.status.set(f"Saved design review to {Path(path).name}")
                box.destroy()

        open_button = self.button(row, "Open selected room", go, accent=True)
        self.button(row, "Save full review…", write, padx=5)
        self.button(row, "Close", box.destroy, side="right")
        tree.bind("<Double-1>", lambda _: go())
        tree.bind("<Return>", lambda _: go())
        entry.bind("<Return>", lambda _: go())
        box.bind("<Escape>", lambda _: box.destroy())
        scope.bind("<<ComboboxSelected>>", refresh)
        watch(box, query, refresh)
        refresh()
        box.transient(self.root)
        box.grab_set()
        entry.focus_set()

    def rehearse(self):
        if self.server and self.ready():
            if self.rehearsal and self.rehearsal.window.winfo_exists():
                self.rehearsal.window.lift()
                return
            self.rehearsal = self.server(self.root, self.draft.plan, dict(self.paths))


def launch(path=None, catalog=None, bounds=None, profile="35", aliases=None, *, server=None, room=None):
    plans = model.rooms(model.read_data(path)) if path else None
    index = model.room_index(plans or [], room) if room is not None else 0
    root = tk.Tk()
    if "clam" in ttk.Style(root).theme_names():
        ttk.Style(root).theme_use("clam")
    editor = Decorator(root, plans=plans, server=server)
    if plans:
        editor.switch(index)
        editor.status.set(f"Opened {counted(len(plans), 'room')}. Use Ctrl+G to find rooms and items.")
    if catalog:
        editor.load(catalog, bounds, profile, aliases)
    root.mainloop()
