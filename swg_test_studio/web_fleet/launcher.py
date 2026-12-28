"""Opt-in desktop run window. Reading a plan never reserves a slot or starts a job."""
from __future__ import annotations

from datetime import datetime, timezone
from pathlib import Path
from secrets import token_hex

from .desktop import DesktopJob
from .plan import MAX_BYTES, decode, parse_plan, test_server
from .transport import parse_targets


def _preview(path):
    # Read once. The displayed host budgets and reviewed digest must describe
    # the same bytes, even if an editor replaces the file while this window opens.
    if path.is_symlink() or not path.is_file():
        raise ValueError("Select a regular web plan file.")
    with path.open("rb") as stream:
        raw = stream.read(MAX_BYTES + 1)
    plan = parse_plan(raw)
    if plan.blocked:
        raise ValueError(" ".join(plan.blocked))
    return plan, decode(raw)["hosts"]


def _new_folder(plan):
    stamp = datetime.now(timezone.utc).strftime("%Y%m%d-%H%M%S")
    return f"{plan.id}-{stamp}-{token_hex(3)}"


def _request(plan, targets, folder):
    if not folder.strip() or folder != folder.strip() or any(ord(c) < 32 for c in folder):
        raise ValueError("Enter a new report folder.")
    output = Path(folder)
    if not output.is_absolute() or ".." in output.parts:
        raise ValueError("Enter the full path to a new report folder.")
    hosts = [host.id for host in plan.hosts]
    if plan.kind == "simulation":
        if targets:
            raise ValueError("Rehearsals run without targets.")
        bindings = ()
    else:
        if set(targets) != set(hosts) or not all(targets.values()):
            raise ValueError("Choose local or enter a distinct SSH alias for every worker.")
        bindings = tuple(f"{host}={targets[host]}" for host in hosts)
        parse_targets(bindings, hosts)
    return plan.sha256, output, bindings


def _progress(row, waves):
    wave = f"Wave {row['wave']:,} of {waves:,}"
    if row["event"] == "wave":
        return f"{wave}   ·   {row['reserved']:,} slots reserved"
    if row["event"] == "wave_done":
        label = "complete" if row["passed"] else "needs review"
        return f"{wave} {label}   ·   {row['completed']:,} checks completed in this wave"
    waiting = row["waiting"]
    label = "starting"
    if waiting:
        stage = max(waiting, key=waiting.get)
        reasons = {"gateway": "gateway", "binary": "binary", "meter": "frame meter",
                   "preload": "preload", "visibility": "visibility", "counter": "counter",
                   "status": "client status", "document": "page load"}
        if stage in reasons:
            label += f" ({waiting[stage]:,} awaiting {reasons[stage]})"
    counts = [(row["queued"], "queued"), (sum(waiting.values()), label),
              (row["presenting"], "presenting"), (row["holding"], "holding"),
              (row["reported"], "awaiting closure"), (row["finished"], "finished")]
    totals = "   ·   ".join(f"{n:,} {name}" for n, name in counts if n)
    return f"{wave}   ·   {row['elapsed_s']:,} s   ·   Provisional\n{totals}"


def _verdict(summary):
    if summary["interrupted"]:
        status = "Interrupted"
    elif not summary["cleanup_ok"]:
        status = "Check worker cleanup before recovery"
    elif summary.get("guard_exit") in (75, 78):
        status = "Launch deferred" if summary["guard_exit"] == 75 else "Launch blocked"
    else:
        status = "Passed" if summary["passed"] else "Needs review"
    if summary["kind"] == "simulation":
        scope = f"Peak reservations {summary['peak_reserved']:,}   ·   No clients launched"
    else:
        label = "Responsive panel peak" if summary["kind"] == "multi" else "Login client peak"
        scope = f"{label} {summary['peak_clients']:,}"
    cleanup = "Cleanup confirmed" if summary["cleanup_ok"] else "Cleanup unconfirmed"
    return (f"{status}   ·   {summary['valid']:,} of {summary['total']:,} valid\n"
            f"{scope}   ·   {cleanup}")


def open_launcher(studio, parent, plan_path, on_result):
    """Open a reviewed plan. Deliver the published summary path on the Tk thread."""
    return _Launcher(studio, parent, Path(plan_path).absolute(), on_result).window


