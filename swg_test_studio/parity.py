"""Explicit local Node parity backend. It never manages a server or opens Stage 5 profiles."""
from concurrent.futures import ThreadPoolExecutor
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
from threading import Barrier, BrokenBarrierError, Event, Lock
import time

from . import actions, gameplay, driver_claim
from .backend import studio_lock
from .batch import write_report
from .coordinator import DEFAULT_CLIENTS, MAX_CLIENTS, Queue, cancellation, client_pool, dispatch, queue_jobs
from .model import exact
from .store import read_json, write_json


POOL = ("alpha", "beta", "gamma", "delta", "epsilon", "zeta", "eta", "theta", "iota", "kappa")
SLOTS = POOL[:DEFAULT_CLIENTS]
BACKEND = "local-parity-node"
PARTNER = dict(zip(SLOTS, ("beta", "alpha", "delta", "gamma")))


def pool_slots(clients):
    if type(clients) is int and 1 <= clients <= MAX_CLIENTS:
        return POOL[:clients]
    if (type(clients) is list and 1 <= len(clients) <= MAX_CLIENTS and
            all(s in POOL for s in clients) and len(set(clients)) == len(clients)):
        return tuple(clients)
    raise ValueError(f"Choose from 1 to {MAX_CLIENTS} distinct local clients")


def sized(data, count):
    pool_slots(count)
    return data if count == DEFAULT_CLIENTS else dict(data, clients=count)


def admission(names):
    """Independent admission of one slot or reciprocal sight of one pair."""
    slots = pool_slots(list(names))
    if len(slots) > 2:
        raise ValueError("Admit a single client or one required pair")
    roles = ("actor",) if len(slots) == 1 else ("first", "second")
    return dict(schema_version=1, backend=BACKEND, mode="admit", clients=list(slots),
                runs=[dict(id="admit", suite="admit", bindings=dict(zip(roles, slots)))])


def template(*, visibility=False):
    # Legacy four-client diagnostic. Never expand its barrier with the pool.
    return {"schema_version": 1, "backend": BACKEND, "mode": "visibility" if visibility else "validate",
            "runs": [{"id": "observe_" + key, "suite": "observe", "bindings": {"actor": key}}
                     for key in SLOTS] + [{"id": "observe_reuse", "suite": "observe"}]}


def prepare_node(path):
    data = read_json(path)
    if not isinstance(data, dict):
        raise ValueError("Expected a local Node queue")
    slots = pool_slots(data.pop("clients", DEFAULT_CLIENTS))
    observation = data.pop("observation", None) if data.get("mode") == "view738" else None
    exact(data, ("schema_version", "backend", "mode", "runs"), "local Node queue")
    mode = data["mode"]
    if (type(data["schema_version"]) is not int or data["schema_version"] != 1
            or data["backend"] != BACKEND or mode not in
            ("admit", "validate", "visibility", "observe", "gameplay", "actions", "view738")):
        raise ValueError("Expected an explicit local-parity-node v1 queue")
    if mode in ("validate", "visibility") and (slots != SLOTS or data != template(visibility=mode == "visibility")):
        raise ValueError("The legacy four-client diagnostic cannot change its roster")
    if mode == "admit" and dict(data, clients=list(slots)) != admission(slots):
        raise ValueError("Admission must use the exact named slot or pair")

    if mode == "view738":
        from .view738 import validate_queue
        validate_queue(data, slots, observation)

    def lookup(name):
        if mode == "view738":
            return {"id": name, "roles": ["fresh"]}
        if mode == "admit":
            return {"id": name, "roles": ["actor"] if len(slots) == 1 else ["first", "second"]}
        if name != "observe":
            raise ValueError("Only read-only parity observations are supported")
        return {"id": name, "roles": ["actor"]}

    env = {"project": BACKEND, "bindings": {key: key for key in slots},
           "mode": data["mode"]}
    clients = client_pool(env, len(slots))
    playing = data["mode"] in ("gameplay", "actions")
    jobs = queue_jobs(data["runs"], clients, gameplay.lookup if playing else lookup)
    if mode == "view738":
        jobs[0].update(case=gameplay.BANDOLIER, observation=observation)
    if mode == "admit":
        jobs[0]["case"] = "admit"
    if playing:
        gameplay.describe(jobs)
        if any("action" in job for job in jobs) != (data["mode"] == "actions"):
            raise ValueError("Typed actions require an explicit actions queue")
        for job in jobs:
            if job.get("action") == "graphical":
                slot = job["bindings"]["viewer"]
                clients[slot].update(kind="graphical", roles=["viewer"])
                if any(slot in other["bindings"].values() for other in jobs if other is not job):
                    raise ValueError("A dedicated graphical slot cannot be used by another session")
    elif data["mode"] == "visibility":
        for job in jobs:
            job["partner"] = PARTNER[job["bindings"].get("actor", "alpha")]
    return Queue(env, clients, jobs)


