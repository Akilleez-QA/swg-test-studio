"""Prepare a reversible maintenance pause without scheduling or sweeping work.

The owner authenticates and locks the board, verifies quiescence and invokes
the normal pause and resume handlers through transition(state, action).
This helper makes no writes. Use the same reviewed inputs in both directions.
"""
import json


def _replace(body, key, old, new):
    decoder = json.JSONDecoder()
    pos = body.index("{") + 1
    seen = set()
    span = None
    while True:
        while body[pos].isspace():
            pos += 1
        field, pos = decoder.raw_decode(body, pos)
        if field in seen:
            raise ValueError("Ambiguous board field")
        seen.add(field)
        pos = body.index(":", pos) + 1
        while body[pos].isspace():
            pos += 1
        value, end = decoder.raw_decode(body, pos)
        if field == key:
            if type(value) is not type(old) or value != old:
                raise ValueError("Unexpected starting state")
            span = pos, end
        pos = end
        while body[pos].isspace():
            pos += 1
        if body[pos] == "}":
            break
        if body[pos] != ",":
            raise ValueError("Invalid board")
        pos += 1
    if span is None:
        raise ValueError("Missing pause field")
    start, end = span
    return body[:start] + json.dumps(new) + body[end:]


def prepare(body, reason, transition, *, resuming=False):
    """Require both normal transitions and an exact round trip before writing."""
    state = json.loads(body)
    if not isinstance(reason, str) or not reason.strip() or state.get("reviewed") is not True:
        raise ValueError("Expected reviewed board and maintenance reason")
    original = _replace(body, "paused", reason, False) if resuming else body
    paused = _replace(original, "paused", False, reason)
    if resuming and paused != body:
        raise ValueError("Unexpected pause representation")
    trial = json.loads(original)
    for action, expected in (("pause", paused), ("resume", original)):
        transition(trial, action)
        if json.dumps(trial, allow_nan=False) != json.dumps(json.loads(expected), allow_nan=False):
            raise ValueError("Unexpected change outside pause")
    return original if resuming else paused
