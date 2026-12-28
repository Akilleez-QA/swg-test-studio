"""One reviewed Studio web job. No Tk calls or subprocesses on the UI thread."""
from collections import deque
import os
from pathlib import Path
import re
import threading

from . import runner
from .claims import ClaimStore
from .plan import MAX_HOSTS, read_plan
from .transport import parse_targets


class DesktopJob:
    """Start once, then poll until fleet_result or error. Cancellation is cooperative.

    The queue retains the newest 64 messages, including the terminal event. The
    saved Studio report is authoritative if a busy UI missed earlier wave updates.
    """

    def __init__(self, workspace):
        self._workspace = Path(workspace).absolute()
        self._stop = threading.Event()
        self._lock = threading.Lock()
        self._events = deque(maxlen=64)
        self._started = self._finished = False

    @property
    def running(self):
        with self._lock:
            return self._started and not self._finished

    @property
    def finished(self):
        with self._lock:
            return self._finished

    def poll(self):
        """Drain a bounded snapshot without waiting for a worker or the filesystem."""
        with self._lock:
            events = list(self._events)
            self._events.clear()
            return events

    def cancel(self):
        """Latch a stop even before start. The runner owns cleanup and lease release."""
        self._stop.set()

    def start(self, plan_path, reviewed_sha256, output, *, bindings=(), live=False):
        """Launch the selected action. A live job needs a fresh, explicit target list."""
        with self._lock:
            if self._started:
                raise RuntimeError("Create a new job for another attempt.")
            self._started = True
        # Freeze the UI selection before the caller can edit its fields again.
        targets = tuple(bindings) if type(bindings) in (tuple, list) and len(bindings) <= MAX_HOSTS else None
        try:
            threading.Thread(target=self._execute, name="studio-web-fleet", daemon=False,
                             args=(plan_path, reviewed_sha256, output, targets, live)).start()
        except RuntimeError:
            self._error("Could not start the Studio web coordinator.")

    def _post(self, row):
        with self._lock:
            self._events.append(row)
            if row["event"] in ("fleet_result", "error"):
                self._finished = True

    def _error(self, message):
        self._post({"event": "error", "error": message})

    def _execute(self, path, digest, output, targets, live):
        # Exceptions may contain local paths, command arguments or worker diagnostics.
        # Return only the applicable operator guidance to the window.
        message = "Studio could not read the saved plan. Preview it again."
        try:
            if self._stop.is_set():
                return self._error("Cancelled before launch.")
            if type(digest) is not str or not re.fullmatch("[0-9a-f]{64}", digest):
                return self._error("Preview the plan before starting it.")
            plan = read_plan(path)
            if plan.sha256 != digest:
                return self._error("The plan changed since preview. Preview it again.")
            if plan.blocked:
                return self._error("This plan is blocked. Check the host budgets in the preview.")
            if type(live) is not bool or plan.kind not in (("login", "multi") if live else ("simulation",)):
                return self._error("Choose the action that matches the previewed plan.")
            if targets is None or any(type(target) is not str for target in targets):
                return self._error("Supply one list of worker bindings.")
            if live:
                if os.name != "posix":
                    return self._error("Start live web clients from Linux or macOS.")
                message = "Assign a distinct local or SSH worker to every host."
                parse_targets(targets, [host.id for host in plan.hosts])
            elif targets:
                return self._error("A rehearsal cannot use worker bindings.")

            # The runner also creates this directory exclusively before dispatch.
            message = "Select a new report folder in a writable directory."
            root = Path(output).absolute()
            if os.path.lexists(root):
                return self._error("The report destination already exists. Choose a new folder.")
            if self._stop.is_set():
                return self._error("Cancelled before launch.")
            message = "Studio could not open this workspace's web worker reservations."
            store = ClaimStore(self._workspace / "web-fleet" / "claims.sqlite3")
            if self._stop.is_set():
                return self._error("Cancelled before launch.")
            message = "Studio could not finish this run. Check the output folder and worker reservations."
            summary = runner.run(plan, root, store, bindings=targets, emit=self._post, cancel=self._stop)
        except FileExistsError:
            return self._error("A required location is already in use. Check the workspace and report folder.")
        except (Exception, KeyboardInterrupt, SystemExit):
            return self._error(message)
        self._post({"event": "fleet_result", "report": str(root / "batch-result.json"), "summary": summary})
