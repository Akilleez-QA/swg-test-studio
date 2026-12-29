"""Private parent-side evidence projection only. No I/O, waits or custody changes."""
from copy import deepcopy

from exchange1508 import retirement, need
from fresh_capacity import disposition

LANES = {"actor": "a", "partner": "b"}
FAILED = {"closed", "cancelled", "disconnected", "logoutTimeout", "sceneTimeout", "gameProtocol"}


def project1619(g, bindings, peers, closes, process, *, verify):
    """Combine independently authenticated World ends with a parent observation.

    verify(kind, grant, bindings, peers, evidence) must authenticate against the
    original private records and the exact shared process incarnation. The lane
    name is the kind for a close. Reject incomplete streams, mismatched owners,
    duplicate terminal events and unverified ordering. No child exit assertion.
    """
    g, bindings, peers, closes, process = map(deepcopy, (g, bindings, peers, closes, process))

    def verified(kind, evidence):
        try:
            return verify(kind, deepcopy(g), deepcopy(bindings), deepcopy(peers),
                          deepcopy(evidence)) is True
        except Exception:
            return False

    need(type(peers) is dict and set(peers) == set(LANES) and
         all(type(p) is str and p for p in peers.values()) and
         peers["actor"] != peers["partner"])
    need(type(closes) is dict and set(closes) <= set(LANES))
    need(verified("binding", None))
    need(all(g["a"][k] != g["b"][k] for k in ("requestSha", "birthSha")))
    shared = dict(attempt=g["attempt"], generation=g["generation"], build=g["build"])
    valid = (type(process) is dict and set(process) == set(shared) | {"returncode"}
             and all(process[k] == v for k, v in shared.items())
             and (process["returncode"] is None or type(process["returncode"]) is int)
             and verified("process", process))
    status = process["returncode"] if valid else None
    ended = status is not None
    process_issue = (None if status == 0 else "nonzero" if ended else
                     "unresolved" if valid or process is None else "unverified")
    observations, exits, issues = {}, {}, {}
    for lane, role in LANES.items():
        owner = g[role]
        identity = dict(slot=bindings[lane], generation=g["generation"], attempt=g["attempt"],
                        actor=owner["actor"], nonce=owner["session"], request_sha=owner["requestSha"],
                        creation_receipt_sha=owner["birthSha"])
        close = closes.get(lane)
        if close is None:
            issues[lane] = "missing-close"
            continue
        fields = {"peer", "world_entered", "leave_requested", "previous_frame", "frame"}
        if type(close) is not dict or set(close) != set(identity) | fields:
            issues[lane] = "close-shape"
            continue
        if close["peer"] != peers[lane] or any(close[k] != v for k, v in identity.items()):
            issues[lane] = "close-owner"
            continue
        entered, requested = close["world_entered"], close["leave_requested"]
        if any(v is not None and type(v) is not bool for v in (entered, requested)):
            issues[lane] = "close-flags"
            continue
        prior, frame = close["previous_frame"], close["frame"]
        if type(frame) is not str or (prior is not None and type(prior) is not str):
            issues[lane] = "close-frame"
            continue
        if not verified(lane, close):
            issues[lane] = "close-unverified"
            continue
        observations[lane] = {k: close[k] for k in fields if k != "peer"}
        if frame == "loggedOut":
            if entered is not True or requested is not True or prior != "leaving":
                issues[lane] = "logout-sequence"
                continue
            logout = True if status == 0 else None
        elif frame in FAILED:
            logout = False
            issues[lane] = "nonordinary-close"
        else:
            issues[lane] = "unknown-close"
            continue
        if not ended:
            continue
        exits[lane] = dict(identity, world_entered=entered, process_ended=True,
                           ordinary_logout=logout)

    def authenticated(grant, slots, rows):
        # Bind only our derivation of the checked originals, never caller exit flags.
        return (grant is g and slots is bindings and rows is exits and
                (not rows or ended and valid) and set(rows) <= set(observations))

    result = retirement(g, bindings, exits, verify=authenticated, disposition=disposition)
    # Only bounded facts leave the parent. Keep original identity evidence private.
    facts = {k: {f: row[f] for f in ("process_ended", "ordinary_logout", "world_entered")}
             for k, row in exits.items()}
    return dict(shared_ended=ended if valid else None, process_issue=process_issue,
                observations=observations, issues=issues, exits=facts, disposition=result)
