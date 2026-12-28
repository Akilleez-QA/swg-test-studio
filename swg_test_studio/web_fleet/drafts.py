"""Check recorded chat input against a separate frozen plan, without dispatch.

The trusted adapter observes the selected actor and the actual visible draft.
It counts unexpected side effects across each whole attempt, including gaps
between frames. This checks consistency, not authenticity or gameplay success.
"""
from __future__ import annotations

from collections import Counter
from hashlib import sha256
from pathlib import Path
import re

from .activity import MAX_JOBS
from .coverage import MAX_ACTORS, MAX_DELTA, MAX_GAP_MS
from .evidence import _decode, _directory, _open
from .plan import count


EMPTY = sha256(b"").hexdigest()
PHASES = ("before", "ready", "typed", "effect", "clear")
MAX_BYTES = 8 * 1024 * 1024
MAX_INT = 2**53 - 1
OWNER = ("actor", "surface", "controller")
FRAME = {"phase", "ms", "frame", "selected", "surface", "controller", "chat",
         "draft_sha256", "submits", "effects", "panel_changes", "item_actions"}


def _check(ok, message="Invalid draft recording"):
    if not ok:
        raise ValueError(message)


def _fields(row, names):
    _check(type(row) is dict and row.keys() == names, "Unexpected or missing draft fields")


def _digest(value):
    _check(type(value) is str and re.fullmatch("[0-9a-f]{64}", value), "Invalid draft digest")


def _read(path, schema, field, run, build):
    try:
        path = Path(path)
        with _open(_directory(path.parent), path.name, MAX_BYTES) as stream:
            raw = stream.read(MAX_BYTES + 1)
            _check(len(raw) <= MAX_BYTES)
            data = _decode(raw)
    except (OSError, ValueError, RuntimeError, OverflowError):
        raise ValueError("Unreadable or malformed draft file") from None
    _fields(data, {"schema", "run", "sha256", field})
    _check(data["schema"] == schema and data["run"] == run and data["sha256"] == build,
           "Unexpected draft schema, run or build")
    rows = data[field]
    _check(type(rows) is list and 1 <= len(rows) <= MAX_JOBS)
    return rows


def _case(row):
    return count(row["case"], 1, 2**31 - 1, "Case")


def _review(frames, job):
    _check(type(frames) is list and len(frames) <= len(PHASES))
    reason = None
    previous = None
    for phase, row in zip(PHASES, frames):
        _fields(row, FRAME)
        _check(row["phase"] == phase, "Unexpected draft phase")
        for k in ("frame", "ms"):
            count(row[k], 1, MAX_INT, "Frame or time")
        for k in ("selected", "surface", "controller"):
            count(row[k], 0, MAX_ACTORS, "Input owner")
        for k in ("submits", "effects", "panel_changes", "item_actions"):
            count(row[k], 0, MAX_INT, "Action count")
            _check(previous is None or row[k] >= previous[k], "Regressing action count")
        _check(type(row["chat"]) is bool)
        if row["draft_sha256"] is not None:
            _digest(row["draft_sha256"])
        if previous is not None:
            _check(0 < row["ms"] - previous["ms"] <= MAX_GAP_MS and
                   0 < row["frame"] - previous["frame"] <= MAX_DELTA, "Stale draft observation")
        previous = row

        sent = int(phase in ("effect", "clear"))
        if (row["selected"], row["surface"], row["controller"]) != tuple(job[k] for k in OWNER):
            issue = "focus"
        elif row["panel_changes"] or row["item_actions"]:
            issue = "side_effect"
        elif row["chat"] != (phase in ("ready", "typed")):
            issue = "chat_focus"
        elif row["draft_sha256"] != (job["draft_sha256"] if phase == "typed" else EMPTY):
            issue = "draft"
        elif row["submits"] != sent:
            issue = "submission"
        elif row["effects"] != sent:
            issue = "effect"
        else:
            continue
        reason = reason or issue
    return reason or ("interrupted" if len(frames) < len(PHASES) else None)


def read_drafts(path: Path, *, plan: Path, expected_sha: str, expected_run: str) -> dict:
    """Review every planned case once. Reports only anonymous IDs and reason codes."""
    _digest(expected_sha)
    _check(type(expected_run) is str and re.fullmatch("[0-9a-f]{32}", expected_run),
           "Invalid draft run")
    planned = _read(plan, "swg-draft-plan-v1", "cases", expected_run, expected_sha)
    jobs, owners, surfaces = {}, {}, {}
    for job in planned:
        _fields(job, {"case", *OWNER, "draft_sha256"})
        key = _case(job)
        _check(key not in jobs, "Duplicate planned case")
        actor, surface, controller = (count(job[k], 1, MAX_ACTORS, "Owner") for k in OWNER)
        _check(owners.setdefault(surface, controller) == controller and
               surfaces.setdefault(actor, surface) == surface, "Conflicting draft ownership")
        _digest(job["draft_sha256"])
        _check(job["draft_sha256"] not in (EMPTY, expected_sha), "Missing planned command")
        jobs[key] = job

    traces = _read(path, "swg-drafts-v1", "traces", expected_run, expected_sha)
    holds, spans = [], []
    for trace in traces:
        _fields(trace, {"case", "frames"})
        key = _case(trace)
        _check(key in jobs, "Repeated or unplanned draft case")
        job = jobs.pop(key)
        frames = trace["frames"]
        reason = _review(frames, job)
        if reason:
            holds.append({"case": key, "reason": reason})
        if frames:
            spans.append((frames[0]["ms"], frames[-1]["ms"], job["surface"],
                          job["actor"], frames[0]["frame"], frames[-1]["frame"]))
    _check(not jobs, "Missing planned draft cases")
    last_ms, last_frame = {}, {}
    for start, end, surface, actor, first, last in sorted(spans):
        _check(start > last_ms.get(surface, 0), "Overlapping draft input on one surface")
        _check(first > last_frame.get(actor, 0), "Reused actor frames")
        last_ms[surface], last_frame[actor] = end, last

    return {"schema_version": 1, "kind": "draft_review", "cases": len(traces),
            "confirmed": len(traces) - len(holds), "held": len(holds),
            "reasons": dict(Counter(h["reason"] for h in holds)), "holds": holds}
