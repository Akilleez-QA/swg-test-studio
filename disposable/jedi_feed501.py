"""Validate C500QA observer442.inc output for one authenticated command.

The operator supplies the independently verified window (Unix milliseconds),
native build, private client receipt, and stable bytes of the matching leaves.
This module neither opens a file nor treats the permit as evidence of a hit.
"""
import json
import math
import re

import jedi_hits442


NATIVE = "4b785474b73291f98bab68e6987b63dd3abb91c006884e4ed31e8062b12f7755"
_ACTIONS = {"89": r"fs_flurry_[1-7]|fs_dm_[1-7]",
            "90": r"fs_dm_cc_crit_[1-5]|fs_dm_[1-7]|fs_saber_reflect_buff"}
_FIELDS = set("invocation roll ms action direction phase success critical damage elemental "
              "hate_before hate_after listed_before listed_after tethered isolated".split())


def _need(ok):
    if not ok:
        raise ValueError("Conflicting C442J observation")


def _unique(pairs):
    obj = dict(pairs)
    _need(len(obj) == len(pairs))
    return obj


def _envelope(raw, client, start, end):
    _need(type(raw) in (str, bytes) and 0 < len(raw) <= 16384 and raw.isascii())
    try:
        data = json.loads(raw.decode("ascii") if type(raw) is bytes else raw, object_pairs_hook=_unique)
    except (ValueError, RecursionError):
        raise ValueError("Invalid C442J envelope") from None
    _need(type(data) is dict and set(data) == {"scope", "actor", "npc", "weapon", "hits"})
    _need(all(data[k] == client[k] for k in ("scope", "actor", "npc", "weapon")))
    rows = data["hits"]
    _need(type(rows) is list and rows)
    for row in rows:
        _need(type(row) is dict and set(row) == _FIELDS)
        _need(type(row["ms"]) is int and start <= row["ms"] < end)
        _need(type(row["invocation"]) is int and 0 < row["invocation"] < 1 << 63)
        _need(type(row["roll"]) is int and 0 <= row["roll"] < 1 << 31)
        _need(type(row["action"]) is str and
              re.fullmatch(r"[A-Za-z][A-Za-z0-9_]{0,95}", row["action"]))
        _need(row["tethered"] is False and row["isolated"] is None)
        for key in ("success", "critical", "listed_before", "listed_after"):
            _need(type(row[key]) is bool)
        for key in ("damage", "elemental", "hate_before", "hate_after"):
            value = row[key]
            if key.startswith("hate_") and value is None:
                continue
            _need(type(value) is int and -(1 << 63) <= value < 1 << 63 or
                  type(value) is float and math.isfinite(value))
            _need(not key.startswith("hate_") or value >= 0)
    return data


def join(client, *, ticket, build, start_ms, end_ms, hits=None, parry=None):
    """Return redacted observations without awarding a verdict or filling gaps.

    hits and parry are the unmodified private ASCII .hits.json and .parry.json
    contents (str or bytes), or None for a missing leaf. A standalone parry
    records only the incoming event. A completed Reflect already includes it.
    """
    _need(type(ticket) is str and ticket in _ACTIONS and build == NATIVE)
    _need(type(start_ms) is int and type(end_ms) is int and
          10**12 <= start_ms < end_ms < 10**13 and end_ms - start_ms <= 30000)
    base = jedi_hits442.join(client)
    action = base["command"]["action"]
    _need(re.fullmatch(_ACTIONS[ticket], action or ""))
    if hits is None and parry is None:
        return base
    _need(base["command"]["sent"] is True)
    reflect = action == "fs_saber_reflect_buff"
    _need(parry is None or reflect)
    prior = None if parry is None else _envelope(parry, client, start_ms, end_ms)
    data = prior if hits is None else _envelope(hits, client, start_ms, end_ms)
    rows = data["hits"]
    if reflect:
        incoming, *rows = rows
        _need(incoming["direction"] == "incoming" and incoming["phase"] == "parry")
        _need(prior is None or prior["hits"] == [incoming])
        if hits is None:
            return jedi_hits442.join(client, data)
        _need(rows and rows[0]["invocation"] > incoming["invocation"] and
              rows[0]["ms"] >= incoming["ms"])
        action, phase = "fs_saber_reflect", "queued"
    else:
        phase = "delayed" if action.startswith("fs_dm_cc_crit_") else "direct"
    # Only the first matched invocation, in its original defender-index order.
    # A gap can represent an unobserved roll. Never turn that gap into a miss.
    last = -1
    for row in rows:
        _need(row["direction"] == "outgoing" and row["phase"] == phase and
              row["action"] == action and row["invocation"] == rows[0]["invocation"] and
              row["roll"] > last)
        last = row["roll"]
    return jedi_hits442.join(client, data)
