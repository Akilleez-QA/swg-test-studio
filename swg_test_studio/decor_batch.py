"""Fit a book of reusable designs to rooms without touching any live objects.

Only full assemblies are proposed. Their outer envelopes must stay on a single
floor patch, outside protected paths and clear of existing furniture. Save the
resolved layout to replay the exact choices against the same two input books.
"""
import math
from collections import defaultdict
from copy import deepcopy

from . import decor_geometry as geo
from . import decor_import as survey
from . import decor_plan as model
from .decor_transfer import transfer

LAYOUT = "decoration-layout-1"
_QUARTERS = (0, 90, 180, -90)
_CLEARANCE = .12


def address(room):
    return f"{room['site']}/{room['room']}"


def _book(plans):
    return {"format": model.BOOK, "rooms": plans}


def _validate_row(row, by_room, by_site, sources):
    fields = {"target", "design", "group", "turn", "x", "z", "floor"}
    if not isinstance(row, dict) or not {"target", "design"} <= row.keys() <= fields:
        raise ValueError("Each placement needs a target and a design. Check the other field names.")
    dest, src = row["target"], row["design"]
    if not isinstance(dest, str) or dest not in by_room and dest not in by_site:
        raise ValueError("Choose an exact destination site or site/room.")
    if not isinstance(src, str) or src not in sources:
        raise ValueError("Choose an exact design by site/room.")
    if "group" in row and (not isinstance(row["group"], str) or not row["group"].strip()):
        raise ValueError("Choose an assembly name or omit group for the entire design.")
    if ("x" in row) != ("z" in row):
        raise ValueError("Give both x and z or let Studio choose the position.")
    if dest not in by_room and {"x", "floor"} & row.keys():
        raise ValueError("Coordinates and floor levels require an exact destination room.")
    for key in ("x", "z", "turn", "floor"):
        if key in row:
            model.number(row[key], 360 if key == "turn" else 100)


def _bands(room, request):
    if "survey" not in room:
        if not room["revision"] and request.get("floor", room["floor"]) == room["floor"]:
            yield room["floor"], None
        return
    guide = room["survey"]
    access = guide["access"]
    if access["mode"] == "hold":
        return
    for band in sorted(guide["bands"], key=lambda b: abs(b["level"] - room["floor"])):
        y = band["level"]
        if y not in access["locks"] and request.get("floor", y) == y:
            yield y, band


def _steps(low, high, direction=0):
    if high < low:
        return ()
    # Include both ends and the midpoint even for a very tight fit. Bound the
    # cost in halls that are far larger than typical residential rooms.
    span = high - low
    n = min(64, max(1, math.ceil(span * 4)))
    middle = (low + high) / 2
    values = {round(low + span * i / n, 6) for i in range(n + 1)}
    values.add(round(middle, 6))
    if direction:
        return sorted(values, reverse=direction < 0)
    return sorted(values, key=lambda v: (abs(middle - v), v))


def _locations(area, half_x, half_z, request, turn):
    if "x" in request:
        yield request["x"], request["z"]
        return
    # A kit looks towards +Z at zero yaw. Start along the back wall.
    a, b, c, d = area
    side = round(turn / 90) % 4
    east = side in (1, 3)
    along = _steps(a + half_x, c - half_x, (1 if side == 1 else -1) if east else 0)
    away = _steps(b + half_z, d - half_z, (1 if side == 0 else -1) if not east else 0)
    if east:
        yield from ((x, z) for x in along for z in away)
    else:
        yield from ((x, z) for z in away for x in along)


def _inside(room, band, blocked, box):
    left, back, right, front = box
    rect = ((left, back), (right, back), (right, front), (left, front))
    if band is not None:
        pose = ((left + right) / 2, band["level"], (back + front) / 2)
        if not survey._covered(band, pose, box):
            return False
    if any(survey._blocked(box, p) for p in blocked):
        return False
    if geo._relation(rect, room["outline"]) != "inside":
        return False
    return all(geo._relation(rect, ring) == "outside" for ring in room["keepouts"])


def _kit(source, group, turn):
    base = model.blank(width=200, depth=200)
    transfer(base, source, x=0, z=0, turn=turn, group=group)
    pieces = base["items"]
    rect = geo._bounds([corner for p in pieces for corner in geo.footprint(p)])
    if any("support" not in p and abs(p["pose"][1] + p["box"][1]) > .005 for p in pieces):
        raise ValueError("Rest each base piece on its source floor before fitting the assembly.")
    return (len(pieces), max(-rect[0], rect[2]), max(-rect[1], rect[3]))


def _check_stop(cancelled):
    if cancelled and cancelled():
        raise InterruptedError("Preview cancelled.")