def preview(queue):
    plan = dict(queue.preview(), backend=BACKEND, mode=queue.env["mode"])
    return dict(plan, queue_sha256=digest(plan))


# One canonical, durable claim across checkouts and workspaces. The tester also has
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


def profile_set(folder, slots=SLOTS):
    private(folder, directory=True)
    profiles = {}
    for key in slots:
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
        if len({v[field].casefold() for v in profiles.values()}) != len(slots):
            raise ValueError("Need distinct dedicated accounts and characters for each slot")
    return profiles


def generation(profiles, server):
    worker_code = {p.name: hashlib.sha256(p.read_bytes()).hexdigest()
                   for p in WORKER.parent.iterdir() if p.suffix in (".mjs", ".swift", ".py")}
    return digest([profiles, server, HASHES, worker_code])


def admission_file(folder, slot):
    return folder / ("admitted-" + slot + ".json")


def admissions(folder, permit, profiles):
    """Only an exact, current, independently released admission can bind a slot."""
    requested = permit["admissions"]
    if not isinstance(requested, dict) or not requested or not requested.keys() <= profiles.keys():
        raise ValueError("Identify the admitted slots in this queue")
    found = {}
    for slot, operation in requested.items():
        if type(operation) is not str or not re.fullmatch("[a-f0-9]{32}", operation):
            raise ValueError("Invalid slot admission operation")
        try:
            record = read_json(private(admission_file(folder, slot)))
        except FileNotFoundError:
            continue
        expected = generation({slot: profiles[slot]}, permit["server_sha256"])
        if (record.get("operation") == operation and record.get("binding") == expected and
                type(record.get("expires")) is int and record["expires"] > time.time()):
            found[slot] = record
    if not found:
        raise ValueError("No current slot admissions for this build and roster")
    return found


