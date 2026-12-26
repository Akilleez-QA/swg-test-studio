"""Read-only axonometric inspection of local room bounds, in metres."""
import heapq
import math
import tkinter as tk
from dataclasses import dataclass
from tkinter import ttk

from . import decor_plan as model
from .decor_canvas import AMBER, FLOOR, ICE, INK, MINT
from .decor_geometry import footprint


def _bounds(points):
    u, v = zip(*points)
    return min(u), min(v), max(u), max(v)


def _heights(item):
    y = item["pose"][1]
    return y + item["box"][1], y + item["box"][4]


@dataclass
class _Camera:
    width: int = 1
    height: int = 1
    u: float = 0
    v: float = 0
    scale: float = 1

    def __post_init__(self):
        self.orient(35, 32)

    def orient(self, bearing, tilt):
        self.bearing, self.tilt = bearing % 360, tilt
        a, b = math.radians(self.bearing), math.radians(tilt)
        self.c, self.s = math.cos(a), math.sin(a)
        self.up, self.slope = math.cos(b), math.sin(b)

    def project(self, x, y, z):
        # Positive Y is up. With zero bearing, +X is right and +Z recedes.
        return self.c*x + self.s*z, self.slope*(self.s*x - self.c*z) - self.up*y

    def screen(self, p):
        return (self.width / 2 + (p[0] - self.u) * self.scale,
                self.height / 2 + (p[1] - self.v) * self.scale)

    def fit(self, points):
        x0, y0, x1, y1 = _bounds(points)
        self.u, self.v = (x0+x1)/2, (y0+y1)/2
        self.scale = min(1600, max(1, self.width-104) / max(.3, x1-x0),
                         max(1, self.height-110) / max(.3, y1-y0))

    def zoom(self, factor, x, y):
        if not math.isfinite(factor) or factor <= 0:
            raise ValueError("Choose a positive, finite zoom factor.")
        new = min(2400, max(.01, self.scale * factor))
        self.u += (x - self.width/2) * (1/self.scale - 1/new)
        self.v += (y - self.height/2) * (1/self.scale - 1/new)
        self.scale = new


class _Prism:
    def __init__(self, camera, item):
        self.item = item
        self.low, self.high = _heights(item)
        corners = footprint(item)
        self.bottom = [camera.project(x, self.low, z) for x, z in corners]
        self.top = [camera.project(x, self.high, z) for x, z in corners]
        self.rect = _bounds(self.bottom + self.top)
        x, z = ((a+b)/2 for a, b in zip(corners[0], corners[2]))
        # Height alone must never bring a tall backdrop in front of a
        # shorter piece standing directly in front of it.
        self.depth = camera.s*x - camera.c*z

    def faces(self):
        # The X/Z perimeter is counterclockwise. Edges going right in this
        # projection face the camera. The back faces would hide the stack.
        for i, end in enumerate(self.top):
            start = self.top[i-1]
            if end[0] > start[0] and self.high > self.low:
                yield (start, end, self.bottom[i], self.bottom[i-1]), 1 if end[1] > start[1] else 2
        yield self.top, 0


def _paint_order(bodies):
    """Respect vertical occlusion before sorting peers by camera depth.

    A small lamp on a table's far edge can be further from the camera than
    the table centre. Where their projections overlap the lower box has to
    paint first. Only compare boxes with intersecting screen extents.
    """
    behind = [0] * len(bodies)
    higher = [[] for _ in bodies]
    active = []
    for i in sorted(range(len(bodies)), key=lambda n: bodies[n].rect[0]):
        a = bodies[i]
        active = [j for j in active if bodies[j].rect[2] > a.rect[0]]
        for j in active:
            b = bodies[j]
            if b.rect[1] >= a.rect[3] or a.rect[1] >= b.rect[3]:
                continue
            if a.high <= b.low and a.low < b.high:
                low, high = i, j
            elif b.high <= a.low and b.low < a.high:
                low, high = j, i
            else:
                continue
            higher[low].append(high)
            behind[high] += 1
        active.append(i)
    queue = [(body.depth, i) for i, body in enumerate(bodies) if not behind[i]]
    heapq.heapify(queue)
    while queue:
        _, i = heapq.heappop(queue)
        yield bodies[i]
        for j in higher[i]:
            behind[j] -= 1
            if not behind[j]:
                heapq.heappush(queue, (bodies[j].depth, j))


