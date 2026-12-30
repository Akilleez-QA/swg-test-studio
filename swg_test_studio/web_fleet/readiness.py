"""Compare each actor's first direct server sighting with one complete surface read.

The trusted adapter supplies only verified actors on their original authority.
This passive timing report cannot establish eligibility or dispatch input.
"""
from __future__ import annotations

from collections import Counter
from hashlib import sha256
from pathlib import Path
from statistics import median

from .coverage import MAX_ACTORS, Tick, _check, _fields, _number, _window
from .evidence import _decode, _directory, _open


MAX_BYTES = 8 * 1024 * 1024


def _observations(ticks, clients):
    """Count a complete group only within a single call on one authority."""
    _check(type(ticks) is list and len(ticks) <= 4096, "Invalid readiness sample count")
    sizes = Counter(c["surface"] for c in clients)
    clocks, authority, first, full = {}, {}, {}, {}
    for tick in ticks:
        _fields(tick, Tick)
        process = _number(tick["process"], 1, MAX_ACTORS)
        game = _number(tick["game"])
        start, end = _window(tick["window"])
        previous, last = clocks.get(process, (0, 0))
        _check(previous <= start and last < game, "Overlapping or stale readiness sample")
        clocks[process] = end, game

        group = tick["actors"]
        _check(type(group) is list and len(group) <= len(clients), "Invalid readiness actors")
        seen, counts = set(), Counter()
        for actor in group:
            _number(actor, 1, len(clients))
            _check(actor not in seen and authority.setdefault(actor, process) == process,
                   "Repeated actor or changed readiness authority")
            seen.add(actor)
            client = clients[actor - 1]
            _check(client["ready_ms"] is not None and client["ready_ms"] <= start
                   and end <= (client["logout_ms"] or client["closed_ms"]),
                   "Readiness sample outside the actor's active window")
            first.setdefault(actor, end)
            counts[client["surface"]] += 1
        for surface, count in counts.items():
            if count == sizes[surface]:
                full.setdefault(surface, end)
    return first, full


def _summarize(data, ticks):
    """Use validated activity jobs only. Keep incomplete surfaces in the report."""
    clients = data["clients"]
    first, full = _observations(ticks, clients)
    issued, progress = {}, {}
    for job in data["jobs"]:
        actor, at = job["actor"], job["issued_ms"]
        if at is not None:
            issued[actor] = min(at, issued.get(actor, at))
        if job["proof"] is not None:
            # An advancing pair is established at the second reading.
            sample = job["proof"]["samples"][1][0]
            progress[actor] = min(sample, progress.get(actor, sample))

    leads, rows = [], []
    for client in clients:
        actor, surface = client["actor"], client["surface"]
        lead = None
        if surface in full:
            lead = full[surface] - first[actor]
            leads.append(lead)
        rows.append(dict(actor=actor, surface=surface, first_seen_ms=first.get(actor),
                         full_group_ms=full.get(surface), lead_ms=lead,
                         first_issue_ms=issued.get(actor), first_progress_ms=progress.get(actor),
                         return_held=client["roster_ms"] is None))
    return {
        "observed_actors": len(first), "complete_surfaces": len(full),
        "timed_actors": len(leads), "earlier_actors": sum(t > 2 * data["uncertainty_ms"] for t in leads),
        "median_lead_ms": median(leads) if leads else None, "max_lead_ms": max(leads, default=None),
        "observed_without_issue": len(first.keys() - issued.keys()),
        "issued_without_progress": len(issued.keys() - progress.keys()),
        "return_holds": sum(r["return_held"] for r in rows), "actors": rows,
    }


def _read_readiness(path: Path, recording: bytes, data: dict) -> dict:
    """Bind the optional observations to the same bytes reviewed by read_activity."""
    path = Path(path)
    try:
        with _open(_directory(path.parent), path.name, MAX_BYTES) as source:
            raw = source.read(MAX_BYTES + 1)
            _check(len(raw) <= MAX_BYTES)
            notes = _decode(raw)
    except (OSError, ValueError, RuntimeError, OverflowError):
        raise ValueError("Unreadable or malformed readiness recording") from None
    _check(notes.keys() == {"schema", "run", "sha256", "activity_sha256", "ticks"}
           and notes["schema"] == "swg-readiness-v1"
           and notes["run"] == data["run"] and notes["sha256"] == data["sha256"]
           and notes["activity_sha256"] == sha256(recording).hexdigest(),
           "Readiness recording does not match this activity")
    return _summarize(data, notes["ticks"])
