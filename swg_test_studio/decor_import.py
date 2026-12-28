"""Import local scene-3 snapshots and optional placement-proposal-3 edits.

All coordinates are room-local metres except the quarter-metre guide grid.
An alias names an object within a snapshot. It is never a server template.
"""
import copy
import hashlib
import json
import math
import re
from decimal import Decimal

_CODE = re.compile(r"[A-Za-z0-9][A-Za-z0-9_.-]{0,63}")
_SHA = re.compile(r"[0-9a-f]{64}")
_INVALID_TEXT = re.compile(r"[\x00-\x1f\x7f\ud800-\udfff]")


def _require(ok, message="Invalid room survey"):
    if not ok:
        raise ValueError(message)


def _fields(row, required, optional=""):
    keys = set(required.split())
    _require(isinstance(row, dict) and keys <= row.keys() <= keys.union(optional.split()),
             "Unexpected or missing scene fields")


def _array(values, limit, minimum=0):
    _require(isinstance(values, list) and minimum <= len(values) <= limit, "Invalid scene list")
    return values


def _code(value):
    _require(isinstance(value, str) and _CODE.fullmatch(value), "Invalid local key")
    return value


def _title(value, limit=124):
    _require(isinstance(value, str) and value.strip() and not _INVALID_TEXT.search(value)
             and len(value.encode("utf-16-le")) <= 2 * limit, "Invalid scene label")
    return value


def _number(v, limit):
    return type(v) in (float, int) and -limit <= v <= limit


def _vector(v, n, limit):
    _require(isinstance(v, list) and len(v) == n and all(_number(x, limit) for x in v),
             "Invalid scene coordinates")
    return list(v)


def _grid(v, n):
    _require(all(type(x) is int for x in _vector(v, n, 400)))
    return v


def _pose(p, yaw_limit=360):
    values = _vector(p, 4, yaw_limit)
    _vector(values[:3], 3, 100)
    return values


def _compact(value):
    """JSON.stringify for the validated schema, whose object keys are nonnumeric.

    Browser snapshots hash the compact UTF-8 body in insertion order. In
    particular, JS spells 1e-7 without a leading exponent zero and 1e-6 in
    decimal notation. Python's default json.dumps would alter both.
    """
    if isinstance(value, dict):
        return "{" + ",".join(_compact(k) + ":" + _compact(v) for k, v in value.items()) + "}"
    if isinstance(value, list):
        return "[" + ",".join(_compact(x) for x in value) + "]"
    if type(value) is float:
        if value == 0:
            return "0"
        if abs(value) < 1e-6:
            mantissa, exponent = repr(value).split("e")
            return mantissa + "e" + str(int(exponent))
        if value.is_integer():
            return str(int(value))
        return format(Decimal(repr(value)), "f")
    return json.dumps(value, allow_nan=False, ensure_ascii=False)


def _round6(value):
    # Match Math.round, including negative half-way values.
    scaled = value * 1_000_000
    base = math.floor(scaled)
    return (base + (scaled - base >= 0.5)) / 1_000_000


def _yaw(value):
    return _round6((math.fmod(value, 360) + 540) % 360 - 180)


def _bounds(item, pose=None):
    x, _, z, yaw = item["pose"] if pose is None else pose
    a, _, b, c, _, d = item["box"]
    theta = math.radians(yaw)
    co, si = math.cos(theta), math.sin(theta)
    xx, zz = zip(*((x + co * u + si * v, z + co * v - si * u)
                   for u in (a, c) for v in (b, d)))
    return min(xx), min(zz), max(xx), max(zz)


