"""Small native dialogs used by the room editor. All file locations are local."""
import tkinter as tk
from tkinter import filedialog, ttk


def watch(owner, variable, callback):
    """Drop Tcl's reference to the callback with the window, even on parent teardown."""
    token = variable.trace_add("write", callback)

    def release(event):
        if event.widget is owner:
            variable.trace_remove("write", token)

    owner.bind("<Destroy>", release, add=True)


def counted(value, noun):
    return f"{value:,} {noun}" + ("" if value == 1 else "s")


def dialog(parent, title, description, fields, accept="Apply"):
    """Return field strings after explicit acceptance, or None if dismissed."""
    box = tk.Toplevel(parent)
    box.withdraw()
    box.transient(parent)
    box.title(title)
    area = ttk.Frame(box, padding=18)
    area.pack(fill="both", expand=True)
    area.columnconfigure(1, weight=1)
    ttk.Label(area, text=title, font=("Segoe UI", 14, "bold")).grid(row=0, columnspan=3, sticky="w")
    ttk.Label(area, text=description, wraplength=510, justify="left").grid(
        row=1, columnspan=3, sticky="ew", pady=(4, 12))
    inputs = {}
    answer = {}
    first = None

    def choose(var, mode, label):
        kinds = [(f"{mode.upper()} file", "*." + mode), ("All files", "*")]
        name = filedialog.askopenfilename(parent=box, title=label, filetypes=kinds)
        if name:
            var.set(name)

    def done(_=None):
        answer.update({k: var.get().strip() for k, var in inputs.items()})
        box.destroy()

    for i, (key, label, value, *mode) in enumerate(fields, 2):
        ttk.Label(area, text=label).grid(row=i, column=0, padx=(0, 12), pady=4, sticky="w")
        var = inputs[key] = tk.StringVar(box, value=str(value))
        kind = mode[0] if mode else None
        if isinstance(kind, (tuple, list)):
            entry = ttk.Combobox(area, textvariable=var, state="readonly", values=kind, width=32)
        else:
            entry = ttk.Entry(area, textvariable=var, width=39)
        if first is None:
            first = entry
        entry.grid(row=i, column=1, sticky="ew", pady=4)
        if kind in ("tsv", "json"):
            action = lambda v=var, k=kind, text=label: choose(v, k, text)
            ttk.Button(area, text="Browse…", width=9, command=action).grid(row=i, column=2, padx=(5, 0))

    controls = ttk.Frame(area)
    controls.grid(row=len(fields)+2, columnspan=3, sticky="e", pady=(15, 0))
    ttk.Button(controls, text="Cancel", command=box.destroy).pack(side="left", padx=(0, 6))
    ttk.Button(controls, text=accept, command=done, style="RoomAccent.TButton").pack(side="left")
    box.bind("<Escape>", lambda _: box.destroy())
    box.bind("<Return>", done)
    box.update_idletasks()
    x = parent.winfo_rootx() + (parent.winfo_width() - box.winfo_reqwidth()) // 2
    y = parent.winfo_rooty() + (parent.winfo_height() - box.winfo_reqheight()) // 3
    box.geometry(f"+{max(0, x)}+{max(0, y)}")
    box.deiconify()
    box.wait_visibility()
    box.grab_set()
    if first is not None:
        first.focus_set()
    box.wait_window()
    return answer or None


def table(parent, headings, *, height=8):
    wrapper = ttk.Frame(parent)
    wrapper.pack(fill="both", expand=True)
    columns = [f"c{i}" for i in range(len(headings))]
    result = ttk.Treeview(wrapper, columns=columns, show="headings", height=height,
                          selectmode="browse", style="Room.Treeview")
    for i, (label, width) in enumerate(headings):
        result.column(columns[i], minwidth=36, width=width, stretch=i == 0)
        result.heading(columns[i], text=label, anchor="w")
    scrollbar = ttk.Scrollbar(wrapper, orient="vertical", command=result.yview)
    result.configure(yscrollcommand=scrollbar.set)
    scrollbar.pack(side="right", fill="y")
    result.pack(side="left", fill="both", expand=True)
    result.tag_configure("quiet", foreground="#64737c")
    return result


def style(root):
    theme = ttk.Style(root)
    # A Toplevel shares the host Studio's theme, so default styles belong
    # exclusively to the standalone designer.
    if isinstance(root, tk.Tk) and theme.theme_use() == "clam":
        root.configure(background="#eef3f5")
        theme.configure(".", background="#eef3f5", foreground="#172f3c", bordercolor="#c0d1d7",
                        darkcolor="#eef3f5", lightcolor="#eef3f5", focuscolor="#1f7c72")
        theme.configure("TEntry", padding=3)
        theme.configure("TCombobox", padding=3)
        theme.configure("TNotebook", background="#eef3f5", borderwidth=0)
        theme.configure("TNotebook.Tab", padding=(8, 5), background="#dce7eb", foreground="#435b68")
        theme.map("TNotebook.Tab", background=[("selected", "#ffffff")],
                  foreground=[("selected", "#0c615d")])
    theme.configure("Room.Treeview", rowheight=26, borderwidth=0, fieldbackground="#ffffff",
                    background="#ffffff", foreground="#192c3a")
    theme.configure("Room.Treeview.Heading", font=("Segoe UI", 9, "bold"), padding=(6, 4))
    theme.map("Room.Treeview", foreground=[("selected", "white")], background=[("selected", "#12695f")])
    theme.configure("RoomAccent.TButton", background="#10645c", foreground="white",
                    font=("Segoe UI", 10, "bold"), borderwidth=0, padding=(9, 6))
    theme.map("RoomAccent.TButton", background=[("active", "#128274"), ("disabled", "#6e8f8a")])
    theme.configure("Room.TButton", padding=(7, 5), borderwidth=1, relief="flat",
                    background="#dce8eb", foreground="#183846", bordercolor="#b4cbd2",
                    darkcolor="#dce8eb", lightcolor="#dce8eb")
    theme.map("Room.TButton", background=[("pressed", "#adc7ca"), ("active", "#c4dddd")],
              foreground=[("disabled", "#69808c")])
    theme.configure("RoomTop.TButton", padding=(8, 5), background="#253e4d", foreground="#f6fbfc",
                    borderwidth=0, relief="flat")
    theme.map("RoomTop.TButton", background=[("pressed", "#355f6b"), ("active", "#325667")],
              foreground=[("disabled", "#819ba6")])
    theme.configure("RoomHint.TLabel", foreground="#445866")
    theme.configure("RoomCap.TLabel", foreground="#155f59", font=("Segoe UI", 9, "bold"))
