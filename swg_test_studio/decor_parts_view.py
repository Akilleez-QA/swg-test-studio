"""A compact parts list for the active room or the whole design book."""
import tkinter as tk
from pathlib import Path
from tkinter import filedialog, ttk

from . import decor_materials, decor_plan
from .decor_forms import counted, table


class Parts:
    def __init__(self, editor):
        self.editor = editor
        self.rows = []
        self.panel = body = ttk.Frame(editor.tabs, padding=8)
        editor.tabs.add(body, text="Materials")
        self.scope = ttk.Combobox(body, state="readonly", values=("Current room", "Whole book"))
        self.scope.current(0)
        self.scope.pack(fill="x", pady=(0, 8))
        self.scope.bind("<<ComboboxSelected>>", lambda _: editor.run(self.refresh))
        self.description, self.summary = tk.StringVar(body), tk.StringVar(body)
        ttk.Label(body, textvariable=self.summary, wraplength=228, justify="left",
                  style="RoomHint.TLabel").pack(fill="x", pady=(0, 8))
        self.parts = table(body, [("Additions", 162), ("Qty", 50)], height=4)
        self.parts.bind("<<TreeviewSelect>>", self.show)
        tk.Label(body, textvariable=self.description, justify="left", anchor="nw", wraplength=224,
                 bg="#e7efee", fg="#203b40", width=1, height=6, padx=6, pady=5,
                 font="TkSmallCaptionFont").pack(fill="x", pady=6)
        actions = ttk.Frame(body)
        actions.pack(fill="x")
        self.kit = editor.button(actions, "Save kit…", lambda: self.write(True),
                                 accent=True, fill="x", expand=True)
        editor.button(actions, "Parts JSON…", lambda: self.write(False), padx=(4, 0))
        editor.tabs.bind("<<NotebookTabChanged>>", lambda _: editor.run(self.refresh), add=True)

    def plans(self):
        current = self.editor.draft
        return current.plans if self.scope.current() == 1 else [current.plan]

    def refresh(self):
        if self.editor.tabs.select() != str(self.panel):
            return
        report = decor_materials.materials(self.plans())
        self.rows = report["rows"]
        self.summary.set(f"{counted(report['added'], 'addition')}  ·  {report['existing']:,} existing\n"
                         f"{counted(report['rooms'], 'room')}  ·  {report['unresolved']:,} without templates")
        self.parts.delete(*self.parts.get_children())
        for index, row in enumerate(self.rows):
            self.parts.insert("", "end", iid=str(index), values=(row["label"], row["quantity"]))
        ready = report["added"] and not report["unresolved"]
        self.kit.state(["!disabled" if ready else "disabled"])
        if self.rows:
            self.parts.selection_set("0")
            self.show()
        else:
            self.description.set("Add new pieces to make a kit. Existing and moved pieces stay in the design.")

    def show(self, _event=None):
        if self.parts.selection():
            row = self.rows[int(self.parts.selection()[0])]
            values = (row["key"], row["template"] or "Select a catalog item first", row["availability"],
                      " · ".join(row["warnings"]))
            self.description.set("\n".join(v for v in values if v))

    def write(self, kit):
        if not self.editor.ready():
            return
        path = filedialog.asksaveasfilename(parent=self.editor.root, title="Save new material list",
                                            initialfile="kit.tsv" if kit else "materials.json",
                                            defaultextension=".tsv" if kit else ".json", confirmoverwrite=False)
        if path:
            if kit:
                decor_materials.write_kit(Path(path), self.plans())
            else:
                decor_plan.write_data(path, decor_materials.materials(self.plans()))
            self.editor.status.set("Saved " + Path(path).name)