def _survey(survey):
    """Check a single guide. Return run and tile counts for the snapshot limits."""
    _fields(survey, "bands access")
    bands = _array(survey["bands"], 5)
    levels, runs, tiles = [], 0, 0
    for band in bands:
        _fields(band, "level bounds runs")
        y = band["level"]
        _require(_number(y, 100) and (not levels or y > levels[-1]))
        levels.append(y)
        x0, z0, x1, z1 = _grid(band["bounds"], 4)
        low, high, last_z, last_x = 400, -400, -401, -401
        for run in _array(band["runs"], 256, 1):
            z, left, right = _grid(run, 3)
            _require(x0 <= left < right <= x1 and z0 <= z < z1
                     and (z > last_z or (z == last_z and left > last_x)))
            low, high = min(low, left), max(high, right)
            last_z, last_x = z, right
            runs += 1
            tiles += right - left
        _require([low, band["runs"][0][0], high, last_z + 1] == band["bounds"])
    access = survey["access"]
    _fields(access, "mode reason locks areas", "corridors")
    _title(access["reason"])
    locks = _array(access["locks"], len(levels))
    _require(all(_number(x, 100) and x in levels for x in locks) and len(set(locks)) == len(locks))
    areas = _array(access["areas"], 32)
    paths = _array(access.get("corridors", []), 80)
    mode = access["mode"]
    _require((mode == "floor" and not (locks or areas or paths))
             or (mode == "hold" and len(locks) == len(levels))
             or (mode == "routes" and (paths or areas) and len(locks) < len(levels)))
    for area in areas:
        _fields(area, "name bounds pad clearance", "epsilon")
        x0, z0, x1, z1 = _vector(area["bounds"], 4, 100)
        e = area.get("epsilon", 0)
        _require(x0 < x1 and z0 < z1 and _number(e, 1e-7) and e >= 0)
    for path in paths:
        _fields(path, "name a b pad clearance")
        _vector(path["a"], 2, 100)
        _vector(path["b"], 2, 100)
    for p in areas + paths:
        _title(p["name"])
        _require(all(_number(p[k], 10) and p[k] >= 0 for k in ("pad", "clearance")))
    return runs, tiles


def _guides(raw, plans):
    _fields(raw, "format axes unit step origin sourceSha256 pending sites")
    _require(raw["format"] == "scene-support-1" and raw["axes"] == "XZ" and raw["unit"] == "m"
             and raw["step"] == 0.25 and _grid(raw["origin"], 2) == [0, 0]
             and isinstance(raw["sourceSha256"], str) and _SHA.fullmatch(raw["sourceSha256"])
             and raw["pending"] == [], "Incomplete or unsupported scene guide")
    seen = set()
    runs = tiles = 0
    for site in _array(raw["sites"], 256, 1):
        _fields(site, "key rooms")
        key = _code(site["key"])
        _require(key not in seen)
        seen.add(key)
        for room in _array(site["rooms"], 64, 1):
            _fields(room, "key bands access", "status")
            plan = plans.get((key, _code(room["key"])))
            _require(plan is not None and "survey" not in plan)
            survey = {"bands": room["bands"], "access": room["access"]}
            r, t = _survey(survey)
            runs += r
            tiles += t
            _require(runs <= 40_000 and tiles <= 1_000_000)
            if survey["bands"]:
                _require("status" not in room)
            else:
                _require(room.get("status") == "no-flat-tiles" and not plan["items"])
            plan["survey"] = copy.deepcopy(survey)
    _require(all("survey" in plan for plan in plans.values()), "Missing room guide")


def _inside(band, pose):
    x, z = math.floor(pose[0] * 4), math.floor(pose[2] * 4)
    return any(row == z and left <= x < right for row, left, right in band["runs"])


def _nearest_band(survey, p):
    """Prefer a tile under the pivot, then the closest height, then the lower level."""
    return min((b for b in survey["bands"] if abs(b["level"] - p[1]) < .005),
               key=lambda b: (not _inside(b, p), abs(b["level"] - p[1])), default=None)


def floor_at(plan, pose):
    """Choose the closest unlocked, measured floor directly below or above the pivot."""
    if not plan.get("revision") and "survey" not in plan:
        return plan["floor"]
    survey = plan.get("survey")
    if not survey or survey["access"]["mode"] == "hold":
        raise ValueError("This room has no editable floor.")
    levels = [b["level"] for b in survey["bands"] if _inside(b, pose)
              and b["level"] not in survey["access"]["locks"]]
    if not levels:
        raise ValueError("Move the piece onto an unlocked floor tile first.")
    return min(levels, key=lambda y: (abs(y - pose[1]), y))


def _level(survey, item):
    if "original" in item:
        return _nearest_band(survey, item["original"])
    y = item["pose"][1]
    if item.get("editorCopy") is True:
        return next((b for b in survey["bands"] if b["level"] == y), None)
    # Studio rests the local bottom on the floor. Its pivot may coincide
    # with a different level. Choose by height before testing coverage.
    bottom = y + item["box"][1]
    return min((b for b in survey["bands"] if abs(b["level"] - bottom) < .005),
               key=lambda b: abs(b["level"] - bottom), default=None)


def _covered(band, pose, box):
    lo, start = (math.floor(x * 4 + 1e-8) for x in box[:2])
    hi, end = (math.ceil(x * 4 - 1e-8) for x in box[2:])
    if lo >= hi or start >= end or not _inside(band, pose):
        return False
    # Runs within a row are strictly disjoint. At most one can span the footprint.
    return sum(start <= z < end and left <= lo and hi <= right
               for z, left, right in band["runs"]) == end - start


