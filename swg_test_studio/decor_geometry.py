"""Deterministic, room-local X/Z geometry for the Studio decorating preview."""
import math

# Distinguish touching from penetration despite round-off at quarter turns.
_EPS = 1e-8


def _edges(points):
    return zip(points, points[1:] + points[:1])


def _bounds(points):
    xs, zs = zip(*points)
    return min(xs), min(zs), max(xs), max(zs)


def _disjoint(first, second):
    return (first[0] >= second[2] or first[2] <= second[0]
            or first[1] >= second[3] or first[3] <= second[1])


def _cross(a, b, p):
    return (b[0] - a[0]) * (p[1] - a[1]) - (b[1] - a[1]) * (p[0] - a[0])


def _on_segment(a, b, p):
    return (abs(_cross(a, b, p)) <= _EPS * math.dist(a, b)
            and all(min(a[i], b[i]) - _EPS <= p[i] <= max(a[i], b[i]) + _EPS for i in (0, 1)))


def _segments_meet(a, b, c, d):
    if (_on_segment(a, b, c) or _on_segment(a, b, d)
            or _on_segment(c, d, a) or _on_segment(c, d, b)):
        return True
    return (_cross(a, b, c) * _cross(a, b, d) < 0
            and _cross(c, d, a) * _cross(c, d, b) < 0)


def _inside(point, polygon):
    """Even-odd containment with the boundary included, for either winding."""
    x, z = point
    inside = False
    for a, b in _edges(polygon):
        if _on_segment(a, b, point):
            return True
        if (a[1] > z) != (b[1] > z) and x < a[0] + (z - a[1]) * (b[0] - a[0]) / (b[1] - a[1]):
            inside = not inside
    return inside


def _numbers(value, count, label):
    if not isinstance(value, (list, tuple)) or len(value) != count:
        raise ValueError(f"{label} requires {count} coordinates")
    try:
        if all(type(n) in (int, float) and math.isfinite(n) for n in value):
            return tuple(float(n) for n in value)
    except OverflowError:
        pass
    raise ValueError(f"{label} requires finite numbers")


def _polygon(points, label):
    if not isinstance(points, (list, tuple)):
        raise ValueError(f"{label} requires an array of points")
    ring = [_numbers(p, 2, label) for p in points]
    if len(ring) > 1 and ring[0] == ring[-1]:
        ring.pop()
    if len(ring) < 3:
        raise ValueError(f"{label} requires at least three vertices")
    edges = list(_edges(ring))
    bounds = [_bounds(edge) for edge in edges]
    for i, (a, b) in enumerate(edges):
        c = ring[i - 1]
        if math.dist(a, b) <= _EPS:
            raise ValueError(f"{label} has a zero-length edge")
        if _on_segment(c, a, b) or _on_segment(a, b, c):
            raise ValueError(f"{label} doubles back on itself")
        x_min, z_min, x_max, z_max = bounds[i]
        for j in range(i - 1):
            if j == 0 and i == len(ring) - 1:
                continue  # The first and last edges share a vertex.
            x0, z0, x1, z1 = bounds[j]
            if x_max < x0 or x_min > x1 or z_max < z0 or z_min > z1:
                continue
            if _segments_meet(a, b, *edges[j]):
                raise ValueError(f"{label} must be a simple polygon without self-intersections")
    return ring


