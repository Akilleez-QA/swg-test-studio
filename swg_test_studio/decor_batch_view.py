"""Preview a layout against a private snapshot of the open rooms."""
import tkinter as tk
from copy import deepcopy
from pathlib import Path
from queue import Empty, Queue
from threading import Event, Thread
from tkinter import filedialog, ttk

from . import decor_batch as batch
from . import decor_plan as model
from .decor_canvas import DecorCanvas
from .decor_forms import counted, table, watch

_SCOPE = ("One per site", "One per room", "Use layout file")


def _fit(messages, stop, rooms, source, pins, per_room):
    """All I/O and geometry search happen away from the Tk event loop."""
    def progress(i, n, target):
        messages.put(("progress", (i, n, target)))

    try:
        library = model.rooms(model.read_data(source))
        layout = model.read_data(pins) if pins else None
        if pins and layout is None:
            raise ValueError("Expected a layout object.")
        result, review = batch.propose(rooms, library, layout, per_room=per_room,
                                       progress=progress, cancelled=stop.is_set)
        titles = {batch.address(r): r["title"] for r in library}
        messages.put(("result", (result, review, titles)))
    except Exception as exc:  # noqa: BLE001 - release the dialog on any worker failure
        messages.put(("error", str(exc) or type(exc).__name__))