def _blocked(box, p):
    """Check a padded rectangle or finite corridor, including its end caps."""
    pad, clear = p["pad"], p["clearance"]
    edges = p["bounds"] if "bounds" in p else p["a"] + p["b"]
    fuzz = 16 * math.ulp(1.0) * max(1, pad, clear, *map(abs, box), *map(abs, edges))
    x0, z0, x1, z1 = box
    if "bounds" in p:
        l, b, r, t = edges
        dx, dz = max(l - x1, x0 - r) - pad, max(b - z1, z0 - t) - pad
        return (max(dx, dz) < -p.get("epsilon", 0) - fuzz
                or (clear > 0 and math.hypot(max(0, dx), max(0, dz)) <= clear + fuzz))

    lo, hi = (x0 - pad, z0 - pad), (x1 + pad, z1 + pad)
    ax, az, bx, bz = edges
    dx, dz = bx - ax, bz - az
    # Clip the segment against both slabs before measuring the disjoint case.
    start, end = 0., 1.
    for a, d, low, high in zip((ax, az), (dx, dz), lo, hi):
        if not d:
            if not low <= a <= high:
                start = 1.
                end = 0.
                break
            continue
        left, right = sorted(((low - a) / d, (high - a) / d))
        start, end = max(start, left), min(end, right)
    if start <= end:
        return True
    for x, z in ((ax, az), (bx, bz)):
        if math.hypot(max(0, lo[0] - x, x - hi[0]), max(0, lo[1] - z, z - hi[1])) <= clear + fuzz:
            return True
    length2 = dx * dx + dz * dz
    if length2:
        for x in (lo[0], hi[0]):
            for z in (lo[1], hi[1]):
                s = min(1., max(0., ((x - ax) * dx + (z - az) * dz) / length2))
                if math.hypot(x - ax - s * dx, z - az - s * dz) <= clear + fuzz:
                    return True
    return False


def _issue(message, *keys, severity="error"):
    return {"severity": severity, "message": message, "keys": list(keys)}


def survey_issues(plan):
    """Check changed destinations only. A saved outlier remains inspectable."""
    if "survey" not in plan:
        if not plan.get("revision"):
            return []
        findings = [_issue("No measured guide is available for this room.", severity="warning")]
        changed = [o["key"] for o in plan["items"] if o.get("original") != o["pose"]]
        if changed:
            findings.append(_issue("This unmeasured room is for inspection only.", *changed))
        return findings
    survey = plan["survey"]
    _survey(survey)
    access = survey["access"]
    items = {o["key"]: o for o in plan["items"]}
    findings = []
    if not survey["bands"]:
        findings.append(_issue("No flat floor tiles were measured here.", severity="warning"))
    elif access["mode"] == "hold":
        findings.append(_issue("This room is reserved for inspection.", severity="warning"))
    obstacles = access["areas"] + access.get("corridors", [])
    for key, item in items.items():
        if item.get("original") == item["pose"]:
            continue
        base = item
        visited = set()
        while "support" in base and base["key"] not in visited:
            visited.add(base["key"])
            base = items.get(base["support"])
            if base is None:
                break
        if base is None or "support" in base:
            findings.append(_issue("Cannot resolve the support to a floor item.", key))
            continue
        band = _level(survey, base)
        # The destination may be covered by a different reserved tread a few
        # millimetres away. Check both locks but never borrow its footprint.
        destination = _nearest_band(survey, base["pose"]) if "original" in base else band
        box = _bounds(item)
        if access["mode"] == "hold":
            findings.append(_issue("This room is held for inspection.", key))
        elif not band or ("original" in base and base["pose"][1] != base["original"][1]):
            findings.append(_issue("Use the measured floor height or select a support.", key))
        elif band["level"] in access["locks"] or (destination and destination["level"] in access["locks"]):
            findings.append(_issue("This measured floor level is reserved.", key))
        elif any(_blocked(box, p) for p in obstacles):
            findings.append(_issue("Keep the footprint clear of reserved areas and routes.", key))
        elif not _covered(band, item["pose"], box):
            findings.append(_issue("The whole footprint must fit on one measured floor patch.", key))
    return findings


def _read_item(row):
    _fields(row, "key label model theme fixed pose box", "support")
    _title(row["theme"])
    original = _pose(row["pose"])
    original[3] = _yaw(original[3])
    box = _vector(row["box"], 6, 30)
    _require(all(box[i] < box[i+3] for i in range(3)) and type(row["fixed"]) is bool,
             "Invalid object bounds or lock")
    item = {"key": _code(row["key"]), "label": _title(row["label"]), "model": _title(row["model"]),
            "box": box, "original": original, "pose": original.copy(),
            "fixed": row["fixed"], "template": ""}
    if "support" in row:
        item["support"] = _code(row["support"])
    return item


