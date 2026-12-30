"""Preview a single dispatch round. No input, reservations or gameplay credit."""
from __future__ import annotations

from hashlib import sha256
from pathlib import Path
import re

from .activity import MAX_ACTORS, MAX_JOBS
from .evidence import _decode, _directory, _open
from .plan import count


SCHEMA = "swg-queue-v1"
INPUT_SCHEMA = "swg-queue-v2"
MAX_BYTES = 512 * 1024
FIELDS = {"role", "surface", "eligible", "active", "ready", "blocked", "finished"}


def _check(ok, message):
    if not ok:
        raise ValueError(message)


def preview_queue(data, *, expected_sha: str, expected_run: str) -> dict:
    """Propose at most one case per available surface, skipping held work.

    Cases belong to a single role for the entire run. Each role has a fixed
    input surface, so taking one waiting role per free surface always gives
    the maximum number of concurrent starts for this snapshot.
    """
    _check(type(data) is dict and data.keys() == {"schema", "run", "sha256", "roles"}
           and data["schema"] in (SCHEMA, INPUT_SCHEMA), "Expected an swg-queue-v1 or swg-queue-v2 snapshot")
    fields = FIELDS | {"first_input_case"} if data["schema"] == INPUT_SCHEMA else FIELDS
    _check(type(expected_sha) is str and re.fullmatch("[0-9a-f]{64}", expected_sha)
           and data["sha256"] == expected_sha, "Unexpected queue build")
    _check(type(expected_run) is str and re.fullmatch("[0-9a-f]{32}", expected_run)
           and data["run"] == expected_run, "Unexpected queue run")
    rows = data["roles"]
    _check(type(rows) is list and 1 <= len(rows) <= MAX_ACTORS, "Invalid queue size")

    roles, cases, occupied, surfaces = set(), set(), set(), set()
    candidates, refill = {}, {}
    parked = 0
    totals = dict(ready=0, blocked=0, finished=0)
    for row in rows:
        _check(type(row) is dict and row.keys() == fields, "Unexpected queue role fields")
        role, active = row["role"], row["active"]
        _check(type(role) is str and re.fullmatch("[a-z0-9][a-z0-9_-]{0,31}", role)
               and role not in roles, "Invalid or duplicate queue role")
        roles.add(role)
        surface = count(row["surface"], 1, MAX_ACTORS, "Input surface")
        surfaces.add(surface)
        _check(type(row["eligible"]) is bool, "Invalid role eligibility")
        for state in totals:
            _check(type(row[state]) is list, "Expected a list of case numbers")
            totals[state] += len(row[state])
        if active is not None:
            _check(surface not in occupied, "Competing active cases on one surface")
            occupied.add(surface)
        _check(sum(totals.values()) + len(occupied) <= MAX_JOBS, "Too many queue cases")
        for group in (row["ready"], row["blocked"], row["finished"],
                      [] if active is None else [active]):
            for case in group:
                count(case, 1, 2**31 - 1, "Case")
                _check(case not in cases, "Case appears more than once")
                cases.add(case)
        first = row.get("first_input_case")
        if first is not None:
            count(first, 1, 2**31 - 1, "First input case")
            _check(first in row["finished"], "First input must refer to a finished case on this role")
        if not row["eligible"]:
            parked += len(row["ready"])
            continue
        depth = len(row["ready"])
        missing = 3 - depth - int(active is not None)
        if missing > 0:
            refill[role] = missing
        if active is None and depth:
            # A retired case can time out before receiving any test input.
            # For v1 the leading key is constant, preserving the original order.
            priority = (first is not None, len(row["finished"]), -depth, role, row["ready"][0])
            candidates.setdefault(surface, []).append(priority)

    totals["ready"] -= parked
    picks = []
    for surface in sorted(candidates.keys() - occupied):
        _, _, _, role, case = min(candidates[surface])
        picks.append({"role": role, "surface": surface, "case": case})
    return {
        "schema_version": 1, "kind": "queue_preview", "run": expected_run, "sha": expected_sha,
        "roles": len(roles), "surfaces": len(surfaces), "cases": len(cases),
        "assigned": len(occupied), "parked": parked, **totals,
        "proposals": picks, "refill": refill,
        "idle_after_proposals": len(surfaces) - len(occupied) - len(picks),
    }


def read_queue(path: Path, *, expected_sha: str, expected_run: str) -> dict:
    """Bind the preview to the exact bytes supplied by the coordinator."""
    path = Path(path)
    try:
        with _open(_directory(path.parent), path.name, MAX_BYTES) as source:
            raw = source.read(MAX_BYTES + 1)
            _check(len(raw) <= MAX_BYTES, "Oversized queue")
            data = _decode(raw)
    except (OSError, ValueError, RuntimeError, OverflowError):
        raise ValueError("Unreadable or malformed queue snapshot") from None
    report = preview_queue(data, expected_sha=expected_sha, expected_run=expected_run)
    report["snapshot_sha256"] = sha256(raw).hexdigest()
    return report
