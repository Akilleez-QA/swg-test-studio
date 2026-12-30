"""Offline accounting for one trusted gameplay adapter, on a common clock.

The adapter freezes clients and ordered case numbers before dispatch. It records
every job, including blocked jobs and timeouts, and binds each assertion to
its own anonymous receipt digest. Only per-command in-game progress belongs
in samples. HUD frames, a click, or two nearby server reads do not suffice.

Client, Proof, Job and Activity define the exact JSON fields. Ordinals start
at one. Job.index refers to that actor's position in Client.cases, including
repeated cases. Use null for missing eligibility, input issue or assertion.
Queue age starts when the job is both ready and eligible. Time waiting for
admission, setup or deliberate pacing before eligibility does not count.

A caller pins the build and a fresh run nonce independently. This reader checks
consistency within that run. It cannot authenticate a producer, establish the
clock error bound or tell if the caller reused a nonce from an earlier run.
"""
from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass
from pathlib import Path
import re
from typing import TypedDict

from .coverage import MAX_ACTORS, MAX_DELTA, MAX_GAP_MS
from .evidence import _decode, _directory, _open
from .proof import peak


SCHEMA = "swg-activity-v1"
MAX_BYTES = 8 * 1024 * 1024
MAX_JOBS = 4096
MAX_SAMPLES = 65_536


class Client(TypedDict):
    actor: int
    surface: int
    controller: int
    cases: list[int]
    started_ms: int
    ready_ms: int | None
    logout_ms: int | None
    roster_ms: int | None
    closed_ms: int
    clean: bool
    offline_ms: list[int]


class Proof(TypedDict):
    run: str
    sha256: str
    actor: int
    surface: int
    controller: int
    index: int
    case: int
    samples: list[list[int]]
    observed_ms: int
    passed: bool
    evidence_sha256: str


class Job(TypedDict):
    actor: int
    index: int
    queued_ms: int
    eligible_ms: int | None
    issued_ms: int | None
    completed_ms: int
    proof: Proof | None


class Activity(TypedDict):
    schema: str
    run: str
    sha256: str
    target: int
    window: list[int]
    uncertainty_ms: int
    clients: list[Client]
    jobs: list[Job]


def _check(ok, message="Invalid activity evidence"):
    if not ok:
        raise ValueError(message)


def _fields(row, shape):
    _check(type(row) is dict and row.keys() == shape.__required_keys__,
           "Unknown or missing activity fields")


def _int(n, low=1, high=2**53 - 1):
    _check(type(n) is int and low <= n <= high, "Invalid activity integer or chronology")
    return n


def _digest(s):
    _check(type(s) is str and re.fullmatch("[0-9a-f]{64}", s), "Invalid activity digest")
    return s


def _lifecycle(client, i, start, end):
    _fields(client, Client)
    _check(_int(client["actor"]) == i, "Expected consecutive actor ordinals")
    for key in ("surface", "controller"):
        _int(client[key], 1, MAX_ACTORS)
    cases = client["cases"]
    _check(type(cases) is list and 1 <= len(cases) <= MAX_JOBS)
    for case in cases:
        _int(case, 1, 2**31 - 1)
    begun = _int(client["started_ms"], start, end)
    closed = _int(client["closed_ms"], begun + 1, end)
    ready, logout, roster = (client[k] for k in ("ready_ms", "logout_ms", "roster_ms"))
    if ready is not None:
        _int(ready, begun, closed - 1)
    if logout is not None:
        _check(ready is not None)
        _int(logout, ready + 1, closed)
    if roster is not None:
        _check(logout is not None)
        _int(roster, logout + 1, closed)
    offline = client["offline_ms"]
    _check(type(client["clean"]) is bool and type(offline) is list and len(offline) <= 2)
    previous = closed
    for t in offline:
        previous = _int(t, previous + 1, end)
    return client["clean"] and roster is not None and len(offline) == 2


@dataclass(frozen=True)
class _Attempt:
    actor: int
    case: int
    status: str
    clean: bool
    wait: int | None
    service: int
    action: tuple[int, int] | None


def _action(proof, client, index, case, data, issued, completed, seen):
    _fields(proof, Proof)
    _check(proof["run"] == data["run"] and proof["sha256"] == data["sha256"],
           "Receipt belongs to another run or build")
    for k in ("actor", "surface", "controller"):
        _check(_int(proof[k]) == client[k], "Wrong actor or input owner")
    _check(_int(proof["index"]) == index and _int(proof["case"]) == case,
           "Receipt does not match the planned job")
    digest = _digest(proof["evidence_sha256"])
    _check(digest != data["sha256"] and digest not in seen, "Reused activity evidence")
    seen.add(digest)
    _check(type(proof["passed"]) is bool)
    observed = _int(proof["observed_ms"], issued + 1, completed)
    samples = proof["samples"]
    _check(type(samples) is list and 2 <= len(samples) <= MAX_SAMPLES)
    # The first and last progress readings bound *execution*. Input routing
    # before the first and assertion latency after the last stay out of it.
    prior = None
    for pair in samples:
        _check(type(pair) is list and len(pair) == 2)
        at, value = _int(pair[0], issued, observed), _int(pair[1], 0)
        if prior is not None:
            _check(0 < at - prior[0] <= MAX_GAP_MS and 0 < value - prior[1] <= MAX_DELTA,
                   "Missing fresh, advancing command progress")
        prior = pair
    return samples[0][0], samples[-1][0]


