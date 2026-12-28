"""Compare repeated, saturated web runs offline. This module never starts a worker."""
from collections import defaultdict
from fractions import Fraction
from pathlib import Path
import re
import sys

from ..model import identifier
from ..results import REPORT_LIMIT
from ..store import read_json
from .plan import MAX_SLOTS, count


_NEAR_PEAK = Fraction(95, 100)


def _number(value, label):
    if type(value) not in (int, float) or not 0 <= value <= sys.float_info.max:
        raise ValueError(f"{label} must be a finite nonnegative number")
    return value


def _load(path):
    path = Path(path)
    if path.is_dir():
        path /= "fleet-summary.json"
    if (path.name != "fleet-summary.json" or path.is_symlink() or path.parent.is_symlink()
            or not path.is_file()):
        raise ValueError("Choose a local fleet-summary.json file or its report directory")
    try:
        data = read_json(path, max_bytes=REPORT_LIMIT)
    except (RecursionError, ValueError) as exc:
        raise ValueError("Invalid fleet summary JSON") from exc
    if not isinstance(data, dict):
        raise ValueError("Expected a fleet summary object")
    if "schema_version" in data:
        count(data["schema_version"], 1, 1, "schema_version")
    return data


def _profile(row):
    kind = row.get("kind")
    if kind not in ("login", "multi"):
        raise ValueError("Only measured login or MULTI summaries qualify")
    pin = row.get("wasm_sha256")
    if not isinstance(pin, str) or not re.fullmatch("[a-f0-9]{64}", pin):
        raise ValueError("Expected a full lowercase WASM SHA-256")
    workers = row.get("workers")
    if not isinstance(workers, list) or len(workers) != 1:
        raise ValueError("Compare one worker at a time")
    count(row.get("planned_waves"), 1, 1, "planned_waves")
    return dict(kind=kind, wasm_sha256=pin, worker=identifier(workers[0]),
                hold_s=count(row.get("hold_s"), 1, 1500, "hold_s"),
                stagger_ms=count(row.get("stagger_ms"), 0, 60000, "stagger_ms"),
                timeout_s=count(row.get("timeout_s"), 2, 1740, "timeout_s"))


def _sample(row, width, budget):
    """Keep a bad attempt in the sweep even if it failed before the hold."""
    reasons = set()
    for name in ("passed", "cleanup_ok", "interrupted"):
        if name in row and type(row[name]) is not bool:
            raise ValueError(f"Expected a boolean {name}")
    if not row.get("passed") or row.get("interrupted"):
        reasons.add("run_failed_or_unconfirmed")
    if not row.get("cleanup_ok"):
        reasons.add("cleanup_unconfirmed")
    for name, reason in (("valid", "incomplete_verdicts"), ("peak_clients", "incomplete_overlap")):
        value = row.get(name)
        if value is None or count(value, 0, width, name) != width:
            reasons.add(reason)
    if row.get("guard_exit") is not None:
        reasons.add("worker_refused")
    for field, expected in (("invalid", 0), ("peak_world", 0), ("peak_reserved", width),
                            ("cohorts", 1)):
        if field in row and (type(row[field]) is not int or row[field] != expected):
            reasons.add("inconsistent_" + field)
    elapsed = row.get("elapsed_s")
    startup = row.get("p95_start_ms")
    # Work in decimal fractions so the near-peak cutoff is inclusive even
    # when the underlying binary floating-point rates would break the tie.
    seconds = Fraction(str(_number(elapsed, "elapsed_s"))) if elapsed is not None else Fraction(0)
    hold_ms = 1000 * row["hold_s"]
    minimum_ms = hold_ms + (width - 1) * row["stagger_ms"]
    if minimum_ms >= row["timeout_s"] * 1000:
        raise ValueError("No time for a single wave with the reported launch interval")
    if seconds * 1000 < minimum_ms:
        reasons.add("elapsed_time_incomplete")
    if startup is None:
        reasons.add("startup_p95_missing")
    else:
        if _number(startup, "p95_start_ms") > budget:
            reasons.add("startup_budget_exceeded")
        if Fraction(str(startup)) + hold_ms > 1000 * min(seconds, row["timeout_s"]):
            reasons.add("inconsistent_startup_time")
    return seconds, startup, reasons


def compare(paths: list[Path], *, p95_ms: float, minimum_repeats: int = 2) -> dict:
    """Choose the narrowest measured width reaching 95% of eligible peak throughput.

    Pass a complete sweep of independent Studio fleet summaries. Split by
    machine, build, launch settings and cache conditions before comparing.
    A single bad attempt stops that width and larger ones, irrespective of
    input order. Missing repeats alone keep only that width out of contention.
    """
    if not isinstance(paths, list) or not paths:
        raise ValueError("Choose at least one measured fleet report")
    if not _number(p95_ms, "p95_ms"):
        raise ValueError("p95_ms must be positive")
    count(minimum_repeats, 2, sys.maxsize, "minimum_repeats")
    groups = defaultdict(list)
    seen = set()
    profile = None
    for path in paths:
        row = _load(path)
        run = row.get("run_id")
        if not isinstance(run, str) or not re.fullmatch("[A-Za-z0-9_-]{1,128}", run):
            raise ValueError("Expected a distinct run_id on every report")
        if run in seen:
            raise ValueError("Duplicate run_id. Copies cannot count as repeats.")
        seen.add(run)
        current = _profile(row)
        if profile is not None and current != profile:
            changed = ", ".join(key for key in profile if current[key] != profile[key])
            raise ValueError(f"Separate sweeps with different settings ({changed})")
        profile = current
        width = count(row.get("total"), 1, MAX_SLOTS, "total")
        count(row.get("parallel_ceiling"), width, width, "parallel_ceiling")
        groups[width].append(_sample(row, width, p95_ms))

    widths, eligible = [], {}
    stop = None
    for width, samples in sorted(groups.items()):
        reasons = set().union(*(s[2] for s in samples))
        if reasons and stop is None:
            stop = width
        if stop is not None and width > stop:
            reasons.add("above_stop_width")
        if len(samples) < minimum_repeats:
            reasons.add("insufficient_repeats")
        rate = None
        if not reasons:
            # Pool wall time. Averaging individual rates overweights fast runs.
            rate = 60 * width * len(samples) / sum(s[0] for s in samples)
            eligible[width] = rate
        latencies = [s[1] for s in samples if s[1] is not None]
        widths.append(dict(width=width, runs=len(samples), eligible=not reasons,
                           verified_per_minute=float(rate) if rate is not None else None,
                           worst_p95_start_ms=max(latencies, default=None),
                           reasons=sorted(reasons)))

    peak = max(eligible, key=eligible.get, default=None)
    chosen = None
    if peak is not None:
        chosen = min(w for w, rate in eligible.items() if rate >= eligible[peak] * _NEAR_PEAK)
    return {**profile, "runs": len(seen), "p95_budget_ms": p95_ms,
            "minimum_repeats": minimum_repeats, "near_peak_fraction": float(_NEAR_PEAK),
            "recommended_width": chosen, "peak_width": peak, "stop_width": stop,
            "widths": widths}
