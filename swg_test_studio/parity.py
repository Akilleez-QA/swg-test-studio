"""Explicit local Node parity backend. It never manages a server or opens Stage 5 profiles."""
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import re
import secrets
import selectors
import shutil
import stat
import subprocess
import sys
from threading import Barrier, Event, Lock
import time

from .backend import studio_lock
from .batch import write_report
from .coordinator import Queue, cancellation, client_pool, dispatch, queue_jobs
from .model import exact
from .store import read_json, write_json


SLOTS = ("alpha", "beta", "gamma", "delta")
BACKEND = "local-parity-node"


def template():
    return {"schema_version": 1, "backend": BACKEND, "mode": "validate",
            "runs": [{"id": "observe_" + key, "suite": "observe", "bindings": {"actor": key}}
                     for key in SLOTS] + [{"id": "observe_reuse", "suite": "observe"}]}


def prepare_node(path):
    data = read_json(path)
    exact(data, ("schema_version", "backend", "mode", "runs"), "local Node queue")
    if (type(data["schema_version"]) is not int or data["schema_version"] != 1
            or data["backend"] != BACKEND or data["mode"] not in ("validate", "observe")):
        raise ValueError("Expected an explicit local-parity-node v1 queue")
    if data["mode"] == "validate" and data != template():
        raise ValueError("Validation needs the four pinned observations and one unbound reuse")

    def lookup(name):
        if name != "observe":
            raise ValueError("Only read-only parity observations are supported")
        return {"id": name, "roles": ["actor"]}

    env = {"project": BACKEND, "bindings": {key: key for key in SLOTS},
           "mode": data["mode"]}
    clients = client_pool(env, len(SLOTS))
    return Queue(env, clients, queue_jobs(data["runs"], clients, lookup))


def preview(queue):
    plan = dict(queue.preview(), backend=BACKEND, mode=queue.env["mode"])
    return dict(plan, queue_sha256=digest(plan))


# One canonical, durable claim across checkouts and workspaces. W1 also has
# to exclude non-cooperating legacy sessions throughout the window.
LEASE = Path("/private/tmp/swg-studio-node-swg-44453.lease")
WORKER = Path(__file__).with_name("parity_worker.mjs")
HASHES = read_json(Path(__file__).with_name("parity_modules.json"))
SHA = re.compile("[0-9a-f]{64}")
RELEASE_SECONDS = 480


def digest(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True).encode()).hexdigest()


def stamp():
    return {"monotonic_ns": time.monotonic_ns(), "utc": datetime.now(timezone.utc).isoformat()}


def private(path, directory=False):
    info = path.lstat()
    mode = stat.S_IFDIR | 0o700 if directory else stat.S_IFREG | 0o600
    if info.st_uid != os.getuid() or info.st_mode != mode or not directory and info.st_nlink != 1:
        raise ValueError("Operator files must be private, owned, unlinked 0600 files in a 0700 directory")
    return path


def profile_set(folder):
    private(folder, directory=True)
    profiles = {}
    for key in SLOTS:
        path = private(folder / (key + ".json"))
        try:
            profile = read_json(path, max_bytes=1024)
            exact(profile, ("username", "characterId", "scene"), "slot profile")
            if not (all(type(v) is str for v in profile.values())
                    and re.fullmatch("[a-zA-Z0-9_-]{1,64}", profile["username"])
                    and re.fullmatch("[1-9][0-9]{0,18}", profile["characterId"])
                    and int(profile["characterId"]) < 2**63
                    and re.fullmatch("[a-z][a-z0-9_]{0,63}", profile["scene"])):
                raise ValueError()
            profiles[key] = profile
        except ValueError:
            raise ValueError("Invalid private profile for " + key) from None
    for field in ("username", "characterId"):
        if len({v[field].casefold() for v in profiles.values()}) != len(SLOTS):
            raise ValueError("Need four distinct dedicated accounts and characters")
    return profiles


