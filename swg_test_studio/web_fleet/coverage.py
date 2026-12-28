"""Offline comparison of sampled residence and measured foreground turns.

One surface can present only one actor at a time. Separate server calls and
separate focus visits are never combined into a simultaneous observation.
"""
from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
import re
from typing import Literal, TypedDict

from .evidence import _decode, _directory, _open
from .reports import publish_fleet


SCHEMA = "swg-coverage-v1"
MAX_BYTES = 8 * 1024 * 1024
MAX_GAP_MS = 6000
MAX_ACTORS = 128
MAX_VISITS = 65_536
MAX_SAMPLES = 32_768
MAX_DELTA = 1_000_000
GOALS = ("selected", "round_robin", "simultaneous")


class Client(TypedDict):
    actor: int
    surface: int
    ready_ms: int
    logout_ms: int
    roster_ms: int
    closed_ms: int
    clean: bool
    offline_ms: list[int]


class Tick(TypedDict):
    process: int
    game: int
    window: list[int]
    actors: list[int]


class Visit(TypedDict):
    actor: int
    window: list[int]
    samples: list[list[int]]


class Coverage(TypedDict):
    schema: str
    sha256: str
    goal: Literal["selected", "round_robin", "simultaneous"]
    clients: list[Client]
    ticks: list[Tick]
    visits: list[Visit]


def _check(ok, message="Invalid coverage evidence"):
    if not ok:
        raise ValueError(message)


def _fields(row, shape):
    _check(isinstance(row, dict) and row.keys() == shape.__required_keys__,
           "Unknown or missing coverage fields")


def _number(value, minimum=1, maximum=2**53-1):
    _check(type(value) is int and minimum <= value <= maximum, "Invalid coverage integer")
    return value


def _window(pair):
    _check(isinstance(pair, list) and len(pair) == 2)
    start, end = map(_number, pair)
    _check(start < end, "Invalid coverage time window")
    return start, end


@dataclass
class _Actor:
    surface: int
    clean: bool
    visits: int = 0
    productive: int = 0
    returns: int = 0
    progress_ms: int = 0
    increments: int = 0


def _actor(client, index):
    _fields(client, Client)
    _check(_number(client["actor"]) == index, "Expected distinct consecutive actor numbers")
    _number(client["surface"], 1, MAX_ACTORS)
    ready, logout, roster, closed = map(_number, (client["ready_ms"], client["logout_ms"],
                                                  client["roster_ms"], client["closed_ms"]))
    _check(ready < logout < roster <= closed, "Inconsistent client lifecycle")
    offline = client["offline_ms"]
    _check(type(client["clean"]) is bool and isinstance(offline, list) and len(offline) <= 2)
    for time in offline:
        _check(_number(time) > closed, "Offline checks must advance after closure")
        closed = time
    return _Actor(client["surface"], client["clean"] and len(offline) == 2)


def _measure(visit, actor, client, start, end):
    """Fresh counter baseline for each turn. Never count time out of focus."""
    _check(client["ready_ms"] <= start < end <= client["logout_ms"],
           "Foreground turn falls outside the client's active lifecycle")
    samples = visit["samples"]
    _check(isinstance(samples, list) and len(samples) <= MAX_SAMPLES)
    previous = count = None
    spans = []
    for sample in samples:
        _check(isinstance(sample, list) and len(sample) == 2)
        at, value = _number(sample[0]), _number(sample[1], 0)
        _check(start <= at <= end, "Sample outside a foreground turn")
        if previous is not None:
            delta = value - count
            _check(previous < at and 0 <= delta <= MAX_DELTA, "Clock or foreground counter reset")
            if delta and at - previous <= MAX_GAP_MS:
                actor.progress_ms += at - previous
                actor.increments += delta
                if spans and spans[-1][1] == previous:
                    spans[-1] = (spans[-1][0], at)
                else:
                    spans.append((previous, at))
        previous, count = at, value
    return spans


