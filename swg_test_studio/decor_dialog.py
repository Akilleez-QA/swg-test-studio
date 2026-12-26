"""Local operator controls for reviewing and testing an isolated Studio room."""
import json
import os
import secrets
import subprocess
import sys
import tempfile
import tkinter as tk
from copy import deepcopy
from pathlib import Path
from queue import Empty, Queue
from threading import Thread
from tkinter import filedialog, messagebox, ttk

from . import decor_plan
from .decor_forms import table, watch
from .store import DEFAULT_WORKSPACE


def invoke(room, workspace, values, token=None, receipt=None):
    """Run the same review and execution path in a separate Studio process."""
    # Both the standalone ZIP and a wheel include the package entry point.
    package_root = Path(__file__).resolve().parents[1]
    with tempfile.TemporaryDirectory(prefix="studio-review-") as folder:
        path = Path(folder) / "room.json"
        decor_plan.write_data(path, room)
        argv = [sys.executable, "-B", "-m", "swg_test_studio", "--workspace", os.path.abspath(workspace),
                "decorate", "rehearse", str(path)]
        for name in ("building", "cell", "role", "scenario", "profile", "catalog", "bounds", "environment"):
            if name != "environment" or values[name]:
                value = values[name]
                if name in ("catalog", "bounds", "environment"):
                    value = os.path.abspath(value)
                argv.append(f"--{name}={value}")
        if token is not None:
            argv.extend(["--apply", token, "--receipt", os.path.abspath(receipt)])
        result = subprocess.run(argv, cwd=package_root, stdin=subprocess.DEVNULL, capture_output=True, check=False)
    try:
        reply = json.loads(result.stdout)
    except (ValueError, UnicodeError) as exc:
        raise ValueError("Studio returned no report. Check the fixture and receipt before retrying.") from exc
    if result.returncode and reply.get("event") != "result":
        raise ValueError(reply.get("error") or "Studio could not complete the request.")
    return reply


