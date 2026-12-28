"""Dispatch small or large cohorts under the same ownership and evidence rules."""
from __future__ import annotations

from collections import Counter
from concurrent.futures import ThreadPoolExecutor, wait
from contextlib import contextmanager
from dataclasses import dataclass
from functools import partial
import json
import math
import os
from pathlib import Path
import secrets
import signal
import threading
import time

from .plan import Plan, Cohort, MAX_CLIENTS, test_server
from .process import exchange
from .proof import Outcome, Proof, peak
from .reports import _destination, publish_fleet
from .transport import command, parse_targets


_POLL_S = 5
_REMINDER_S = 30
_STAGES = ("document", "gateway", "binary", "meter", "preload", "visibility", "status", "counter")


class _WaveProgress:
    """Provisional counts only. The terminal proof still decides each verdict.

    Workers update one fixed-size slot list after proof acceptance. Only the
    coordinator calls emit, outside the lock, so output cannot block the pipe readers.
    """

    def __init__(self, kind, wave):
        self.kind = kind
        self.wave = wave[0].wave
        self.lock = threading.Lock()
        self.slots = {g.number: ["queued"] * g.clients for g in wave}
        self.verified = 0
        self.previous = None
        self.start = self.changed = self.sent = time.monotonic()

    def observe(self, group, row):
        event = row["event"]
        with self.lock:
            phases = self.slots[group.number]
            if event == "verified":
                self.verified += 1
            elif event == "starting":
                phases[row["index"]] = "starting"
            elif event == "waiting":
                stage = row.get("stage")
                phases[row["index"]] = stage if stage in _STAGES else "other"
            elif event == "presenting":
                phases[row["index"]] = "presenting"
            elif event == "hold":
                self.slots[group.number] = ["holding" if p == "presenting" else p for p in phases]
            elif event == "client":
                phases[row["index"]] = "reported"

    def sample(self, futures, stopping, now):
        counts = Counter()
        finished = 0
        with self.lock:
            verified = self.verified
            for group, future in futures.items():
                if future.done():
                    finished += 1
                    counts["finished"] += group.clients
                else:
                    counts.update(self.slots[group.number])
        if finished == len(futures):
            return None
        state = verified, finished, stopping, counts
        if state != self.previous:
            self.previous = state
            self.changed = now
        elif now - self.sent < _REMINDER_S:
            return None
        self.sent = now
        return {"event": "wave_progress", "wave": self.wave, "kind": self.kind,
                "elapsed_s": int(now - self.start), "unchanged_s": int(now - self.changed),
                "stopping": stopping, "workers": len(futures), "verified_workers": verified,
                "finished_workers": finished, "queued": counts["queued"],
                "waiting": {s: counts[s] for s in ("starting", *_STAGES, "other") if counts[s]},
                "presenting": counts["presenting"], "holding": counts["holding"],
                "reported": counts["reported"], "finished": counts["finished"]}


def _save(path, data):
    with path.open("xb") as out:
        os.chmod(path, 0o600)
        out.write((json.dumps(data, allow_nan=False, separators=(",", ":")) + "\n").encode())


def _run_probe(plan, cohort, argv, stop, progress=None):
    request = plan.request(cohort)
    proof = Proof(plan.kind, request)

    def receive(row):
        proof.receive(row)
        if progress is not None:
            progress.observe(cohort, row)

    try:
        code = exchange(argv, request, stop, receive)
        if code is None:
            return Outcome(True, "Cancelled before launch")
        return proof.outcome(code)
    except (FileNotFoundError, PermissionError):
        return Outcome(True, "Worker executable unavailable")
    except Exception:
        return Outcome(False, "No valid terminal receipt. Check the worker before recovery.")


def _rehearse(plan, cohort, argv, stop):
    """Dry scheduling exercises real atomic reservations but produces no frame receipts."""
    return Outcome(True, "Rehearsal cancelled" if stop.is_set() else "")


@contextmanager
def _signals(cancel):
    previous = {}
    try:
        if threading.current_thread() is threading.main_thread():
            for number in (signal.SIGINT, signal.SIGTERM):
                previous[number] = signal.signal(number, lambda *_: cancel.set())
        yield
    finally:
        for number, handler in previous.items():
            signal.signal(number, handler)