def _fit(room, source, request, cache, cancelled):
    levels = list(_bands(room, request))
    if not levels:
        return None, "No editable floor at this location."
    count = len(room["items"])
    occupied = []
    for p in room["items"]:
        a, b, c, d = geo._bounds(geo.footprint(p))
        occupied.append((a - _CLEARANCE, b - _CLEARANCE, c + _CLEARANCE, d + _CLEARANCE))
    access = room.get("survey", {}).get("access", {})
    protected = access.get("areas", []) + access.get("corridors", [])
    rotations = [request["turn"]] if "turn" in request else _QUARTERS
    group = request.get("group")
    for turn in rotations:
        key = (address(source), group, turn)
        if key not in cache:
            cache[key] = _kit(source, group, turn)
        n, hx, hz = cache[key]
        if n + count > model.MAX_ITEMS:
            return None, "The complete assembly exceeds the room item limit."
        for floor, band in levels:
            area = [v / 4 for v in band["bounds"]] if band else geo._bounds(room["outline"])
            for x, z in _locations(area, hx, hz, request, turn):
                _check_stop(cancelled)
                box = (x - hx, z - hz, x + hx, z + hz)
                if any(not geo._disjoint(box, other) for other in occupied):
                    continue
                if not _inside(room, band, protected, box):
                    continue
                # Copy only into a private trial. The normal editor review is
                # authoritative even when the cheap envelope test succeeded.
                trial = {**room, "items": list(room["items"])}
                transfer(trial, source, x=x, z=z, turn=turn, group=group)
                for part in trial["items"][count:]:
                    part["pose"][1] = math.fsum((part["pose"][1], floor, -room["floor"]))
                review = model.report(trial)
                if review["errors"]:
                    return None, next(f["message"] for f in review["findings"] if f["severity"] == "error")
                chosen = {"target": address(room), "design": key[0], "x": x,
                          "z": z, "floor": floor, "turn": turn}
                if group:
                    chosen["group"] = group
                return (trial, chosen, n), None
    return None, "No clear space for the whole assembly on the sampled floor."


def propose(plans, designs, layout=None, *, per_room=False, progress=None, cancelled=None):
    """Return a new book and a review. Explicit mappings are all-or-nothing.

    Automatic selection rotates the design order between buildings. A site
    that has no legal fit is reported and left as it was. The optional layout
    is data only. It never identifies live buildings, players or server calls.
    """
    plans = model.rooms(_book(list(plans)))
    designs = model.rooms(_book(list(designs)))
    rooms = {address(r): deepcopy(r) for r in plans}
    sites = defaultdict(list)
    for k, r in rooms.items():
        sites[r["site"]].append(k)
    sources = {address(r): r for r in designs}
    pins = {"rooms_sha256": model.digest(_book(plans)), "designs_sha256": model.digest(_book(designs))}
    # Include the trailing newline. Bound the expanding result before fitting
    # the next assembly even for very large, compact input books.
    size = len(model.canonical(_book(plans))) + 1
    if layout is None:
        requests = [{"target": k} for k in (rooms if per_room else sites)]
    else:
        if per_room:
            raise ValueError("Choose either per-room placement or a layout.")
        if (not isinstance(layout, dict) or layout.get("format") != LAYOUT
                or layout.keys() - {"format", "placements", *pins}):
            raise ValueError("Choose a decoration-layout-1 file.")
        if any(layout.get(k, value) != value for k, value in pins.items()):
            raise ValueError("The saved layout uses different rooms or designs. Preview a new layout.")
        requests = layout.get("placements")
        if not isinstance(requests, list) or not 1 <= len(requests) <= 1000:
            raise ValueError("Choose a layout containing 1 to 1,000 placements.")
        for row in requests:
            _validate_row(row, rooms, sites, sources)
    placed, skipped = [], []
    added = 0
    options = list(sources)
    cache = {}
    for i, row in enumerate(requests):
        _check_stop(cancelled)
        target = row["target"]
        if progress:
            progress(i, len(requests), target)
        if layout is not None:
            choices = [row["design"]]
        else:
            offset = i % len(options)
            choices = options[offset:] + options[:offset]
        reason = "No editable floor at this location."
        for design in choices:
            for dest in ([target] if target in rooms else sites[target]):
                outcome, message = _fit(rooms[dest], sources[design], row, cache, cancelled)
                if outcome:
                    trial, chosen, n = outcome
                    size += len(model.canonical(trial["items"])) - len(model.canonical(rooms[dest]["items"]))
                    if size > model.MAX_BYTES:
                        raise ValueError("The proposed book exceeds 32 MiB. Split the request into smaller books.")
                    rooms[dest] = trial
                    placed.append(chosen)
                    added += n
                    break
                if message != "No editable floor at this location.":
                    reason = message
            else:
                continue
            break
        else:
            if layout is not None:
                raise ValueError(f"Placement {i + 1} in {target} could not fit. {reason}")
            skipped.append({"target": target, "reason": reason})
    result = _book(list(rooms.values()))
    _check_stop(cancelled)
    changed = {p["target"] for p in placed}
    return result, {
        "scope": "local-design", "added": added, "assemblies": len(placed), "modified": len(changed),
        "sites": len({rooms[k]["site"] for k in changed}), "rooms": len(rooms), "skipped": skipped,
        "warnings": sum(model.report(rooms[k])["warnings"] for k in changed),
        "canonical_sha256": model.digest(result), "layout": {"format": LAYOUT, **pins, "placements": placed},
    }