def _turns(visits, actors, clients):
    rows = []
    for visit in visits:
        _fields(visit, Visit)
        start, end = _window(visit["window"])
        number = _number(visit["actor"], 1, len(actors))
        rows.append((start, end, number, visit))
    occupied, last_productive = {}, {}
    events = []
    for start, end, number, visit in sorted(rows, key=lambda row: row[:3]):
        actor = actors[number]
        surface = actor.surface
        _check(start >= occupied.get(surface, 0), "Overlapping turns on a single rendering surface")
        occupied[surface] = end
        actor.visits += 1
        intervals = _measure(visit, actor, clients[number - 1], start, end)
        if intervals:
            # Splitting a single selection into many records cannot simulate a return.
            if actor.productive and last_productive[surface] != number:
                actor.returns += 1
            last_productive[surface] = number
            actor.productive += 1
            for left, right in intervals:
                events.extend(((left, number), (right, -number)))
    # Negative IDs end first at a shared boundary. Keep an interval with the
    # same actors throughout, rather than joining equal peaks across handoffs.
    active, members = set(), []
    previous = 0
    window = []
    for at, change in sorted(events):
        if (active and at > previous and
                (len(active) > len(members) or len(active) == len(members)
                 and at - previous > window[1] - window[0])):
            members, window = sorted(active), [previous, at]
        if change < 0:
            active.remove(-change)
        else:
            active.add(change)
        previous = at
    focus = (min(x[0] for x in rows), max(x[1] for x in rows)) if rows else None
    return focus, members, window


def _residence(ticks, clients, focus):
    """Use the nearest complete reads on both sides. Never pool authorities."""
    streams = {}
    for tick in ticks:
        _fields(tick, Tick)
        process = _number(tick["process"], 1, MAX_ACTORS)
        game = _number(tick["game"])
        start, end = _window(tick["window"])
        group = tick["actors"]
        _check(isinstance(group, list) and len(group) <= len(clients))
        listed, ready = set(), set()
        for number in group:
            _number(number, 1, len(clients))
            _check(number not in listed, "Duplicate actor in one server read")
            listed.add(number)
            source = clients[number - 1]
            offline = source["offline_ms"]
            _check(not offline or end <= offline[0], "Server presence conflicts with offline evidence")
            if source["ready_ms"] <= start and end <= source["logout_ms"]:
                ready.add(number)
        stream = streams.setdefault(process, [])
        _check(not stream or (stream[-1][1] <= start and stream[-1][2] <= game),
               "Unordered server reads")
        stream.append((start, end, game, ready))
    best, windows = set(), []
    if focus:
        for process in sorted(streams):
            stream = streams[process]
            left = next((i for i in reversed(range(len(stream))) if stream[i][1] <= focus[0]), None)
            right = next((i for i, t in enumerate(stream) if t[0] >= focus[1]), None)
            if left is None or right is None or stream[left][2] >= stream[right][2]:
                continue
            common = set(stream[left][3])
            for _, _, _, present in stream[left+1:right+1]:
                common &= present
            if len(common) > len(best):
                best = common
                windows = [list(stream[left][:2]), list(stream[right][:2])]
    return best, windows


def summarize_coverage(data: Coverage, *, expected_sha: str | None = None) -> dict:
    """Review one trusted recording. Raw counts never become login or world verdicts."""
    _fields(data, Coverage)
    digest, goal = data["sha256"], data["goal"]
    _check(data["schema"] == SCHEMA and isinstance(digest, str) and re.fullmatch("[0-9a-f]{64}", digest),
           "Expected a coverage v1 recording and full build digest")
    _check(expected_sha is None or expected_sha == digest, "Unexpected coverage build SHA-256")
    _check(goal in GOALS, "Invalid coverage goal")
    clients, ticks, visits = data["clients"], data["ticks"], data["visits"]
    _check(isinstance(clients, list) and 1 <= len(clients) <= MAX_ACTORS)
    _check(isinstance(visits, list) and len(visits) <= MAX_VISITS)
    _check(isinstance(ticks, list) and len(ticks) <= 4096)
    actors = {i: _actor(c, i) for i, c in enumerate(clients, 1)}
    focus, peak, interval = _turns(visits, actors, clients)
    residents, windows = _residence(ticks, clients, focus)
    return _summary(digest, goal, actors, residents, windows, focus, peak, interval)