def _clip(points, width, height):
    """Keep even a magnified city survey inside Tk's drawing range."""
    x0, y0, x1, y1 = _bounds(points)
    if x1 < 0 or y1 < 0 or x0 > width or y0 > height:
        return []
    if x0 >= 0 and y0 >= 0 and x1 <= width and y1 <= height:
        return points
    for axis, edge, sign in ((0, -3, 1), (1, -3, 1), (0, width+3, -1), (1, height+3, -1)):
        result = []
        prev = points[-1]
        inside = (prev[axis] - edge) * sign >= 0
        for current in points:
            keep = (current[axis] - edge) * sign >= 0
            if keep != inside:
                t = (edge - prev[axis]) / (current[axis] - prev[axis])
                result.append(tuple(a + (b-a)*t for a, b in zip(prev, current)))
            if keep:
                result.append(current)
            prev, inside = current, keep
        if not result:
            return []
        points = result
    return points


def _floor(plan):
    """Emit actual bands at their own heights. Never fill gaps in the survey."""
    if "survey" not in plan:
        yield plan["floor"], plan["outline"], FLOOR
        return
    survey = plan["survey"]
    for band in survey["bands"]:
        level = band["level"]
        locked = level in survey["access"]["locks"]
        color = "#554436" if locked else FLOOR if level == plan["floor"] else "#28404d"
        # Join identical spans in consecutive rows, without expanding the tiles.
        spans = {}
        for z, left, right in band["runs"]:
            rows = spans.setdefault((left, right), [])
            if rows and rows[-1][1] == z:
                rows[-1][1] += 1
            else:
                rows.append([z, z+1])
        for (left, right), rows in spans.items():
            a, b = left/4, right/4
            for first, end in rows:
                yield level, [(a, first/4), (b, first/4), (b, end/4), (a, end/4)], color


def _grid(ring, scale):
    """Intersect metric grid lines with a possibly concave room outline."""
    l, b, r, t = _bounds(ring)
    step = next(n for n in (.25, .5, 1, 2, 5, 10, 20, 50, 100, 200)
                if n >= max(min(200, 32/scale), (r-l)/40, (t-b)/40))
    for axis, low, high in ((0, l, r), (1, b, t)):
        for k in range(math.ceil(low/step), math.ceil(high/step)):
            pos = k * step
            cuts = []
            for a, p in zip(ring[-1:] + ring[:-1], ring):
                if (a[axis] <= pos) != (p[axis] <= pos):
                    u = (pos-a[axis]) / (p[axis]-a[axis])
                    cuts.append(a[1-axis] + u * (p[1-axis]-a[1-axis]))
            cuts.sort()
            for start, end in zip(cuts[::2], cuts[1::2]):
                yield ((start, pos), (end, pos)) if axis else ((pos, start), (pos, end))


def _metres(value):
    if 0 < abs(value) < .001:
        return f"{value * 1000:.3g} mm"
    return f"{value:.3f} m"


def _support(item, parts, floor):
    base = parts.get(item.get("support"))
    if item.get("support") and base is None:
        return "Support missing"
    level = _heights(base)[1] if base else floor
    gap = _heights(item)[0] - level
    name = base["label"] if base else "Room floor"
    if abs(gap) < .0005:
        return f"Level with {name}"
    return f"{_metres(abs(gap))} {'above' if gap > 0 else 'below'} {name}"