def operator(queue, path):
    private(path.parent, directory=True)
    permit = read_json(private(path))
    exact(permit, ("operator", "exclusive", "dedicated", "expires", "server_sha256",
                   "queue_sha256", "web_client"), "W1 permit")
    if (permit["operator"] != "W1" or permit["exclusive"] is not True or permit["dedicated"] is not True
            or type(permit["expires"]) is not int or not 0 < permit["expires"] - time.time() <= 3600
            or permit["queue_sha256"] != preview(queue)["queue_sha256"]
            or not isinstance(permit["server_sha256"], str) or not SHA.fullmatch(permit["server_sha256"])):
        raise ValueError("Need a current exclusive W1 permit for this queue and build")
    library = Path(permit["web_client"])
    if not library.is_absolute() or any(
            hashlib.sha256((library / name).read_bytes()).hexdigest() != sha for name, sha in HASHES.items()):
        raise ValueError("Unverified web client module set")
    profiles = profile_set(path.parent)
    binding = digest([profiles, permit["server_sha256"], HASHES, WORKER.read_bytes().hex()])
    proof = path.parent / "validated.json"
    if queue.env["mode"] != "validate" and read_json(private(proof)).get("binding") != binding:
        raise ValueError("This build and roster require a successful four-client validation")
    permit["web_client"] = str(library.resolve(strict=True))
    return permit, profiles, binding


def runtime():
    if sys.platform != "darwin":
        raise ValueError("The local parity operator runs on the Mac host only")
    node = shutil.which("node")
    if not node or subprocess.check_output([node, "--version"], env={}, timeout=5).strip() != b"v24.4.0":
        raise ValueError("Select the verified Mac Node v24.4.0 installation")
    return str(Path(node).resolve(strict=True))


def confirm(attempt, proof):
    """Operator assertion after checking independent, attempt-specific server evidence."""
    if not SHA.fullmatch(proof):
        raise ValueError("Expected the SHA-256 of W1's private release evidence")
    request = read_json(private(attempt / "release-request.json"))
    if request["operation"] != read_json(LEASE / "owner.json")["operation"] or attempt.name != request["job"]:
        raise ValueError("Stale release request")
    write_json(attempt / "release.json", dict(request, evidence_sha256=proof))
    return {"event": "operator_confirmed", "job": request["job"], "slot": request["slot"]}


def verify_release(folder, slot, emit):
    request = {"operation": folder.parent.name, "job": folder.name, "slot": slot,
               "nonce": secrets.token_hex(16)}
    write_json(folder / "release-request.json", request)
    emit({"event": "verify_save_and_unload", "attempt": str(folder), "slot": slot})
    deadline = time.monotonic() + RELEASE_SECONDS
    path = folder / "release.json"
    while time.monotonic() < deadline:
        if path.exists():
            try:
                receipt = read_json(private(path))
            except ValueError:
                time.sleep(.1)
                continue
            proof = receipt.pop("evidence_sha256", None)
            return receipt == request and isinstance(proof, str) and bool(SHA.fullmatch(proof))
        time.sleep(.2)
    return False


