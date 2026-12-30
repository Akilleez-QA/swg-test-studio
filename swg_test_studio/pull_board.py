"""Read-only legacy intake, immutable file references and local queue storage."""
from contextlib import contextmanager
import hashlib
import json
import os
from pathlib import Path
import re
import secrets
import sqlite3
import stat
import time

from .legacy import ARCHIVED as LEGACY
from .model import exact


MANAGER = "W1"
# Eligibility and the existing authorization route are separate.
TESTING_ROLES = tuple(f"W{i}" for i in range(2, 12))
# Preserve the narrower grants of historical operators and disposable tools.
TESTERS = ("W2", "W3", "W7", "W8")
HELD = {"parked", "assigned", "claimed", "running", "quarantined", "recovering", "reconciled"}
DIRECTORY = ".studio-pull"


def require(condition, message):
    if not condition:
        raise ValueError(message)


def name(value):
    require(isinstance(value, str) and re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_-]{0,94}", value),
            "Use a short alphanumeric ID, underscore or dash")
    return value


def tester(value):
    """Known testing roles. Membership and per-operation permits are checked separately."""
    return isinstance(value, str) and value in TESTING_ROLES


def identity(value):
    require(tester(value) or value in (MANAGER, "Controller"),
            "Unknown board identity")
    return value


def sha(data):
    return hashlib.sha256(data).hexdigest()


def fingerprint(value):
    return sha(json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False).encode())


def hex_digest(value):
    require(isinstance(value, str) and re.fullmatch("[0-9a-f]{64}", value), "Expected SHA-256")
    return value


def pinned(root, relative, allowed=None):
    require(isinstance(relative, str) and re.fullmatch(r"[a-zA-Z0-9_.\-/]+", relative)
            and all(p not in ("", ".", "..") for p in relative.split("/")), "Unsafe board path")
    require(not allowed or relative.split("/")[0] in allowed, "Unexpected evidence directory")
    path = root / relative
    require(path.resolve() == path, "No symbolic links on the board")
    info = path.lstat()
    require(stat.S_ISREG(info.st_mode) and info.st_nlink == 1 and 0 < info.st_size <= 8_388_608,
            "Expected a bounded, nonempty regular file")
    return {"path": relative, "sha256": sha(path.read_bytes())}


def verify(root, ref, allowed=None):
    exact(ref, ("path", "sha256"), "board reference")
    require(pinned(root, ref["path"], allowed) == ref, "Changed board file: " + ref["path"])
    return ref


def case_name(key):
    return re.sub(r"^(w(?:[1-9]|10|11)|controller)-", "", name(key).lower()).replace("_", "-")


def snapshot(board):
    """Never treat a historical GO as permission to run, including after a restart."""
    root = Path(board).resolve(strict=True)
    refs = {}
    for folder in ("inbox", "assignments", "results", "returns"):
        for path in sorted((root / folder).glob("*.md")):
            ref = pinned(root, path.relative_to(root).as_posix())
            refs[ref["path"]] = ref["sha256"]
    for label in ("INDEX.md", "PICKUP.md", "STATUS.md", "W1.md"):
        if (root / label).exists():
            refs[label] = pinned(root, label)["sha256"]
    index = {}
    if "INDEX.md" in refs:
        for line in (root / "INDEX.md").read_text().splitlines():
            fields = line.split("|")
            if len(fields) < 6:
                continue
            match = re.search(r"\]\(inbox/([\w-]+)\.md\)", fields[1])
            if match:
                key = match[1]
                require(key not in index, "Duplicate intake row")
                index[key] = (fields[2].strip(), fields[3].strip().lower())
    paths = {Path(p).stem: p for p in refs if p.startswith("inbox/")}
    require(index.keys() <= paths.keys(), "Missing indexed request")
    for key in LEGACY:
        for candidate in (f"assignments/{key}.md", f"returns/W1-{key}.md"):
            if candidate in refs:
                paths.setdefault(key, candidate)
                break
    jobs = []
    seen = set()
    for key in dict.fromkeys([*index, *paths]):
        case = case_name(key)
        require(case and case not in seen, "Duplicate legacy case")
        seen.add(case)
        who = identity(key.split("-")[0])
        path = paths[key]
        prefix, state = index.get(key, ("", "unreviewed"))
        mismatch = bool(prefix and not refs[path].startswith(prefix))
        if key in LEGACY:
            state = "historical"
        jobs.append({"id": key, "case": case, "requester": "W6" if who == MANAGER else who,
                     "source": {"path": path, "sha256": refs[path]}, "legacy": state,
                     "status": ("archived" if state in {"historical", "validated", "measured"}
                                else "blocked"), "reason": "Changed indexed request" if mismatch
                     else "Imported " + state + " — review evidence and remaining scope",
                     "priority": 1,
                     "version": 1, "history": []})
        require(not mismatch, "Indexed request hash mismatch: " + key)
    return {"manifest": fingerprint(refs), "files": refs, "jobs": jobs}


def make_key(path):
    """Only the fingerprint goes to the board. Never print the local key."""
    path = Path(path).absolute()
    require(not path.parent.is_symlink() and stat.S_IMODE(path.parent.stat().st_mode) == 0o700,
            "Use a private 0700 folder outside the board")
    data = secrets.token_bytes(32)
    with os.fdopen(os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600), "wb") as stream:
        stream.write(data)
    return {"fingerprint": sha(data)}