# The top and two vertical faces use different values even without colour.
_NORMAL = ("#83b2cb", "#457895", "#315976")
_PICK = ("#86f7d3", "#279981", "#16715f")
_BASE = ("#a7cbd0", "#507e84", "#39606b")
_LOCK = ("#e3b878", "#a47844", "#765331")


class _Inspector(tk.Toplevel):
    def __init__(self, parent, plan, selected, on_select):
        super().__init__(parent)
        self.title("Height view  ·  " + plan["title"])
        self.transient(parent.winfo_toplevel())
        self.geometry(f"{min(1080, self.winfo_screenwidth()-40)}x{min(735, self.winfo_screenheight()-64)}")
        self.minsize(710, 445)
        self.plan, self.on_select = plan, on_select
        self.parts = {p["key"]: p for p in plan["items"]}
        self.selected = selected if selected in self.parts else None
        self.view = _Camera()
        self.mode = "room"
        self.pending = self.drag = None
        self._layout()
        self._project()
        self._info()
        self.bind("<Destroy>", self._stop)
        self.bind("<Escape>", lambda _: self.destroy())
        self.bind("<Left>", lambda _: self.turn(-30))
        self.bind("<Right>", lambda _: self.turn(30))
        self.bind("<Key-f>", lambda _: self.fit())
        self.bind("<Key-plus>", lambda _: self.zoom(1.25))
        self.bind("<Key-minus>", lambda _: self.zoom(.8))

    def _layout(self):
        bar = tk.Frame(self, bg="#142733")
        bar.pack(fill="x")
        tk.Label(bar, text="HEIGHT VIEW", font=("Segoe UI", 10, "bold"), bg="#142733",
                 fg=MINT, padx=14, pady=13).pack(side="left")
        tk.Label(bar, text=self.plan["title"], width=1, anchor="w", font=("Segoe UI", 13, "bold"),
                 bg="#142733", fg="white").pack(side="left", fill="x", expand=True)
        tk.Label(bar, text="Local bounds only", bg="#142733", fg=ICE, padx=14).pack(side="right")
        tools = ttk.Frame(self, padding=(10, 6))
        tools.pack(fill="x")

        def button(title, action):
            widget = ttk.Button(tools, text=title, width=0, command=action, style="Room.TButton")
            widget.pack(side="left", padx=2)
            return widget

        button("−30°", lambda: self.turn(-30))
        button("+30°", lambda: self.turn(30))
        button("Tilt", self._tilt)
        ttk.Separator(tools, orient="vertical").pack(side="left", fill="y", padx=8)
        button("−", lambda: self.zoom(.8))
        button("+", lambda: self.zoom(1.25))
        button("Fit room", self.fit)
        self.focus_button = button("Focus piece", self.focus_piece)
        self.reading = ttk.Label(tools, style="RoomHint.TLabel", anchor="e", width=1)
        self.reading.pack(fill="x", expand=True, padx=6)

        panel = ttk.Frame(self, width=246, padding=(11, 10))
        panel.pack(side="right", fill="y")
        panel.pack_propagate(False)
        ttk.Label(panel, text=f"{len(self.parts)} PIECES   ·   TOP Y", style="RoomCap.TLabel").pack(anchor="w")
        holder = ttk.Frame(panel)
        holder.pack(side="top", fill="both", expand=True, pady=(7, 10))
        self.picker = tree = ttk.Treeview(holder, show="headings", height=3, columns=("part", "top"),
                                         selectmode="browse", style="Room.Treeview")
        tree.heading("part", text="Piece")
        tree.heading("top", text="m")
        tree.column("part", width=124, minwidth=65)
        tree.column("top", width=68, anchor="e", stretch=False)
        scroll = ttk.Scrollbar(holder, orient="vertical", command=tree.yview)
        tree.configure(yscrollcommand=scroll.set)
        scroll.pack(side="right", fill="y")
        tree.pack(fill="both", expand=True)
        for key, item in sorted(self.parts.items(), key=lambda pair: -_heights(pair[1])[1]):
            tree.insert("", "end", iid=key, values=(item["label"], f"{_heights(item)[1]:.3f}"))
        tree.bind("<<TreeviewSelect>>", self._pick_row)
        self.name = ttk.Label(panel, font=("Segoe UI", 11, "bold"), anchor="w", width=1)
        self.name.pack(fill="x")
        self.details = ttk.Label(panel, justify="left", anchor="nw", width=1, wraplength=218)
        self.details.pack(fill="x", pady=(5, 3))
        self.relation = ttk.Label(panel, style="RoomCap.TLabel", anchor="w", width=1)
        self.relation.pack(fill="x", pady=(3, 0))
        ttk.Label(panel, text=f"Room floor   {_metres(self.plan['floor'])}",
                  style="RoomHint.TLabel").pack(anchor="w", pady=(5, 0))

        tk.Label(self, text="Click to select    ·    Drag to pan    ·    Wheel to zoom    ·    ← → to turn",
                 background="#192b38", foreground=ICE, padx=9, pady=5,
                 font="TkSmallCaptionFont", anchor="w", width=1).pack(side="bottom", fill="x")
        self.canvas = c = tk.Canvas(self, width=2, height=2, background=INK, borderwidth=0,
                                    highlightthickness=0, takefocus=True, cursor="crosshair")
        c.pack(fill="both", expand=True)
        c.bind("<Configure>", self._resize)
        c.bind("<ButtonPress-1>", self._press)
        c.bind("<B1-Motion>", self._motion)
        c.bind("<ButtonRelease-1>", self._release)
        for event in ("<Button-4>", "<Button-5>", "<MouseWheel>"):
            c.bind(event, self._wheel)

    def _info(self):
        item = self.parts.get(self.selected)
        self.focus_button.state(["!disabled" if item else "disabled"])
        if not item:
            self.name.configure(text="Inspect a piece")
            self.details.configure(text="Choose a solid or select a hidden piece from the list.")
            self.relation.configure(text="")
            return
        self.picker.selection_set(self.selected)
        self.picker.see(self.selected)
        y, top = _heights(item)
        x0, _, z0, x1, _, z1 = item["box"]
        kind = "Estimated" if item.get("approximate") else "Protected" if item["fixed"] else "Local"
        self.name.configure(text=item["label"])
        width, depth = x1-x0, z1-z0
        size = (f"{width:.2f} × {depth:.2f} m" if min(width, depth) >= .01
                else f"{width*1000:.3g} × {depth*1000:.3g} mm")
        self.details.configure(text=f"{kind} bounds   ·   {item['pose'][3]:g}°\n"
                                    f"Width × depth   {size}\n"
                                    f"Bottom Y   {_metres(y)}\nTop Y          {_metres(top)}\n"
                                    f"Height        {_metres(top-y)}")
        self.relation.configure(text=_support(item, self.parts, self.plan["floor"]))

    def _project(self):
        v = self.view
        self.bodies = {k: _Prism(v, obj) for k, obj in self.parts.items()}
        self.order = list(_paint_order(list(self.bodies.values())))
        self.floors = [([v.project(x, level, z) for x, z in ring], color)
                       for level, ring, color in _floor(self.plan)]
        self.outline = [v.project(x, self.plan["floor"], z) for x, z in self.plan["outline"]]
        self.reading.configure(text=f"Turn {v.bearing}°   ·   Tilt {v.tilt}°")
        self._frame()

    def _frame(self):
        if self.mode == "room":
            points = list(self.outline)
            for ring, _ in self.floors:
                points.extend(ring)
            for body in self.order:
                points.extend(body.top + body.bottom)
            self.view.fit(points)
        elif self.mode == "part":
            body = self.bodies[self.selected]
            self.view.fit(body.top + body.bottom)
        self._schedule()

    def _resize(self, event):
        self.drag = None
        self.view.width, self.view.height = event.width, event.height
        self._frame()

    def _schedule(self):
        if self.pending is None:
            self.pending = self.after_idle(self._paint)

    def _stop(self, event):
        if event.widget is not self:
            return
        self.on_select = None
        if self.pending is not None:
            self.after_cancel(self.pending)
            self.pending = None

    def fit(self):
        self.mode = "room"
        self._frame()

    def focus_piece(self):
        if self.selected:
            self.mode = "part"
            self._frame()

    def turn(self, degrees, tilt=None):
        v = self.view
        # Keep the floor point under the centre fixed during manual navigation.
        y = self.plan["floor"]
        d = (v.v + y*v.up) / v.slope
        x, z = v.u*v.c + d*v.s, v.u*v.s - d*v.c
        v.orient(v.bearing + degrees, tilt or v.tilt)
        v.u, v.v = v.project(x, y, z)
        self._project()

    def _tilt(self):
        self.turn(0, {32: 55, 55: 16, 16: 32}[self.view.tilt])

    def zoom(self, factor, x=None, y=None):
        if self.drag is None:
            self.mode = "free"
            v = self.view
            v.zoom(factor, v.width/2 if x is None else x, v.height/2 if y is None else y)
            self._schedule()

    def _wheel(self, event):
        delta = {4: 1, 5: -1}.get(event.num, event.delta)
        if delta:
            self.zoom(1.2 if delta > 0 else 1/1.2, event.x, event.y)
        return "break"

    def _press(self, event):
        self.canvas.focus_set()
        self.panning = False
        self.drag = event.x, event.y, self.view.u, self.view.v

    def _motion(self, event):
        if self.drag:
            x, y, u, v = self.drag
            if self.panning or math.hypot(x-event.x, y-event.y) >= 4:
                self.panning = True
                self.mode = "free"
                self.view.u = u + (x-event.x)/self.view.scale
                self.view.v = v + (y-event.y)/self.view.scale
                self.canvas.configure(cursor="fleur")
                self._schedule()

    def _release(self, event):
        if self.drag:
            self._motion(event)
            x, y, _, _ = self.drag
            self.drag = None
            c = self.canvas
            c.configure(cursor="crosshair")
            if not self.panning:
                for radius in (0, 3):
                    hits = c.find_overlapping(x-radius, y-radius, x+radius, y+radius)
                    for item in reversed(hits):
                        tags = c.gettags(item)
                        if "part" in tags:
                            self._choose(tags[1].removeprefix("piece_"))
                            return

    def _pick_row(self, _):
        rows = self.picker.selection()
        if rows and rows[0] != self.selected:
            self._choose(rows[0])

    def _choose(self, key):
        obj = self.parts.get(key)
        if obj is None or not any(item is obj and item["key"] == key for item in self.plan["items"]):
            return
        self.selected = key
        self._info()
        v = self.view
        if self.mode != "room":
            points = self.bodies[key].top + self.bodies[key].bottom
            if self.mode == "part" or not all(0 <= u < v.width and 0 <= w < v.height
                                               for u, w in map(v.screen, points)):
                self.focus_piece()
        self._schedule()
        self.on_select(key)

    def _polygon(self, points, **style):
        points = _clip(points, self.view.width, self.view.height)
        if len(points) >= 3:
            self.canvas.create_polygon(points, **style)

    def _line(self, a, b, **style):
        points = _clip((a, b), self.view.width, self.view.height)
        if len(points) >= 2:
            self.canvas.create_line(points, **style)

    def _paint(self):
        self.pending = None
        c, v = self.canvas, self.view
        c.delete("all")
        if min(v.width, v.height) < 4:
            return
        for ring, color in self.floors:
            self._polygon(list(map(v.screen, ring)), fill=color, outline="", tags="floor")
        level = self.plan["floor"]
        if "survey" not in self.plan:
            for a, b in _grid(self.plan["outline"], v.scale):
                self._line(*(v.screen(v.project(x, level, z)) for x, z in (a, b)),
                           fill="#31515f", tags="grid")
        self._polygon(list(map(v.screen, self.outline)), fill="", outline="#7697a7",
                      dash=(4, 5) if "survey" in self.plan else (), tags="outline")
        for ring in self.plan["keepouts"]:
            self._polygon([v.screen(v.project(x, level, z)) for x, z in ring],
                          fill="#a87137", stipple="gray25", outline=AMBER, tags="keepout")

        parent = self.parts[self.selected].get("support") if self.selected else None
        for body in self.order:
            l, b, r, t = body.rect
            x0, y0 = v.screen((l, b))
            x1, y1 = v.screen((r, t))
            if x1 < 0 or y1 < 0 or x0 > v.width or y0 > v.height:
                continue
            obj = body.item
            key = obj["key"]
            selected = key == self.selected
            colors = _PICK if selected else _LOCK if obj["fixed"] else _BASE if key == parent else _NORMAL
            tags = ("part", "piece_" + key)
            if max(x1-x0, y1-y0) < 4:
                u, w = (x0+x1)/2, (y0+y1)/2
                c.create_oval(u-2, w-2, u+2, w+2, fill=colors[0], outline=INK, tags=tags)
                continue
            for corners, index in body.faces():
                self._polygon([v.screen(p) for p in corners], fill=colors[index],
                              outline=MINT if selected else "#203f52",
                              dash=(3, 3) if obj.get("approximate") else (), tags=tags)
        if self.selected:
            self._dimension(self.bodies[self.selected])
        self._axes()

    def _dimension(self, body):
        # A dashed outline keeps the selected piece visible through its supports.
        top = list(map(self.view.screen, body.top))
        bottom = list(map(self.view.screen, body.bottom))
        for ring in (top, bottom):
            self._polygon(ring, fill="", outline="#c3ffed", dash=(4, 3), tags="selection")
        for a, b in zip(top, bottom):
            self._line(a, b, fill=MINT, dash=(3, 3), tags="selection")
        u, y = max(top)
        end = y + (body.high - body.low)*self.view.scale*self.view.up
        if end - y < 12 or not (0 < u < self.view.width-25 and 0 < y < end < self.view.height):
            return
        self.canvas.create_line(u+6, y, u+17, y, u+17, end, u+6, end, fill=MINT, width=2, tags="height")
        if u < self.view.width-112:
            self.canvas.create_text(u+23, (y+end)/2, text=_metres(body.high-body.low),
                                    anchor="w", fill="#e2fff6", font="TkSmallCaptionFont", tags="height")

    def _axes(self):
        v = self.view
        if v.width < 230 or v.height < 140:
            return
        c = self.canvas
        x, y = 59, v.height-49
        for label, vector, color in (("X", (1, 0, 0), ICE), ("Y", (0, 1, 0), AMBER),
                                    ("Z", (0, 0, 1), MINT)):
            u, w = v.project(*vector)
            c.create_line(x, y, x+33*u, y+33*w, fill=color, width=2, arrow="last")
            c.create_text(x+45*u, y+45*w, text=label, fill=color, font="TkSmallCaptionFont")
        # A vertical metre projects shorter as elevation increases.
        px = v.scale * v.up
        base = 10 ** math.floor(math.log10(38/px))
        metres = next(t*base for t in (1, 2, 5, 10) if t*base*px >= 38)
        right, y = v.width-16, v.height-18
        c.create_line(right-6, y, right, y, right, y-metres*px, right-6, y-metres*px, fill=ICE, width=2)
        c.create_text(right-10, y-metres*px/2, text=f"{metres:g} m", anchor="e",
                      fill=ICE, font="TkSmallCaptionFont", tags="scale")


def open_height(parent, plan, selected, on_select):
    """Open a read-only room inspector. Only an explicit pick calls on_select(key)."""
    # Validate the room and survey once. Opening the inspector should not
    # generate up to 124,750 pairwise collision reports for a dense draft.
    model.validate(plan)
    model.check(dict(plan, items=[]))
    for item in plan["items"]:
        footprint(item)
    return _Inspector(parent, plan, selected, on_select)