def footprint(item):
    """Return the four box corners in cell X/Z, winding counterclockwise.

    SWG yaw is clockwise from +Z. The pose is the model origin, so a pivot
    offset rotates with the box before its translation to cell coordinates.
    """
    if not isinstance(item, dict):
        raise ValueError("Expected an item")
    x, _, z, yaw = _numbers(item.get("pose"), 4, "Item pose")
    left, bottom, back, right, top, front = _numbers(item.get("box"), 6, "Item box")
    if right - left <= 2 * _EPS or front - back <= 2 * _EPS or top < bottom:
        raise ValueError("Item box needs positive width and depth and ordered heights")
    yaw = math.remainder(yaw, 360)
    if yaw % 90 == 0:
        c, s = ((1, 0), (0, 1), (-1, 0), (0, -1))[int(yaw // 90) % 4]
    else:
        c, s = math.cos(math.radians(yaw)), math.sin(math.radians(yaw))
    return [[x + c * u + s * v, z - s * u + c * v]
            for u, v in ((left, back), (right, back), (right, front), (left, front))]


def _cuts_interior(a, b, rect):
    """Clip a polygon edge to the open interior of a CCW rectangle."""
    start, stop = 0.0, 1.0
    for p, q in _edges(rect):
        tolerance = _EPS * math.dist(p, q)
        d = _cross(p, q, a) - tolerance
        e = _cross(p, q, b) - tolerance
        if d <= 0 and e <= 0:
            return False
        if d <= 0:
            start = max(start, d / (d - e))
        elif e <= 0:
            stop = min(stop, d / (d - e))
        if start >= stop:
            return False
    return True


def _relation(rect, ring):
    # Corners alone miss a re-entrant wall and a keepout enclosed by a box.
    # If no ring edge enters the rectangle, its connected interior is all on
    # the same side of the ring. Boundary-only contact is allowed.
    if any(_cuts_interior(a, b, rect) for a, b in _edges(ring)):
        return "crosses"
    center = [(rect[0][i] + rect[2][i]) / 2 for i in (0, 1)]
    return "inside" if _inside(center, ring) else "outside"


def _overlap(first, second):
    # A separating line for two rectangles must be parallel to a box edge.
    for rect, other in ((first, second), (second, first)):
        for a, b in _edges(rect):
            tol = _EPS * math.dist(a, b)
            if all(_cross(a, b, v) <= tol for v in other):
                return False
    return True


def _cycles(supports):
    visited = set()
    for start in supports:
        order = {}
        key = start
        while key in supports and key not in visited:
            if key in order:
                yield list(order)[order[key]:]
                break
            order[key] = len(order)
            key = supports[key]
        visited.update(order)


def issues(plan):
    """Report geometry concerns in plan order, without changing the design.

    The boxes are bounding envelopes. A design may combine overlapping
    parts. Report intersections for review and flag invalid support links
    or edits that breach the room or reserved regions as errors.
    """
    if not isinstance(plan, dict) or not isinstance(plan.get("items"), list):
        raise ValueError("Expected a decorating plan with an item list")
    room = _polygon(plan.get("outline"), "Room outline")
    if not isinstance(plan.get("keepouts"), list):
        raise ValueError("Expected a list of keepouts")
    keepouts = [_polygon(r, f"Keepout {i + 1}") for i, r in enumerate(plan["keepouts"])]
    keepout_bounds = [_bounds(ring) for ring in keepouts]
    floor, = _numbers([plan.get("floor")], 1, "Floor")
    findings = []

    def report(severity, message, *keys):
        findings.append({"severity": severity, "message": message, "keys": list(keys)})

    boxes, heights, supports, limits = {}, {}, {}, {}
    changed = set()
    for item in plan["items"]:
        rect = footprint(item)
        key = item.get("key")
        if not isinstance(key, str) or not key or key in boxes:
            raise ValueError("Each item needs a unique key")
        boxes[key] = rect
        limits[key] = _bounds(rect)
        y = item["pose"][1]
        heights[key] = y + item["box"][1], y + item["box"][4]
        if "support" in item:
            if not isinstance(item["support"], str) or not item["support"]:
                raise ValueError("Expected a supporting item key")
            supports[key] = item["support"]
        if "original" not in item:
            changed.add(key)
        elif _numbers(item["original"], 4, "Original pose") != tuple(item["pose"]):
            changed.add(key)
            if item.get("fixed"):
                report("error", "A fixed item cannot be moved.", key)

    cyclic = set()
    for cycle in _cycles(supports):
        cyclic.update(cycle)
        report("error", "The support references form a cycle.", *cycle)

    for key, rect in boxes.items():
        base = supports.get(key)
        if key in changed:
            if _relation(rect, room) != "inside":
                report("error", "The footprint extends outside the room.", key)
            for i, ring in enumerate(keepouts):
                if not _disjoint(limits[key], keepout_bounds[i]) and _relation(rect, ring) != "outside":
                    report("error", f"The footprint enters keepout {i + 1}.", key)
        if base is not None and base not in boxes:
            report("error", "The supporting item is missing from this room.", key)
            continue
        if key in cyclic or (key not in changed and base not in changed):
            continue  # Cycles already reported. Leave unchanged survey outliers alone.
        bottom = heights[key][0]
        if base is not None:
            if not all(_inside(corner, boxes[base]) for corner in rect):
                report("warning", "The footprint overhangs its support.", key, base)
            if abs(bottom - heights[base][1]) > 0.01 + _EPS:
                report("warning", "The bottom is more than 1 cm from the support surface.", key, base)
        elif "survey" not in plan and abs(bottom - floor) > 0.01 + _EPS:
            report("warning", "Check the item height against the floor or choose a support.", key)

    keys = list(boxes)
    for i, key in enumerate(keys):
        bottom, top = heights[key]
        for other in keys[i + 1:]:
            if key not in changed and other not in changed:
                continue
            if supports.get(key) == other or supports.get(other) == key:
                continue  # The explicit support relation is checked above.
            if _disjoint(limits[key], limits[other]):
                continue
            low, high = heights[other]
            if min(top, high) - max(bottom, low) > _EPS and _overlap(boxes[key], boxes[other]):
                report("warning", "The item boxes overlap. Check the intended assembly.", key, other)
    return findings
