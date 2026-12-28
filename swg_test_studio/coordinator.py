"""One bounded queue of Studio suites on one prepared test galaxy."""
from concurrent.futures import FIRST_COMPLETED, ThreadPoolExecutor, wait
from contextlib import contextmanager, nullcontext
from dataclasses import dataclass
from datetime import datetime, timezone
from itertools import permutations
from pathlib import Path
import secrets
import signal
import sys
from threading import Event, current_thread, main_thread

from .backend import environment, plan, studio_lock, validate_environment
from .batch import MAX_RUNS, run_one, write_report
from .collection import is_driver_suite
from .model import ROLE, exact, identifier, validate
from .server_tools import load_tool
from .setup import available_setups, checked_setup
from .store import read_json, write_json


DEFAULT_CLIENTS = 4
MAX_CLIENTS = 5  # Studio environment binding limit
WORLD = {"deployment", "restart", "db_reset", "global_event"}
SCENARIOS = {"studio_action_sequence", "ship_group", "group_affinity_ord", "group_affinity_rryatt"}


def queue_template():
    return {"schema_version": 1, "environment": "environment.json", "clients": DEFAULT_CLIENTS,
            "runs": [{"id": "first", "suite": "login_relogin"},
                     {"id": "second", "suite": "login_relogin"},
                     {"id": "travel", "suite": "gamma_shuttle", "depends_on": ["first"],
                      "resources": ["station_terminal"]}]}


@dataclass
class Queue:
    env: dict
    clients: dict
    jobs: list

    def preview(self):
        project = self.env.get("project") or Path(self.env["folder"]).parent.name
        return {"project": project, "clients": self.clients,
                "max_workers": len(self.clients), "runs": [
                    dict(job, suite=job["suite"]["id"], roles=job["suite"]["roles"])
                    for job in self.jobs]}


def client_pool(env, clients):
    if type(clients) is int:
        if not 1 <= clients <= len(env["bindings"]):
            raise ValueError(f"Requested {clients} protocol clients. Supply enough distinct profile bindings "
                             f"or choose a smaller pool (1–{MAX_CLIENTS}).")
        clients = [{"id": name} for name in list(env["bindings"])[:clients]]
    if not isinstance(clients, list) or not 1 <= len(clients) <= MAX_CLIENTS:
        raise ValueError(f"Choose 1–{MAX_CLIENTS} protocol clients")
    pool = {}
    for entry in clients:
        if not isinstance(entry, dict):
            raise ValueError("A client needs a profile binding ID")
        client = {"kind": "protocol", "roles": [], **entry}
        exact(client, ("id", "kind", "roles"), "client")
        name = client["id"]
        if client["kind"] != "protocol":
            raise ValueError("Only protocol clients can replay suites. Windows graphical input is unsupported.")
        if not isinstance(name, str) or name not in env["bindings"] or name in pool:
            raise ValueError("Each client must name a distinct environment binding")
        roles = client["roles"]
        if not isinstance(roles, list) or any(not isinstance(r, str) or not ROLE.fullmatch(r) for r in roles):
            raise ValueError("Client roles must be a list of Studio roles")
        pool[name] = client
    return pool


def assignment(job, clients, busy):
    """Try whole rosters. A flexible role cannot strand a later constrained one."""
    roles = job["suite"]["roles"]
    for names in permutations((key for key in clients if key not in busy), len(roles)):
        bound = dict(zip(roles, names))
        if all(job["bindings"].get(role, key) == key and
               (not clients[key]["roles"] or role in clients[key]["roles"]) for role, key in bound.items()):
            return bound
    return None


def bind(env, assignment):
    return dict(env, bindings={role: env["bindings"][key] for role, key in assignment.items()})


