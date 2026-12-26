"""Copy an independent design or named assembly into another local room."""
import math

from . import decor_plan as model
from .decor_geometry import footprint


def _check_supports(parts):
    """Keep each support chain inside its own assembly, including forward references."""
    by_key = {part["key"]: part for part in parts}
    done = set()
    for start in by_key:
        key = start
        chain = set()
        while key is not None and key not in done:
            if key in chain:
                raise ValueError("Resolve the support cycle before copying this assembly.")
            if key not in by_key:
                raise ValueError("Include every supporting piece in the same assembly.")
            chain.add(key)
            key = by_key[key].get("support")
        done.update(chain)


def _fresh_group(destination, source, title):
    names = {p.get("group") for room in (destination, source) for p in room["items"]}
    prefix = title[:490]
    n = 1
    while f"{prefix} copy {n}" in names:
        n += 1
    return f"{prefix} copy {n}"


def transfer(destination, source, *, x, z, turn=0.0, group=None):
    """Append a portable assembly and return its first new key.

    The centre of the original X/Z footprint bounds maps to (x, z). Positive
    turns rotate clockwise around that point. A named group must include its
    own supports. All source poses and survey references remain untouched.
    Review the destination with decor_plan.check for fit and clearance.
    """
    model.validate(destination)
    model.validate(source)
    model.number(x)
    model.number(z)
    model.number(turn, 360)
    if source["items"] is destination["items"]:
        raise ValueError("Choose a separate source room.")
    if group is not None and (not isinstance(group, str) or not group.strip()):
        raise ValueError("Choose an exact assembly name or the entire room.")

    parts = [p for p in source["items"] if group is None or p.get("group") == group]
    if not parts:
        raise ValueError("The selected room or assembly has no pieces.")
    if len(destination["items"]) + len(parts) > model.MAX_ITEMS:
        raise ValueError(f"Keep the destination within {model.MAX_ITEMS} pieces.")
    if any(p["fixed"] or "original" in p or p.get("editorCopy") for p in parts):
        raise ValueError("Protected pieces, surveyed originals and editor copies must stay in their room.")
    _check_supports(parts)
    # An unresolved reference in the target might silently attach to a new key.
    _check_supports(destination["items"])

    xs, zs = zip(*(corner for part in parts for corner in footprint(part)))
    cx, cz = (min(xs) + max(xs)) / 2, (min(zs) + max(zs)) / 2
    if turn % 90 == 0:
        c, s = ((1, 0), (0, 1), (-1, 0), (0, -1))[int(turn // 90) % 4]
    else:
        c, s = math.cos(math.radians(turn)), math.sin(math.radians(turn))
    name = _fresh_group(destination, source, group or source["title"])
    copies = []
    for part in parts:
        px, py, pz, yaw = part["pose"]
        dx, dz = px - cx, pz - cz
        pose = [math.fsum((x, dx * c, dz * s)),
                math.fsum((py, destination["floor"], -source["floor"])),
                math.fsum((z, dz * c, -dx * s)),
                model.angle(yaw + turn) if turn % 360 else yaw]
        copies.append(dict(part, pose=pose, group=name))
    # insert remaps supports, deep-copies and validates every item before extending.
    return model.insert(destination, copies)