def operator(queue, path):
    private(path.parent, directory=True)
    permit = read_json(private(path))
    fields = ("operator", "exclusive", "dedicated", "expires", "server_sha256", "queue_sha256", "web_client")
    mode = queue.env["mode"]
    scoped = mode in ("observe", "gameplay", "actions") and "admissions" in permit
    if scoped:
        fields += ("admissions",)
    if mode in ("gameplay", "actions"):
        fields += ("fixtures_sha256",) if scoped else ("fixtures_sha256", "visibility_operation")
    if queue.env["mode"] == "actions":
        fields += ("authorized_actions",)
        expected = {job["id"]:job["suite"]["id"] for job in queue.jobs if "action" in job}
        permitted = permit.get("authorized_actions")
        if (not isinstance(permitted, dict) or not permitted or
                any(k not in expected or expected[k] != v for k, v in permitted.items())):
            raise ValueError("Bind each approved action ID to its exact operation")
    exact(permit, fields, "tester permit")
    if (permit["operator"] not in ("W2", "W3", "W4", "W5", "W6", "W7", "W8", "W9", "W10") or permit["exclusive"] is not True or permit["dedicated"] is not True
            or type(permit["expires"]) is not int or not 0 < permit["expires"] - time.time() <= 3600
            or permit["queue_sha256"] != preview(queue)["queue_sha256"]
            or not isinstance(permit["server_sha256"], str) or not SHA.fullmatch(permit["server_sha256"])):
        raise ValueError("Need a current exclusive tester permit for this queue and build")
    library = Path(permit["web_client"])
    if not library.is_absolute() or any(
            hashlib.sha256((library / name).read_bytes()).hexdigest() != sha for name, sha in HASHES.items()):
        raise ValueError("Unverified web client module set")
    profiles = profile_set(path.parent, tuple(queue.clients))
    binding = generation(profiles, permit["server_sha256"])
    proof = path.parent / "validated.json"
    if scoped:
        approved = admissions(path.parent, permit, profiles)
        if mode == "observe" and approved.keys() != profiles.keys():
            raise ValueError("Select only admitted slots for unbound observations")
        permit["approved_slots"] = approved
        permit["visible_pairs"] = [[a,b] for a in approved for b in approved if a < b and
                approved[a].get("partner") == b and approved[b].get("partner") == a and
                approved[a]["operation"] == approved[b]["operation"]]
        permit["expires"] = min(permit["expires"], *(r["expires"] for r in approved.values()))
    elif mode not in ("admit", "validate", "visibility", "view738"):
        receipt = read_json(private(proof))
        if receipt.get("binding") != binding:
            raise ValueError("This build and roster require a successful validation of the exact pool")
        if queue.env["mode"] in ("gameplay", "actions"):
            operation = permit["visibility_operation"]
            if (not isinstance(operation, str) or not re.fullmatch("[a-f0-9]{32}", operation)
                    or receipt.get("operation") != operation or receipt.get("mode") != "visibility"
                    or type(receipt.get("expires")) is not int or receipt["expires"] <= time.time()):
                raise ValueError("Need this window's successful, current visibility operation")
            permit["expires"] = min(permit["expires"], receipt["expires"])
        permit["visible_pairs"] = receipt.get("visible_pairs", [])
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
        raise ValueError("Expected the SHA-256 of the tester's private release evidence")
    request = read_json(private(attempt / "release-request.json"))
    if not driver_claim.owner_at(LEASE, request["operation"]) or attempt.name != request["job"]:
        raise ValueError("Stale release request")
    check_receipt(request["operation"])
    write_json(attempt / "release.json", dict(request, evidence_sha256=proof))
    return {"event": "operator_confirmed", "job": request["job"], "slot": request["slot"]}


def verify_release(folder, slot, emit, *, window=None):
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
            if time.monotonic() >= deadline or receipt != request or not isinstance(proof, str) or not SHA.fullmatch(proof):
                return False
            if window:
                window.claim_proof(proof)
            return True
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
        self.visibility = {}
        self.team = None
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
                if self.team and self.team.revoked:
                    raise BrokenBarrierError()
                self.window.guard()
                if time.monotonic() > deadline:
                    raise TimeoutError("Timed out waiting for " + str(event))
                if selector.select(.2):
                    chunk = os.read(self.process.stdout.fileno(), 1024)
                    if not chunk or len(self.buffer) > 4096:
                        raise ValueError("Worker channel closed or invalid")
                    self.buffer += chunk
        line, self.buffer = self.buffer.split(b"\n", 1)
        message = json.loads(line)
        if message.get("event") not in (event if isinstance(event, tuple) else (event,)):
            raise ValueError("Missing " + str(event))
        return message

    def observe(self, config, team=None):
        self.team = team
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
        if team:
            return team.interact(self)
        self.window.observe(self)

    def quiet(self):
        """At a barrier a dead worker, pending failure or EOF excludes dispatch."""
        if self.process.poll() is not None or self.buffer:
            return False
        with selectors.DefaultSelector() as selector:
            selector.register(self.process.stdout, selectors.EVENT_READ)
            return not selector.select(0)

    def visible(self, wave):
        replacement = self.slot == "beta" and wave == 1 and wave not in self.visibility
        self.send("replacement" if replacement else "available")
        reply = self.receive("available", 5)
        ready = reply.get("ready") is True
        if "diagnostic" in reply:
            self.record("action_preflight", wave=wave, **reply["diagnostic"])
        self.visibility[wave] = self.visibility.get(wave, True) and ready
        self.record("partner_visibility", wave=wave, visible=ready)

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
        prior = {"connecting", "authorizing", "selecting", "loading", "ready", "objects", "reply", "available", "interaction", "verified", "step"}
        if child.returncode or events[-2:] != ["leaving", "loggedOut"] or not set(events[:-2]) <= prior:
            return False
        self.directory.rmdir()  # refuse unexpected residue
        self.record("loggedOut_and_exited")
        return True