@dataclass
class Completed:
    group: Cohort
    result: Outcome
    launched: bool

    def count(self, simulation):
        if self.result.error or not self.result.clean:
            return 0
        return self.group.clients if simulation else len(self.result.valid)

    def report(self, plan):
        g, result = self.group, self.result
        simulation = plan.kind == "simulation"
        passed = self.count(simulation) == g.clients
        observed = {sample["index"]: sample for sample in result.valid}
        cases = []
        for i in range(g.clients):
            item = {"id": f"client_{g.first+i:05d}", "action": plan.kind}
            text = [f"Worker {g.host.id}   Wave {g.wave}   Kind {plan.kind}"]
            if simulation:
                text.append("Reservation rehearsal only. No client was started.")
            elif i in observed:
                s = observed[i]
                text.extend([f"Observed frame advances {s['frames']}",
                             f"Time to first progress {s['start_ms']:.1f} ms",
                             f"Time after cohort ready {s['hold_s']:.3f} s",
                             f"Expected WASM {plan.wasm_sha256}"])
                if plan.kind == "multi":
                    text.append("Foreground rotation. Background panels do not draw continuously.")
            if plan.kind == "multi":
                turns = observed[i].get("foreground") if i in observed else result.failed_foreground.get(i)
                if turns is not None:
                    text.extend([
                        f"Foreground progress on {turns['productive']} of {turns['turns']} turns",
                        f"Expired turns {turns['expired']}   Preempted {turns['preempted']}   Loading {turns['loading']}",
                        f"Longest progress gap {turns['max_gap_ms']} ms   Longest completed turn {turns['max_turn_ms']} ms",
                    ])
            item["passed"] = bool(result.clean and not result.error and (simulation or i in observed))
            if not item["passed"]:
                item["error"] = result.error or result.errors.get(i, "Missing progress evidence")
                text.append(item["error"])
            item["log"] = "\n".join(text) + "\n"
            cases.append(item)
        return {"id": g.id, "suite": plan.id, "passed": passed, "cases": cases}


def _dispatch(plan, wave, pool, commands, stop, store, owner, targets, emit):
    simulation = plan.kind == "simulation"
    # One all-or-none transaction across *all* the hosts in this wave. A second
    # coordinator cannot claim a worker through a different display name.
    prefix = "dry:" if simulation else "worker:"
    resources = {prefix + targets[g.host.id]: 1 for g in wave}
    limits = dict(resources)
    resources[prefix + "@slots"] = sum(g.clients for g in wave)
    limits[prefix + "@slots"] = MAX_CLIENTS
    token = store.acquire(owner, resources, limits, ttl=120)
    if token is None:
        return [Completed(g, Outcome(True, "Contended or quarantined worker"), False) for g in wave]
    clean = False
    completed = []
    futures = {}
    try:
        emit({"event": "wave", "wave": wave[0].wave, "owner": owner,
              "hosts": [g.host.id for g in wave], "reserved": resources[prefix + "@slots"]})
        progress = None if simulation else _WaveProgress(plan.kind, wave)
        job = _rehearse if simulation else partial(_run_probe, progress=progress)
        for g in wave:
            futures[g] = pool.submit(job, plan, g, commands.get(g.host.id), stop)
        pending = set(futures.values())
        renew_at = time.monotonic() + 15
        while pending:
            _, pending = wait(pending, timeout=15 if simulation else _POLL_S)
            if not pending:
                break
            now = time.monotonic()
            if simulation or now >= renew_at:
                if not store.renew(token, ttl=120):
                    stop.set()
                    raise RuntimeError("Reservation ownership lost")
                renew_at = now + 15
            if progress is not None:
                update = progress.sample(futures, stop.is_set(), now)
                if update is not None:
                    emit(update)
        completed = [Completed(g, f.result(), True) for g, f in futures.items()]
        clean = all(item.result.clean for item in completed)
    except BaseException:
        stop.set()
        wait(set(futures.values()))
        raise
    finally:
        if not store.release(token, clean=clean):
            raise RuntimeError("Claim expired. Verify the worker before recovery.")
    return completed


def _statistics(plan, completed):
    """Use the greater of each worker's own peak and guaranteed cross-worker overlap."""
    observed = {}
    local_peak = 0
    samples = []
    minima = []
    for item in completed:
        result = item.result
        if result.minimum_mib is not None:
            minima.append(result.minimum_mib)
        if not result.clean or result.error:
            continue
        rows = result.valid
        local_peak = max(local_peak, peak([(s["first_s"], s["last_s"]) for s in rows]))
        observed.setdefault(item.group.wave, []).extend(
            (s["receipt"], s["earliest_end"]) for s in rows)
        samples.extend(s["start_ms"] for s in rows)
    p95 = sorted(samples)[math.ceil(.95 * len(samples)) - 1] if samples else None
    return {"peak_clients": max(local_peak, max(map(peak, observed.values()), default=0)), "peak_world": 0,
            "p95_start_ms": p95, "min_launch_available_mib": min(minima, default=None)}