class FitDesigns(tk.Toplevel):
    def __init__(self, editor):
        super().__init__(editor.root)
        self.transient(editor.root.winfo_toplevel())
        self.title("Fit designs  ·  SWG Test Studio")
        self.geometry(f"{min(1160, self.winfo_screenwidth()-48)}x{min(730, self.winfo_screenheight()-70)}")
        self.minsize(840, 530)
        self.rooms = deepcopy(editor.draft.plans)
        self.original = {batch.address(r): r for r in self.rooms}
        self.index = editor.draft.index
        self.pending = self.stop = None
        self.result = self.report = None
        self.designs, self.layout = tk.StringVar(self), tk.StringVar(self)
        self.summary, self.detail, self.status = (tk.StringVar(self) for _ in range(3))
        self._build()
        self.bind("<Destroy>", self._stop)
        self.bind("<Escape>", lambda _: self.destroy())
        self.scope.bind("<<ComboboxSelected>>", self.reset)
        for var in (self.designs, self.layout):
            watch(self, var, self.reset)
        self.reset()
        self.grab_set()

    def _build(self):
        sites = len({r["site"] for r in self.rooms})
        title = f"Fit designs     ·     {counted(sites, 'site')}     /     {counted(len(self.rooms), 'room')}"
        tk.Label(self, text=title, bg="#142733", fg="#ffffff", anchor="w", padx=16, pady=11,
                 font=("Segoe UI", 14, "bold")).pack(fill="x")
        form = ttk.Frame(self, padding=(14, 12, 14, 4))
        form.pack(fill="x")
        form.columnconfigure(1, weight=1)
        self.fields = []
        for i, (name, var) in enumerate((("Design library", self.designs), ("Layout file", self.layout))):
            ttk.Label(form, text=name).grid(row=i, column=0, sticky="w", padx=(0, 12))
            entry = ttk.Entry(form, textvariable=var)
            entry.grid(row=i, column=1, sticky="ew", pady=2)
            button = ttk.Button(form, text="Browse…", style="Room.TButton",
                                command=lambda v=var, t=name: self.browse(v, t))
            button.grid(row=i, column=2, padx=6)
            self.fields.extend((entry, button))
        self.scope = ttk.Combobox(form, state="readonly", width=17, values=_SCOPE)
        self.scope.current(0)
        self.scope.grid(row=0, column=3, sticky="ew")
        self.preview = ttk.Button(form, text="Preview", command=self.start, style="RoomAccent.TButton")
        self.preview.grid(row=1, column=3, sticky="ew")
        ttk.Label(self, textvariable=self.summary, style="RoomCap.TLabel").pack(fill="x", padx=16, pady=(8, 6))
        main = ttk.Frame(self)
        main.pack(fill="both", expand=True, padx=14)
        main.columnconfigure(0, weight=4, minsize=372)
        main.columnconfigure(1, weight=6)
        main.rowconfigure(0, weight=1)
        left = ttk.Frame(main)
        left.grid(row=0, column=0, sticky="nsew")
        self.tree = table(left, [("Destination", 178), ("Design", 162), ("Turn", 54)])
        self.tree.bind("<<TreeviewSelect>>", self.show)
        self.tree.bind("<Double-1>", lambda _: self.inspect())
        self.tree.bind("<Return>", lambda _: self.inspect())
        self.map = DecorCanvas(main, on_select=self.pick, on_move=None)
        self.map.grid(row=0, column=1, sticky="nsew", padx=(8, 0))
        ttk.Label(self, textvariable=self.detail, anchor="w", width=1).pack(fill="x", padx=15, pady=(9, 3))
        ttk.Label(self, textvariable=self.status, anchor="w", style="RoomHint.TLabel",
                  wraplength=790).pack(fill="x", padx=15, pady=(0, 4))
        buttons = ttk.Frame(self)
        buttons.pack(fill="x", padx=14, pady=(4, 10))
        ttk.Button(buttons, text="Inspect height", command=self.inspect, style="Room.TButton").pack(side="left")
        ttk.Button(buttons, text="Close", command=self.destroy, style="Room.TButton").pack(side="right")
        self.save_book = ttk.Button(buttons, text="Save book…", command=self.save, style="RoomAccent.TButton")
        self.save_book.pack(side="right", padx=8)
        self.save_layout = ttk.Button(buttons, text="Save layout…", command=lambda: self.save(True),
                                      style="Room.TButton")
        self.save_layout.pack(side="right")

    def browse(self, var, title):
        path = filedialog.askopenfilename(parent=self, title=title, filetypes=[("JSON", "*.json"), ("All", "*")])
        if path:
            var.set(path)

    def reset(self, *_args):
        self.result = self.report = None
        self.tree.delete(*self.tree.get_children())
        self.save_book.state(["disabled"])
        self.save_layout.state(["disabled"])
        self.summary.set("Preview only. Saving creates a separate file and leaves the open rooms unchanged.")
        self.status.set("Choose a room or book of reusable designs, then preview where they fit.")
        self.map.show_plan(self.rooms[self.index], fit=True)
        self.detail.set("Current room    ·    " + self.rooms[self.index]["title"])
        self._controls(False)

    def _controls(self, running):
        self.scope.state(["disabled" if running else "!disabled"])
        for i, widget in enumerate(self.fields):
            widget.state(["disabled" if running or (i >= 2 and self.scope.current() != 2) else "!disabled"])
        required = self.designs.get().strip() and (self.scope.current() != 2 or self.layout.get().strip())
        self.preview.configure(text="Cancel" if running else "Preview")
        self.preview.state(["!disabled" if required or running else "disabled"])

    def start(self):
        if self.stop is not None:
            self.stop.set()
            self.preview.state(["disabled"])
            self.status.set("Cancelling preview…")
            return
        self.reset()
        self._controls(True)
        self.status.set("Checking the rooms and design library…")
        self.messages, self.stop = Queue(), Event()
        pins = self.layout.get().strip() if self.scope.current() == 2 else ""
        args = (self.messages, self.stop, self.rooms, self.designs.get().strip(), pins, self.scope.current() == 1)
        Thread(target=_fit, args=args, daemon=True).start()
        self.pending = self.after(35, self._poll)

    def _stop(self, event):
        if event.widget is not self:
            return
        # Toplevel children refer back to this window. Release the Tcl
        # variables on this thread even if a worker triggers cyclic GC.
        self.designs = self.layout = self.summary = self.detail = self.status = None
        if self.stop is not None:
            self.stop.set()
            if self.pending is not None:
                self.after_cancel(self.pending)

    def _poll(self):
        try:
            while True:
                kind, data = self.messages.get_nowait()
                if kind != "progress":
                    break
                i, n, name = data
                self.status.set(f"Checking {name}    ·    {i+1:,} of {n:,}")
        except Empty:
            self.pending = self.after(35, self._poll)
            return
        cancelled = self.stop.is_set()
        self.stop = self.pending = None
        self._controls(False)
        if cancelled or kind == "error":
            self.status.set("Preview cancelled." if cancelled else data)
            return
        self.result, self.report, titles = data
        self.plans = {batch.address(r): r for r in self.result["rooms"]}
        self.changes = self.report["layout"]["placements"]
        for i, row in enumerate(self.changes):
            name = self.plans[row["target"]]["title"]
            design = row.get("group", titles[row["design"]])
            self.tree.insert("", "end", iid=str(i), values=(name, design, f"{row['turn']:g}°"))
        for i, row in enumerate(self.report["skipped"]):
            name = self.original.get(row["target"], {}).get("title", row["target"])
            self.tree.insert("", "end", iid=f"s{i}", values=(name, "Skipped", "—"), tags=("quiet",))
        r = self.report
        self.summary.set(f"{counted(r['added'], 'piece')} added    ·    {counted(r['modified'], 'room')} changed"
                         f"    ·    {counted(r['sites'], 'site')}    ·    {len(r['skipped']):,} skipped"
                         f"    ·    {counted(r['warnings'], 'note')}")
        self.status.set("New pieces are teal. Open the saved book to review measurements and edit individual pieces."
                        if self.changes else "No whole design fit. Select a destination for details.")
        if self.changes:
            self.save_book.state(["!disabled"])
            self.save_layout.state(["!disabled"])
        self.tree.selection_set(self.tree.get_children()[0])
        self.show()

    def show(self, _event=None):
        selected = self.tree.selection()
        if not selected or self.report is None:
            return
        key = selected[0]
        if key.startswith("s"):
            row = self.report["skipped"][int(key[1:])]
            target = row["target"]
            room = self.original.get(target) or next(r for r in self.rooms if r["site"] == target)
            self.map.show_plan(room, fit=True)
            self.detail.set(f"{target}    ·    {row['reason']}")
        else:
            row = self.changes[int(key)]
            room = self.plans[row["target"]]
            offset = len(self.original[row["target"]]["items"])
            added = [p["key"] for p in room["items"][offset:]]
            self.map.show_plan(room, added[0], fit=True, highlights=added)
            self.detail.set(f"{row['target']}    ·    {row['design']}    ·    X {row['x']:.2f} m"
                            f"    Z {row['z']:.2f} m    ·    floor {row['floor']:.2f} m    ·    {row['turn']:g}°")

    def pick(self, key):
        if key:
            piece = model.find(self.map.plan, key)
            x, y, z, yaw = piece["pose"]
            self.detail.set(f"{piece['label']}    ·    X {x:.2f} m    Y {y:.2f} m    Z {z:.2f} m    ·    {yaw:g}°")
        else:
            self.show()

    def inspect(self):
        from .decor_height import open_height
        return open_height(self, self.map.plan, self.map.selected, lambda _: None)

    def save(self, layout=False):
        if not self.report or not self.changes:
            return
        path = filedialog.asksaveasfilename(parent=self, title="Save a new layout" if layout else "Save a new book",
                                            initialfile="layout.json" if layout else "fitted.json",
                                            defaultextension=".json", confirmoverwrite=False)
        if path:
            try:
                model.write_data(path, self.report["layout"] if layout else self.result)
                self.status.set(f"Saved {Path(path).name}. Your open rooms are unchanged.")
            except (ValueError, OSError) as exc:
                self.status.set(f"Could not save. {exc}")