class Window:
    def __init__(self, root, validate, cancelled, expires, slots=SLOTS):
        self.root, self.validate = root, validate
        self.cancelled, self.expires = cancelled, expires
        self.stop = Event()
        self.slots = slots
        self.barrier = Barrier(len(slots))
        self.lock = Lock()
        self.ports = set()
        self.proofs = set()
        self.continuing = {}
        self.intervals = {}
        self.visibility = False
        self.check = None
        self.next_check = 0

    def abort(self):
        self.stop.set()
        self.barrier.abort()

    def claim_proof(self, proof):
        with self.lock:
            if not actions.sha(proof) or proof in self.proofs:
                raise ValueError("Missing or reused independent evidence")
            self.proofs.add(proof)

    def lost_peer(self):
        # While the three continuing slots are parked, no output is expected.
        # A queued failure or EOF must block reuse even before process exit.
        with self.lock:
            return any(not peer.quiet() for peer in self.continuing.values())

    def guard(self):
        if self.check and time.monotonic() >= self.next_check:
            try:
                self.check()
            except Exception:
                self.abort()
                raise ValueError("Lost worker assignment") from None
            self.next_check = time.monotonic() + .5
        if (self.stop.is_set() or self.cancelled() or self.lost_peer() or time.time() >= self.expires or
                not driver_claim.owner_at(LEASE, self.root.name)):
            raise ValueError("Stopped or lost exclusive window")

    def rendezvous(self, timeout=180):
        self.guard()
        if self.validate:
            self.barrier.wait(timeout=timeout)

    def observe(self, peer):
        # Alpha leaves first. The other clients enter the same barrier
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
            if self.visibility:
                peer.visible(wave)
            with self.lock:
                if self.validate and wave == rounds[0]:
                    if peer.port in self.ports:
                        raise ValueError("Duplicate connected game socket")
                    self.ports.add(peer.port)
            self.rendezvous()
            if self.stop.wait(.5):
                raise ValueError("Stopped before second observation")
            upper, _ = peer.sample(2 * wave + 1)
            if self.visibility:
                peer.visible(wave)
            with self.lock:
                self.intervals.setdefault(wave, {})[name] = (lower, upper)
                if self.validate and peer.slot != "alpha" and wave == 0:
                    self.continuing[peer.slot] = peer
            self.rendezvous()
            if self.validate and peer.slot == "alpha":
                timestamps = self.intervals[wave]
                start = max(t[0] for t in timestamps.values())
                end = min(t[1] for t in timestamps.values())
                if len(timestamps) != len(self.slots) or end <= start:
                    raise ValueError("No verified simultaneous overlap across the entire pool")
                write_json(self.root / f"overlap-{wave}.json",
                           {"jobs": sorted(timestamps), "start_ns": start, "end_ns": end,
                            "distinct_udp_peers": len(self.slots), **stamp()})
            self.rendezvous()



def outcome(reply):
    menu = reply.get("menu")
    examine = reply.get("examine")
    if (menu not in ("enabled", "disabled", "absent", "invalid", "unavailable")
            or examine not in ("match", "mismatch", "invalid", "unavailable")):
        raise ValueError("Unknown game interaction result")
    return dict(menu=menu, examine=examine, passed=reply.get("passed") is True)