def run(plan: Plan, root, store, *, bindings, emit=lambda _: None, cancel=None):
    """Execute one bounded, preflighted plan. A failed wave stops all further launches."""
    if os.getenv("SWG_PULL_BOARD"):
        raise ValueError("Shared board forbids independent runtime operations")
    preview = plan.summary()
    if plan.blocked:
        raise ValueError(" ".join(plan.blocked))
    rehearsal = plan.kind == "simulation"
    workers = [h.id for h in plan.hosts]
    commands = {}
    if rehearsal:
        if bindings:
            raise ValueError("Rehearsals do not accept client bindings")
        targets = {name: name for name in workers}
    else:
        test_server()  # Require the deployment pin before creating claims or output.
        targets = parse_targets(bindings, workers)
        commands = {name: command(plan.kind, target) for name, target in targets.items()}
    root = Path(root)
    root = _destination(root, exclusive=True)
    stop = cancel if cancel is not None else threading.Event()
    completed = []
    start = time.monotonic()
    run_id = secrets.token_hex(16)
    stopped = ""
    high = 0
    journal = root / "waves"
    journal.mkdir(mode=0o700)
    with _signals(stop), ThreadPoolExecutor(max_workers=min(plan.width, len(workers))) as pool:
        for wave in plan.waves():
            n = wave[0].wave
            if stop.is_set():
                stopped = "Operator interrupted"
            if stopped:
                completed.extend(Completed(g, Outcome(True, stopped), False) for g in wave)
                continue
            owner = f"{run_id}_wave_{n:05d}"
            batch = _dispatch(plan, wave, pool, commands, stop, store, owner, targets, emit)
            high = max(high, sum(item.group.clients for item in batch if item.launched))
            completed.extend(batch)
            receipts = []
            for item in batch:
                g, result = item.group, item.result
                if item.count(rehearsal) != g.clients:
                    stopped = "Earlier wave did not pass"
                receipts.append({"cohort": g.id, "worker": g.host.id, "first": g.first,
                                 "reserved": item.launched, "count": g.clients,
                                 "valid": item.count(rehearsal), "clean": result.clean,
                                 "error": result.error, "errors": result.errors,
                                 "guard_exit": result.guard_exit, "minimum_mib": result.minimum_mib,
                                 "samples": [{**{k: v for k, v in row.items()
                                                  if k not in ("receipt", "earliest_end")},
                                              "received_s": row["receipt"] - start,
                                              "earliest_end_s": row["earliest_end"] - start}
                                             for row in result.valid]})
                if result.cleanup is not None:
                    receipts[-1]["cleanup"] = result.cleanup
                if result.failed_foreground:
                    receipts[-1]["failed_foreground"] = result.failed_foreground
            _save(journal / f"wave_{n:05d}.json", {"owner": owner, "kind": plan.kind, "receipts": receipts})
            emit({"event": "wave_done", "wave": n, "passed": not stopped and not stop.is_set(),
                  "completed": sum(c.count(rehearsal) for c in batch)})
    elapsed = time.monotonic() - start
    valid = sum(c.count(rehearsal) for c in completed)
    cleanup = all(c.result.clean for c in completed)
    passed = valid == plan.clients and cleanup and not stop.is_set()
    # Forward an admission code only when all failed launches were clean refusals.
    # A policy refusal (78) takes priority over a retryable deferral (75).
    failures = {c.result.guard_exit for c in completed
                if c.launched and c.count(rehearsal) != c.group.clients}
    guard_code = max(failures) if cleanup and failures and None not in failures else None
    summary = {"schema_version": 1, "id": plan.id, "kind": plan.kind,
               "run_id": run_id, "plan_sha256": plan.sha256,
               "wasm_sha256": plan.wasm_sha256 if not rehearsal else None,
               "total": plan.clients, "valid": valid, "invalid": plan.clients - valid,
               "peak_reserved": high, "parallel_ceiling": plan.width,
               "planned_waves": preview["planned_waves"], "workers": workers,
               "cohorts": len(completed), "hold_s": plan.hold_s, "timeout_s": plan.timeout_s,
               "stagger_ms": plan.stagger_ms, "elapsed_s": elapsed,
               "interrupted": stop.is_set(), "cleanup_ok": cleanup, "passed": passed,
               "guard_exit": guard_code, **_statistics(plan, completed)}
    publish_fleet(root, [c.report(plan) for c in completed], summary,
                  max_workers=plan.width, interrupted=stop.is_set())
    return summary
