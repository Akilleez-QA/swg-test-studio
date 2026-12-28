"""SWG-941: classify one isolated nonlethal server receipt. No I/O or live verdict.

The caller authenticates the worker receipt and scopes every event to one build and
attempt. Strings are opaque aliases. Missing observations must never be filled
from client state, neighboring frames, or defaults. See Gameplay2-W9.md.
"""

import math
import re

__all__ = ["assess"]

# The only authorized trial binary for these cases. No implicit version upgrade.
_BUILD = "c3e7cd45e1897b371e832bf8f65c10f2b0fb298858ec1b17a05539e47a325b08"
_MAX_INT = (1 << 31) - 1
_ALIAS = re.compile(r"[A-Za-z0-9][A-Za-z0-9_.-]{0,63}")


def _alias(value):
    return type(value) is str and _ALIAS.fullmatch(value) is not None


def _uint(value):
    return type(value) is int and 0 <= value <= _MAX_INT


def _positive(value):
    return _uint(value) and value > 0


def _flag(value):
    return type(value) is bool


def _weapon_index(value):
    return _uint(value) and value <= 99


def _projectile_index(value):
    return _uint(value) and value <= 127


def _distance(value):
    return _uint(value) or (type(value) is float and math.isfinite(value) and value >= 0)


def _delta(value):
    return type(value) is int and -_MAX_INT <= value <= _MAX_INT


def _matches(row, schema):
    # Reject extras, ambiguous containers, coercions and bool-as-int.
    return (type(row) is dict and len(row) == len(schema)
            and all(type(k) is str and k in schema for k in row)
            and all(check(row[k]) for k, check in schema.items()))


_EVENT = dict(impact=_alias, source=_alias, defender=_alias, pid=_positive,
              authoritative=_flag, order=_positive)
_CALLBACK = dict(_EVENT, count=_uint, shooter=_alias, weapon_index=_weapon_index,
                 manual=_flag, eligible=_flag, distance_m=_distance,
                 raw=_uint, blocked=_uint, accepted=_uint)
_QUEUE = dict(_EVENT, count=_uint, entry=_alias, weapon_id=_uint, health_delta=_delta)
_DRAIN = dict(_EVENT, entry=_alias, first=_flag, received_from=_uint,
              started_in_combat=_flag, ship_applies=_uint, other_applies=_uint,
              health_damage=_uint, hp_before=_positive, hp_after=_uint, cleared=_flag)
_SERVER = dict(build=lambda value: type(value) is str and value == _BUILD,
               attempt=_alias, impact=_alias, source=_alias, defender=_alias,
               weapon_index=_weapon_index, projectile_index=_projectile_index,
               handoff=_flag,
               callback=lambda row: _matches(row, _CALLBACK),
               queue=lambda row: _matches(row, _QUEUE),
               drain=lambda row: _matches(row, _DRAIN))


def assess(server):
    """Return idle, active, incomplete, contradiction or forwarded only."""
    if not _matches(server, _SERVER) or server["handoff"]:
        return "incomplete"
    cb, q, d = server["callback"], server["queue"], server["drain"]

    # Never splice mismatched records or choose among candidate impacts.
    if (cb["count"] != 1 or q["count"] != 1 or not d["first"]
            or not d["authoritative"] or q["entry"] != d["entry"]
            or not cb["order"] < q["order"] < d["order"]
            or cb["weapon_index"] != server["weapon_index"]
            or len({cb["source"], cb["defender"], cb["shooter"]}) != 3
            or not all(server[k] == cb[k] == q[k] == d[k]
                       for k in ("impact", "source", "defender"))):
        return "incomplete"

    # A relayed script trigger is not a forwarded damage list. A forwarding
    # witness must identify the sender on the matching nonempty received list.
    if cb["pid"] != q["pid"] or cb["authoritative"] != q["authoritative"]:
        return "incomplete"
    local = q["authoritative"] and q["pid"] == d["pid"] and d["received_from"] == 0
    remote = (not q["authoritative"] and q["pid"] != d["pid"]
              and d["received_from"] == q["pid"])
    if not local and not remote:
        return "incomplete"

    amount = cb["accepted"]
    if cb["blocked"] > cb["raw"] or amount != cb["raw"] - cb["blocked"]:
        return "contradiction"
    if amount == 0:
        return "incomplete"
    if (not cb["manual"] or not cb["eligible"] or cb["distance_m"] > 500
            or q["weapon_id"] != 0 or q["health_delta"] != -amount):
        return "contradiction"

    # Wounds, regeneration within the observation and mixed drains need
    # separate accounting. Only use immediate HP around the isolated apply.
    if d["other_applies"]:
        return "incomplete" if d["started_in_combat"] else "contradiction"
    if d["hp_after"] == 0 or amount >= d["hp_before"]:
        return "incomplete"
    if not d["cleared"]:
        return "incomplete"
    if (d["ship_applies"] != 1 or d["health_damage"] != amount
            or d["hp_before"] - d["hp_after"] != amount):
        return "contradiction"
    if remote:
        return "forwarded"
    return "active" if d["started_in_combat"] else "idle"