class Team:
    """Hold each assigned roster until every member's final release receipt."""

    def __init__(self, tasks, window):
        self.tasks, self.window = tasks, window
        self.barrier = Barrier(len(tasks))
        self.live, self.ready = {}, {}
        self.dispatch_lock = Lock()
        self.revoked = False

    def abort(self):
        with self.dispatch_lock:
            self.revoked = True
        self.barrier.abort()

    def issue(self, peer):
        # No receive or barrier wait under this lock. The first send
        # failure revokes the roster before a sibling can enter.
        with self.dispatch_lock:
            try:
                self.window.guard()
                if self.revoked or self.barrier.broken:
                    raise BrokenBarrierError()
                peer.send("interact")
            except Exception:
                self.revoked = True
                raise

    def sync(self):
        self.window.guard()
        self.barrier.wait(timeout=105)
        self.window.guard()

    def interact(self, peer):
        # Both parties must independently see their current live targets
        # before either asks the game server for a menu.
        self.sync()
        _, lower = peer.sample(0)
        self.live[peer.slot] = (peer.port, lower)
        self.sync()
        peer.send("available")
        self.ready[peer.slot] = peer.receive("available", 5).get("ready") is True
        self.sync()
        result = {"passed": False, "menu": "unavailable", "examine": "unavailable"}
        if all(self.ready.values()) and len({p for p, _ in self.live.values()}) == len(self.tasks):
            self.issue(peer)
            reply = peer.receive("interaction", 23)
            if "controls" in reply:
                expected = peer.controls
                if not isinstance(reply["controls"], dict) or not set(reply["controls"]) <= set(expected):
                    raise ValueError("Unapproved controls")
                controls = {key: outcome(value) for key, value in reply["controls"].items()}
                result = dict(controls=controls, passed=reply.get("passed") is True and
                              set(controls) == set(expected) and all(v["passed"] for v in controls.values()))
            else:
                if peer.controls:
                    raise ValueError("Missing item outcomes")
                result = outcome(reply)
        self.sync()
        upper, _ = peer.sample(1)
        peer.send("verify")
        stable = peer.receive("verified", 5).get("stable") is True
        result["passed"] = result["passed"] and stable
        result.update(stable=stable, start_ns=lower, end_ns=upper)
        peer.record("interaction", **result)
        self.sync()
        return result


class SightTeam(Team):
    """One reciprocal, passive pair. Never issue a menu or a game action."""

    def interact(self, peer):
        self.sync()
        _, start = peer.sample(0)
        self.live[peer.slot] = peer.port
        for sample in range(2):
            peer.send("available")
            reply = peer.receive("available", 5)
            status = reply["diagnostic"]
            peer.record("action_preflight", **status)
            if reply.get("ready") is not True or status["blocked"] is not None:
                raise ValueError("Unverified partner")
            self.sync()
            if sample == 0 and self.window.stop.wait(.5):
                raise ValueError("Stopped during admission")
        end, _ = peer.sample(1)
        self.sync()
        return dict(passed=len(set(self.live.values())) == 2, start_ns=start, end_ns=end)


def run_team(job, tasks, window, node, library, profiles, emit, *, team=None):
    team = team or Team(tasks, window)

    def member(role):
        slot = job["env"]["bindings"][role]
        attempt = dict(job, id=job["id"] + "-" + role, env={"bindings": {"actor": slot}})
        try:
            return run_peer(attempt, window, node, library, profiles, emit, team=team, role=role)
        except Exception:
            team.abort()
            window.abort()
            raise

    with ThreadPoolExecutor(max_workers=len(tasks)) as workers:
        members = dict(zip(tasks, workers.map(member, tasks)))
    passed = all(r["passed"] for r in members.values())
    row = {"passed": passed, "case": job["case"], "members": members,
           "cleanup_failed": any(r["cleanup_failed"] for r in members.values())}
    if not passed:
        row["error"] = ("Unverified roster cleanup" if row["cleanup_failed"]
                        else "Gameplay prerequisites or assertions did not pass")
    if all("interaction" in r for r in members.values()):
        lower = max(r["interaction"]["start_ns"] for r in members.values())
        upper = min(r["interaction"]["end_ns"] for r in members.values())
        row.update(start_ns=lower, end_ns=upper)
        if upper <= lower:
            row.update(passed=False, error="Missing shared in-world interval")
    return row


