"""Verify per-client chronology before counting runs. Keep diagnostics portable."""
from __future__ import annotations

from dataclasses import dataclass, field
from math import isfinite
import time

from .process import ProtocolError


def require(condition):
    if not condition:
        raise ProtocolError("Missing or inconsistent worker evidence")


def seconds(value):
    require(type(value) in (float, int) and 0 < value < 10**11 and isfinite(value))
    return value


def _progress(row):
    """Validate each copy of a passing sample before relying on numeric equality."""
    require(type(row.get("frames")) is int and 1 < row["frames"] < 2**53)
    return (seconds(row.get("started")), seconds(row.get("first_frame")),
            seconds(row.get("last_frame")), seconds(row.get("ended")))


def peak(intervals):
    """Half-open periods. A handover at exactly the same instant adds no overlap."""
    events = sorted((t, k) for a, b in intervals if a < b for t, k in ((a, 1), (b, -1)))
    live = best = 0
    for _, delta in events:
        live += delta
        best = max(best, live)
    return best


@dataclass
class Outcome:
    clean: bool
    error: str = ""
    valid: list = field(default_factory=list)
    minimum_mib: int | None = None
    guard_exit: int | None = None
    errors: dict = field(default_factory=dict)
    cleanup: dict | None = None
    failed_foreground: dict = field(default_factory=dict)


_CLEANUP_FIELDS = {"status", "contexts", "disposed", "close_requested", "close_ack",
                   "wait_ms", "elapsed_ms", "profile_removed"}
_CLEANUP_STATES = {"closed", "guard_refusal", "early_exit", "signal", "nonzero_exit",
                   "forced_term", "forced_kill", "unconfirmed", "profile_failed"}


_TURN_COUNTS = ("productive", "expired", "preempted", "loading")
_FOREGROUND_FIELDS = {"turns", *_TURN_COUNTS, "max_gap_ms", "max_turn_ms"}


def _foreground(row, kind):
    """Optional MULTI turn counters. These never substitute for overlapping frame evidence."""
    if "foreground" not in row:
        return None
    data = row["foreground"]
    require(kind == "multi" and type(data) is dict and data.keys() == _FOREGROUND_FIELDS)
    require(all(type(v) is int and 0 <= v <= 2_000_000 for v in data.values()))
    require(data["turns"] >= sum(data[key] for key in _TURN_COUNTS))
    if row["passed"]:
        # The worker rounds up sub-millisecond gaps. A reported 10000 can
        # represent 9999.9 ms, but a larger value contradicts a passing run.
        require(data["productive"] > 0 and data["max_gap_ms"] <= 10_000)
    return data.copy()


def _cleanup(end, limit, guard_exit):
    """Keep bounded measurements. They may contradict, never grant, a clean release."""
    if "cleanup" not in end:  # Older workers and pre-launch refusals
        return None
    data = end["cleanup"]
    require(type(data) is dict and data.keys() == _CLEANUP_FIELDS)
    status = data["status"]
    require(type(status) is str and status in _CLEANUP_STATES)
    require(all(type(data[k]) is int for k in ("contexts", "disposed", "wait_ms", "elapsed_ms")))
    require(all(type(data[k]) is bool for k in ("close_requested", "close_ack", "profile_removed")))
    require(0 <= data["disposed"] <= data["contexts"] <= limit)
    require(0 <= data["wait_ms"] <= data["elapsed_ms"] <= 60_000)
    require(not data["close_ack"] or data["close_requested"])
    require(end["clean"] == (status in ("closed", "guard_refusal")))
    require((guard_exit is not None) == (status == "guard_refusal"))
    require(not end["clean"] or data["profile_removed"])
    require(status != "closed" or data["close_requested"])
    require(status != "profile_failed" or not data["profile_removed"])
    require(status != "guard_refusal" or data["contexts"] == 0)
    return data.copy()


def _reason(message):
    """Keep untrusted command strings, paths and remote output out of portable artifacts."""
    reasons = {
        "memory reserve reached", "memory telemetry unavailable", "cohort timeout",
        "invalid disk budget", "disk reserve reached", "disk telemetry unavailable", "disk runway exhausted",
        "browser admission deferred", "browser guard blocked launch", "worker already busy",
        "worker admission refused", "browser exit unconfirmed", "cleanup unconfirmed",
        "MULTI host telemetry unavailable", "MULTI gateway navigation failed",
        "MULTI host rejected setup", "MULTI host readiness timeout", "invalid MULTI slot",
        "MULTI panel creation failed", "MULTI panel cleanup unconfirmed",
        "gateway selection mismatch", "WASM build mismatch", "native client stopped",
        "lost graphics context", "client reported failure", "engine stall or observation gap", "browser executable unavailable",
        "WASM entity tag mismatch", "invalid gateway metadata",
        "duplicate or missing client identity", "browser or client disconnected",
        "browser exited early", "operator interrupted", "client exception", "client rejection",
        "WASM preflight failed", "client binary changed while starting",
        "gateway changed while starting", "probe execution failed", "engine counter restarted",
        "visible game telemetry lost", "probe validation failed", "invalid request shape",
        "native client failed", "engine telemetry unavailable",
    }
    stages = ("gateway", "binary", "meter", "preload", "visibility", "status", "counter", "document", "ready")
    reasons.update("login readiness timeout at " + stage for stage in stages)
    return message if isinstance(message, str) and message in reasons else "Web probe failed"


