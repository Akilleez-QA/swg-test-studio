"""Import native-test.mjs receipts without copying private test data.

The two sources are events.jsonl and result.json. Timestamps in the exported
receipts are UTC epoch seconds. This checks consistency of local observations,
not the authenticity of their producer. Use synchronized host clocks when
combining machines. An input sent by a world harness does not prove arrival.
"""
from collections import Counter
from contextlib import contextmanager
from datetime import datetime
from hashlib import sha256
import json
import math
import os
from pathlib import Path
import re
import stat
import sys

from ..model import identifier


_EVENT_LIMIT = 64 * 1024 * 1024
_LINE_LIMIT = 512 * 1024
_RESULT_LIMIT = 8 * 1024 * 1024
_MAX_EVENTS = 250_000
# The harness polls every 2–2.5 seconds. Never interpolate long scripted waits.
_MAX_GAP = 6.0
_SHA = re.compile(r"[a-f0-9]{64}")
_TAG = re.compile(r"[a-zA-Z0-9_-]{1,255}")
_LOGIN = {"idle", "click", "unlock", "defocus", "pointerpair", "emulated",
          "natural", "naturalIdle", "recovery", "control", "mixed"}
_WORLD = {"world1", "world2"}
_ACTIONS = {"key", "cmd", "left", "right", "dbl", "drag", "scroll", "pan", "zoom", "runcut"}
_FAILURE = re.compile(
    r"\b(?:fatal|aborted|runtimeerror|winmain returned|context lost|memory[- ]guard|"
    r"quitroute (?:loop ended|game::quit)|client (?:exited|stopped|crashed)|"
    r"lane_trap|lane_rejection|memory access out of bounds|failed to start)\b", re.I)
_ERROR_KEYS = {"failure", "exception", "stepError", "trap", "workerError", "watchError", "pipe"}


class _Invalid(ValueError):
    """Only fixed, non-sensitive descriptions may be surfaced."""


def _run_id(name, *, verified):
    if not verified or not _TAG.fullmatch(name):
        return "run_" + sha256(os.fsencode(name)).hexdigest()[:16]
    key = name.lower().replace("-", "_")
    if not key[0].isalpha() or len(key) < 3:
        key = "run_" + key
    if len(key) > 64:
        key = key[:47] + "_" + sha256(name.encode()).hexdigest()[:16]
    return identifier(key)


def _directory(folder):
    # Directory choice belongs to the caller. Never derive a path from a log.
    root = Path(os.path.abspath(folder))
    if not root.is_dir() or root.is_symlink():
        raise _Invalid("Invalid run directory")
    resolved = folder.resolve(strict=True)
    if sys.platform == "darwin" and root.parts[1:2] in (("var",), ("tmp",)):
        # macOS tempfile paths normally start with /var or /tmp.
        root = Path("/private", *root.parts[1:])
    if resolved != root:
        raise _Invalid("Unexpected directory redirection")
    return resolved


def _unchanged(before, after):
    return (os.path.samestat(before, after) and before.st_size == after.st_size
            and before.st_mtime_ns == after.st_mtime_ns)


@contextmanager
def _open(folder, name, limit):
    """Only a stable, bounded regular file in the chosen run directory."""
    target = folder / name
    before = target.lstat()
    if not stat.S_ISREG(before.st_mode) or before.st_size > limit:
        raise _Invalid("Unsafe or oversized " + name)
    flags = os.O_RDONLY | getattr(os, "O_NONBLOCK", 0) | getattr(os, "O_NOFOLLOW", 0)
    flags |= getattr(os, "O_BINARY", 0)
    with os.fdopen(os.open(target, flags), "rb") as stream:
        def check(current):
            if not _unchanged(before, current):
                raise _Invalid("Changed during read: " + name)
        check(os.fstat(stream.fileno()))
        yield stream
        check(os.fstat(stream.fileno()))
        check(target.lstat())


def _fields(pairs):
    obj = {}
    for key, value in pairs:
        if key in obj:
            raise _Invalid("Duplicate JSON field")
        obj[key] = value
    return obj