def _summary(digest, goal, actors, residents, windows, focus, peak, interval):
    """Derive all aggregate counts, actor issues and verdicts in one place."""
    targeted = {i for i, a in actors.items() if a.visits}
    advanced = {i for i, a in actors.items() if a.productive}
    returned = {i for i, a in actors.items() if a.returns}
    cleaned = {i for i, a in actors.items() if a.clean}
    any_verified = bool(residents & advanced & cleaned)
    results = []
    for i, actor in actors.items():
        issue = ""
        if not actor.clean:
            issue = "Missing clean shutdown or two post-exit offline checks"
        elif i not in residents:
            issue = "Missing paired server presence around the focus sequence"
        elif goal == "selected" and not any_verified:
            issue = "No verified foreground visit"
        elif not actor.productive and (goal != "selected" or actor.visits):
            issue = "No advancing foreground visit"
        elif goal == "round_robin" and not actor.returns:
            issue = "No productive return after another view advanced on this surface"
        results.append({"actor": i, "surface": actor.surface, "resident": i in residents,
                        "clean": actor.clean, "visits": actor.visits, "productive": actor.productive,
                        "returns": actor.returns, "progress_ms": actor.progress_ms,
                        "increments": actor.increments, "valid": not issue, "issue": issue})
    total = len(actors)
    valid = sum(r["valid"] for r in results)
    passed = valid == total and (goal != "simultaneous" or len(peak) == total)
    return {
        "schema_version": 1, "kind": "coverage", "id": "view_coverage", "cohorts": 1,
        "sha": digest, "goal": goal, "total": total, "valid": valid, "invalid": total - valid,
        "passed": passed, "cleanup_ok": len(cleaned) == total,
        "surfaces": len({a.surface for a in actors.values()}),
        "trusted_checks": 2 if passed else 0,
        "sampled_residents": len(residents), "residence_windows_ms": windows,
        "focus_window_ms": list(focus) if focus else [], "advanced_actors": len(advanced),
        "returned_actors": len(returned), "peak_foreground": len(peak),
        "peak_actors": peak, "peak_window_ms": interval,
        "never_selected": sorted(actors.keys() - targeted),
        "never_advanced": sorted(actors.keys() - advanced),
        "never_returned": sorted(actors.keys() - returned), "actors": results,
    }


def _same(actual, expected):
    """Compare the closed JSON shape without treating true, 1 and 1.0 as equal."""
    if type(actual) is not type(expected):
        return False
    if isinstance(expected, dict):
        return actual.keys() == expected.keys() and all(_same(actual[k], v) for k, v in expected.items())
    if isinstance(expected, list):
        return len(actual) == len(expected) and all(_same(a, b) for a, b in zip(actual, expected))
    return actual == expected


def _saved_actor(row, index):
    _check(type(row) is dict and _number(row.get("actor")) == index)
    _check(type(row.get("resident")) is bool and type(row.get("clean")) is bool)
    surface = _number(row.get("surface"), 1, MAX_ACTORS)
    visits = _number(row.get("visits"), 0, MAX_VISITS)
    productive = _number(row.get("productive"), 0, visits)
    returns = _number(row.get("returns"), 0, max(0, productive - 1))
    # Every productive visit contains at least one positive counter delta.
    pairs = productive * (MAX_SAMPLES - 1)
    progress = _number(row.get("progress_ms"), productive, pairs * MAX_GAP_MS)
    increments = _number(row.get("increments"), productive, pairs * MAX_DELTA)
    _check(progress <= increments * MAX_GAP_MS and increments <= progress * MAX_DELTA)
    return _Actor(surface, row["clean"], visits, productive, returns, progress, increments)


