"""Offline review of anonymous in-world evidence. No client or account operations."""
from __future__ import annotations

from bisect import bisect_right
from pathlib import Path
import re
from typing import TypedDict

from .evidence import _decode, _directory, _open
from .proof import peak
from .reports import publish_fleet


SCHEMA = "swg-world-v1"
MAX_BYTES = 8 * 1024 * 1024
MAX_GAP_MS = 6000


class Client(TypedDict):
    actor: int
    samples: list[list[int]]
    hud: list[int]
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


class WorldEvidence(TypedDict):
    schema: str
    sha256: str
    clients: list[Client]
    ticks: list[Tick]


def _require(ok, reason="Invalid world evidence"):
    if not ok:
        raise ValueError(reason)


def _shape(row, schema):
    _require(isinstance(row, dict) and row.keys() == schema.__required_keys__,
             "Unknown or missing world evidence fields")


def _integer(value, low=1, high=2**53 - 1):
    _require(type(value) is int and low <= value <= high, "Invalid world evidence integer")
    return value


def _window(pair):
    _require(isinstance(pair, list) and len(pair) == 2)
    a, b = map(_integer, pair)
    _require(a < b, "Invalid observation window")
    return a, b


def _progress(client, index):
    _shape(client, Client)
    _require(_integer(client["actor"]) == index, "Actors must be distinct consecutive ordinals")
    first, last = _window(client["hud"])
    logout, roster, closed = (_integer(client[k]) for k in ("logout_ms", "roster_ms", "closed_ms"))
    _require(last <= logout < roster <= closed, "Inconsistent HUD, logout or roster chronology")
    offline = client["offline_ms"]
    _require(type(client["clean"]) is bool and isinstance(offline, list) and len(offline) <= 2)
    previous = closed
    for at in offline:
        _require(_integer(at) > previous, "Offline checks must follow closure and advance")
        previous = at
    samples = client["samples"]
    _require(isinstance(samples, list) and 2 <= len(samples) <= 32_768)
    spans = []
    at = count = None
    for pair in samples:
        _require(isinstance(pair, list) and len(pair) == 2)
        now, current = _integer(pair[0]), _integer(pair[1], 0)
        _require(now <= closed, "Samples cannot follow client closure")
        if at is not None:
            _require(now > at and 0 <= current - count <= 1_000_000, "Clock or loop counter reset")
            if first <= at < now <= last and now - at <= MAX_GAP_MS and current > count:
                if spans and spans[-1][1] == at:
                    spans[-1] = (spans[-1][0], now)
                else:
                    spans.append((at, now))
        at, count = now, current
    return spans, client["clean"] and len(offline) == 2


def _review(data: WorldEvidence, expected_sha):
    _shape(data, WorldEvidence)
    digest = data["sha256"]
    _require(data["schema"] == SCHEMA and isinstance(digest, str)
             and re.fullmatch("[0-9a-f]{64}", digest), "Invalid world schema or build")
    _require(expected_sha is None or expected_sha == digest, "Unexpected world build SHA-256")
    clients, ticks = data["clients"], data["ticks"]
    _require(isinstance(clients, list) and 1 <= len(clients) <= 128)
    _require(isinstance(ticks, list) and len(ticks) <= 600)
    n = len(clients)
    spans, cleaned = zip(*(_progress(c, i) for i, c in enumerate(clients, 1)))
    clean = sum(1 << i for i, ok in enumerate(cleaned) if ok)
    # Never union separate server calls. A bit is credited only if the entire
    # observation fits inside that actor's advancing HUD sample interval.
    history = {}
    observed = eligible = high = 0
    witness = []
    for tick in ticks:
        _shape(tick, Tick)
        process = _integer(tick["process"], 1, 128)
        game = _integer(tick["game"])
        a, b = _window(tick["window"])
        group = tick["actors"]
        _require(isinstance(group, list) and 1 <= len(group) <= n)
        listed = covered = 0
        for actor in group:
            index = _integer(actor, 1, n) - 1
            bit = 1 << index
            _require(not listed & bit, "Duplicate actor in an observation")
            listed |= bit
            # A later active observation breaks the pair of clean sweeps even
            # when it falls outside the HUD intervals used for peak counting.
            offline = clients[index]["offline_ms"]
            _require(not offline or b <= offline[0],
                     "Server presence conflicts with an offline confirmation")
            windows = spans[index]
            j = bisect_right(windows, a, key=lambda interval: interval[0]) - 1
            if j >= 0 and b <= windows[j][1]:
                covered |= bit
        prior = history.setdefault(process, [])
        if prior:
            previous = prior[-1]
            _require(previous[1] <= a and previous[2] <= game, "Reordered server observations")
        observed |= covered
        for start, end, previous_game, mask in prior:
            if game <= previous_game or a <= end:
                continue
            verified = covered & mask & clean
            eligible |= verified
            if verified.bit_count() > high:
                high = verified.bit_count()
                witness = [[start, end], [a, b]]
        prior.append((a, b, game, covered))
    valid = eligible.bit_count()
    summary = {
        "schema_version": 1, "kind": "world", "id": "world_evidence", "cohorts": 1,
        "sha": digest, "total": n,
        "valid": valid, "invalid": n - valid, "cleanup_ok": all(cleaned),
        "peak_clients": peak(s for group in spans for s in group),
        "peak_world": high, "witness_ms": witness, "passed": high == n,
    }
    errors = []
    for i in range(n):
        if not cleaned[i]:
            errors.append("Missing clean client shutdown or two post-exit offline checks")
        elif not spans[i]:
            errors.append("No advancing HUD samples")
        elif not observed & (1 << i):
            errors.append("No server observation inside an advancing HUD interval")
        elif not eligible & (1 << i):
            errors.append("Missing a second observation on the same advancing server clock")
        else:
            errors.append("")
    return summary, errors


def summarize_world(data: WorldEvidence, *, expected_sha: str | None = None) -> dict:
    """Require the same group twice on one authority. No duration between reads is inferred."""
    return _review(data, expected_sha)[0]


def import_world(path: Path, root: Path, *, expected_sha: str | None = None) -> dict:
    """Validate one sanitized cohort and write a new, portable Studio batch."""
    path = Path(path)
    try:
        with _open(_directory(path.parent), path.name, MAX_BYTES) as source:
            raw = source.read(MAX_BYTES + 1)
            _require(len(raw) <= MAX_BYTES)
            data = _decode(raw)
    except (OSError, ValueError, RecursionError, OverflowError):
        raise ValueError("Unreadable or malformed world evidence file") from None
    summary, errors = _review(data, expected_sha)
    cases = [{"id": f"actor_{i:03d}", "passed": not error, "error": error}
             for i, error in enumerate(errors, 1)]
    cases.append({"id": "joint_observations", "passed": summary["passed"],
                  "error": "" if summary["passed"] else "Entire cohort not verified together twice"})
    rows = [{"id": "world_cohort", "suite": summary["id"],
             "passed": summary["passed"], "cases": cases}]
    publish_fleet(Path(root), rows, summary, max_workers=1)
    return summary