class _Launcher:
    def __init__(self, studio, parent, path, on_result):
        import tkinter as tk
        from tkinter import ttk

        self.plan, budgets = _preview(path)
        plan = self.plan
        self.studio, self.parent, self.on_result = studio, parent, on_result
        self.path, self.workspace = path, Path(studio.library.workspace).absolute()
        self.live = plan.kind != "simulation"
        self.waves = plan.summary()["planned_waves"]
        self.targets = {h.id: "" for h in plan.hosts} if self.live else {}
        self.selected = self.reviewed = self.job = self.timer = None
        self.stopping = self.closing = self.closed = self.published = False

        window = self.window = tk.Toplevel(parent)
        window.title("Web client run · SWG Test Studio")
        window.geometry("960x620" if self.live else "920x510")
        window.minsize(780, 540 if self.live else 430)
        body = ttk.Frame(window, padding=14)
        body.pack(fill="both", expand=True)
        body.columnconfigure(0, weight=1)
        body.rowconfigure(4, weight=1)
        kind = {"simulation": "Reservation rehearsal", "login": "Login checks",
                "multi": "MULTI login checks"}[plan.kind]
        ttk.Label(body, text=f"{kind}  ·  {plan.id}", font=("Segoe UI", 13, "bold"),
                  wraplength=730).grid(sticky="w")
        self.server = None
        scope = "No browser or remote worker will start."
        if self.live:
            try:
                self.server = test_server()
                scope = f"Private galaxy {self.server}   ·   Login page only"
                if plan.kind == "multi":
                    scope += "   ·   Panels take turns drawing"
            except ValueError as exc:
                scope = str(exc)
        summary = (f"{plan.clients:,} checks   ·   Up to {plan.width:,} at once   ·   "
                   f"{self.waves:,} waves   ·   {plan.hold_s:,} s hold   ·   "
                   f"{plan.stagger_ms:,} ms spacing   ·   {plan.timeout_s:,} s timeout\n{scope}")
        ttk.Label(body, text=summary).grid(sticky="w", pady=(4, 8))
        details = ttk.Frame(body)
        details.grid(sticky="ew")
        details.columnconfigure(1, weight=1)
        for i, (name, value) in enumerate((("Plan file", str(path)), ("Plan SHA-256", plan.sha256),
                                            ("WASM SHA-256", plan.wasm_sha256))):
            if value:
                ttk.Label(details, text=name).grid(row=i, column=0, sticky="w", padx=(0, 8))
                entry = ttk.Entry(details, font="TkFixedFont")
                entry.insert(0, value)
                entry.configure(state="readonly")
                entry.grid(row=i, column=1, sticky="ew", pady=1)
        self.table_title = ttk.Label(body)
        self.table_title.grid(sticky="w", pady=(9, 4))
        table = ttk.Frame(body)
        table.grid(sticky="nsew")
        table.columnconfigure(0, weight=1)
        table.rowconfigure(0, weight=1)
        columns = [("Worker", 110)]
        if self.live:
            columns.extend([("Target", 110), ("Port", 58)])
        columns.extend([("Slots", 50), ("Capacity", 75), ("Limit", 70), ("Cores", 60),
                        ("CPU / client", 95), ("Available", 82), ("Reserve", 75), ("RSS / client", 98)])
        self.rows = ttk.Treeview(table, show="headings", columns=[n for n, _ in columns],
                                 height=4, selectmode="browse")
        for name, width in columns:
            anchor = "w" if name in ("Worker", "Target") else "center" if name == "Limit" else "e"
            self.rows.heading(name, text=name, anchor=anchor)
            self.rows.column(name, minwidth=width, width=width, anchor=anchor)
        across = ttk.Scrollbar(table, orient="horizontal", command=self.rows.xview)
        down = ttk.Scrollbar(table, orient="vertical", command=self.rows.yview)
        self.rows.configure(xscrollcommand=across.set, yscrollcommand=down.set)
        self.rows.grid(row=0, column=0, sticky="nsew")
        down.grid(row=0, column=1, sticky="ns")
        across.grid(row=1, column=0, sticky="ew")
        for host, budget in zip(plan.hosts, budgets):
            prefix = (host.id, "Unassigned", host.port) if self.live else (host.id,)
            values = (*prefix, host.slots, host.capacity, host.limiting, budget["cpu_cores"],
                      budget["cpu_per_client"], budget["available_mib"], host.reserve_mib, host.rss_per_client_mib)
            self.rows.insert("", "end", iid=host.id, values=values)

        if self.live:
            edit = ttk.Frame(body)
            edit.grid(sticky="ew", pady=(7, 0))
            self.worker = ttk.Label(edit, wraplength=440)
            self.worker.pack(side="left")
            self.alias = tk.StringVar(master=window)
            self.target = ttk.Combobox(edit, textvariable=self.alias, values=("local",), width=20)
            self.target.pack(side="left", fill="x", expand=True, padx=(6, 0))
            self.target.bind("<Return>", self._next_target)
            self.alias_trace = self.alias.trace_add("write", self._bind)
            self.rows.bind("<<TreeviewSelect>>", self._select)
            self.rows.selection_set(plan.hosts[0].id)
            self._select()
        output = ttk.Frame(body)
        output.grid(sticky="ew", pady=(9, 0))
        ttk.Label(output, text="New report folder").pack(side="left")
        suggested = self.workspace / "web-fleet" / "runs" / _new_folder(plan)
        self.folder = tk.StringVar(master=window, value=str(suggested))
        self.destination = ttk.Entry(output, textvariable=self.folder)
        self.destination.pack(side="left", fill="x", expand=True, padx=6)
        self.destination.xview_moveto(1)
        self.browse = ttk.Button(output, text="Choose parent…", command=self._choose)
        self.browse.pack(side="right")
        if self.live:
            self.checked = tk.BooleanVar(master=window, value=False)
            self.confirm = ttk.Checkbutton(body, variable=self.checked, command=self._review,
                                           text="I verified the targets, plan and WASM digests, and report folder.")
            self.confirm.grid(sticky="w", pady=(7, 0))
        self.progress = ttk.Progressbar(body, mode="determinate", maximum=self.waves)
        self.progress.grid(sticky="ew", pady=(10, 6))
        self.status = ttk.Label(body, wraplength=730, justify="left")
        self.status.grid(sticky="w")
        footer = ttk.Frame(body)
        footer.grid(sticky="ew", pady=(9, 0))
        ttk.Button(footer, text="Close", command=self._close).pack(side="right")
        self.start = ttk.Button(footer, text="Start login checks" if self.live else "Start rehearsal",
                                command=self._start)
        self.start.pack(side="right", padx=7)
        self.cancel = ttk.Button(footer, text="Cancel run", command=self._stop, state="disabled")
        self.cancel.pack(side="left")
        self.folder_trace = self.folder.trace_add("write", self._changed)
        window.protocol("WM_DELETE_WINDOW", self._close)
        window.bind("<Escape>", self._close)
        window.bind("<Destroy>", self._destroyed, add="+")
        self._changed()

    def _select(self, _event=None):
        selected = self.rows.selection()
        if selected:
            # Selecting a host for inspection must not resubmit its target.
            self.selected = None
            key = selected[0]
            self.worker.configure(text=f"{key}   ·   Local or SSH alias")
            self.alias.set(self.targets[key])
            self.selected = key

    def _bind(self, *_):
        if self.selected and self.job is None and not self.published:
            key, value = self.selected, self.alias.get()
            self.targets[key] = value
            try:
                parse_targets([f"{key}={value}"], [key])
                display = value
            except ValueError:
                display = "Invalid alias" if value else "Unassigned"
            self.rows.set(key, "Target", display)
            self._changed()

    def _next_target(self, _event):
        """Move through long target lists without making Enter a launch action."""
        if self.selected and self.job is None and not self.published:
            keys = list(self.targets)
            index = keys.index(self.selected)
            key = keys[(index + 1) % len(keys)]
            self.rows.selection_set(key)
            self.rows.focus(key)
            self.rows.see(key)
            self._select()
            self.target.selection_range(0, "end")
        return "break"

    def _choose(self):
        from tkinter import filedialog
        parent = filedialog.askdirectory(parent=self.window, initialdir=self.workspace, mustexist=True,
                                         title="Choose where to create a new report folder")
        if parent and not self.closed:
            self.folder.set(str(Path(parent) / _new_folder(self.plan)))
            self.destination.xview_moveto(1)

    def _changed(self, *_):
        if self.job is not None or self.published:
            return
        self.reviewed = None
        count = len(self.plan.hosts)
        title = f"{count} {'worker' if count == 1 else 'workers'}   ·   CPU in cores   ·   Memory in MiB"
        if self.live:
            title += f"   ·   {sum(not t for t in self.targets.values())} unassigned"
            self.checked.set(False)
            self.confirm.configure(state="disabled")
        self.table_title.configure(text=title)
        self.start.configure(state="disabled")
        try:
            self._verify_server()
            _request(self.plan, self.targets, self.folder.get())
        except ValueError as exc:
            self.status.configure(text=str(exc))
            return
        if self.live:
            self.status.configure(text="Review the targets and both SHA-256 values before starting.")
            self.confirm.configure(state="normal")
        else:
            self.start.configure(state="normal")
            self.status.configure(text="Ready to rehearse the reservations and report delivery offline.")

    def _verify_server(self):
        if self.live and test_server() != self.server:
            raise ValueError("The deployment target changed. Reopen the plan for review.")

    def _review(self):
        if self.job is not None or self.published:
            return
        if not self.checked.get():
            return self._changed()
        self.reviewed = _request(self.plan, self.targets, self.folder.get())
        self.start.configure(state="normal")
        self.status.configure(text="Ready to start the reviewed login checks.")

    def _lock(self, running):
        self.destination.configure(state="readonly" if running else "normal")
        self.browse.configure(state="disabled" if running else "normal")
        if self.live:
            self.target.configure(state="disabled" if running else "normal")
            self.confirm.configure(state="disabled")
        self.start.configure(state="disabled")

    def _start(self):
        if self.job is not None or self.published or self.closed:
            return
        try:
            self._verify_server()
            request = _request(self.plan, self.targets, self.folder.get())
            if self.live and (not self.checked.get() or self.reviewed != request):
                return self._changed()
            digest, output, bindings = request
            self.job = DesktopJob(self.workspace)
            self.job.start(self.path, digest, output, bindings=bindings, live=self.live)
        except (ValueError, RuntimeError, OSError) as exc:
            self.job = None
            self._changed()
            self.status.configure(text=str(exc))
            return
        self._lock(True)
        self.cancel.configure(state="normal")
        self.progress.configure(value=0)
        self.status.configure(text="Checking the plan digest, report folder and reservations…")
        self.timer = self.window.after(100, self._poll)

    def _poll(self):
        self.timer = None
        if self.closed or self.job is None:
            return
        events = self.job.poll()
        for row in events:
            event = row["event"]
            if event in ("error", "fleet_result"):
                self._finish(row)
                return
            if event == "wave_done":
                self.progress.configure(value=row["wave"])
        if events and not self.stopping:
            self.status.configure(text=_progress(events[-1], self.waves))
        self.timer = self.window.after(100, self._poll)

    def _finish(self, row):
        self.job = None
        self.stopping = False
        self.cancel.configure(state="disabled")
        if row["event"] == "error":
            self._lock(False)
            self._changed()
            self.status.configure(text=row["error"])
        else:
            self.published = True
            summary = row["summary"]
            if summary["passed"]:
                self.progress.configure(value=self.waves)
            self.status.configure(text=_verdict(summary))
            if self.parent.winfo_exists():
                report = Path(row["report"]).with_name("fleet-summary.json")
                self.studio.guarded(lambda: self.on_result(report))
        if self.closing and not self.closed:
            self.window.destroy()

    def _stop(self):
        if self.job is not None and not self.stopping:
            self.stopping = True
            self.job.cancel()
            self.cancel.configure(state="disabled")
            self.status.configure(text="Stopping. Waiting for worker cleanup and any final report…")

    def _close(self, _event=None):
        if self.job is None:
            self.window.destroy()
        else:
            self.closing = True
            self._stop()

    def _destroyed(self, event):
        if event.widget is not self.window or self.closed:
            return
        self.closed = True
        if self.job is not None and not self.stopping:
            self.job.cancel()
        if self.timer is not None:
            self.window.after_cancel(self.timer)
        # Variable traces belong to the Tcl interpreter. Without removal,
        # each closed launcher keeps its target list and callbacks alive.
        self.folder.trace_remove("write", self.folder_trace)
        if self.live:
            self.alias.trace_remove("write", self.alias_trace)
        self.targets.clear()
        self.reviewed = None