def _finite(token):
    number = float(token)
    if not math.isfinite(number):
        raise _Invalid("Non-finite number")
    return number


def _integer(token):
    # Python 3.10 installations can lack a default decimal digit limit.
    if len(token) > 64:
        raise _Invalid("Oversized JSON integer")
    return int(token)


def _decode(raw):
    value = json.loads(raw.decode("utf-8"), object_pairs_hook=_fields,
                       parse_constant=_finite, parse_float=_finite, parse_int=_integer)
    if not isinstance(value, dict):
        raise _Invalid("Expected a JSON object")
    return value


def _events(folder):
    size = 0
    with _open(folder, "events.jsonl", _EVENT_LIMIT) as stream:
        for index in range(_MAX_EVENTS + 1):
            raw = stream.readline(_LINE_LIMIT + 1)
            if not raw:
                return
            size += len(raw)
            if index >= _MAX_EVENTS or size > _EVENT_LIMIT or len(raw) > _LINE_LIMIT:
                raise _Invalid("Event data exceeds import limit")
            yield _decode(raw)


def _utc(value):
    if not isinstance(value, str) or not re.fullmatch(
            r"\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d(?:\.\d{1,6})?(?:Z|\+00:00)", value):
        raise _Invalid("Missing UTC timestamp")
    return datetime.fromisoformat(value.replace("Z", "+00:00")).timestamp()


def _number(value):
    return type(value) in (int, float) and -sys.float_info.max <= value <= sys.float_info.max


def _counter(state):
    if not isinstance(state, dict):
        raise _Invalid("Missing loop state")
    count = state.get("loops")
    if type(count) is not int or not 0 < count < 2**32:
        raise _Invalid("Invalid loop counter")
    if (any(state.get(k) != 0 for k in ("done", "gameOver", "uiClosed"))
            or any(state.get(k) is not True for k in ("ioTop", "uiOpen", "hwnd"))):
        raise _Invalid("Client loop terminated")
    return count


def _matches(value, pattern):
    return isinstance(value, str) and pattern.fullmatch(value)


