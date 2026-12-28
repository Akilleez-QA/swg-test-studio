"""Repeat a room assembly or stage a catalog basket in an editable local plan."""
from itertools import pairwise

from . import decor_plan as model


def _count(value, name):
    if type(value) is not int or not 1 <= value <= model.MAX_ITEMS:
        raise ValueError(f"{name} must be an integer from 1 to {model.MAX_ITEMS}.")
    return value


def _space(plan, added):
    if len(plan["items"]) + added > model.MAX_ITEMS:
        raise ValueError(f"Keep this room within {model.MAX_ITEMS} pieces, including all supports.")


def _assembly(plan, anchor, group):
    items = {p["key"]: p for p in plan["items"]}
    selection = {anchor["key"]}
    if group and anchor.get("group"):
        selection.update(k for k, p in items.items() if p.get("group") == anchor["group"])

    # Copy any display resting on a selected table. A cup selected on its
    # own brings its supporting table and leaves the other dishes in place.
    children = {}
    for key, item in items.items():
        if "support" in item:
            children.setdefault(item["support"], []).append(key)
    todo = list(selection)
    while todo:
        for key in children.get(todo.pop(), ()):
            if key not in selection:
                selection.add(key)
                todo.append(key)

    included = set()
    for start in items:
        if start not in selection:
            continue
        chain = set()
        key = start
        while key is not None and key not in included:
            if key in chain:
                raise ValueError("Resolve the support cycle before copying.")
            if key not in items:
                raise ValueError("The assembly is missing a supporting piece.")
            if items[key]["fixed"]:
                raise ValueError("The assembly includes a fixed piece.")
            chain.add(key)
            key = items[key].get("support")
        included.update(chain)
    return [anchor] + [p for k, p in items.items() if k in included and p is not anchor]


def stamp(plan, key, *, group=False, count=1, columns=1, dx=1.0, dz=1.0, turn=0.0):
    """Append copies and return the first new anchor key.

    Starting at (dx, 0) relative to the selection, advance by dx along X.
    Each new row starts at the first column and advances by dz along Z.
    Copy n rotates n * turn degrees around the selected piece's local pivot.
    Every copy uses the original poses, with independent keys and supports.
    """
    model.validate(plan)
    _count(count, "Count")
    _count(columns, "Columns")
    if type(group) is not bool:
        raise ValueError("Choose whether to copy the named group.")
    model.number(dx, 200)
    model.number(dz, 200)
    model.number(turn, 360)
    anchor = model.find(plan, key)
    parts = _assembly(plan, anchor, group)
    _space(plan, count * len(parts))

    origin = anchor["pose"]
    names = {p.get("group") for p in plan["items"]}
    prefix = (anchor.get("group") or "Assembly")[:490]
    suffix = 0
    # Only publish appended items after every copy, including the last,
    # has passed the same item validation and key allocation as a manual insert.
    staged = dict(plan, items=list(plan["items"]))
    first = None
    for i in range(count):
        row, col = divmod(i, columns)
        angle = (i + 1) * turn
        mx, mz = (col + 1) * dx, row * dz
        target = [origin[0] + mx, origin[1], origin[2] + mz, origin[3] + angle]
        while True:
            suffix += 1
            name = f"{prefix} copy {suffix}"
            if name not in names:
                break
        copies = []
        for part in parts:
            x, y, z, yaw = part["pose"]
            if angle % 360 == 0:
                pose = [x + mx, y, z + mz, yaw]
            elif part is anchor:
                pose = [target[0], y, target[2], model.angle(target[3])]
            else:
                pose = model.translated(part["pose"], origin, target)
                pose[1] = y
            copy = dict(part, pose=pose)
            if len(parts) > 1 or part.get("group"):
                copy["group"] = name
            copies.append(copy)
        new_key = model.insert(staged, copies)
        if first is None:
            first = new_key
    plan["items"].extend(staged["items"][len(plan["items"]):])
    return first


def _centers(start, sizes, gap):
    out = [start]
    for a, b in pairwise(sizes):
        out.append(out[-1] + (a + b) / 2 + gap)
    return out


def arrange(plan, rows, *, x, z, columns, gap=0.1):
    """Stage a mixed, row-major basket, returning the first new item key.

    (x, z) is the first footprint's center. Each column and row reserves its
    widest and deepest item respectively, with gap metres between envelopes.
    Local box bottoms meet the plan floor. No support or group is inferred.
    """
    model.validate(plan)
    model.number(x)
    model.number(z)
    _count(columns, "Columns")
    if model.number(gap, 200) < 0:
        raise ValueError("Use a non-negative gap between pieces.")
    if not isinstance(rows, (list, tuple)) or not rows:
        raise ValueError("Choose at least one catalog row.")
    items = []
    for row in rows:
        if not isinstance(row, dict) or "label" not in row:
            raise ValueError("Every catalog row needs a label.")
        amount = _count(row.get("quantity", 1), "Quantity")
        _space(plan, len(items) + amount)
        try:
            base = model.piece(row, 0, 0, plan["floor"])
        except (TypeError, IndexError, KeyError, OverflowError) as exc:
            raise ValueError("Check the six local bounds in this catalog row.") from exc
        for _ in range(amount):
            items.append(dict(base, key=f"item{len(items)}", box=list(base["box"])))

    widths = [0] * min(columns, len(items))
    depths = [0] * ((len(items) + columns - 1) // columns)
    for i, item in enumerate(items):
        r, c = divmod(i, columns)
        left, _, back, right, _, front = item["box"]
        widths[c] = max(widths[c], right - left)
        depths[r] = max(depths[r], front - back)
    xs, zs = _centers(x, widths, gap), _centers(z, depths, gap)
    for i, item in enumerate(items):
        r, c = divmod(i, columns)
        left, _, back, right, _, front = item["box"]
        item["pose"] = [xs[c] - (left + right) / 2, item["pose"][1], zs[r] - (back + front) / 2, 0]
    return model.insert(plan, items)