class Proof:
    """Reduce a single NDJSON exchange, excluding all browser text and host addresses."""

    def __init__(self, kind, request, clock=time.monotonic):
        self.kind = kind
        self.request = request
        self.clock = clock
        self.origin = clock()
        self.n = request["clients"]
        self.stamp = self.hold = self.terminal = self.minimum = None
        self.starts, self.shown, self.ends = {}, {}, {}
        self.ready_at = None

    def receive(self, row):
        ev = row.get("event")
        require(self.terminal is None)
        if ev == "complete":
            self.terminal = row
            self.finished = self.clock()
            return
        if ev == "verified":
            require(self.stamp is None and row.get("wasm_sha256") == self.request["wasm_sha256"]
                    and type(row.get("clients")) is int and row["clients"] == self.n)
            self.stamp = seconds(row.get("at"))
            if self.kind != "multi":
                self.ready_at = self.stamp
            return
        require(self.stamp is not None)
        if ev == "multi":
            ready_at = seconds(row.get("at"))
            require(self.kind == "multi" and self.ready_at is None and not self.starts and self.hold is None
                    and type(row.get("clients")) is int and row["clients"] == self.n
                    and type(row.get("switch_ms")) is int and 40 <= row["switch_ms"] <= 250
                    and ready_at >= self.stamp)
            self.ready_at = ready_at
            return
        if ev in ("starting", "presenting", "waiting", "hold"):
            require(self.ready_at is not None)
        if ev == "hold":
            require(self.hold is None and type(row.get("presenting")) is int
                    and row["presenting"] == len(self.shown.keys() - self.ends.keys()))
            self.hold = seconds(row.get("at"))
            require(self.hold >= self.ready_at and len(self.shown.keys() | self.ends.keys()) >= self.n - 1)
            return
        i = row.get("index")
        require(type(i) is int and 0 <= i < self.n and i not in self.ends)
        if ev == "starting":
            free = row.get("available_mib")
            # Pending launches may have used some of their forecast already.
            # The current and remaining unstarted slots get no such credit.
            future = (self.n - i) * self.request.get("rss_per_client_mib", 0)
            minimum = self.request.get("reserve_mib", 2048) + (4 * future + 2) // 3
            require(self.hold is None and i == len(self.starts) and type(free) is int
                    and free >= minimum)
            start = seconds(row.get("at"))
            require(start >= self.ready_at)
            if i:
                # Allow timer quantization, never a catch-up burst or a
                # backwards timestamp. Measure from the actual previous start.
                spacing_ms = (start - self.starts[i - 1]) * 1000
                require(spacing_ms >= max(0, self.request["stagger_ms"] - 2))
            self.minimum = free if self.minimum is None else min(self.minimum, free)
            self.starts[i] = start
        elif ev == "presenting":
            require(i in self.starts and i not in self.shown and self.hold is None)
            self.shown[i] = seconds(row.get("at")), self.clock()
        elif ev == "client":
            require(type(row.get("passed")) is bool)
            _foreground(row, self.kind)
            if row["passed"]:
                require(self.hold is not None and i in self.shown)
            self.ends[i] = row
        else:
            require(ev == "waiting" and i in self.starts)

    def outcome(self, code):
        end = self.terminal
        require(type(code) is int and isinstance(end, dict) and type(end.get("clean")) is bool)
        rows = end.get("results")
        require(isinstance(rows, list))
        result = Outcome(end["clean"], minimum_mib=self.minimum)
        if code in (75, 78):
            require(not self.starts and type(end.get("guard_exit")) is int and end["guard_exit"] == code)
            result.guard_exit = code
        elif code not in (0, 1) or end.get("guard_exit") is not None:
            raise ProtocolError("Unexpected worker exit")
        limit = 1 if self.kind == "multi" else self.n
        result.cleanup = _cleanup(end, limit, result.guard_exit)
        if code == 0 and result.cleanup is not None:
            require(result.cleanup["contexts"] == limit)
        if not result.clean or "error" in end or code in (75, 78):
            require(code != 0)
            result.error = _reason(end.get("error")) if result.clean else "Cleanup unconfirmed"
            return result
        require(self.ready_at is not None and self.hold is not None)
        require(len(rows) == len(self.ends) == self.n)
        for i, row in enumerate(rows):
            require(isinstance(row, dict) and type(row.get("index")) is int and row["index"] == i
                    and type(row.get("passed")) is bool)
            previous = self.ends[i]
            require(row == {k: v for k, v in previous.items() if k != "event"})
            # Validate both records. Python equality alone equates True and 1.
            foreground = _foreground(row, self.kind)
            if not row["passed"]:
                result.errors[i] = _reason(row.get("error"))
                if foreground is not None:
                    # Keep stall diagnostics separate from frame evidence.
                    result.failed_foreground[i] = foreground
                continue
            require("error" not in row and i in self.starts and i in self.shown)
            show, received = self.shown[i]
            _progress(previous)
            start, first, last, finish = _progress(row)
            require(self.starts[i] == start <= first < show <= self.hold < last <= finish)
            require(last - self.hold >= self.request["seconds"])
            require(finish - self.stamp <= self.request["timeout_s"] + 2)
            require(finish - self.stamp <= self.finished - self.origin + .1)
            # Each worker uses a monotonic clock. Its verified event follows dispatch.
            # Its presenting event precedes receipt. Thus this narrower interval can
            # be compared across workers without equating different wall clocks.
            result.valid.append({"index": i, "frames": row["frames"],
                                 "start_ms": (show - start) * 1000,
                                 "first_s": show - self.stamp, "last_s": last - self.stamp,
                                 "hold_s": last - self.hold,
                                 "receipt": received, "earliest_end": self.origin + (last - self.stamp)})
            if foreground is not None:
                result.valid[-1]["foreground"] = foreground
        require((code == 0) == (len(result.valid) == self.n))
        return result