class _Run:
    def __init__(self, name):
        self.name = name
        self.sha = self.mode = self.started = self.ended = self.variant = None
        self.browser_exit = "unknown"
        self.watch = self.page_time = None
        self.first = self.last = self.advanced = self.observation = None
        self.baseline = self.count = None
        self.errors = set()
        self.warnings = set()
        self.spans = []
        self.preloaded = self.ready = self.done = False
        self.first_input = None
        self.refused = self.restarted = self.restored = False

    def start(self, row, at):
        if (not _matches(row.get("tag"), _TAG) or row["tag"] != self.name
                or not _matches(row.get("hash"), _SHA)
                or type(row.get("pid")) is not int or row["pid"] <= 0):
            raise _Invalid("Invalid run header or folder mismatch")
        self.started = at
        self.sha = row["hash"]
        self.variant = mode = row.get("mode")
        if not isinstance(mode, str) or mode not in _LOGIN | _WORLD:
            self.errors.add("Unrecognized client mode")
            mode = "other"
        self.mode = mode

    def observe(self, row, at):
        self.observation = {k: v for k, v in row.items() if k != "utc"}
        if not self.preloaded or row.get("status") not in ("Running", "Running."):
            self.errors.add("Client not running after preload")
            return
        try:
            count = _counter(row.get("state"))
        except _Invalid as exc:
            self.errors.add(str(exc))
            return
        if "time" in row:
            page_time = row["time"]
            if not _number(page_time) or page_time < 0 or (
                    self.page_time is not None and page_time <= self.page_time):
                self.errors.add("Non-monotonic page clock")
            else:
                self.page_time = page_time
        if self.last is None:
            if self.watch and count < _counter(self.watch.get("last")):
                self.errors.add("Loop counter below initial observer reading")
            self.first, self.baseline = at, count
        elif at <= self.last or count < self.count:
            self.errors.add("Non-monotonic sample time or loop counter")
        elif count == self.count:
            self.warnings.add("Stalled sample intervals excluded")
        else:
            self.advanced = at
            if at - self.last > _MAX_GAP:
                self.warnings.add("Long sampling gaps excluded")
            elif self.spans and self.spans[-1][1] == self.last:
                self.spans[-1][1] = at
            else:
                self.spans.append([self.last, at])
        self.last, self.count = at, count

    def recovery(self, row):
        # The recovery control deliberately exits a muted login before reloading.
        if "refused" in row:
            refused = row["refused"]
            self.refused = (isinstance(refused, dict) and refused.get("levels") == 0
                            and any(isinstance(m, str) and "TEST: sound refused" in m
                                    for m in refused.get("messages", [])))
        if "intentionalExit" in row:
            entry = row["intentionalExit"]
            self.restarted = (self.refused and not self.preloaded and isinstance(entry, dict)
                              and any(isinstance(m, str) and "WinMain returned 0" in m
                                      for m in entry.get("messages", [])))
        if "restored" in row:
            entry = row["restored"]
            self.restored = (self.restarted and self.preloaded and isinstance(entry, dict)
                             and entry.get("refused") is False and _number(entry.get("positive"))
                             and entry["positive"] >= 3)

    def scan(self, folder):
        previous = ended = None
        exit_kind = "unknown"
        for row in _events(folder):
            at = _utc(row.get("utc"))
            if previous is None:
                self.start(row, at)
            elif at < previous or any(k in row for k in ("tag", "hash", "mode", "pid")):
                raise _Invalid("Inconsistent event sequence")
            previous = at
            if ended is not None and not set(row) <= {"utc", "workerFailure", "event"}:
                raise _Invalid("Events after browser exit")
            if "code" in row or "signal" in row:
                if not {"code", "signal"} <= row.keys() or self.started >= at:
                    raise _Invalid("Incomplete browser exit evidence")
                ended = at
                if type(row["code"]) is int and row["code"] == 0 and row["signal"] is None:
                    exit_kind = "clean"
                else:
                    exit_kind = "abnormal"
                    self.errors.add("Abnormal browser exit")
            if (_ERROR_KEYS.intersection(row) or row.get("error")
                    or str(row.get("event", "")).endswith("targetCrashed")):
                self.errors.add("Client or harness error")
            if "watch" in row:
                if (not isinstance(row["watch"], dict) or row["watch"].get("error")
                        or not self.preloaded or self.watch is not None or self.first is not None):
                    self.errors.add("Loop observer failed")
                else:
                    self.watch = row["watch"]
                    build = self.watch.get("build")
                    if not isinstance(build, str) or not build:
                        self.errors.add("Missing observer build")
                    elif re.search(r"-[a-f0-9]{8}$", build) and not build.endswith(self.sha[:8]):
                        self.errors.add("Observer build mismatch")
            if "workerFailure" in row:
                # Optional stack capture is attached after login on some runs.
                if row["workerFailure"] == "Error: Timeout Runtime.evaluate":
                    self.warnings.add("Optional worker instrumentation timed out")
                else:
                    self.errors.add("Worker instrumentation failed")
            if row.get("guard") or row.get("memoryGuard") or row.get("exit"):
                self.errors.add("Client or resource guard stopped the test")
            if self.mode == "recovery":
                self.recovery(row)
            muted = self.mode == "recovery" and self.refused and not self.restarted
            for key in ("line", "status", "tail", "event"):
                line = row.get(key)
                if isinstance(line, str) and _FAILURE.search(line):
                    if not (muted and re.fullmatch(r"(?:\[win32\] )?WinMain returned 0", line)):
                        self.errors.add("Client error or exit reported")
            if any(isinstance(s, str) and _FAILURE.search(s) for s in row.get("routes", [])):
                self.errors.add("Client exit route reported")
            if isinstance(row.get("preload"), dict):
                if (self.preloaded or row["preload"].get("preload") is not True
                        or row["preload"].get("status") not in ("Running", "Running.")):
                    self.errors.add("Unconfirmed or repeated preload")
                self.preloaded = True
            if row.get("ready") is True:
                self.ready = self.preloaded
            if "step" in row:
                if not isinstance(row["step"], str) or self.done:
                    raise _Invalid("Invalid fixture step")
                op = row["step"].partition(" ")[0]
                if self.mode in _WORLD and self.ready and op in _ACTIONS and self.first_input is None:
                    self.first_input = at
                self.done = row["step"] == "done"
            if "state" in row or "time" in row and "status" in row:
                self.observe(row, at)
        # A malformed or interrupted stream cannot confirm process cleanup.
        self.ended, self.browser_exit = ended, exit_kind

    def finish(self, result):
        if (result.get("tag") != self.name or result.get("hash") != self.sha
                or result.get("variant") != self.variant):
            self.errors.add("Result identity mismatch")
        end = result.get("end")
        if end != "elapsed" and not (end == "fixture-stop" and self.done and self.mode in _WORLD):
            self.errors.add("Incomplete run or client exit")
        if self.mode in _WORLD and self.first_input is None:
            self.errors.add("No world input observed")
        if self.mode == "recovery" and not self.restored:
            self.errors.add("Audio recovery unverified")
        if self.started is None or self.ended is None or self.ended <= self.started:
            self.errors.add("Incomplete browser lifetime")
        if not self.spans:
            self.errors.add("No observed loop progression")
        if self.observation is None or result.get("observation") != self.observation:
            self.errors.add("Final observation missing or inconsistent")
        elapsed = result.get("elapsed")
        if (not _number(elapsed) or elapsed <= 0
                or self.ended is not None and elapsed > self.ended - self.started + 0.1
                or self.first is not None and elapsed + 0.1 < self.last - self.first):
            self.errors.add("Inconsistent elapsed time")
        watch = result.get("watch")
        if (not self.watch or not isinstance(watch, dict)
                or watch.get("build") != self.watch.get("build")):
            self.errors.add("Observer mismatch in final report")
        if isinstance(watch, dict):
            if watch.get("error"):
                self.errors.add("Loop observer failed")
            observed = _counter(watch.get("last"))
            if self.count is not None and observed < self.count:
                self.errors.add("Final loop counter regressed")
            previous = 0
            for change in watch.get("changes", []):
                count = _counter(change)
                if not previous <= count <= observed:
                    self.errors.add("Inconsistent final observer history")
                previous = count
        if self.advanced is not None and self.last - self.advanced > _MAX_GAP:
            self.errors.add("Loop progress stopped before completion")
        if (_ERROR_KEYS.intersection(result) or result.get("error") or result.get("guard")
                or result.get("memoryGuard") or result.get("exit")):
            self.errors.add("Result reports an error")
        lines = result.get("lines")
        if not isinstance(lines, list) or any(not isinstance(s, str) or _FAILURE.search(s) for s in lines):
            self.errors.add("Final report contains exit or error")

    def receipt(self):
        kind = ("login" if self.mode in _LOGIN else
                "world-input" if self.first_input is not None else "other")
        name = _run_id(self.name, verified=self.started is not None)
        return {"id": name, "sha": self.sha, "mode": self.mode,
                "valid": not self.errors, "issues": sorted(self.errors), "warnings": sorted(self.warnings),
                "started": self.started, "ended": self.ended, "classification": kind,
                "browser_exit": self.browser_exit,
                "first_loop": self.first, "last_loop": self.last, "first_input": self.first_input,
                "loops": (self.count - self.baseline if self.first is not None
                          and self.count >= self.baseline else None),
                "duration": round(self.last - self.first, 6) if self.first is not None else None,
                "intervals": self.spans if not self.errors else []}


