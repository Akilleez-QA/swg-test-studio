"""Optional, anonymous logout timing for an already validated activity run."""
from collections import defaultdict
from hashlib import sha256
from pathlib import Path

from .activity import _check, _int
from .evidence import _decode, _directory, _open
from .proof import peak


MAX_BYTES = 1024 * 1024


def _overlap(submits, background, error):
    """Count each instant once on this surface, even with many pending returns."""
    events = []
    for spans, kind in ((submits, 0), (background, 1)):
        for start, stop in spans:
            if start + error < stop - error:
                events.extend(((start + error, kind, 1), (stop - error, kind, -1)))
    active = [0, 0]
    total = previous = 0
    for at, kind, change in sorted(events):
        if all(active):
            total += at - previous
        active[kind] += change
        previous = at
    return total


def _summarize(data, exits):
    clients = data["clients"]
    _check(type(exits) is list and len(exits) == len(clients), "Missing or extra drain records")
    costs = {k: {"count": 0, "ms": 0} for k in
             ("submit", "returned", "background", "timeout", "held", "clean_close", "unloaded")}

    def record(kind, duration):
        costs[kind]["count"] += 1
        costs[kind]["ms"] += duration

    last, busy = defaultdict(int), defaultdict(list)
    submits, background = defaultdict(list), defaultdict(list)
    for job in data["jobs"]:
        actor = job["actor"]
        last[actor] = max(last[actor], job["completed_ms"])
        if job["issued_ms"] is not None:
            surface = clients[actor - 1]["surface"]
            busy[surface].append((job["issued_ms"], job["completed_ms"]))

    for client, row in zip(clients, exits):
        actor, surface = client["actor"], client["surface"]
        _check(type(row) is dict and row.keys() == {"actor", "start_ms", "stop_ms", "result", "background"}
               and _int(row["actor"]) == actor, "Expected one drain record per actor in order")
        submitted, roster, closed = (client[k] for k in ("logout_ms", "roster_ms", "closed_ms"))
        earliest = max(last[actor], client["ready_ms"] or client["started_ms"])
        start = _int(row["start_ms"], earliest, submitted or closed)
        stop = _int(row["stop_ms"], submitted or start, closed)
        result = row["result"]
        _check((result == "returned" and roster == stop)
               or (roster is None and (result == "held" or
                   (result == "timeout" and submitted is not None and stop > submitted))),
               "Drain outcome conflicts with activity")
        if submitted is not None:
            record("submit", submitted - start)
            submits[surface].append((start, submitted))
        record(result, stop - (submitted or start))
        if client["clean"]:
            record("clean_close", closed - stop)
        if len(client["offline_ms"]) == 2:
            record("unloaded", client["offline_ms"][1] - closed)

        windows = row["background"]
        _check(type(windows) is list and (not windows or submitted is not None), "Unexpected background time")
        previous = submitted
        for pair in windows:
            _check(type(pair) is list and len(pair) == 2, "Invalid background window")
            left = _int(pair[0], previous, stop)
            previous = _int(pair[1], left + 1, stop)
            if roster is not None:
                record("background", previous - left)
                background[surface].append((left, previous))

    overlap = 0
    for surface, spans in submits.items():
        _check(peak(spans + busy[surface]) <= 1, "Overlapping input on one drain surface")
        overlap += _overlap(spans, background[surface], data["uncertainty_ms"])
    return {**costs, "submit_overlap_ms": overlap,
            "elapsed_ms": max(r["stop_ms"] for r in exits) - min(r["start_ms"] for r in exits),
            "unverified_unloads": len(clients) - costs["unloaded"]["count"]}


def _read_drain(path: Path, recording: bytes, data: dict) -> dict:
    path = Path(path)
    try:
        with _open(_directory(path.parent), path.name, MAX_BYTES) as source:
            raw = source.read(MAX_BYTES + 1)
            _check(len(raw) <= MAX_BYTES)
            notes = _decode(raw)
    except (OSError, ValueError, RuntimeError, OverflowError):
        raise ValueError("Unreadable or malformed drain recording") from None
    _check(notes.keys() == {"schema", "run", "sha256", "activity_sha256", "exits"}
           and notes["schema"] == "swg-drain-v1" and notes["run"] == data["run"]
           and notes["sha256"] == data["sha256"] and notes["activity_sha256"] == sha256(recording).hexdigest(),
           "Drain recording does not match this activity")
    return _summarize(data, notes["exits"])
