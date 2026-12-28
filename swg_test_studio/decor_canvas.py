"""Orthographic local X/Z plan. The owner alone commits edits on release."""
import math
import tkinter as tk
from dataclasses import dataclass
from tkinter import font

from . import decor_geometry

INK = "#101a23"
FLOOR = "#1b3541"
MINT = "#73f0cf"
AMBER = "#ffc579"
ICE = "#c0d8e5"


@dataclass
class View:
    width: int = 1
    height: int = 1
    x: float = 0
    z: float = 0
    scale: float = 1

    def screen(self, x, z):
        return (self.width / 2 + (x - self.x) * self.scale,
                self.height / 2 - (z - self.z) * self.scale)

    def local(self, u, v):
        return (self.x + (u - self.width / 2) / self.scale,
                self.z - (v - self.height / 2) / self.scale)

    def fit(self, points):
        xs, zs = zip(*points)
        self.x = (min(xs) + max(xs)) / 2
        self.z = (min(zs) + max(zs)) / 2
        self.scale = min(300, max(1, self.width - 108) / max(1, max(xs) - min(xs)),
                         max(1, self.height - 124) / max(1, max(zs) - min(zs)))

    def zoom(self, factor, u, v):
        if not math.isfinite(factor) or factor <= 0:
            raise ValueError("Zoom factor must be positive and finite.")
        x, z = self.local(u, v)
        self.scale = max(.01, min(640, self.scale * factor))
        after_x, after_z = self.local(u, v)
        self.x += x - after_x
        self.z += z - after_z

    def grid_step(self):
        """Keep tick labels readable while zooming through several orders of magnitude."""
        target = 48 / self.scale
        base = 10 ** math.floor(math.log10(target))
        return next(n * base for n in (1, 2, 5, 10) if n * base >= target)


def hit_test(items, x, z, tolerance=0):
    """Use the inverse of the SWG yaw transform, including off-centre pivots."""
    near = None
    best = tolerance
    for item in reversed(items):
        px, _, pz, angle = item["pose"]
        c, s = math.cos(math.radians(angle)), math.sin(math.radians(angle))
        u = (x - px) * c - (z - pz) * s
        v = (x - px) * s + (z - pz) * c
        left, _, back, right, _, front = item["box"]
        distance = math.hypot(max(left - u, 0, u - right), max(back - v, 0, v - front))
        if distance <= 1e-8:
            return item
        if distance < best:
            near, best = item, distance
    return near


def _route_outline(rule, scale):
    """Draw the solver's square padding, followed by radial clearance.

    Intersect consecutive supporting lines, so rounded corners err outwards
    by at most a fraction of a pixel. Include the exact segment normals for
    diagonal corridors and the cardinal directions for the square padding.
    """
    pad, radius = rule["pad"], rule["clearance"]
    quarter = max(1, math.ceil(math.sqrt(radius * scale * 2)))
    angles = [i * math.pi / (2 * quarter) for i in range(4 * quarter)]
    if "bounds" in rule:
        l, b, r, t = rule["bounds"]
        points = ((l, b), (r, b), (r, t), (l, t))
    else:
        a, b = points = rule["a"], rule["b"]
        normal = math.atan2(b[0] - a[0], a[1] - b[1]) % math.pi
        if abs(math.sin(normal * 2 * quarter)) > 1e-8:
            angles.extend((normal, normal + math.pi))
            angles.sort()
    lines = []
    for angle in angles:
        u, v = math.cos(angle), math.sin(angle)
        distance = max(x * u + z * v for x, z in points) + pad * (abs(u) + abs(v)) + radius
        lines.append((u, v, distance))
    ring = []
    for (u, v, d), (x, z, r) in zip(lines, lines[1:] + lines[:1]):
        det = u * z - v * x
        ring.append(((d * z - v * r) / det, (u * r - d * x) / det))
    return ring


def _shift(value, step):
    # Snap displacement, preserving the initial offset of a measured placement.
    if not step:
        return value
    if not math.isfinite(step) or step < 0:
        raise ValueError("Snap interval must be zero or a positive number of metres.")
    return math.copysign(math.floor(abs(value) / step + .5) * step, value)


