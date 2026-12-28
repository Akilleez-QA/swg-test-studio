"""Check normalized, independently sourced worker action and recovery evidence.

Callers own provenance, authorization, complete event windows and logout.
This module has no side effects and cannot authorize any operation.
"""

__all__ = ["observed", "restored"]

_BINDING = ("operation", "job", "attempt", "build", "kind", "case", "roles", "baseline")
_RECEIPT = (*_BINDING, "outcome", "action", "final", "settled", "order")
_ROLES = {"trade": ("first", "second"), "equip": ("wearer",),
          "combat": ("attacker", "target"), "graphical": ("viewer",)}
_CASES = {
    # kind, intended outcome, required action fields
    "gift": ("trade", "completed", ("state", "completions", "money_events")),
    "exchange": ("trade", "completed", ("state", "completions", "money_events")),
    "cancel_pre_accept": ("trade", "cancelled",
                          ("events", "accepts", "verifies", "completions", "money_events", "transfers")),
    "equip": ("equip", "completed", ("state", "commands")),
    "occupied_preflight": ("equip", "refused", ("state", "commands", "reason")),
    "duel": ("combat", "completed", ("state", "attacks", "hits", "damage")),
    "strike": ("combat", "completed", ("state", "attacks", "hits", "damage", "source", "defender")),
    "capture": ("graphical", "completed", ("actor", "surface", "input", "panel", "inputs", "comparison")),
    "escape": ("graphical", "completed",
               ("actor", "surface", "panel", "down", "up", "before", "after", "changed")),
}


def _fields(row, keys):
    return (type(row) is dict and len(row) == len(keys) and
            all(type(k) is str for k in row) and all(k in row for k in keys))


def _same(actual, reference):
    """Compare against a bounded validated shape, never equating True with 1."""
    if type(reference) is dict:
        return _fields(actual, reference) and all(_same(actual[k], v) for k, v in reference.items())
    if type(reference) is list:
        return (type(actual) is list and len(actual) == len(reference) and
                all(_same(a, b) for a, b in zip(actual, reference)))
    return type(actual) is type(reference) and actual == reference


def _identifier(s):
    return (type(s) is str and 0 < len(s) <= 19 and s.isascii() and s.isdecimal()
            and s[0] != "0" and int(s) < 2**63)


def _token(s):
    return (type(s) is str and 0 < len(s) <= 128 and s.isascii() and s[0].isalnum()
            and all(c.isalnum() or c in "._:-" for c in s))


def _digest(s):
    return (type(s) is str and len(s) == 64 and s != "0" * 64
            and all(c in "0123456789abcdef" for c in s))


def _positive(n, bits=31):
    return type(n) is int and 0 < n < 2**bits


def _baseline(expected):
    roles, state = expected["roles"], expected["baseline"]
    kind, case = expected["kind"], expected["case"]
    if not _fields(roles, _ROLES[kind]) or not _fields(state, roles):
        return False
    if not all(_identifier(v) for v in roles.values()) or len(set(roles.values())) != len(roles):
        return False
    ids = set(roles.values())
    for name, actor in roles.items():
        row = state[name]
        if type(row) is not dict:
            return False
        if kind in ("trade", "equip"):
            inv, item = row.get("inventory"), row.get("item")
            if not _identifier(inv) or inv in ids:
                return False
            ids.add(inv)
            if case == "gift" and name == "second":
                if "item" not in row or item is not None:
                    return False
            else:
                if not _identifier(item) or item in ids:
                    return False
                ids.add(item)
            clean = dict(actor=actor, inventory=inv, item=item, parent=inv, arrangement=-1)
            if kind == "trade":
                clean["open"] = False
            elif case == "occupied_preflight":
                slot = row.get("hold_r")
                if type(slot) is not list or len(slot) != 1 or not _identifier(slot[0]) or slot[0] in ids:
                    return False
                clean["hold_r"] = [slot[0]]
            else:
                clean["hold_r"] = []
        elif kind == "combat":
            if not _positive(row.get("hp")):
                return False
            clean = dict(actor=actor, hp=row["hp"], combat=False, duels=[], queued=0, effects=0, auto=False)
        else:
            if not all(_digest(row.get(k)) for k in ("surface", "input", "panel")):
                return False
            clean = dict(actor=actor, surface=row["surface"], input=row["input"], panel=row["panel"],
                         keys_down=0, buttons_down=0, pending=0)
        if not _same(row, clean):
            return False
    return True


