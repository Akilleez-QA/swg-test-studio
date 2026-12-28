"""Author declarative fleet plans. The desktop never starts a worker here."""
from dataclasses import dataclass
import json
import os
from pathlib import Path

from . import plan


_TIMING = (("clients", "Clients"), ("parallel", "Max at once"), ("hold_s", "Hold (s)"),
           ("timeout_s", "Timeout (s)"), ("stagger_ms", "Spacing (ms)"))
_HOST = (("id", "Host ID"), ("port", "Gateway port"), ("slots", "Slots"),
         ("cpu_cores", "CPU cores"), ("available_mib", "Available MiB"),
         ("reserve_mib", "Reserve MiB"), ("rss_per_client_mib", "MiB per client"),
         ("cpu_per_client", "Cores per client"))
_MODES = {
    "simulation": "Reservation rehearsal only. Build and gateway fields are omitted from the file.",
    "login": "Separate login pages. Enter the approved build hash and each host’s local gateway port.",
    "multi": "Rotating MULTI login panels. Use the shared GPU build hash and each host’s local gateway port.",
}


def _number(text, label):
    try:
        value = plan.decode(text)
    except ValueError:
        value = None
    if type(value) not in (int, float):
        raise ValueError(f"{label} needs a number.")
    return value


@dataclass
class Draft:
    """Keep incomplete edits as text, including edits on unselected hosts."""
    fields: dict[str, str]
    hosts: list[dict[str, str]]

    @classmethod
    def from_data(cls, data):
        fields = {key: str(data.get(key, "")) for key in
                  ("id", "kind", "wasm_sha256", *(name for name, _ in _TIMING))}
        hosts = [{key: str(row.get(key, "")) for key, _ in _HOST} for row in data["hosts"]]
        return cls(fields, hosts)

    @classmethod
    def single(cls):
        data = plan.template()
        data.update(id="web_plan", clients=1, parallel=1, hosts=[dict(data["hosts"][0], slots=1)])
        return cls.from_data(data)

    @classmethod
    def load(cls, path: Path):
        if path.is_symlink() or not path.is_file():
            raise ValueError("Choose a regular plan file.")
        with path.open("rb") as stream:
            raw = stream.read(plan.MAX_BYTES + 1)
        # Validate before filling controls. Read the same bytes again in memory
        # to retain the original budgets, which the compiled host omits.
        plan.parse_plan(raw)
        return cls.from_data(plan.decode(raw.decode("utf-8")))

    def add(self, source=None, count=1):
        if not 1 <= count <= plan.MAX_HOSTS - len(self.hosts):
            raise ValueError(f"A plan can have up to {plan.MAX_HOSTS} hosts.")
        host = Draft.single().hosts[0] if source is None else self.hosts[source]
        used = {row["id"].strip() for row in self.hosts}
        first = len(self.hosts)
        number = 1
        for _ in range(count):
            while f"worker_{number:02d}" in used:
                number += 1
            self.hosts.append(dict(host, id=f"worker_{number:02d}"))
            number += 1
        return first

    def remove(self, index):
        if len(self.hosts) == 1:
            raise ValueError("Keep at least one host in the plan.")
        self.hosts.pop(index)
        return min(index, len(self.hosts) - 1)

    def compile(self):
        """Project only supported fields, then validate the exact bytes to save."""
        mode = self.fields["kind"]
        data = {"schema": plan.SCHEMA, "id": self.fields["id"].strip(), "kind": mode,
                **{key: _number(self.fields[key], label) for key, label in _TIMING}}
        if mode != "simulation":
            data["wasm_sha256"] = self.fields["wasm_sha256"].strip()
        rows = []
        for n, host in enumerate(self.hosts, 1):
            row = {"id": host["id"].strip()}
            for key, label in _HOST:
                if key == "id" or key == "port" and mode == "simulation":
                    continue
                row[key] = _number(host[key], f"Host {n} · {label}")
            rows.append(row)
        data["hosts"] = rows
        raw = (json.dumps(data, indent=2, allow_nan=False) + "\n").encode("utf-8")
        return plan.parse_plan(raw), raw

    def save_new(self, path: Path):
        compiled, raw = self.compile()
        if compiled.blocked:
            raise ValueError(compiled.blocked[0])
        if path.is_symlink() or path.parent.is_symlink():
            raise ValueError("Choose a new file in a regular folder.")
        path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
        flags = os.O_CREAT | os.O_WRONLY | os.O_EXCL | getattr(os, "O_BINARY", 0)
        try:
            fd = os.open(path, flags, 0o600)
        except FileExistsError:
            raise FileExistsError("That file already exists. Choose a new file name.") from None
        owned = os.fstat(fd)
        try:
            with os.fdopen(fd, "wb") as stream:
                stream.write(raw)
        except BaseException:
            try:
                if os.path.samestat(owned, path.lstat()):
                    path.unlink()
            except OSError:
                pass
            raise
        return compiled