@dataclass
class _Drag:
    button: int
    u: int
    v: int
    x: float
    z: float
    item: dict | None
    preview: dict | None = None

    def delta(self, u, v, view, step):
        if math.hypot(u - self.u, v - self.v) < 4:
            return 0, 0
        return (_shift((u - self.u) / view.scale, step),
                _shift((self.v - v) / view.scale, step))


class DecorCanvas(tk.Frame):
    """Room plan with local drag previews. Resupply the plan after each edit."""

    def __init__(self, parent, *, on_select, on_move):
        super().__init__(parent, background=INK)
        self.on_select, self.on_move = on_select, on_move
        self.snap = .05
        self.view = View()
        self.plan = None
        self.selected = None
        self._items = []
        self._supports = set()
        self._highlights = frozenset()
        self._drag = None
        self._fitted = True
        self._picking = False
        self._pending = None
        self.canvas = c = tk.Canvas(self, width=280, height=220, bg=INK, bd=0, takefocus=True,
                                    highlightthickness=1, highlightcolor=MINT, highlightbackground="#405664")
        self._font = font.nametofont("TkDefaultFont", root=self)
        self._footer = tk.Label(self, bg="#192b38", fg=ICE, anchor="w", padx=9, pady=5,
                                width=1, font="TkSmallCaptionFont")
        self._footer.pack(side="bottom", fill="x")
        c.pack(fill="both", expand=True)
        self.bind("<Destroy>", self._destroy)
        c.bind("<Configure>", self._resize)
        c.bind("<Motion>", self._motion)
        c.bind("<Leave>", self._leave)
        for button in (1, 2, 3):
            c.bind(f"<ButtonPress-{button}>", self._press)
            c.bind(f"<ButtonRelease-{button}>", self._release)
        for binding in ("<MouseWheel>", "<Button-4>", "<Button-5>"):
            c.bind(binding, self._wheel)
        c.bind("<Escape>", self._cancel)
        c.bind("<FocusOut>", self._cancel)
        c.bind("<Unmap>", self._cancel)
        c.bind("<Key-f>", lambda _: self.fit())
        c.bind("<Key-plus>", lambda _: self.zoom(1.25))
        c.bind("<Key-minus>", lambda _: self.zoom(.8))

    def show_plan(self, plan, selected=None, *, fit=False, highlights=()):
        self._highlights = frozenset(highlights)
        self._drag = None
        old = self.plan
        self.plan = plan
        # Draw by the visible top surface. A lamp's origin can lie below its table.
        self._items = sorted(plan["items"], key=lambda i: i["pose"][1] + i["box"][4])
        self._supports = {i["support"] for i in self._items if "support" in i}
        self.selected = selected
        if fit or old is None or (old["site"], old["room"]) != (plan["site"], plan["room"]):
            self.fit()
        else:
            if selected and not self._picking and min(self.view.width, self.view.height) > 1:
                self._reveal(selected)
            self._redraw()

    def _reveal(self, selected):
        item = next((o for o in self._items if o["key"] == selected), None)
        if item is None:
            return
        x, _, z, _ = item["pose"]
        points = [*decor_geometry.footprint(item), (x, z)]
        view = self.view
        if not all(24 <= u <= view.width - 24 and 50 <= v <= view.height - 32
                   for u, v in (view.screen(*p) for p in points)):
            scale = view.scale
            view.fit(points)
            view.scale = min(scale, view.scale)
            self._fitted = False

    def fit(self):
        self._drag = None
        self._fitted = True
        if self.plan:
            points = list(self.plan["outline"])
            for item in self._items:
                points.extend(decor_geometry.footprint(item))
                points.append((item["pose"][0], item["pose"][2]))
            self.view.fit(points)
        self._redraw()

    def zoom(self, factor):
        self._zoom(factor, self.view.width / 2, self.view.height / 2)

    def _zoom(self, factor, u, v):
        if self._drag is None:
            self.view.zoom(factor, u, v)
            self._fitted = False
            self._redraw()

    def _wheel(self, event):
        direction = {4: 1, 5: -1}.get(event.num, event.delta)
        if direction:
            self._zoom(1.2 if direction > 0 else 1 / 1.2, event.x, event.y)
        return "break"

    def _resize(self, event):
        self._drag = None
        self.view.width, self.view.height = event.width, event.height
        if self._fitted:
            self.fit()
        else:
            self._redraw()

    def _inside(self, event):
        return 0 <= event.x < self.view.width and 0 <= event.y < self.view.height

    def _press(self, event):
        if not self.plan or self._drag or not self._inside(event):
            return
        self.canvas.focus_set()
        item = None
        if event.num == 1:
            item = hit_test(self._items, *self.view.local(event.x, event.y), 3 / self.view.scale)
            if item:
                owner = self.plan
                self.selected = item["key"]
                self._picking = True
                try:
                    self.on_select(self.selected)
                finally:
                    self._picking = False
                self._redraw()
                # A synchronous selection callback can replace the room, or
                # replace a piece with an equal-valued one. Never drag its twin.
                if (self.on_move is None or owner is not self.plan or item["fixed"] or item["key"] != self.selected
                        or not any(current is item for current in owner["items"])):
                    return
        self._drag = _Drag(event.num, event.x, event.y, self.view.x, self.view.z, item)
        self.canvas.configure(cursor="fleur")

    def _pan(self, event):
        drag = self._drag
        dx, dz = drag.delta(event.x, event.y, self.view, 0)
        self.view.x, self.view.z = drag.x - dx, drag.z - dz
        self._redraw()
        return bool(dx or dz)

    def _motion(self, event):
        drag = self._drag
        if not drag:
            x, z = self.view.local(event.x, event.y)
            hovered = hit_test(self._items, x, z, 3 / self.view.scale)
            self._position(x, z, hover=hovered)
            self.canvas.configure(cursor="hand2" if hovered else "crosshair")
        elif not drag.item:
            self._pan(event)
        else:
            self.canvas.delete("preview")
            drag.preview = None
            if self._inside(event):
                dx, dz = drag.delta(event.x, event.y, self.view, self.snap)
                if dx or dz:
                    x, y, z, yaw = drag.item["pose"]
                    self._position(x + dx, z + dz, moving=True)
                    drag.preview = dict(drag.item, pose=[x + dx, y, z + dz, yaw])
                    self._prop(drag.preview, preview=True)
                else:
                    self._position(drag.item["pose"][0], drag.item["pose"][2], moving=True)

    def _release(self, event):
        drag = self._drag
        if not drag or drag.button != event.num:
            return
        if not self._inside(event):
            self._cancel()
            return
        # Compute from the final event even when Tk coalesces mouse motions.
        panned = not drag.item and self._pan(event)
        self._drag = None
        self._redraw()
        if drag.item:
            dx, dz = drag.delta(event.x, event.y, self.view, self.snap)
            if dx or dz:
                x, _, z, _ = drag.item["pose"]
                self.on_move(drag.item["key"], round(x + dx, 6), round(z + dz, 6))
        elif panned:
            self._fitted = False
        elif drag.button == 1:
            self.selected = None
            self.on_select(None)

    def _leave(self, event):
        if self._drag:
            self._drag.preview = None
        self.canvas.delete("preview")
        self._hint()

    def _cancel(self, event=None):
        if self._drag:
            if not self._drag.item:
                self.view.x, self.view.z = self._drag.x, self._drag.z
            self._drag = None
            self._redraw()
            return "break"

    def _position(self, x, z, *, moving=False, hover=None):
        coords = f"X {x:.2f}   Z {z:.2f} m"
        if hover:
            name = ("Fixed  ·  " if hover["fixed"] else "") + hover["label"]
            hint = f"{coords}    ·    {name}"
        elif moving:
            hint = f"Move   {coords}    ·    Release to move    Esc cancels"
        else:
            hint = f"{coords}    ·    Drag floor to pan    ·    Wheel to zoom    ·    F to fit"
        self._footer.configure(text=hint)

    def _destroy(self, event):
        self.on_move = self.on_select = None
        if self._pending is not None:
            self.after_cancel(self._pending)
            self._pending = None

    def _hint(self):
        hint = ("Drag to move    ·    " if self.on_move else "") + "Drag floor to pan    ·    Wheel to zoom    ·    F to fit"
        selected = next((i for i in self._items if i["key"] == self.selected), None)
        if selected and self._has_envelope(selected):
            hint = "Dotted box checks floor and route clearance    ·    Wheel to zoom    ·    F to fit"
        self._footer.configure(text=hint)

    def _has_envelope(self, item):
        return self.plan.get("survey") and not math.isclose(
            math.remainder(item["pose"][3], 90), 0, abs_tol=1e-8)

    def _envelope(self, points, preview=False):
        # Survey checks use the axis-aligned bounds of the rotated footprint.
        # Freehand room and prop tests use the actual quadrilateral instead.
        x, y = zip(*points)
        tags = ("survey-box", "preview") if preview else ("survey-box",)
        self.canvas.create_rectangle(min(x), min(y), max(x), max(y),
                                     outline=ICE, dash=(2, 4), tags=tags)

    def _redraw(self):
        if self._pending is None:
            self._pending = self.after_idle(self._draw)

    def _draw(self):
        self._pending = None
        c = self.canvas
        c.delete("all")
        if self._drag is None:
            c.configure(cursor="crosshair")
            self._hint()
        if not self.plan or min(self.view.width, self.view.height) < 4:
            return
        survey = self.plan.get("survey")
        outline = [self.view.screen(*p) for p in self.plan["outline"]]
        if survey:
            access = survey.get("access") or {}
            for band in survey["bands"]:
                locked = access.get("mode") == "hold" or band["level"] in access.get("locks", [])
                color = "#493c38" if locked else FLOOR if band["level"] == self.plan["floor"] else "#22303e"
                for row, x, end in band["runs"]:
                    c.create_rectangle(*self.view.screen(x / 4, row / 4),
                                       *self.view.screen(end / 4, (row + 1) / 4),
                                       fill=color, outline="", tags="survey")
        else:
            c.create_polygon(outline, fill=FLOOR)
        self._grid()
        c.create_polygon(outline, fill="", outline="#7cadbb", width=2, tags="outline")
        self._routes((survey or {}).get("access") or {})
        for item in self._items:
            self._prop(item)
        selected = next((i for i in self._items if i["key"] == self.selected), None)
        if selected:
            saved = selected.get("original")
            if saved and saved != selected["pose"]:
                initial = decor_geometry.footprint(dict(selected, pose=saved))
                c.create_polygon([self.view.screen(*p) for p in initial], fill="", outline=ICE,
                                 dash=(3, 4), tags="original")
            self._label(selected)
        if self._drag and self._drag.preview:
            self._prop(self._drag.preview, preview=True)
        self._scale()

    def _routes(self, access):
        c = self.canvas

        def reserve(points, tag="keepout"):
            c.create_polygon([self.view.screen(*p) for p in points], fill="#a87137",
                             stipple="gray25", outline=AMBER, dash=(5, 4), tags=tag)
        for polygon in self.plan["keepouts"]:
            reserve(polygon)
        for area in access.get("areas", []):
            reserve(_route_outline(area, self.view.scale))
            l, b, r, t = area["bounds"]
            c.create_rectangle(*self.view.screen(l, b), *self.view.screen(r, t), outline=AMBER,
                               tags="boundary")
        for path in access.get("corridors", []):
            a, b = self.view.screen(*path["a"]), self.view.screen(*path["b"])
            if path["pad"] or path["clearance"]:
                reserve(_route_outline(path, self.view.scale), "corridor")
            c.create_line(*a, *b, fill=AMBER, dash=(4, 5), tags="corridor")

    def _grid(self):
        c, view = self.canvas, self.view
        step = view.grid_step()
        left, top = view.local(0, 0)
        right, bottom = view.local(view.width, view.height)
        for i in range(math.ceil(left / step), math.floor(right / step) + 1):
            u, _ = view.screen(i * step, 0)
            c.create_line(u, 0, u, view.height, fill="#36505c" if i else "#6396a3", tags="grid")
            if u > 28:
                c.create_text(u + 4, 7, anchor="nw", text=f"{i * step:g}", fill="#91aebd", font="TkSmallCaptionFont")
        for j in range(math.ceil(bottom / step), math.floor(top / step) + 1):
            _, v = view.screen(0, j * step)
            c.create_line(0, v, view.width, v, fill="#36505c" if j else "#6396a3", tags="grid")
            if 28 < v < view.height - 52:
                c.create_text(7, v - 2, anchor="sw", text=f"{j * step:g}", fill="#91aebd", font="TkSmallCaptionFont")

    def _scale(self):
        c, view = self.canvas, self.view
        if view.width < 220 or view.height < 135:
            return
        origin = (23, view.height - 21)
        c.create_line(*origin, 23, view.height - 47, fill=MINT, arrow="last", width=2)
        c.create_line(*origin, 49, origin[1], fill=ICE, arrow="last", width=2)
        c.create_text(23, view.height - 57, text="+Z", fill=MINT, font="TkSmallCaptionFont")
        c.create_text(62, origin[1], text="+X", fill=ICE, font="TkSmallCaptionFont")
        step = view.grid_step()
        u, v = view.width - 15, view.height - 17
        left = u - step * view.scale
        c.create_line(left, v - 6, left, v, u, v, u, v - 6, fill=ICE, width=2)
        c.create_text((left + u) / 2, v - 6, anchor="s", text=f"{step:g} m", fill=ICE,
                      font="TkSmallCaptionFont", tags="scale")

    def _prop(self, item, preview=False):
        c = self.canvas
        selected = item["key"] == self.selected
        points = [self.view.screen(*p) for p in decor_geometry.footprint(item)]
        x, _, z, yaw = item["pose"]
        u, v = self.view.screen(x, z)
        angle = math.radians(yaw)
        highlight = selected or item["key"] in self._highlights
        accent = AMBER if item["fixed"] else MINT if highlight else "#9ec1da"
        tags = ("preview",) if preview else ("prop", "selected" if selected else "ordinary")
        color = "#694c33" if item["fixed"] else "#20695e" if highlight else "#365975"
        c.create_polygon(points, fill="" if preview else color, outline="#ffffff" if preview else accent,
                         width=2 if selected else 1, dash=(5, 3) if preview or item.get("approximate") else (),
                         tags=tags)
        if preview and self._has_envelope(item):
            self._envelope(points, preview=True)
        width, depth = (math.dist(points[i], points[i + 1]) for i in (0, 1))
        # Only write a name inside the footprint if the whole text rectangle
        # fits after rotation. Keep occupied surfaces clear for the props on top.
        if not selected and min(width, depth) >= 25 and item["key"] not in self._supports:
            text_w = self._font.measure(item["label"]) + 10
            text_h = self._font.metrics("linespace") + 6
            co, si = abs(math.cos(angle)), abs(math.sin(angle))
            if text_w * co + text_h * si < width and text_w * si + text_h * co < depth:
                cx, cy = [(a + b) / 2 for a, b in zip(points[0], points[2])]
                c.create_text(cx, cy, text=item["label"], font=self._font, fill="#e9f4f8", tags="name")
                return
        if selected or min(width, depth) > 21:
            length = 15 if selected else 9
            c.create_line(u, v, u + length * math.sin(angle), v - length * math.cos(angle),
                          fill=accent, width=2, arrow="last", arrowshape=(4, 5, 2), tags=tags)
            c.create_oval(u - 2, v - 2, u + 2, v + 2, fill=accent, outline="", tags=tags)

    def _label(self, item):
        c, view = self.canvas, self.view
        points = [view.screen(*p) for p in decor_geometry.footprint(item)]
        us, vs = zip(*points)
        if max(us) < 0 or min(us) > view.width or max(vs) < 0 or min(vs) > view.height:
            return
        c.create_polygon(points, fill="", outline=AMBER if item["fixed"] else MINT,
                         width=2, dash=(5, 3) if item.get("approximate") else (), tags="selection")
        if self._has_envelope(item):
            self._envelope(points)
        label = ("Fixed  ·  " if item["fixed"] else "") + item["label"]
        width = self._font.measure(label)
        available = view.width - 38
        if width > available:
            lo, hi = 0, len(label)
            while lo < hi:
                mid = (lo + hi + 1) // 2
                if self._font.measure(label[:mid] + "…") <= available:
                    lo = mid
                else:
                    hi = mid - 1
            label = label[:lo] + "…"
            width = self._font.measure(label)
        height = self._font.metrics("linespace") + 8
        u = max(10, min((min(us) + max(us) - width) / 2 - 8, view.width - width - 26))
        v = min(vs) - height - 8
        if v < 22:
            v = min(view.height - height - 8, max(vs) + 8)
        c.create_rectangle(u, v, u + width + 16, v + height, fill=INK, outline=MINT, tags="label")
        c.create_text(u + 8, v + height / 2, text=label, anchor="w", fill="#e7fffa",
                      font=self._font, tags="label")