def _supports(items):
    linked = set()
    for obj in items.values():
        if "support" not in obj:
            continue
        base = items.get(obj["support"])
        _require(base and not (base["fixed"] or obj["fixed"] or "support" in base)
                 and base["pose"][1] < obj["pose"][1], "Invalid support in this room")
        top, lower = _bounds(obj), _bounds(base)
        gap = obj["pose"][1] + obj["box"][1] - base["pose"][1] - base["box"][4]
        _require(abs(gap) < .02 and all(min(top[i+2], lower[i+2]) > max(top[i], lower[i])
                                       for i in (0, 1)), "The support is not under its object")
        linked.update((base["key"], obj["key"]))
    return linked


def _prepare(plan):
    items = {item["key"]: item for item in plan["items"]}
    linked = _supports(items)
    survey = plan.get("survey")
    access = survey["access"] if survey else None
    if not survey:
        plan["floor"] = next((o["pose"][1] for o in items.values()
                              if not o["fixed"] and o["key"] not in linked), 0)
    for item in items.values():
        if item["fixed"]:
            item["note"] = "Protected fixture."
        elif item["key"] in linked:
            item.update(fixed=True, note="Protected support and tabletop arrangement.")
        elif not survey:
            item.update(fixed=True, note="No measured guide. Inspection only.")
        else:
            band = _level(survey, item)
            if access["mode"] == "hold" or not band or band["level"] in access["locks"]:
                item.update(fixed=True, note="Protected by the imported room or floor restrictions.")

    if survey and survey["bands"]:
        bands = survey["bands"]
        plan["floor"] = next((b["level"] for b in bands if b["level"] not in access["locks"]),
                             bands[0]["level"])
        boxes = [[n * .25 for n in b["bounds"]] for b in bands]
        if access["mode"] == "hold":
            plan["note"] = "Inspection only. " + access["reason"]
    else:
        plan.setdefault("floor", 0)
        plan["note"] = ("No sampled flat tiles. The outline is only a viewing frame." if survey
                        else "Inspection only. No measured floor guide. The outline is an estimate.")
        boxes = []
        for item in items.values():
            x0, z0, x1, z1 = _bounds(item)
            x, _, z, _ = item["pose"]
            boxes.append([max(-100, min(x, x0) - 1), max(-100, min(z, z0) - 1),
                          min(100, max(x, x1) + 1), min(100, max(z, z1) + 1)])
        if not boxes:
            boxes.append([-5, -5, 5, 5])
    xs, zs, xx, zz = zip(*boxes)
    l, b, r, t = min(xs), min(zs), max(xx), max(zz)
    plan["outline"] = [[l, b], [r, b], [r, t], [l, t]]


def _stops(stops, objects):
    visited = set()
    for stop in _array(stops, 128):
        _fields(stop, "site title targets")
        _title(stop["title"])
        for target in _array(stop["targets"], 32, 1):
            _fields(target, "room item name why")
            key = _code(target["item"])
            _require(key in objects and key not in visited
                     and objects[key][0] == (stop["site"], target["room"]), "Invalid inspection target")
            visited.add(key)
            _title(target["name"])
            _title(target["why"], 230)


def _baseline(scene):
    _fields(scene, "format title sites revision", "guide stops")
    revision = scene["revision"]
    _require(scene["format"] == "scene-3" and isinstance(revision, str) and _SHA.fullmatch(revision),
             "Choose a scene-3 snapshot")
    _title(scene["title"])
    plans, objects, library = {}, {}, {}
    seen = set()
    for site in _array(scene["sites"], 256, 1):
        _fields(site, "key title rooms")
        site_id = _code(site["key"])
        _require(site_id not in seen, "Duplicate building")
        seen.add(site_id)
        for room in _array(site["rooms"], 64, 1):
            _fields(room, "key title items")
            loc = site_id, _code(room["key"])
            _require(loc not in plans, "Duplicate room in building")
            plan = {"format": "decoration-1", "title": _title(site["title"]) + " · " + _title(room["title"]),
                    "site": site_id, "room": loc[1], "revision": revision, "keepouts": [], "items": []}
            for row in _array(room["items"], 500):
                item = _read_item(row)
                key = item["key"]
                _require(key not in objects and len(objects) < 6000, "Duplicate key or too many objects")
                plan["items"].append(item)
                objects[key] = loc, item
                # The original library takes the first floor copy of each model.
                # Preserve that identity before locking bases and held rooms.
                if not item["fixed"] and "support" not in item:
                    library.setdefault(item["model"], item)
            plans[loc] = plan
    _require(objects, "The scene contains no objects")
    if "guide" in scene:
        _guides(scene["guide"], plans)
    _stops(scene.get("stops", []), objects)
    body = {k: v for k, v in scene.items() if k != "revision"}
    _require(hashlib.sha256(_compact(body).encode("utf-8")).hexdigest() == revision,
             "Scene revision does not match its contents")
    for plan in plans.values():
        _prepare(plan)
    return plans, objects, {item["key"]: item for item in library.values()}