def _timeline(data, cleaned):
    """A job holds one actor and its input surface from issue until completion."""
    jobs, clients = data["jobs"], data["clients"]
    plan = {(c["actor"], i): case for c in clients for i, case in enumerate(c["cases"], 1)}
    _check(type(jobs) is list and len(jobs) == len(plan), "Missing or extra planned jobs")
    by_job = {}
    for job in jobs:
        _fields(job, Job)
        key = (_int(job["actor"]), _int(job["index"]))
        _check(key in plan and key not in by_job, "Duplicate or unplanned job")
        by_job[key] = job

    attempts, evidence, previous = [], set(), {}
    events = defaultdict(list)
    samples = 0
    for (actor, index), case in plan.items():
        client, row = clients[actor - 1], by_job[actor, index]
        ready, surface = client["ready_ms"], client["surface"]
        limit = client["logout_ms"] or client["closed_ms"]
        queued = _int(row["queued_ms"], data["window"][0], limit)
        completed = _int(row["completed_ms"], max(queued, previous.get(actor, 0)), limit)
        eligible, issued = row["eligible_ms"], row["issued_ms"]
        wait, service, action = None, 0, None
        if eligible is not None:
            _check(ready is not None)
            _int(eligible, max(queued, ready, previous.get(actor, 0)), completed)
        if issued is not None:
            _check(eligible is not None, "Issued to an ineligible actor")
            _int(issued, eligible, completed - 1)
            service = completed - issued
            events[surface].extend(((issued, 0, 1), (completed, 0, -1)))
        if eligible is not None:
            stop = completed if issued is None else issued
            wait = stop - eligible
            if wait:
                events[surface].extend(((eligible, 1, 0), (stop, -1, 0)))
        proof = row["proof"]
        if proof is None:
            status = "blocked" if issued is None else "unverified"
        else:
            _check(issued is not None, "Outcome without a dispatch")
            action = _action(proof, client, index, case, data, issued, completed, evidence)
            samples += len(proof["samples"])
            _check(samples <= MAX_SAMPLES)
            status = "passed" if proof["passed"] else "failed"
        previous[actor] = completed
        attempts.append(_Attempt(actor, case, status, cleaned[actor], wait, service, action))
    return attempts, events


def _free_wait(events):
    """Count one waiting millisecond per free surface, regardless of queue depth."""
    total = 0
    for changes in events.values():
        waiting = busy = previous = 0
        for at, queued, running in sorted(changes):
            if waiting and not busy:
                total += at - previous
            waiting += queued
            busy += running
            _check(busy <= 1, "Overlapping assignments on one input surface")
            previous = at
    return total


def _witness(attempts, error):
    # Shrink both ends to count only overlap that survives clock uncertainty.
    events = []
    for a in attempts:
        if a.action:
            left, right = a.action[0] + error, a.action[1] - error
            if left < right:
                events.extend(((left, a.actor), (right, -a.actor)))
    active, members, window = set(), [], []
    previous = 0
    for at, change in sorted(events):
        if len(active) > len(members) and previous < at:
            members, window = sorted(active), [previous, at]
        if change < 0:
            active.remove(-change)
        else:
            active.add(change)
        previous = at
    return members, window