def key_hash(root, path):
    require(path, "Provide a private queue key file")
    path = Path(path).absolute()
    info = path.lstat()
    require(stat.S_ISREG(info.st_mode) and info.st_nlink == 1 and info.st_size == 32
            and stat.S_IMODE(info.st_mode) == 0o600 and root not in path.resolve().parents
            and stat.S_IMODE(path.parent.stat().st_mode) == 0o700, "Invalid private key location or mode")
    return sha(path.read_bytes())


def initialize(root, manager_key, expected):
    root = Path(root).resolve(strict=True)
    imported = snapshot(root)
    require(imported["manifest"] == expected, "Board changed since preview")
    manager = key_hash(root, manager_key)
    folder = root / DIRECTORY
    folder.mkdir(mode=0o700)
    db = folder / "queue.sqlite3"
    # Exclusive creation is the bootstrap fence. Never recreate a missing queue.
    with closing_database(db, create=True) as con:
        con.execute("BEGIN IMMEDIATE")
        con.execute("CREATE TABLE board (id INTEGER PRIMARY KEY CHECK(id=1), body TEXT NOT NULL)")
        con.execute("CREATE TABLE audit (seq INTEGER PRIMARY KEY, stamp INTEGER, actor TEXT, action TEXT, job TEXT, data TEXT)")
        state = dict(format=1, root=str(root), inode=db.stat().st_ino, paused="Legacy reconciliation",
                     manager=manager, members={}, manifest=expected, imported=imported["files"],
                     jobs={j["id"]: j for j in imported["jobs"]}, setup=None, epoch=0,
                     reviewed=False, holds={}, now=int(time.time()))
        for job in imported["jobs"]:
            if job["legacy"] in {"active", "claimed", "running", "live", "cleanup", "in-flight",
                                 "quarantined", "recovering", "unreleased"}:
                state["holds"][job["id"]] = dict(world=True, locks=[], imported=True,
                    reason="Inherited uncertain operation", nonce=secrets.token_hex(16))
        con.execute("INSERT INTO board VALUES(1,?)", (json.dumps(state),))
        audit(con, MANAGER, "init", "", {"manifest": expected})
        con.commit()
    return {"paused": True, "manifest": expected, "imported": len(state["jobs"])}


@contextmanager
def closing_database(path, create=False):
    if not create:
        info = path.lstat()
        require(path.resolve() == path and info.st_nlink == 1 and stat.S_ISREG(info.st_mode),
                "Expected the original local board database")
    con = sqlite3.connect(path.as_uri() + ("?mode=rwc" if create else "?mode=rw"),
                          uri=True, timeout=15, isolation_level=None)
    try:
        con.execute("PRAGMA synchronous=FULL")
        from .retained import register
        register(con)
        yield con
    finally:
        con.close()


def audit(con, actor, action, key, data):
    con.execute("INSERT INTO audit(stamp,actor,action,job,data) VALUES(?,?,?,?,?)",
                (int(time.time()), actor, action, key, json.dumps(data, sort_keys=True)))


@contextmanager
def authenticated(root, actor, key_file):
    root = Path(root).resolve(strict=True)
    db = root / DIRECTORY / "queue.sqlite3"
    with closing_database(db) as con:
        con.execute("BEGIN IMMEDIATE")
        state = json.loads(con.execute("SELECT body FROM board WHERE id=1").fetchone()[0])
        require(state["root"] == str(root) and state["inode"] == db.stat().st_ino and state["format"] in (1,2),
                "Wrong, copied or unsupported board")
        from swg_test_studio.authority import effective
        expected = effective(state).get(actor)
        require(expected and secrets.compare_digest(expected, key_hash(root, key_file)),
                "Credential does not match this board identity")
        from .retained import check_guards
        check_guards(con, state)
        yield con, state


@contextmanager
def transaction(root, actor, key_file):
    with authenticated(root, actor, key_file) as (con, state):
        now = int(time.time())
        for job in state["jobs"].values():
            if job["status"] == "assigned" and (now < state["now"] or now >= job["deadline"]):
                # No acceptance or start occurred. Never use this path for accepted work.
                job.update(status="ready", reason="Unaccepted offer expired")
                job["version"] += 1
                audit(con, "queue", "offer-expired", job["id"], {"attempt": job["attempt"]})
            if job["status"] in ("claimed", "running", "recovering") and (
                    now < state["now"] or now >= job["deadline"]):
                job.update(status="quarantined", reason="Clock rollback or missed heartbeat")
                job["version"] += 1
                audit(con, "queue", "quarantine", job["id"], {"attempt": job["attempt"]})
        state["now"] = now
        # Even a rejected stale operation must persist the quarantine.
        con.execute("SAVEPOINT operation")
        before = json.dumps(state)
        try:
            yield con, state
        except Exception:
            con.execute("ROLLBACK TO operation")
            con.execute("UPDATE board SET body=? WHERE id=1", (before,))
            con.commit()
            raise
        con.execute("UPDATE board SET body=? WHERE id=1", (json.dumps(state, allow_nan=False),))
        con.commit()
