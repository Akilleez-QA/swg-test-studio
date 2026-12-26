"""Small native dialogs used by the room editor. All file locations are local."""
import tkinter as tk
from tkinter import filedialog, ttk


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
    theme.configure("Room.Treeview", rowheight=26, borderwidth=0, fieldbackground="#ffffff",
                    background="#ffffff", foreground="#192c3a")
    theme.configure("Room.Treeview.Heading", font=("Segoe UI", 9, "bold"), padding=(6, 4))
    theme.map("Room.Treeview", foreground=[("selected", "white")], background=[("selected", "#12695f")])
    theme.configure("RoomAccent.TButton", background="#10645c", foreground="white",
                    font=("Segoe UI", 10, "bold"), borderwidth=0, padding=(9, 6))
    theme.map("RoomAccent.TButton", background=[("active", "#128274"), ("disabled", "#6e8f8a")])
    theme.configure("Room.TButton", padding=(7, 5))
    theme.configure("RoomHint.TLabel", foreground="#445866")
    theme.configure("RoomCap.TLabel", foreground="#155f59", font=("Segoe UI", 9, "bold"))
