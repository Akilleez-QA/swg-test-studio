"""Portable room plans. A plan describes a design, never a server operation."""
import hashlib
import json
import math
import re
from collections import Counter
from copy import deepcopy
from pathlib import Path

PLAN = "decoration-1"
BOOK = "decoration-book-1"
MAX_ITEMS = 500
MAX_BYTES = 32 * 1024 * 1024
_ID = re.compile(r"[A-Za-z0-9][A-Za-z0-9_.-]{0,63}")
_PLAN_FIELDS = {"format", "title", "site", "room", "revision", "floor", "outline", "keepouts", "items"}
_ITEM_FIELDS = {"key", "label", "template", "pose", "box", "fixed"}


def _unique(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError(f"Duplicate field {key[:80]!r}")
        result[key] = value
    return result


def _reject(value):
    raise ValueError(f"Invalid numeric value {value}")


def read_data(path):
    source = Path(path)
    if not source.is_file():
        raise ValueError(f"Choose a regular file: {source.name}")
    with source.open("rb") as stream:
        data = stream.read(MAX_BYTES + 1)
    if len(data) > MAX_BYTES:
        raise ValueError("A design file can contain at most 32 MiB.")
    try:
        return json.loads(data.decode("utf-8-sig"), object_pairs_hook=_unique, parse_constant=_reject)
    except RecursionError as exc:
        raise ValueError("The design file is nested too deeply.") from exc


def canonical(data):
    try:
        return json.dumps(data, ensure_ascii=False, sort_keys=True, separators=(",", ":"),
                          allow_nan=False).encode()
    except (RecursionError, UnicodeError) as exc:
        raise ValueError("Check text encoding and nesting.") from exc


def digest(data):
    return hashlib.sha256(canonical(data)).hexdigest()


def write_data(path, data):
    """Save a new file only. Never replace a source snapshot or an earlier revision."""
    payload = canonical(data) + b"\n"
    if len(payload) > MAX_BYTES:
        raise ValueError("This file exceeds 32 MiB. Save the selected room separately.")
    target = Path(path)
    with target.open("xb") as stream:
        stream.write(payload)


def _fields(value, required, extra, where):
    if not isinstance(value, dict):
        raise ValueError(f"{where} must be an object.")
    missing = required - value.keys()
    if missing:
        raise ValueError(f"{where} is missing {min(missing)}.")
    unknown = value.keys() - required - extra
    if unknown:
        raise ValueError(f"Unknown field in {where}: {min(unknown)[:80]}")


def _text(value, field, length=160, empty=False):
    if (not isinstance(value, str) or len(value) > length or (not empty and not value.strip())
            or not all(c.isprintable() for c in value)):
        raise ValueError(f"Check {field}. Use printable text of at most {length} characters.")


def _code(value, field):
    if not isinstance(value, str) or not _ID.fullmatch(value):
        raise ValueError(f"Check {field}. Use a short letter or number identifier.")


def number(value, limit=100.0):
    if type(value) not in (float, int) or not -limit <= value <= limit:
        raise ValueError(f"Use a finite number between {-limit:g} and {limit:g}.")
    return value


def _vec(values, size, name):
    if not isinstance(values, list) or len(values) != size:
        raise ValueError(f"Check the {size} values for {name}.")
    for i, value in enumerate(values):
        number(value, 360.0 if size == 4 and i == 3 else 100.0)


def _item(item):
    from .decor_catalog import valid_template

    _fields(item, _ITEM_FIELDS, {"original", "support", "model", "group", "note", "approximate", "variant", "flags", "editorCopy", "profile", "availability"}, "piece")
    _code(item["key"], "piece key")
    _text(item["label"], "piece name")
    for field in ("fixed", "approximate", "editorCopy"):
        if field in item and type(item[field]) is not bool:
            raise ValueError(f"{field} must be true or false.")
    for field in ("pose", "original"):
        if field in item:
            _vec(item[field], 4, field)
    _vec(item["box"], 6, "local bounds")
    if any(lo >= hi for lo, hi in zip(item["box"], item["box"][3:])):
        raise ValueError(f"Check the three dimensions of {item['label']}.")
    for field in ("model", "note", "group", "variant", "flags", "profile", "availability"):
        if field in item:
            _text(item[field], field, 512, empty=True)
    if "support" in item:
        _code(item["support"], "support key")
    if item.get("editorCopy") and "support" in item:
        raise ValueError("Editor copies must stay on a measured floor.")
    path = item["template"]
    if path != "" and (not isinstance(path, str) or not valid_template(path)):
        raise ValueError(f"Invalid template for {item['label']}.")


def validate(plan):
    """Validate structure, keeping imperfect decorating drafts editable."""
    _fields(plan, _PLAN_FIELDS, {"note", "survey"}, "room")
    if plan["format"] != PLAN:
        raise ValueError(f"Expected {PLAN}.")
    _text(plan["title"], "room title", 320)
    _code(plan["site"], "building key")
    _code(plan["room"], "room key")
    if not isinstance(plan["revision"], str) or not re.fullmatch(r"(?:[0-9a-f]{64})?", plan["revision"]):
        raise ValueError("Check the source revision.")
    if "note" in plan:
        _text(plan["note"], "room note", 1024, empty=True)
    number(plan["floor"])
    if not isinstance(plan["keepouts"], list) or len(plan["keepouts"]) > 128:
        raise ValueError("Use a list of at most 128 reserved areas.")
    for ring in [plan["outline"], *plan["keepouts"]]:
        if not isinstance(ring, list) or not 3 <= len(ring) <= 256:
            raise ValueError("A floor or reserved area needs 3 to 256 corners.")
        for point in ring:
            _vec(point, 2, "corner")
    if not isinstance(plan["items"], list) or len(plan["items"]) > MAX_ITEMS:
        raise ValueError(f"Use a list of up to {MAX_ITEMS} pieces per room.")
    seen = set()
    for item in plan["items"]:
        _item(item)
        if ("original" in item or item.get("editorCopy")) and not plan["revision"]:
            raise ValueError("Original poses and editor copies need a source revision.")
        if item.get("editorCopy") and (item["template"] or "original" in item):
            raise ValueError("An editor copy cannot assert a template or an original pose.")
        if item["key"] in seen:
            raise ValueError(f"Duplicate piece key {item['key']}.")
        seen.add(item["key"])
    return plan


def unchanged(item):
    return "original" in item and item["original"] == item["pose"]


def check(plan):
    """Review only local geometry and provenance. This never verifies a running game."""
    from .decor_geometry import issues
    from .decor_import import survey_issues

    findings = issues(validate(plan))
    findings.extend(survey_issues(plan))
    for item in plan["items"]:
        if unchanged(item):
            continue
        for present, message in (
            (item.get("approximate"), "Local bounds are estimated. Check the size and pivot in game."),
            (not item["template"] and "original" not in item, "Choose a server template before rehearsal."),
            ("scripted" in item.get("flags", "").lower(), "Scripted template. Check its creation path before use."),
            (item.get("variant"), "This catalog variant needs its own creation path. Do not substitute a base object."),
        ):
            if present:
                findings.append({"severity": "warning", "message": message, "keys": [item["key"]]})
    return findings


def report(plan):
    findings = check(plan)
    new = [p for p in plan["items"] if "original" not in p]
    moved = [p for p in plan["items"] if "original" in p and not unchanged(p)]
    return {"site": plan["site"], "room": plan["room"], "title": plan["title"], "sha256": digest(plan),
            "pieces": len(plan["items"]), "moved": len(moved), "added": len(new),
            "templates": dict(sorted(Counter(p["template"] for p in new if p["template"]).items())),
            "errors": sum(f["severity"] == "error" for f in findings),
            "warnings": sum(f["severity"] == "warning" for f in findings), "findings": findings}


def rooms(data, proposal=None):
    if not isinstance(data, dict):
        raise ValueError("Choose a room plan, a design book or an editor scene.")
    if data.get("format") == "scene-3":
        from .decor_import import import_scene
        result = import_scene(data, proposal)
    elif proposal is not None:
        raise ValueError("Open the original scene with its matching proposal.")
    elif data.get("format") == BOOK:
        _fields(data, {"format", "rooms"}, set(), "design book")
        result = data["rooms"]
    else:
        result = [data]
    if not isinstance(result, list) or not 1 <= len(result) <= 1000:
        raise ValueError("A design book holds between one and 1,000 rooms.")
    found = set()
    for plan in result:
        check(plan)
        key = plan["site"], plan["room"]
        if key in found:
            raise ValueError(f"Repeated room {key[0]}/{key[1]}.")
        found.add(key)
    return result


def room_index(plans, address):
    """Resolve an exact site/room without removing the rest of the book."""
    for index, room in enumerate(plans):
        if f"{room['site']}/{room['room']}" == address:
            return index
    raise ValueError("Unknown building/room. Run review to see all exact keys.")


def blank(title="New room", width=10, depth=8, *, floor=0, site="studio", room="room1"):
    x, z = number(width, 200) / 2, number(depth, 200) / 2
    if min(x, z) < 0.1:
        raise ValueError("A room needs at least 20 cm on each side.")
    return validate({"format": PLAN, "title": title, "site": site, "room": room,
                     "revision": "", "floor": number(floor), "keepouts": [], "items": [],
                     "outline": [[-x, -z], [x, -z], [x, z], [-x, z]]})


def piece(row, x, z, floor, yaw=0):
    """Start on the local bottom of the measured box, even for an off-axis pivot."""
    box = row.get("box")
    approx = box is None or row.get("approximate", False)
    if box is None:
        box = [-0.25, 0, -0.25, 0.25, 0.5, 0.25]
    result = {"key": "new", "template": row.get("template", ""), "label": row["label"],
              "pose": [x, round(floor - box[1], 6), z, yaw], "box": list(box), "fixed": False}
    for field in ("model", "flags", "availability", "profile"):
        if row.get(field):
            result[field] = row[field]
    if row.get("key"):
        result["variant"] = row["key"]
    if approx:
        result["approximate"] = True
    _item(result)
    return result


def angle(value):
    return round((value + 180) % 360 - 180, 6)


def translated(pose, origin, target):
    """Keep each component's relative transform when relocating an assembly."""
    x, y, z, heading = pose
    dx, dz = x - origin[0], z - origin[2]
    turn = target[3] - origin[3]
    c, s = math.cos(math.radians(turn)), math.sin(math.radians(turn))
    # Survey heights and unchanged axes may have more precision than the editor grid.
    return [x if not turn and origin[0] == target[0] else round(target[0] + dx*c + dz*s, 6),
            y if origin[1] == target[1] else round(target[1] + (y - origin[1]), 6),
            z if not turn and origin[2] == target[2] else round(target[2] + dz*c - dx*s, 6),
            heading if not turn else angle(heading + turn)]


def find(plan, key):
    for item in plan["items"]:
        if item["key"] == key:
            return item
    raise ValueError("Select a piece first.")


def insert(plan, items):
    """Insert one self-contained assembly, remapping keys together with its supports."""
    if not items or len(items) + len(plan["items"]) > MAX_ITEMS:
        raise ValueError(f"Choose at least one piece and keep the room within {MAX_ITEMS} pieces.")
    used = {p["key"] for p in plan["items"]}
    # Do not accidentally fix a broken link by assigning its name to an unrelated item.
    used.update(p["support"] for p in plan["items"] if "support" in p)
    names = (f"d{i}" for i in range(1, len(used) + len(items) + 1) if f"d{i}" not in used)
    keys = {p["key"]: next(names) for p in items}
    if len(keys) != len(items):
        raise ValueError("Each assembly piece needs its own key.")
    copies = deepcopy(items)
    for p in copies:
        p["key"] = keys[p["key"]]
        if p.pop("original", None) is not None and not p["template"]:
            p["editorCopy"] = True
        if p.get("editorCopy") and (not plan["revision"] or p["template"]):
            raise ValueError("Editor copies must stay in a surveyed room without an asserted template.")
        if p["fixed"]:
            raise ValueError("Reserved pieces cannot be duplicated.")
        if "support" in p:
            if p["support"] not in keys:
                raise ValueError("Include the supporting piece in this assembly.")
            p["support"] = keys[p["support"]]
        _item(p)
    plan["items"].extend(copies)
    return copies[0]["key"]


def rest_on(plan, key, support=None):
    """Rest a stack on a floor or support without changing horizontal positions."""
    from .decor_import import floor_at

    item = find(plan, key)
    if item["fixed"] or "original" in item:
        raise ValueError("Set down a new draft piece. Imported originals keep their measured height.")
    parent, seen = support, {key}
    while parent is not None:
        if parent in seen:
            raise ValueError("This choice would create a support cycle.")
        seen.add(parent)
        parent = find(plan, parent).get("support")

    x, y, z, yaw = item["pose"]
    offset = 0 if item.get("editorCopy") else item["box"][1]
    if support is None:
        top = floor_at(plan, [x, y + offset, z, yaw])
    else:
        if item.get("editorCopy"):
            raise ValueError("Editor copies need an exact floor tile.")
        parent = find(plan, support)
        top = parent["pose"][1] + parent["box"][4]
    height = number(top - offset)
    delta = height - y
    moved = {key: height}
    for _ in range(len(plan["items"])):
        before = len(moved)
        for child in plan["items"]:
            if child["key"] not in moved and child.get("support") in moved:
                if child["fixed"] or "original" in child or child.get("editorCopy"):
                    raise ValueError("This stack includes a piece with a protected height.")
                moved[child["key"]] = number(child["pose"][1] + delta)
        if before == len(moved):
            break
    for piece in plan["items"]:
        if piece["key"] in moved:
            piece["pose"][1] = moved[piece["key"]]
    if support is None:
        item.pop("support", None)
    else:
        item["support"] = support
    return key


def relocate(plan, key, target, group=False):
    anchor = find(plan, key)
    _vec(target, 4, "location")
    origin = list(anchor["pose"])
    selected = [p for p in plan["items"] if p is anchor or
                (group and anchor.get("group") and p.get("group") == anchor["group"])]
    if any(p["fixed"] for p in selected):
        raise ValueError("The selection includes a protected piece.")
    if origin == target:
        return key
    for p in selected:
        p["pose"] = list(target) if p is anchor else translated(p["pose"], origin, target)
    return key


class Draft:
    """Undoable edits never change the source object or a saved snapshot in place."""
    def __init__(self, plans):
        self.plans = deepcopy(list(plans))
        self.index = 0
        self.selected = None
        self.past, self.future = [], []
        self.mark_saved()

    @property
    def plan(self):
        return self.plans[self.index]

    def document(self):
        return deepcopy(self.plan if len(self.plans) == 1 else {"format": BOOK, "rooms": self.plans})

    def mark_saved(self):
        self.saved = [digest(plan) for plan in self.plans]

    @property
    def dirty(self):
        return any(self.saved[i] != digest(p) for i, p in enumerate(self.plans))

    def _snapshot(self, index):
        return index, self.plans[index], self.selected if self.index == index else None

    def edit(self, change):
        updated = deepcopy(self.plan)
        selected = change(updated)
        check(updated)
        if selected is not None:
            find(updated, selected)
        if updated == self.plan:
            self.selected = selected
            return
        self.past.append(self._snapshot(self.index))
        del self.past[:-100]
        self.future.clear()
        self.plans[self.index] = updated
        self.selected = selected

    def undo(self, redo=False):
        source, target = (self.future, self.past) if redo else (self.past, self.future)
        if source:
            i, plan, selected = source.pop()
            target.append(self._snapshot(i))
            self.index, self.plans[i], self.selected = i, plan, selected