class Peer:
    """One process, one private input pipe, one bounded stream of observations."""

    def __init__(self, node, folder, slot, window):
        self.directory = folder / "session"
        self.directory.mkdir(mode=0o700)
        self.timeline = folder / "events.jsonl"
        self.window = window
        self.buffer = b""
        self.port = None
        self.slot = slot
        self.process = subprocess.Popen(
            [node, str(WORKER)], cwd=self.directory, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
            stderr=subprocess.DEVNULL, start_new_session=True, bufsize=0,
            env={"HOME": str(self.directory), "TMPDIR": str(self.directory), "TZ": "UTC"})

    def record(self, event, **data):
        when = stamp()
        with self.timeline.open("a", encoding="utf-8") as output:
            print(json.dumps(dict(when, event=event, **data)), file=output)
        return when["monotonic_ns"]

    def send(self, line):
        data = (line + "\n").encode()
        if self.process.stdin.write(data) != len(data):
            raise ValueError("Incomplete worker control message")

    def receive(self, event, timeout=90):
        deadline = time.monotonic() + timeout
        with selectors.DefaultSelector() as selector:
            selector.register(self.process.stdout, selectors.EVENT_READ)
            while b"\n" not in self.buffer:
                self.window.guard()
                if time.monotonic() > deadline:
                    raise TimeoutError("Timed out waiting for " + event)
                if selector.select(.2):
                    chunk = os.read(self.process.stdout.fileno(), 1024)
                    if not chunk or len(self.buffer) > 4096:
                        raise ValueError("Worker channel closed or invalid")
                    self.buffer += chunk
        line, self.buffer = self.buffer.split(b"\n", 1)
        message = json.loads(line)
        if message.get("event") != event:
            raise ValueError("Missing " + event)
        return message

    def observe(self, config):
        self.record("started", pid=self.process.pid)
        self.window.guard()
        self.send(json.dumps(config))
        for event in ("connecting", "authorizing", "selecting", "loading", "ready"):
            self.receive(event)
            self.record(event)
        count = self.receive("objects")["count"]
        if type(count) is not int or count <= 0:
            raise ValueError("Missing actor baseline")
        self.record("objects", count=count)
        self.window.observe(self)

    def sample(self, index):
        token = secrets.token_hex(16)
        start = self.record("round_start", index=index)
        self.send(token)
        message = self.receive("reply", 68)
        port = message.get("port")
        if (message.get("challenge") != token or type(port) is not int or not 0 < port < 65536
                or self.port not in (None, port)):
            raise ValueError("Stale or mismatched game peer observation")
        self.port = port
        return start, self.record("matched_clock_reply", index=index)

    def close(self):
        child = self.process
        try:
            self.record("leave_requested")
            self.send("leave")
        except (OSError, ValueError):
            pass
        try:
            output, _ = child.communicate(timeout=165)
        except subprocess.TimeoutExpired:
            # Only this child. A forced close never authorizes reuse.
            child.kill()
            child.communicate()
            self.record("timeout")
            return False
        self.record("exit", code=child.returncode)
        events = [json.loads(line)["event"] for line in (self.buffer + output).splitlines()]
        # A cancellation while loading or sampling can leave observations in
        # the pipe. Never treat a second exit, error or reconnect as a drain.
        prior = {"connecting", "authorizing", "selecting", "loading", "ready", "objects", "reply"}
        if child.returncode or events[-2:] != ["leaving", "loggedOut"] or not set(events[:-2]) <= prior:
            return False
        self.directory.rmdir()  # refuse unexpected residue
        self.record("loggedOut_and_exited")
        return True


class Window:
    def __init__(self, root, validate, cancelled, expires):
        self.root, self.validate = root, validate
        self.cancelled, self.expires = cancelled, expires
        self.stop = Event()
        self.barrier = Barrier(len(SLOTS))
        self.lock = Lock()
        self.ports = set()
        self.continuing = {}
        self.intervals = {}

    def abort(self):
        self.stop.set()
        self.barrier.abort()

    def lost_peer(self):
        # While the three continuing slots are parked, no output is expected.
        # A queued failure or EOF must block reuse even before process exit.
        with self.lock:
            for peer in self.continuing.values():
                if peer.process.poll() is not None or peer.buffer:
                    return True
                with selectors.DefaultSelector() as selector:
                    selector.register(peer.process.stdout, selectors.EVENT_READ)
                    if selector.select(0):
                        return True
        return False

    def guard(self):
        if (self.stop.is_set() or self.cancelled() or self.lost_peer() or time.time() >= self.expires or
                read_json(LEASE / "owner.json")["operation"] != self.root.name):
            raise ValueError("Stopped or lost exclusive window")

    def rendezvous(self, timeout=180):
        self.guard()
        if self.validate:
            self.barrier.wait(timeout=timeout)

    def observe(self, peer):
        # Alpha leaves first. The remaining three enter the same barrier
        # again with the *next* assignment on the released slot.
        name = peer.directory.parent.name
        rounds = [1] if name == "observe_reuse" else [0]
        if self.validate and peer.slot != "alpha":
            rounds.append(1)
        for wave in rounds:
            self.rendezvous(RELEASE_SECONDS + 310 if wave else 180)
            if self.validate and wave:
                with self.lock:
                    self.continuing.pop(peer.slot, None)
            _, lower = peer.sample(2 * wave)
            with self.lock:
                if self.validate and wave == rounds[0]:
                    if peer.port in self.ports:
                        raise ValueError("Duplicate connected game socket")
                    self.ports.add(peer.port)
            self.rendezvous()
            if self.stop.wait(.5):
                raise ValueError("Stopped before second observation")
            upper, _ = peer.sample(2 * wave + 1)
            with self.lock:
                self.intervals.setdefault(wave, {})[name] = (lower, upper)
                if self.validate and peer.slot != "alpha" and wave == 0:
                    self.continuing[peer.slot] = peer
            self.rendezvous()
            if self.validate and peer.slot == "alpha":
                timestamps = self.intervals[wave]
                start = max(t[0] for t in timestamps.values())
                end = min(t[1] for t in timestamps.values())
                if len(timestamps) != len(SLOTS) or end <= start:
                    raise ValueError("No verified four-way overlap")
                write_json(self.root / f"overlap-{wave}.json",
                           {"jobs": sorted(timestamps), "start_ns": start, "end_ns": end,
                            "distinct_udp_peers": len(SLOTS), **stamp()})
            self.rendezvous()