def run_peer(job, window, node, library, profiles, emit, *, team=None, role=None):
    folder = window.root / job["id"]
    slot = job["env"]["bindings"]["actor"]
    row = {"folder": str(folder), "passed": False, "cleanup_failed": True, "assigned": stamp()}
    peer = None
    if window.stop.is_set() or window.cancelled():
        if team:
            team.abort()
        window.abort()
        return dict(row, cleanup_failed=False, skipped=True, error="Stopped before launch")
    try:
        folder.mkdir(mode=0o700)
        window.guard()
        write_json(folder / "pending.json", {"slot": slot, **row["assigned"]})
        peer = Peer(node, folder, slot, window)
        config = {"root": library, "hashes": HASHES, "profile": profiles[slot]}
        if team:
            config["task"] = dict(team.tasks[role], expires=window.expires)
            peer.controls = config["task"].get("controls", {})
            row["interaction"] = peer.observe(config, team)
            row["passed"] = row["interaction"]["passed"]
        else:
            if window.visibility:
                if job["partner"] != PARTNER[slot]:
                    raise ValueError("Wrong visibility partner")
                config["task"] = {"kind": "peer", "partnerId": profiles[PARTNER[slot]]["characterId"]}
            peer.observe(config)
            if window.visibility:
                row["visibility"] = peer.visibility
            row["passed"] = True
    except Exception as exc:
        row["error"] = type(exc).__name__ + " during local Node observation"
        if team:
            team.abort()
        else:
            window.abort()
    finally:
        try:
            opts = {"window":window} if team and team.tasks[role].get("kind") == "action" else {}
            if isinstance(team, SightTeam) or getattr(team, "single_session", False):
                opts = {"window":window}
            if (peer and peer.close() and verify_release(folder, slot, emit, **opts)
                    and (not getattr(team, "single_session", False) or team.restored)):
                row.update(cleanup_failed=False, released=stamp())
                write_json(folder / "released.json", {"slot": slot, **row["released"]})
                (folder / "pending.json").unlink()
        except Exception:
            row["cleanup_failed"] = True
        if row["cleanup_failed"]:
            if team:
                team.abort()
            window.abort()
            row.update(passed=False, error="Client exit, save or removal unverified. Hold realm lease.")
        write_json(folder / "result.json", dict(row, slot=slot))
    return row


def roster(queue, path, permit, profiles):
    return gameplay.eligible(queue, private(path.parent / "fixtures.json"), permit, profiles)


def preflight(queue, path):
    plan = preview(queue)
    if path is not None:
        permit, profiles, _ = operator(queue, path)
        if queue.env["mode"] in ("gameplay", "actions"):
            prepared, _ = roster(queue, path, permit, profiles)
            plan["eligibility"] = [{"id": j["id"], "bindings": j["bindings"],
                                    "resources":j["resources"], "blocked": j.get("blocked")} for j in prepared.jobs]
    return plan


def board_call(action, data):
    from .pull import operate
    return operate(os.environ["SWG_PULL_BOARD"], os.environ["SWG_PULL_ACTOR"],
                   os.environ["SWG_PULL_KEY_FILE"], action, key=os.environ["SWG_PULL_ID"],
                   attempt=os.environ["SWG_PULL_ATTEMPT"], data=data)


def require_pull_claim(permit, plan, owner, profiles, *, spool=None):
    """Consume the exact started assignment, once, before entering the driver."""
    from .pull_board import fingerprint
    if not os.getenv("SWG_PULL_BOARD") or permit["operator"] != os.getenv("SWG_PULL_ACTOR"):
        raise ValueError("Run Node only from the assigned tester’s started claim")
    if plan["mode"] not in ("admit", "view738") and set(permit.get("approved_slots", {})) != set(profiles):
        raise ValueError("Need per-slot admission receipts for this generation")
    return board_call("node-launch", dict(plan=plan["queue_sha256"], owner=owner, spool=spool,
                      admissions=permit.get("admissions", {}),
                      generations=[v.get("realm_generation") for v in permit.get("approved_slots",{}).values()],
                      profiles={k:fingerprint(v) for k,v in profiles.items()},
                      scenes=sorted({v["scene"] for v in profiles.values()}),
                      fixtures=permit.get("fixtures_sha256"), engine=generation({}, permit["server_sha256"])))