def _metrics(attempts, elapsed, error):
    waits = sorted(a.wait for a in attempts if a.wait is not None)
    passed = sum(a.status == "passed" for a in attempts)
    failed = sum(a.status == "failed" for a in attempts)
    useful = sum(a.status == "passed" and a.clean for a in attempts)
    # Retrying a case does not create a new outcome or erase a failure.
    qualified = {(a.actor, a.case) for a in attempts if a.clean and a.action}
    problems = {(a.actor, a.case) for a in attempts if a.status != "passed"}
    durations = sum(a.action[1] - a.action[0] for a in attempts if a.action)
    return {
        "jobs": len(attempts), "passed_jobs": passed, "failed_jobs": failed,
        "blocked_jobs": sum(a.status == "blocked" for a in attempts),
        "unverified_jobs": sum(a.status == "unverified" for a in attempts),
        "verified_jobs": passed + failed, "useful_jobs": useful,
        "qualified_outcomes": len(qualified), "passed_outcomes": len(qualified - problems),
        "qualified_per_minute": round(len(qualified) * 60_000 / elapsed, 3),
        "eligible_jobs": len(waits), "eligible_wait_ms": sum(waits),
        "p95_wait_ms": waits[(95 * len(waits) - 1) // 100] if waits else None,
        "service_ms": sum(a.service for a in attempts), "action_ms": durations,
        "action_ms_per_job": round(durations / len(attempts), 3),
        "peak_actions": peak((a.action[0] + error, a.action[1] - error)
                             for a in attempts if a.action),
    }


def summarize_activity(data: Activity, *, expected_sha: str, expected_run: str) -> dict:
    """Review one closed cohort. All intervals use half-open milliseconds.

    A failed assertion with verified execution counts as a test. The primary
    rate counts distinct actor-case outcomes after cleanup. A passed outcome
    requires every attempt for the pair to pass. Every planned job stays in
    the per-case denominator. Elapsed time includes startup and cleanup.
    """
    _fields(data, Activity)
    _check(data["schema"] == SCHEMA and _digest(expected_sha) == data["sha256"],
           "Unexpected activity schema or build")
    _check(type(expected_run) is str and re.fullmatch("[0-9a-f]{32}", expected_run)
           and data["run"] == expected_run, "Unexpected activity run")
    window = data["window"]
    _check(type(window) is list and len(window) == 2)
    start, end = map(_int, window)
    _check(start < end)
    elapsed = end - start
    error = _int(data["uncertainty_ms"], 0, elapsed)
    clients = data["clients"]
    _check(type(clients) is list and 1 <= len(clients) <= MAX_ACTORS)
    target = _int(data["target"], 1, len(clients))
    owners, cleaned = {}, {}
    planned = 0
    for i, client in enumerate(clients, 1):
        cleaned[i] = _lifecycle(client, i, start, end)
        planned += len(client["cases"])
        _check(planned <= MAX_JOBS)
        _check(owners.setdefault(client["surface"], client["controller"]) == client["controller"],
               "Competing controllers on one input surface")
    attempts, events = _timeline(data, cleaned)
    free_wait = _free_wait(events)
    members, interval = _witness(attempts, error)
    by_actor, by_case = defaultdict(list), defaultdict(list)
    for attempt in attempts:
        by_actor[attempt.actor].append(attempt)
        by_case[attempt.case].append(attempt)
    actors = []
    for c in clients:
        actor = c["actor"]
        costs = _metrics(by_actor[actor], elapsed, error)
        ready = c["ready_ms"]
        available = (c["logout_ms"] or c["closed_ms"]) - ready if ready is not None else 0
        actors.append({
            "actor": actor, "surface": c["surface"], "clean": cleaned[actor],
            "load_ms": (ready or c["closed_ms"]) - c["started_ms"],
            "ready_duration_ms": available,
            "idle_ms": available - costs["eligible_wait_ms"] - costs["service_ms"],
            **costs,
        })
    valid = sum(a["useful_jobs"] == a["jobs"] for a in actors)
    return {
        "schema_version": 1, "kind": "activity", "sha": expected_sha,
        "target": target, "total": len(clients), "surfaces": len(owners),
        "ready_actors": sum(c["ready_ms"] is not None for c in clients),
        "executed_actors": sum(a["verified_jobs"] > 0 for a in actors),
        "valid": valid, "invalid": len(clients) - valid,
        "passed": valid == len(clients) and len(members) >= target,
        "cleanup_ok": all(cleaned.values()), "elapsed_ms": elapsed,
        "uncertainty_ms": error, "free_surface_wait_ms": free_wait,
        "peak_actors": members, "peak_window_ms": interval,
        **_metrics(attempts, elapsed, error),
        "actors": actors,
        "cases": [{"case": case, **_metrics(group, elapsed, error)}
                  for case, group in sorted(by_case.items())],
    }


def read_activity(path: Path, *, expected_sha: str, expected_run: str,
                  readiness: Path | None = None, drain: Path | None = None) -> dict:
    """Read one bounded local JSON recording, omitting private data from errors."""
    path = Path(path)
    try:
        with _open(_directory(path.parent), path.name, MAX_BYTES) as source:
            raw = source.read(MAX_BYTES + 1)
            _check(len(raw) <= MAX_BYTES)
            data = _decode(raw)
    except (OSError, ValueError, RuntimeError, OverflowError):
        raise ValueError("Unreadable or malformed activity recording") from None
    result = summarize_activity(data, expected_sha=expected_sha, expected_run=expected_run)
    if readiness is not None:
        from .readiness import _read_readiness
        result["readiness"] = _read_readiness(readiness, raw, data)
    if drain is not None:
        from .drain import _read_drain
        result["drain"] = _read_drain(drain, raw, data)
    return result