def run_peer(job, window, node, library, profiles, emit):
    folder = window.root / job["id"]
    slot = job["env"]["bindings"]["actor"]
    row = {"folder": str(folder), "passed": False, "cleanup_failed": True, "assigned": stamp()}
    peer = None
    if window.stop.is_set() or window.cancelled():
        window.abort()
        return dict(row, cleanup_failed=False, skipped=True, error="Stopped before launch")
    try:
        folder.mkdir(mode=0o700)
        window.guard()
        write_json(folder / "pending.json", {"slot": slot, **row["assigned"]})
        peer = Peer(node, folder, slot, window)
        peer.observe({"root": library, "hashes": HASHES, "profile": profiles[slot]})
        row["passed"] = True
    except Exception as exc:
        row["error"] = type(exc).__name__ + " during local Node observation"
        window.abort()
    finally:
        try:
            if peer and peer.close() and verify_release(folder, slot, emit):
                row.update(cleanup_failed=False, released=stamp())
                write_json(folder / "released.json", {"slot": slot, **row["released"]})
                (folder / "pending.json").unlink()
        except Exception:
            row["cleanup_failed"] = True
        if row["cleanup_failed"]:
            window.abort()
            row.update(passed=False, error="Client exit, save or removal unverified. Hold realm lease.")
        write_json(folder / "result.json", dict(row, slot=slot))
    return row


def run_node(queue, path, workspace, emit):
    node = runtime()
    path = Path(path).absolute()
    results = {}
    root = Path(workspace).absolute() / "batches" / secrets.token_hex(16)
    with studio_lock(workspace), cancellation() as cancel:
        permit, profiles, binding = operator(queue, path)
        plan = preview(queue)
        validate = plan["mode"] == "validate"
        root.mkdir(mode=0o700, parents=True)
        write_json(root / "queue.json", plan)
        write_json(root / "module-hashes.json", HASHES)
        owner = {"operation": root.name, "pid": os.getpid(), "server_sha256": permit["server_sha256"],
                 "slots": list(SLOTS), **stamp()}
        # The private one-use permit and persistent lease fence independent
        # attempts. Never recover an interrupted operator window automatically.
        write_json(path.with_name(path.name + ".used"), owner)
        LEASE.mkdir(mode=0o700)
        write_json(LEASE / "owner.json", owner)
        write_json(root / "owner.json", owner)
        emit({"event": "batch_started", "runs": len(queue.jobs), "max_workers": len(SLOTS),
              "clients": list(SLOTS), "backend": BACKEND, "evidence": str(root)})

        def cancelled():
            if (root / "cancel").is_file():
                cancel.set()
            return cancel.is_set()

        window = Window(root, validate, cancelled, permit["expires"])

        def run(job):
            try:
                return run_peer(job, window, node, permit["web_client"], profiles, emit)
            except Exception:
                # A report write can fail even after a verified logout.
                window.abort()
                raise

        def stopped():
            try:
                window.guard()
            except (OSError, KeyError, ValueError):
                window.abort()
            return window.stop.is_set()

        dispatch(queue, run, results, emit, stopped)
        clean = not any(row.get("cleanup_failed") for row in results.values())
        if read_json(LEASE / "owner.json") != owner:
            clean = False
        error = None
        if not clean:
            error = "Unverified release. W1 must reconcile the retained realm lease."
        elif stopped() and not cancelled():
            error = "Local Node window expired or observation failed"
        report = write_report(root, queue.jobs, results, not cancelled(), len(SLOTS), error=error)
        if clean:
            if validate and report["passed"]:
                write_json(path.parent / "validated.json", {"operation": root.name, "binding": binding},
                           replace=True)
            (LEASE / "owner.json").unlink()
            LEASE.rmdir()
        return dict(report, backend=BACKEND, lease_released=clean)
