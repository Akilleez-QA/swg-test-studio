"""Correlate one isolated manual projectile from normalized private receipts.

Inputs are evidence, never raw logs. Only a trusted normalizer can supply the
server's unique mapping from the pilot stamp to the observer's relay stamp.
A successful join makes no assertion about damage, combat state or rendering.
"""

import re

__all__ = ["correlate"]

_WINDOW_US = 4_000_000  # Scope of the 69w observation, not a projectile lifetime.
_U32 = 2**32 - 1
_NAME = re.compile(r"[A-Za-z0-9][A-Za-z0-9_.-]{0,63}")
_COMMON = frozenset(("attempt", "build", "impact", "source", "defender",
                     "weapon_index", "projectile_index"))
_BASE = _COMMON | {"kind", "at_us", "uncertainty_us"}
_FIRE = frozenset({"shooter", "component_crc", "fire_stamp"})
_RELAY = frozenset({"ship_id", "relay_stamp"})
_IMPACT = _BASE | _FIRE | _RELAY | {"window_us", "matches"}


def _integer(value, low, high):
    return type(value) is int and low <= value <= high


def _alias(value):
    return type(value) is str and _NAME.fullmatch(value) is not None


def _build(value):
    return (type(value) is str and len(value) == 64 and value != "0" * 64
            and all(c in "0123456789abcdef" for c in value))


def _valid(row, kind, keys):
    if (type(row) is not dict or len(row) != len(keys)
            or any(type(key) is not str for key in row) or row.keys() != keys):
        return False
    return (
        type(row["kind"]) is str and row["kind"] == kind
        and _alias(row["attempt"]) and _build(row["build"]) and _alias(row["impact"])
        and _alias(row["source"])
        and _alias(row["defender"])
        and _integer(row["weapon_index"], 0, 99)
        and _integer(row["projectile_index"], 0, 127)
        and _integer(row["at_us"], 0, _WINDOW_US)
        and _integer(row["uncertainty_us"], 0, _WINDOW_US)
        and ("shooter" not in keys or (
            _alias(row["shooter"])
            and _integer(row["component_crc"], 1, _U32)
            and _integer(row["fire_stamp"], 0, _U32)))
        and ("ship_id" not in keys or (
            _integer(row["ship_id"], 0, 4095)
            and _integer(row["relay_stamp"], 0, _U32)))
    )


def correlate(pilot, target, impact) -> bool:
    """Require one fire, one receipt and one independently linked impact."""
    if (type(pilot) is not list or len(pilot) != 1
            or type(target) is not list or len(target) != 1):
        return False
    fire, received = pilot[0], target[0]
    if not (_valid(fire, "manual_fire", _BASE | _FIRE)
            and _valid(received, "received", _BASE | _RELAY)
            and _valid(impact, "impact", _IMPACT)
            and _integer(impact["matches"], 1, 1)
            and _integer(impact["window_us"], 1, _WINDOW_US)):
        return False

    if len({impact["shooter"], impact["source"], impact["defender"]}) != 3:
        return False
    # The short ship ID is local. The projectile index describes a type.
    # Neither it nor the target-side sync stamp identifies the pilot's shot.
    if any(fire[k] != impact[k] for k in _COMMON | _FIRE):
        return False
    if any(received[k] != impact[k] for k in _COMMON | _RELAY):
        return False

    for row in (fire, received, impact):
        t, error = row["at_us"], row["uncertainty_us"]
        if t - error < 0 or t + error > impact["window_us"]:
            return False
    # Both events follow firing. Network delay can place receipt after impact.
    latest_fire = fire["at_us"] + fire["uncertainty_us"]
    return all(latest_fire < row["at_us"] - row["uncertainty_us"]
               for row in (received, impact))
