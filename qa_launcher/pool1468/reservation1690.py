"""Resolve a previously observed fresh reservation within a verified snapshot."""
import json


def current(state, observed):
    """Return the actual mapping member. Never exclude an equal neighbour."""
    if type(observed) is not dict or type(observed.get("id")) is not str:
        raise ValueError("reservation identity missing")
    row = state["fresh766"].get(observed["id"])
    if type(row) is not dict or row.get("id") != observed["id"]:
        raise ValueError("reservation missing or moved")
    if row is not observed:
        # Python equality alone conflates booleans, integers and floats.
        def encode(value):
            return json.dumps(value, sort_keys=True, allow_nan=False, separators=(",", ":"))
        if row != observed or encode(row) != encode(observed):
            raise ValueError("reservation changed on reload")
    return row


def available(root, state, observed, *, member, held, resources, fingerprint):
    row = current(state, observed)
    role = member(root, state, row["tester"])
    if "protocol" not in role["capabilities"]:
        raise ValueError("protocol capability missing")
    if any(other is not row and other["tester"] == row["tester"]
           for other in held(state, testers=True)):
        raise ValueError("competing tester reservation")
    count, busy = resources(state, row)
    if count + row["spec"]["actors"] > 10:
        raise ValueError("client capacity exceeded")
    if "driver:local-node" in busy:
        raise ValueError("legacy driver occupied")
    return fingerprint(role), busy