def queue_jobs(entries, pool, lookup):
    """Validate the shared scheduling fields independently of the selected driver."""
    if not isinstance(entries, list) or not 1 <= len(entries) <= MAX_RUNS:
        raise ValueError(f"Select 1–{MAX_RUNS} queue entries")
    jobs, seen = [], set()
    for entry in entries:
        if not isinstance(entry, dict):
            raise ValueError("Expected a queue entry")
        job = {"resources": [], "depends_on": [], "bindings": {}, "exclusive": False, **entry}
        exact(job, ("id", "suite", "resources", "depends_on", "bindings", "exclusive"), "queue entry")
        name = identifier(job["id"])
        if name in seen:
            raise ValueError("Duplicate queue ID: " + name)
        for field in ("resources", "depends_on"):
            values = job[field]
            if not isinstance(values, list) or len({identifier(v) for v in values}) != len(values):
                raise ValueError(field + " requires distinct IDs")
        if not set(job["depends_on"]) <= seen:
            raise ValueError("Dependencies must reference earlier queue IDs")
        seen.add(name)
        suite = lookup(identifier(job["suite"]))
        job["suite"] = suite
        if (type(job["exclusive"]) is not bool or not isinstance(job["bindings"], dict) or
                not set(job["bindings"]) <= set(suite["roles"])):
            raise ValueError("Expected a boolean exclusive flag and bindings from suite roles to client IDs")
        bound = assignment(job, pool, set())
        if bound is None:
            raise ValueError("No compatible client roster for " + name)
        if WORLD.intersection(job["resources"]):
            job["exclusive"] = True
        jobs.append(job)
    return jobs


def prepare(env, clients, entries, library):
    pool = client_pool(validate_environment(env), clients)
    env = dict(env, bindings={key: env["bindings"][key] for key in pool})

    def lookup(name):
        suite = library.get(name)
        if is_driver_suite(suite) or not suite["roles"]:
            raise ValueError("The coordinator requires Studio gameplay suites with character roles")
        return validate(suite, runnable=True)

    jobs = queue_jobs(entries, pool, lookup)
    for job in jobs:
        suite = job["suite"]
        bound = assignment(job, pool, set())
        selected = plan(suite, bind(env, bound))
        kinds = {case["kind"] for case in selected["manifest"]["tests"]}
        if selected["effects"]["creates_dedicated_character"] or not kinds <= SCENARIOS | {
                "protocol_session", "studio_journey"}:
            raise ValueError("Coordinated replay requires existing characters and approved gameplay actions")
        resources = set(job["resources"])
        job["requires_preservation"] = bool(kinds & SCENARIOS)
        if "ship_group" in kinds or any(
                action["kind"] in ("launch", "land") for case in selected["manifest"]["tests"]
                if case["kind"] == "studio_action_sequence" for action in case["options"]["actions"]):
            resources.add("ord_space")
        job["resources"] = sorted(resources)
        if kinds & {"group_affinity_ord", "group_affinity_rryatt"}:
            job["exclusive"] = True
    return Queue(env, pool, jobs)


def prepare_queue(path, library):
    data = read_json(path)
    if isinstance(data, dict):
        data.setdefault("clients", DEFAULT_CLIENTS)
    exact(data, ("schema_version", "environment", "clients", "runs"), "queue")
    if type(data["schema_version"]) is not int or data["schema_version"] != 1:
        raise ValueError("Unsupported queue version")
    profile = data["environment"]
    if not isinstance(profile, str) or not profile.strip() or any(ord(c) < 32 for c in profile):
        raise ValueError("A queue needs one environment JSON path")
    return prepare(environment(Path(path).parent / profile), data["clients"], data["runs"], library)


def prepare_selection(names, clients, library, workspace, *, profile, project, source):
    if profile is None:
        setups = available_setups(workspace, source=source)
        if not project and len(setups) == 1:
            project = next(iter(setups))
        if project not in setups:
            raise ValueError("Select one verified Docker test server for this queue")
        profile = setups[project]
    return prepare(profile, clients, [{"id": name, "suite": name} for name in names], library)