def _move(item, row):
    _require(not item["fixed"], "A proposal cannot move protected objects")
    before = item["original"]
    _require(_pose(row["before"]) == before, "The original pose does not match")
    x, y, z, yaw = _pose(row["after"], yaw_limit=720)
    _require(y == before[1] and abs(math.sin((before[3] - yaw) * math.pi / 90)) < 1e-8,
             "Keep the original height and rotate in quarter turns")
    after = [_round6(x), y, _round6(z), _yaw(yaw)]
    if abs(after[3] - before[3]) == 360:
        after[3] = before[3]
    _require(any(abs(a - b) > 1e-6 for a, b in zip(after, before)), "Redundant proposed change")
    item["pose"] = after


def _add(plan, row, source, key):
    x, y, z, yaw = _pose(row["after"])
    _require(yaw % 90 == 0 and any(b["level"] == y for b in plan.get("survey", {}).get("bands", ())),
             "An addition needs a measured floor level and quarter-turn yaw")
    _require(len(plan["items"]) < 500, "Too many proposed items for one room")
    plan["items"].append({"key": key, "label": source["label"], "model": source["model"],
                          "template": "", "box": list(source["box"]), "fixed": False, "editorCopy": True,
                          "pose": [_round6(x), y, _round6(z), _yaw(yaw)],
                          "note": "Proposed copy of local item " + source["key"] + "."})


def _proposal_checks(plan):
    for issue in survey_issues(plan):
        if issue["severity"] == "error":
            raise ValueError(issue["message"])
    # The source editor uses world-aligned boxes for draft conflicts, even
    # when two oriented footprints could pass the general Studio check.
    volumes = []
    for item in plan["items"]:
        x0, z0, x1, z1 = _bounds(item)
        y = item["pose"][1]
        lo = (x0, y + item["box"][1], z0)
        hi = (x1, y + item["box"][4], z1)
        changed = item.get("original") != item["pose"]
        for low, high, other_changed in volumes:
            if changed or other_changed:
                _require(any(max(low[i] - hi[i], lo[i] - high[i]) >= -1e-6 for i in range(3)),
                         "The proposal has overlapping objects")
        volumes.append((lo, hi, changed))


def import_scene(scene: dict, proposal: dict | None = None) -> list[dict]:
    """Build independent room plans from decoded local JSON, without mutating it.

    A draft must reference these exact original objects and this revision.
    Test only final poses, so exchanging two items is possible in one edit.
    """
    plans, objects, library = _baseline(scene)
    if proposal is not None:
        _require("guide" in scene, "A placement proposal needs a measured scene guide")
        _fields(proposal, "format revision changes additions")
        _require(proposal["format"] == "placement-proposal-3" and proposal["revision"] == scene["revision"],
                 "Select the placement proposal for this scene revision")
        changes = _array(proposal["changes"], len(objects))
        additions = _array(proposal["additions"], min(256, 6000 - len(objects)))
        _require(changes or additions, "The proposal has no edits")
        touched, moved = set(), set()
        for row in changes:
            _fields(row, "building room key before after")
            key = _code(row["key"])
            loc = (_code(row["building"]), _code(row["room"]))
            _require(key in objects and objects[key][0] == loc and key not in moved,
                     "Unknown, misplaced or duplicate proposed object")
            _move(objects[key][1], row)
            moved.add(key)
            touched.add(loc)
        serial = 0
        for row in additions:
            _fields(row, "building room after template")
            loc = (_code(row["building"]), _code(row["room"]))
            source = library.get(_code(row["template"]))
            _require(loc in plans and source, "Unknown room or floor library source")
            serial += 1
            while f"proposal_{serial}" in objects:
                serial += 1
            _add(plans[loc], row, source, f"proposal_{serial}")
            touched.add(loc)
        for loc, plan in plans.items():
            if loc in touched:
                _proposal_checks(plan)
    return list(plans.values())