def _bound(r, expected):
    if not _fields(expected, _BINDING) or not _fields(r, _RECEIPT):
        return False
    case = expected["case"]
    if type(case) is not str or case not in _CASES:
        return False
    kind, outcome, keys = _CASES[case]
    if (not _same(expected["kind"], kind) or not _digest(expected["build"])
            or not all(_token(expected[k]) for k in ("operation", "job", "attempt"))
            or not _baseline(expected) or not all(_same(r[k], expected[k]) for k in _BINDING)):
        return False
    sequence = r["order"]
    if (type(sequence) is not list or len(sequence) != 4 or
            not all(_positive(n, 63) for n in sequence) or
            not all(a < b for a, b in zip(sequence, sequence[1:])) or type(r["settled"]) is not bool):
        return False
    if not _fields(r["final"], expected["roles"]):
        return False
    for role, actor in expected["roles"].items():
        row = r["final"][role]
        if not _fields(row, expected["baseline"][role]) or not _same(row["actor"], actor):
            return False
    if _same(r["outcome"], "aborted"):
        return r["action"] is None
    return _same(r["outcome"], outcome) and _fields(r["action"], keys)


def _both(rows, first, second):
    return _same(rows, [first, second]) or _same(rows, [second, first])


def _cancel(action, base):
    # A deliberately bounded projection. Require both begins, two exact
    # peer offers, one intentional abort and two independent notifications.
    events = action["events"]
    if (type(events) is not list or len(events) != 8
            or not all(_same(action[k], 0) for k in action if k != "events")):
        return False
    a, b = base["first"], base["second"]
    x, y = a["actor"], b["actor"]
    if not _both(events[:2], dict(kind="begin", actor=x, partner=y),
                 dict(kind="begin", actor=y, partner=x)):
        return False
    if not _both(events[2:4], dict(kind="offer", actor=x, item=b["item"]),
                 dict(kind="offer", actor=y, item=a["item"])):
        return False
    request, sent = events[-4:-2]
    return (_same(request, dict(kind="cancel", actor=x))
            and _same(sent, dict(kind="sent_abort", actor=x))
            and _both(events[-2:], dict(kind="abort", actor=x), dict(kind="abort", actor=y)))


def observed(receipt, expected) -> bool:
    """Was the prebound case observed? A dirty final state does not erase it."""
    if not _bound(receipt, expected) or receipt["outcome"] == "aborted":
        return False
    action, case, base = receipt["action"], expected["case"], expected["baseline"]
    if case == "cancel_pre_accept":
        return _cancel(action, base)
    if case in ("exchange", "gift"):
        a, b = base["first"], base["second"]
        swapped = dict(first=dict(a, item=b["item"]), second=dict(b, item=a["item"]))
        return (_same(action["state"], swapped) and _same(action["money_events"], 0)
                and _both(action["completions"], a["actor"], b["actor"]))
    if case == "occupied_preflight":
        return _same(action, dict(state=base, commands=0, reason="occupied_hold_r"))
    if case == "equip":
        row = base["wearer"]
        worn = dict(row, parent=row["actor"], arrangement=4, hold_r=[row["item"]])
        return _same(action, dict(state={"wearer": worn}, commands=1))
    if case in ("duel", "strike"):
        a, b = base["attacker"], base["target"]
        strike = case == "strike"
        damage = action["damage"]
        if strike:
            if not _positive(damage) or damage >= b["hp"]:
                return False
        elif not _same(damage, 0):
            return False
        state = dict(attacker=dict(a, duels=[b["actor"]], combat=strike),
                     target=dict(b, duels=[a["actor"]], combat=strike, hp=b["hp"] - damage))
        evidence = dict(state=state, attacks=int(strike), hits=int(strike), damage=damage)
        if strike:
            evidence.update(source=a["actor"], defender=b["actor"])
        return _same(action, evidence)
    viewer = base["viewer"]
    if case == "capture":
        result = action["comparison"]
        if not _fields(result, ("verdict", "changed", "pixels")):
            return False
        return (all(_same(action[k], viewer[k]) for k in ("actor", "surface", "input", "panel"))
                and _same(action["inputs"], 0) and _same(result["verdict"], "match")
                and _positive(result["pixels"]) and type(result["changed"]) is int
                and 0 <= result["changed"] < result["pixels"])
    return (_positive(action["changed"]) and
            _same(action, dict(actor=viewer["actor"], surface=viewer["surface"], panel=viewer["panel"],
                               down=1, up=1, before="approved_overlay", after="approved_baseline",
                               changed=action["changed"])))


def restored(receipt, expected) -> bool:
    """Were all bound actors positively back at baseline after settlement?"""
    return (_bound(receipt, expected) and receipt["settled"] is True
            and _same(receipt["final"], expected["baseline"]))