def dispatch(queue, run, results, emit, cancelled):
    """Only this thread owns the pending list and reserves or releases clients."""
    pending = queue.jobs.copy()
    active = {}
    stopped = None

    def finish(job, clients, row):
        result = dict(row, id=job["id"], suite=job["suite"]["id"], clients=clients,
                      resources=job["resources"], exclusive=job["exclusive"])
        results[job["id"]] = result
        emit({"event": "batch_job_finished", **result})

    def skip(job, reason):
        finish(job, {}, {"passed": False, "skipped": True, "error": reason})

    with ThreadPoolExecutor(max_workers=len(queue.clients)) as pool:
        while pending or active:
            # Continue polling during active-only waits. A cancellation may
            # need to wake an in-flight multi-client observation barrier.
            if active and cancelled():
                stopped = "Queue cancelled before assignment"
            busy = {key for _, bound in active.values() for key in bound.values()}
            resources = {key for job, _ in active.values() for key in job["resources"]}
            exclusive = any(job["exclusive"] for job, _ in active.values())
            for job in pending.copy():
                if cancelled():
                    stopped = "Queue cancelled before assignment"
                if stopped:
                    pending.remove(job)
                    skip(job, stopped)
                    continue
                if job.get("blocked"):
                    pending.remove(job)
                    skip(job, job["blocked"])
                    continue
                # World changes are ordered barriers. No backfill across one.
                if exclusive or job["exclusive"] and (active or pending[0] is not job):
                    break
                deps = job["depends_on"]
                if any(dep in results and not results[dep]["passed"] for dep in deps):
                    pending.remove(job)
                    skip(job, "Dependency did not pass")
                    continue
                if not all(dep in results for dep in deps) or resources.intersection(job["resources"]):
                    continue
                bound = assignment(job, queue.clients, busy)
                if bound is None:
                    continue
                pending.remove(job)
                busy.update(bound.values())
                resources.update(job["resources"])
                exclusive = job["exclusive"]
                emit({"event": "batch_job_started", "id": job["id"], "suite": job["suite"]["id"],
                      "clients": bound, "resources": job["resources"], "exclusive": exclusive})
                worker = dict(job, env=bind(queue.env, bound))
                active[pool.submit(run, worker)] = job, bound
            if active:
                done, _ = wait(active, timeout=.25, return_when=FIRST_COMPLETED)
                for future in done:
                    job, bound = active.pop(future)
                    try:
                        row = future.result()
                    except Exception as exc:
                        row = {"passed": False, "error": type(exc).__name__ + ": " + str(exc),
                               "cleanup_failed": True}
                    if row.get("cleanup_failed"):
                        stopped = "Queue stopped because client cleanup could not be verified"
                    finish(job, bound, row)
    return not cancelled()


@contextmanager
def cancellation():
    # Interrupting submit()/wait() can lose track of a running child. Drain
    # instead, including during startup and the server's shutdown sequence.
    cancel = Event()
    previous = {}
    try:
        if current_thread() is main_thread():
            for signum in (signal.SIGINT, signal.SIGTERM):
                previous[signum] = signal.signal(signum, lambda *_: cancel.set())
        yield cancel
    finally:
        for signum, handler in previous.items():
            signal.signal(signum, handler)


def run_queue(queue, workspace, emit, *, managed=False, keep_running=False):
    from .docker_runtime import active_server, plain_login

    if sys.platform != "linux":
        raise ValueError("Coordinated replay requires Linux/WSL")
    workspace = Path(workspace).absolute()
    operation = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S") + "-" + secrets.token_hex(4)
    root = workspace / "batches" / operation
    env = queue.env
    driver, folder, *_ = checked_setup(env)
    results = {}
    with studio_lock(workspace), cancellation() as cancel, \
            driver.coordinator_lock(driver.REPO / "StarWarsGalaxies", folder) as locks:
        # Repeat identity checks under both locks, before any startup or login.
        _, _, _, _, schema, _, roster = checked_setup(env)
        if any(job["requires_preservation"] for job in queue.jobs):
            load_tool("zones/protocol_preservation.py").require_scope(folder.parent.name, schema)
        if not all(roster.values()):
            raise ValueError("Every coordinated slot needs an existing registered character")
        if any((folder / "fixture/teststudio").glob("*.control")):
            raise ValueError("Stop recording before starting the coordinator")
        root.mkdir(mode=0o700, parents=True)
        write_json(root / "queue.json", queue.preview())
        emit({"event": "batch_started", "runs": len(queue.jobs), "max_workers": len(queue.clients),
              "clients": list(queue.clients), "evidence": str(root)})

        def cancelled():
            if (root / "cancel").is_file():
                cancel.set()
            return cancel.is_set()

        server = nullcontext()
        if managed and not cancelled():
            server = active_server(env, keep_running=keep_running, emit=emit, locks=locks,
                                   login_only=all(plain_login(job["suite"]) for job in queue.jobs))
        error = None
        try:
            with server:
                dispatch(queue, lambda job: run_one(root, job, locks=locks), results, emit, cancelled)
        except Exception as exc:
            # A startup or shutdown failure must survive in both aggregate
            # reports even when all individually executed suites passed.
            error = type(exc).__name__ + ": " + str(exc)
        return write_report(root, queue.jobs, results, not cancelled(), len(queue.clients), error=error)