def inspect_run(folder: Path, *, expected_sha: str | None = None) -> dict:
    """Return a JSON-safe receipt. Missing evidence fails closed.

    Supply a lowercase 8–64 digit build prefix, or the full SHA for release
    verification. Duration and loop count are deltas between observed samples.
    Missing measurements remain null. Never include raw event contents.
    """
    if expected_sha is not None and (not isinstance(expected_sha, str)
                                     or not re.fullmatch("[0-9a-f]{8,64}", expected_sha)):
        raise ValueError("Expected a lowercase SHA-256 or an 8–64 digit prefix")
    folder = Path(folder)
    run = _Run(Path(os.path.abspath(folder)).name)
    try:
        folder = _directory(folder)
        events = folder / "events.jsonl"
        initial = events.lstat()
        run.scan(folder)
        with _open(folder, "result.json", _RESULT_LIMIT) as stream:
            raw = stream.read(_RESULT_LIMIT + 1)
            if len(raw) > _RESULT_LIMIT:
                raise _Invalid("Oversized result.json")
            run.finish(_decode(raw))
        if not _unchanged(initial, events.lstat()):
            run.ended, run.browser_exit = None, "unknown"
            raise _Invalid("Event stream changed during report validation")
    except _Invalid as exc:
        run.errors.add(str(exc))
    except OSError:
        run.errors.add("Missing or inaccessible receipt file")
    except (ValueError, TypeError, OverflowError, RuntimeError):
        run.errors.add("Malformed receipt")
    if expected_sha is not None and not (run.sha or "").startswith(expected_sha):
        run.errors.add("Unexpected build SHA-256")
    return run.receipt()