def preview(compiled):
    """Report clock budgets for the widest actual host group, not the fleet total."""
    if compiled.blocked:
        return "Blocked  ·  0 at once", compiled.blocked[0]
    groups = waves = widest = 0
    for wave in compiled.waves():
        waves += 1
        groups += len(wave)
        widest = max(widest, *(group.clients for group in wave))
    spacing = (widest - 1) * compiled.stagger_ms
    startup = (compiled.timeout_s - compiled.hold_s) * 1000 - spacing
    metrics = (f"Up to {compiled.width:,} at once   ·   {waves:,} wave{'s' if waves != 1 else ''}   ·   "
               f"{groups:,} host group{'s' if groups != 1 else ''}")
    timing = (f"Largest group {widest}   ·   {spacing / 1000:.7g} s spacing total   ·   "
              f"{compiled.hold_s} s hold   ·   {startup / 1000:.7g} s left for startup")
    return metrics, timing


def open_designer(studio, parent, on_saved):
    """Show the native plan editor. Notify the caller only after a new file closes."""
    import tkinter as tk
    from tkinter import filedialog, messagebox, simpledialog, ttk

    window = tk.Toplevel(parent)
    window.title("Web client plan · SWG Test Studio")
    window.geometry("880x635")
    window.minsize(810, 590)
    window.transient(parent)
    body = ttk.Frame(window, padding=14)
    body.pack(fill="both", expand=True)
    top = ttk.Frame(body)
    top.pack(fill="x")
    ttk.Label(top, text="Web client plan", font=("Segoe UI", 14, "bold")).pack(side="left")
    ttk.Button(top, text="Open plan…", command=lambda: load()).pack(side="right")
    ttk.Button(top, text="Use template", command=lambda: replace(Draft.from_data(plan.template()))).pack(
        side="right", padx=6)
    ttk.Button(top, text="New single host", command=lambda: replace(Draft.single())).pack(side="right")

    draft = Draft.single()
    active = 0
    dirty = changing = False
    pending = None
    values = {key: tk.StringVar(master=window) for key in draft.fields}
    host_values = {key: tk.StringVar(master=window) for key, _ in _HOST}

    def field(frame, label, variable, row, col, *, span=1, choices=()):
        ttk.Label(frame, text=label).grid(row=row, column=col, columnspan=span, sticky="w", padx=4)
        if choices:
            widget = ttk.Combobox(frame, textvariable=variable, values=choices, state="readonly", width=13)
        else:
            widget = ttk.Entry(frame, textvariable=variable, width=11)
        widget.grid(row=row + 1, column=col, columnspan=span, sticky="ew", padx=4, pady=(2, 5))
        frame.columnconfigure(col, weight=1)
        return widget

    settings = ttk.Frame(body)
    settings.pack(fill="x", pady=(10, 0))
    field(settings, "Plan ID", values["id"], 0, 0)
    field(settings, "Mode", values["kind"], 0, 1, choices=tuple(_MODES))
    digest = field(settings, "Approved WASM SHA-256", values["wasm_sha256"], 0, 2)
    digest.configure(width=65, font="TkFixedFont")
    settings.columnconfigure(2, weight=2)
    hint = ttk.Label(body, wraplength=765)
    hint.pack(anchor="w", padx=4, pady=(0, 8))
    timing = ttk.Frame(body)
    timing.pack(fill="x")
    for col, (key, label) in enumerate(_TIMING):
        field(timing, label, values[key], 0, col)

    actions = ttk.Frame(body)
    actions.pack(fill="x", pady=(10, 6))
    count = ttk.Label(actions, font=("Segoe UI", 11, "bold"))
    count.pack(side="left")
    remove = ttk.Button(actions, text="Remove", command=lambda: modify("remove"))
    copy = ttk.Button(actions, text="Duplicate…", command=lambda: modify("copy"))
    add = ttk.Button(actions, text="Add host", command=lambda: modify("add"))
    for widget in (remove, copy, add):
        widget.pack(side="right", padx=(6, 0))

    footer = ttk.Frame(body)
    footer.pack(side="bottom", fill="x", pady=(10, 0))
    save = ttk.Button(footer, text="Save new copy…", command=lambda: save_copy())
    save.pack(side="right")
    ttk.Button(footer, text="Cancel", command=lambda: close()).pack(side="right", padx=6)
    ttk.Label(footer, text="Estimates only. Saving starts no clients.").pack(side="left")
    status = ttk.LabelFrame(body, text="Plan preview", padding=8)
    status.pack(side="bottom", fill="x", pady=(10, 0))
    metrics = ttk.Label(status, font=("Segoe UI", 11, "bold"))
    metrics.pack(anchor="w")
    detail = ttk.Label(status, wraplength=746)
    detail.pack(anchor="w", pady=(3, 0))
    hosts = ttk.Frame(body)
    hosts.pack(fill="both", expand=True)
    editor = ttk.Frame(hosts)
    editor.pack(side="right", fill="y", padx=(10, 0))
    controls = {}
    for i, (key, label) in enumerate(_HOST):
        controls[key] = field(editor, label, host_values[key], i // 2 * 2, i % 2)
        controls[key].configure(width=16)
    table = ttk.Treeview(hosts, columns=("name", "slots", "capacity", "limit"),
                         show="headings", selectmode="browse", height=7)
    for key, label, width in (("name", "Host", 165), ("slots", "Slots", 62),
                              ("capacity", "Capacity", 84), ("limit", "Limited by", 100)):
        table.heading(key, text=label)
        table.column(key, width=width)
    scroll = ttk.Scrollbar(hosts, orient="vertical", command=table.yview)
    table.configure(yscrollcommand=scroll.set)
    scroll.pack(side="right", fill="y")
    table.pack(fill="both", expand=True)

    def cancel_preview():
        nonlocal pending
        if pending is not None:
            window.after_cancel(pending)
            pending = None

    def refresh():
        nonlocal pending
        pending = None
        parsed = None
        try:
            parsed, _ = draft.compile()
            title, notes = preview(parsed)
            if parsed.blocked:
                prefix = parsed.hosts[active].id + " "
                notes = next((text for text in parsed.blocked if text.startswith(prefix)), notes)
        except ValueError as exc:
            title, notes = "Check your plan", str(exc)
        metrics.configure(text=title)
        detail.configure(text=notes)
        save.configure(state="normal" if parsed and not parsed.blocked else "disabled")
        for i, row in enumerate(draft.hosts):
            host = parsed.hosts[i] if parsed else None
            table.item(str(i), values=(row["id"], row["slots"], host.capacity if host else "—",
                                       host.limiting if host else "—"))

    def update_mode():
        mode = draft.fields["kind"]
        hint.configure(text=_MODES[mode])
        for control in (digest, controls["port"]):
            control.configure(state="disabled" if mode == "simulation" else "normal")

    def changed(key, host=False):
        nonlocal dirty, pending
        if changing:
            return
        target = draft.hosts[active] if host else draft.fields
        target[key] = (host_values if host else values)[key].get()
        dirty = True
        if key == "kind":
            update_mode()
        cancel_preview()
        save.configure(state="disabled")
        pending = window.after(120, refresh)

    def select(index):
        nonlocal active, changing
        active = index
        changing = True
        for key, var in host_values.items():
            var.set(draft.hosts[index][key])
        changing = False
        cancel_preview()
        refresh()

    def rebuild(index=0):
        nonlocal changing
        changing = True
        for key, variable in values.items():
            variable.set(draft.fields[key])
        update_mode()
        size = len(draft.hosts)
        count.configure(text=f"Hosts  ·  {size} of {plan.MAX_HOSTS}")
        remove.configure(state="normal" if size > 1 else "disabled")
        for control in (add, copy):
            control.configure(state="normal" if size < plan.MAX_HOSTS else "disabled")
        table.delete(*table.get_children())
        for i in range(size):
            table.insert("", "end", iid=str(i))
        table.selection_set(str(index))
        table.focus(str(index))
        table.see(str(index))
        select(index)

    def selection(_event):
        chosen = table.selection()
        if chosen and not changing and int(chosen[0]) != active:
            select(int(chosen[0]))

    def modify(action):
        nonlocal dirty
        if action == "remove":
            index = draft.remove(active)
        elif action == "copy":
            number = simpledialog.askinteger("Duplicate host", "How many additional hosts with these settings?",
                                             initialvalue=1, minvalue=1, maxvalue=plan.MAX_HOSTS - len(draft.hosts),
                                             parent=window)
            if not number:
                return
            index = draft.add(active, number)
        else:
            index = draft.add()
        dirty = True
        rebuild(index)
        controls["id"].focus_set()
        controls["id"].selection_range(0, "end")

    def discard():
        return not dirty or messagebox.askyesno("Unsaved plan", "Discard the edits to this plan?", parent=window)

    def replace(other):
        nonlocal draft, dirty
        if discard():
            draft, dirty = other, False
            rebuild()

    def load():
        path = filedialog.askopenfilename(parent=window, title="Open web client plan",
                                          initialdir=studio.library.workspace, filetypes=[("Web plan JSON", "*.json")])
        if path:
            try:
                replace(Draft.load(Path(path)))
            except (OSError, ValueError) as exc:
                messagebox.showerror("Cannot load plan", str(exc), parent=window)

    def save_copy():
        path = filedialog.asksaveasfilename(parent=window, title="Save a new web client plan",
                                            initialdir=studio.library.workspace, initialfile=draft.fields["id"].strip() + ".json",
                                            defaultextension=".json", confirmoverwrite=False,
                                            filetypes=[("Web plan JSON", "*.json")])
        if path:
            try:
                draft.save_new(Path(path))
            except (OSError, ValueError) as exc:
                messagebox.showerror("Cannot save plan", str(exc), parent=window)
                return
            cancel_preview()
            window.destroy()
            studio.guarded(lambda: on_saved(Path(path)))

    def close():
        if discard():
            cancel_preview()
            window.destroy()

    traces = []
    for local, fields in ((False, values), (True, host_values)):
        for key, var in fields.items():
            token = var.trace_add("write", lambda *_, key=key, host=local: changed(key, host))
            traces.append((var, token))

    def destroyed(event):
        if event.widget is window:
            cancel_preview()
            for variable, token in traces:
                variable.trace_remove("write", token)
            traces.clear()

    table.bind("<<TreeviewSelect>>", selection)
    window.bind("<Escape>", lambda _: close())
    window.bind("<Destroy>", destroyed)
    window.protocol("WM_DELETE_WINDOW", close)
    rebuild()
    return window