class RoomRehearsal:
    def __init__(self, root, room, paths, workspace):
        self.root, self.workspace, self.room = root, workspace, deepcopy(room)
        self.busy = False
        self.review = None
        w = self.window = tk.Toplevel(root)
        w.title("Room rehearsal  ·  Studio")
        w.transient(root)
        w.protocol("WM_DELETE_WINDOW", self.close)
        w.bind("<Escape>", lambda _: self.close())
        panel = ttk.Frame(w, padding=16)
        panel.pack(fill="both", expand=True)
        ttk.Label(panel, text="ISOLATED FIXTURE", style="RoomCap.TLabel").pack(anchor="w")
        ttk.Label(panel, text=room["title"], font=("Segoe UI", 14, "bold"), wraplength=680).pack(anchor="w")
        ttk.Label(panel, text="Use a dedicated owner in an empty room. A rehearsal places the design, reads back "
                  "each pose and removes its own test pieces. Review runs offline.", wraplength=700,
                  style="RoomHint.TLabel").pack(anchor="w", pady=(2, 10))
        fields = ttk.Frame(panel)
        fields.pack(fill="x")
        self.fields, self.controls = {}, []
        for index, (name, label, default) in enumerate((
                ("building", "Building ID", ""), ("cell", "Cell", room["room"]),
                ("role", "Owner role", ""), ("scenario", "New scenario", "room_" + secrets.token_hex(6)),
                ("profile", "Profile", paths.get("profile", "35")), ("catalog", "Approved TSV", ""),
                ("bounds", "Bounds TSV", paths.get("bounds", "")), ("environment", "Fixture JSON", ""))):
            variable = self.fields[name] = tk.StringVar(w, str(default or ""))
            watch(w, variable, self.invalidate)
            row = index // 2 if index < 4 else index - 2
            col = 2 * (index % 2) if index < 4 else 0
            ttk.Label(fields, text=label).grid(row=row, column=col, sticky="w", padx=(0, 8), pady=3)
            field = ttk.Entry(fields, textvariable=variable, width=24)
            field.grid(row=row, column=col+1, columnspan=1 if index < 5 else 3, sticky="ew", padx=(0, 7))
            self.controls.append(field)
            if index >= 5:
                button = ttk.Button(fields, text="Browse…", command=lambda k=name: self.choose(k))
                button.grid(row=row, column=4)
                self.controls.append(button)
        for col in (1, 3):
            fields.columnconfigure(col, weight=1)
        ttk.Label(panel, text="Use a local catalog limited to reviewed, inert templates. "
                  "Leave Fixture JSON empty for an unbound preview.", style="RoomHint.TLabel",
                  wraplength=700).pack(anchor="w", pady=6)
        self.rows = table(panel, (("Template", 400), ("X", 73), ("Y", 73), ("Z", 73), ("Yaw", 65)), height=6)
        self.message = tk.StringVar(w, f"{len(room['items'])} pieces   ·   Review before connecting.")
        ttk.Label(panel, textvariable=self.message, wraplength=690, justify="left").pack(anchor="w", pady=10)
        bar = ttk.Frame(panel)
        bar.pack(fill="x")
        self.preview = ttk.Button(bar, text="Review design", command=self.preview_room)
        self.preview.pack(side="left")
        self.go = ttk.Button(bar, text="Run and restore…", style="RoomAccent.TButton", command=self.execute)
        self.go.state(["disabled"])
        self.go.pack(side="left", padx=8)
        self.exit = ttk.Button(bar, text="Close", command=self.close)
        self.exit.pack(side="right")
        self.controls.extend([self.preview, self.exit])
        w.grab_set()
        w.lift()

    def choose(self, key):
        pattern = "*.json" if key == "environment" else "*.tsv"
        path = filedialog.askopenfilename(parent=self.window, filetypes=[("Local file", pattern)])
        if path:
            self.fields[key].set(path)

    def close(self):
        if self.busy:
            self.window.bell()
        else:
            self.window.destroy()

    def invalidate(self, *_):
        self.go.state(["disabled"])
        self.review = None
        self.rows.delete(*self.rows.get_children())
        self.message.set("Review again to check this selection.")

    def preview_room(self):
        if not self.busy:
            self.invalidate()
            self.start()

    def execute(self):
        if self.busy or self.review is None or not self.review["bound"] or os.name == "nt":
            return
        summary = self.review
        target = summary["request"]
        receipt = filedialog.asksaveasfilename(parent=self.window, title="Save a new private receipt",
                                             defaultextension=".jsonl", confirmoverwrite=False,
                                             initialfile=target["scenario"] + ".jsonl")
        if not receipt:
            return
        text = (f"Place {len(summary['keys'])} pieces in {target['building']} / {target['cell']} as "
                f"{target['role']}, verify them and remove them?\n\n"
                f"Use only an isolated empty test room with its dedicated owner. "
                f"Review {summary['review_sha256'][:16]}")
        if messagebox.askyesno("Run isolated rehearsal?", text, default="no", parent=self.window):
            self.start(summary["review_sha256"], receipt)

    def start(self, token=None, receipt=None):
        self.go.state(["disabled"])
        self.review = None
        values = {k: v.get().strip() for k, v in self.fields.items()}
        if any(not v for k, v in values.items() if k != "environment"):
            self.message.set("Fill in the room, role, scenario, profile and both TSV files.")
            return
        self.busy = True
        for control in self.controls:
            control.state(["disabled"])
        self.message.set("Checking local files…" if token is None else "Rehearsing and restoring. Keep Studio open.")
        results = Queue()
        room, workspace = self.room, self.workspace

        def work():
            try:
                results.put(invoke(room, workspace, values, token, receipt))
            except Exception as exc:  # noqa: BLE001 - always release the UI after a failed worker
                results.put(str(exc))

        def poll():
            try:
                answer = results.get_nowait()
            except Empty:
                self.window.after(80, poll)
                return
            self.busy = False
            for control in self.controls:
                control.state(["!disabled"])
            if isinstance(answer, str):
                self.message.set(answer)
            elif token is not None:
                self.fields["scenario"].set("room_" + secrets.token_hex(6))
                if answer.get("ok"):
                    self.message.set(f"{answer['checked']} poses verified. Original contents restored. "
                                     f"Receipt saved as {Path(receipt).name}.")
                else:
                    self.message.set(f"Stopped during {answer['stage']} ({answer['status']}). "
                                     f"Cleanup result is {answer['cleanup']['status']}. Check the receipt.")
            else:
                self.review = answer
                for row in answer["request"]["placements"]:
                    self.rows.insert("", "end", values=row)
                state = "Choose a fixture JSON to bind this review."
                if answer["bound"] and os.name != "nt":
                    self.go.state(["!disabled"])
                    state = "Ready for a local fixture rehearsal."
                elif answer["bound"]:
                    state = "Run this rehearsal from Linux or WSL."
                self.message.set(f"{len(answer['keys'])} pieces   ·   {answer['review_sha256'][:16]}   ·   {state}")

        Thread(target=work, daemon=False).start()
        self.window.after(80, poll)


def operator(root, room, paths, *, workspace=DEFAULT_WORKSPACE):
    return RoomRehearsal(root, room, paths, workspace)