def _peak(deltas):
    """Combine ends and starts at each timestamp to enforce [start, end)."""
    count = peak = 0
    spans = []
    times = sorted(at for at, change in deltas.items() if change)
    for at, until in zip(times, times[1:]):
        count += deltas[at]
        if count > peak:
            peak, spans = count, []
        if count == peak and count:
            spans.append([at, until])
    return peak, spans


def summarize_runs(receipts: list[dict]) -> dict:
    """Summarize unique, inspected runs using half-open UTC intervals.

    Browser occupancy includes failed sessions when both endpoints exist.
    Loop peaks count only completed healthy runs, during adjacent advancing
    sample intervals no more than six seconds apart. World-input sessions
    count from their first observed fixture input. No pixel or world verdict
    is inferred from these intervals.
    """
    series = {name: Counter() for name in ("browser", "loops", "login", "world_inputs")}
    seen = set()
    valid = 0
    for record in receipts:
        key = identifier(record["id"])
        if key in seen:
            raise ValueError("Duplicate run ID")
        seen.add(key)
        start, end = record["started"], record["ended"]
        known = _number(start) and _number(end) and start < end
        if known:
            series["browser"][start] += 1
            series["browser"][end] -= 1
        if record["valid"] is not True:
            continue
        first, last = record.get("first_loop"), record.get("last_loop")
        intervals = record.get("intervals")
        if (not known or not _number(first) or not _number(last) or not start <= first < last <= end
                or not isinstance(intervals, list) or not intervals or record.get("issues")
                or type(record.get("loops")) is not int or record["loops"] <= 0):
            raise ValueError("Inconsistent completed run")
        kind = record.get("classification")
        first_input = record.get("first_input")
        if kind not in ("login", "world-input", "other"):
            raise ValueError("Unknown session classification")
        if kind == "world-input" and (not _number(first_input) or not start <= first_input <= end):
            raise ValueError("Missing or invalid world input time")
        valid += 1
        previous = first
        for pair in intervals:
            if not isinstance(pair, (list, tuple)) or len(pair) != 2:
                raise ValueError("Invalid loop intervals")
            left, right = pair
            if not (_number(left) and _number(right)
                    and previous <= left < right <= last):
                raise ValueError("Invalid loop intervals")
            series["loops"][left] += 1
            series["loops"][right] -= 1
            if kind == "login":
                series["login"][left] += 1
                series["login"][right] -= 1
            elif kind == "world-input" and first_input < right:
                series["world_inputs"][max(left, first_input)] += 1
                series["world_inputs"][right] -= 1
            previous = right
    out = {"total": len(seen), "valid": valid, "invalid": len(seen) - valid, "peak_intervals": {}}
    for name, changes in series.items():
        out["peak_" + name], out["peak_intervals"][name] = _peak(changes)
    return out