def check_receipt(operation):
    board_call("node-proof", operation)


def check_grant(owner):
    return board_call("node-check", owner)


def end_claim(owner, clean, passed=False):
    board_call("node-ended", dict(owner=owner, clean=clean, passed=passed))


def run_node(queue, path, workspace, emit):
    slots = tuple(queue.clients)
    node = runtime()
    path = Path(path).absolute()
    results = {}
    root = Path(workspace).absolute() / "batches" / secrets.token_hex(16)
    with studio_lock(workspace), cancellation() as cancel:
        permit, profiles, binding = operator(queue, path)
        plan = preview(queue)
        validate = plan["mode"] in ("validate", "visibility")
        if plan["mode"] in ("gameplay", "actions"):
            queue, tasks = roster(queue, path, permit, profiles)
            if not tasks:
                raise ValueError("No eligible gameplay fixtures. Use plan-node --permit to review blockers.")
        root.mkdir(mode=0o700, parents=True)
        write_json(root / "queue.json", plan)
        write_json(root / "module-hashes.json", HASHES)
        owner = {"operation": root.name, "pid": os.getpid(), "server_sha256": permit["server_sha256"],
                 "pool": list(slots), **stamp()}
        # The private one-use permit and persistent lease fence independent
        # attempts. Never recover an interrupted operator window automatically.
        write_json(path.with_name(path.name + ".used"), owner)
        viewing = plan["mode"] == "view738"
        if viewing:
            from .view738 import Observer, spool_pin
            pin = spool_pin(path.parent, os.environ["SWG_PULL_ATTEMPT"])
            grant = require_pull_claim(permit, plan, owner, profiles, spool=pin)
        else:
            grant = require_pull_claim(permit, plan, owner, profiles)
        try:
            driver_claim.enter(LEASE, owner, grant, profiles,
                               tasks if plan["mode"] in ("gameplay", "actions") else {})
        except FileExistsError:
            end_claim(owner, True)
            raise

        def close_grant(passed=False):
            driver_claim.leave(LEASE, owner, grant["attempt"])
            end_claim(owner, True, passed)


        write_json(root / "owner.json", owner)
        admitting = plan["mode"] == "admit"
        if viewing:
            # A single initial connection, no re-login or reusable admission.
            if generation(profile_set(path.parent, slots), permit["server_sha256"]) != binding:
                close_grant()
                raise ValueError("Changed operator or client generation")
        elif "approved_slots" in permit:
            try:
                current = profile_set(path.parent, slots)
                if current != profiles or admissions(path.parent, permit, current) != permit["approved_slots"]:
                    raise ValueError("Slot admissions changed before dispatch")
            except Exception:
                close_grant()
                raise
        elif not (validate or admitting):
            # An independent workspace might have completed a validation
            # while this operation was preparing its manifest. Recheck the
            # generation under the realm lease, before any worker can start.
            receipt = read_json(private(path.parent / "validated.json"))
            if (receipt.get("binding") != binding or (plan["mode"] in ("gameplay", "actions") and
                    receipt.get("operation") != permit["visibility_operation"])):
                close_grant()
                raise ValueError("The observed operation changed before dispatch")
        else:
            # Once a new validation has claimed the realm, even a cancelled
            # or interrupted attempt must invalidate the previous generation.
            write_json(path.parent / "validated.json", {"invalidated_by": root.name}, replace=True)
            for slot in slots:
                write_json(admission_file(path.parent, slot), {"invalidated_by": root.name}, replace=True)
        emit({"event": "batch_started", "runs": len(queue.jobs), "max_workers": len(slots),
              "clients": list(slots), "backend": BACKEND, "evidence": str(root)})

        def cancelled():
            if (root / "cancel").is_file():
                cancel.set()
            return cancel.is_set()

        window = Window(root, validate, cancelled, permit["expires"], slots)
        window.visibility = plan["mode"] == "visibility"
        window.check = lambda: check_grant(owner)

        def run(job):
            try:
                if viewing:
                    observer = Observer(job, window, path.parent, owner, grant, profiles)
                    return run_team(job, observer.tasks, window, node, permit["web_client"],
                                    profiles, emit, team=observer)
                if admitting and len(slots) == 2:
                    views = {role: dict(kind="peer", partnerId=profiles[slots[1-i]]["characterId"])
                             for i, role in enumerate(("first", "second"))}
                    return run_team(job, views, window, node, permit["web_client"], profiles,
                                    emit, team=SightTeam(views, window))
                if "action" in job:
                    from .action_run import execute
                    return execute(job, tasks[job["id"]], window, node, permit["web_client"],
                                   profiles, emit, path.parent)
                if plan["mode"] in ("gameplay", "actions"):
                    return run_team(job, tasks[job["id"]], window, node, permit["web_client"], profiles, emit)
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

        # Do not dispatch if an assignment was withdrawn during private setup.
        check_grant(owner)
        dispatch(queue, run, results, emit, stopped)
        clean = not any(row.get("cleanup_failed") for row in results.values())
        if driver_claim.owner_at(LEASE, root.name) != owner:
            clean = False
        error = None
        if not clean:
            error = "Unverified release. The tester must reconcile the retained realm lease."
        elif stopped() and not cancelled():
            error = "Local Node window expired or observation failed"
        if admitting and clean and not error:
            try:
                unchanged = generation(profile_set(path.parent, slots), permit["server_sha256"]) == binding
            except (OSError, TypeError, ValueError):
                unchanged = False
            if not unchanged:
                error = "Profile or worker generation changed during admission"
        report = write_report(root, queue.jobs, results, not cancelled(), len(slots), error=error)
        if clean:
            # Measure genuine overlap after the fact. Independent jobs do
            # not wait for each other to start or release.
            eligible = [j for j in queue.jobs if j["suite"]["id"] == "peer_menu"]
            if len(eligible) == 2 and all(results[j["id"]]["passed"] for j in eligible):
                pairs = [results[j["id"]] for j in eligible]
                lower = max(r["start_ns"] for r in pairs)
                upper = min(r["end_ns"] for r in pairs)
                if upper > lower:
                    report["pair_overlap_ns"] = upper - lower
                    write_json(root / "pair-overlap.json", {"jobs": [r["id"] for r in pairs],
                               "start_ns": lower, "end_ns": upper,
                               "slots": sorted({slot for row in pairs for slot in row["clients"].values()})})
            if admitting and not error and report["passed"]:
                report["admitted"] = list(slots)
                for i, slot in enumerate(slots):
                    record = dict(operation=root.name, expires=permit["expires"],
                                  realm_generation=grant["generation"],
                                  partner=slots[1-i] if len(slots) == 2 else None,
                                  binding=generation({slot:profiles[slot]}, permit["server_sha256"]))
                    write_json(admission_file(path.parent, slot), record, replace=True)
            if validate and report["passed"]:
                visible = []
                if window.visibility:
                    for a, b in zip(slots[::2], slots[1::2]):
                        if all(results["observe_" + ("reuse" if slot == "alpha" and wave else slot)]
                               ["visibility"].get(wave) is True for slot in (a, b) for wave in (0, 1)):
                            visible.append([a, b])
                    report["visible_pairs"] = visible
                    write_json(root / "visibility.json", {"visible_pairs": visible})
                write_json(path.parent / "validated.json", {"operation": root.name, "binding": binding,
                           "mode": plan["mode"], "expires": permit["expires"],
                           "visible_pairs": visible}, replace=True)
            close_grant(report["passed"])
        else:
            end_claim(owner, False)
        return dict(report, backend=BACKEND, lease_released=clean)