def _check_schedule(actors, span, peak, interval):
    """Check necessary bounds recoverable without the raw turns."""
    by_surface = {}
    for actor in actors.values():
        by_surface.setdefault(actor.surface, []).append(actor)
    for group in by_surface.values():
        # Even an unproductive visit occupies a positive, exclusive interval.
        _check(sum(a.progress_ms + a.visits - a.productive for a in group) <= span)
        # Each productive return starts a new run of that actor. Its other
        # runs must be separated by runs of other actors on this surface.
        runs = [1 + a.returns for a in group if a.productive]
        _check(2 * max(runs, default=0) <= 1 + sum(runs))
    _check(type(peak) is list and len(peak) <= len(by_surface))
    members = [actors[_number(i, 1, len(actors))] for i in peak]
    _check(peak == sorted(peak) and len({a.surface for a in members}) == len(peak))
    _check(sum(a.progress_ms for a in actors.values()) <= len(peak) * span)
    if peak:
        left, right = _window(interval)
        _check(all(a.productive and a.progress_ms >= right - left + a.productive - 1
                   for a in members))
    else:
        _check(interval == [])


def _validated_summary(summary: dict) -> dict:
    """Validate and rebuild in the original writer's field order for log comparison."""
    _check(type(summary) is dict)
    digest, goal = summary.get("sha"), summary.get("goal")
    _check(type(digest) is str and re.fullmatch("[0-9a-f]{64}", digest))
    _check(type(goal) is str and goal in GOALS)
    rows = summary.get("actors")
    _check(type(rows) is list and 1 <= len(rows) <= MAX_ACTORS)
    actors = {i: _saved_actor(row, i) for i, row in enumerate(rows, 1)}
    residents = {i for i, row in enumerate(rows, 1) if row["resident"]}
    visits = sum(a.visits for a in actors.values())
    _check(visits <= MAX_VISITS)
    focus, windows = summary.get("focus_window_ms"), summary.get("residence_windows_ms")
    peak, interval = summary.get("peak_actors"), summary.get("peak_window_ms")
    if visits:
        start, end = _window(focus)
    else:
        _check(focus == [] and not residents)
        start = end = 0
    if residents:
        _check(type(windows) is list and len(windows) == 2)
        _check(_window(windows[0])[1] <= start and end <= _window(windows[1])[0])
    else:
        _check(windows == [])
    _check_schedule(actors, end - start, peak, interval)
    if peak:
        _check(start <= interval[0] and interval[1] <= end)
    expected = _summary(digest, goal, actors, residents, windows, focus, peak, interval)
    _check(_same(summary, expected), "Inconsistent saved coverage report")
    return expected


def validate_coverage_summary(summary: dict) -> None:
    """Reject inconsistent or unrecognized saved reports, including altered verdicts.

    This checks what survives aggregation. Verifying the original observations,
    exact peak and actor sequence requires the trusted recording.
    """
    _validated_summary(summary)


def coverage_cases(summary: dict) -> list[dict]:
    """Validate a coverage summary and recreate its ordered Studio cases, including logs."""
    summary = _validated_summary(summary)
    cases = []
    for row in summary["actors"]:
        details = [f"{key} = {value}" for key, value in row.items()]
        cases.append({"id": f"actor_{row['actor']:03d}", "passed": row["valid"],
                      "error": row["issue"], "log": "\n".join(details) + "\n"})
    passed = summary["passed"]
    counts = ("goal", "sampled_residents", "advanced_actors", "returned_actors",
              "peak_foreground", "trusted_checks")
    error = "" if passed else "The cohort did not satisfy the requested coverage goal"
    cases.append({"id": "coverage_goal", "passed": passed, "error": error,
                  "log": "".join(f"{key} = {summary[key]}\n" for key in counts)})
    return cases


def import_coverage(path: Path, root: Path, *, expected_sha: str | None = None) -> dict:
    """Write a relocatable Studio report without launching clients or reading host bindings."""
    path = Path(path)
    try:
        with _open(_directory(path.parent), path.name, MAX_BYTES) as source:
            raw = source.read(MAX_BYTES + 1)
            _check(len(raw) <= MAX_BYTES)
            data = _decode(raw)
    except (OSError, ValueError, RecursionError, OverflowError):
        raise ValueError("Unreadable or malformed coverage file") from None
    summary = summarize_coverage(data, expected_sha=expected_sha)
    rows = [{"id": "coverage_cohort", "suite": summary["id"], "passed": summary["passed"],
             "cases": coverage_cases(summary)}]
    publish_fleet(Path(root), rows, summary, max_workers=1)
    return summary
