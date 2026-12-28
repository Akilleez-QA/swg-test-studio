"""Short, serialized membership changes for compatible shared-realm Node supervisors.

The directory itself still excludes uncoordinated legacy owners. Its contents
survive worker death. Never infer a safe logout from process death or a timeout.
"""
from contextlib import contextmanager
import os
from pathlib import Path
import stat

from .pull_board import fingerprint, hex_digest, require
from .store import read_json, write_json


@contextmanager
def gate(path):
    import fcntl
    sibling = path.with_name(path.name + ".gate")
    fd = os.open(sibling, os.O_RDWR | os.O_CREAT | os.O_NOFOLLOW, 0o600)
    try:
        info = os.fstat(fd)
        require(info.st_uid == os.getuid() and info.st_nlink == 1 and
                info.st_mode == stat.S_IFREG | 0o600, "Unsafe realm gate")
        fcntl.flock(fd, fcntl.LOCK_EX)
        require(sibling.lstat().st_ino == info.st_ino, "Changed realm gate")
        yield
    finally:
        os.close(fd)


def manifest(path):
    info = path.lstat()
    require(info.st_mode == stat.S_IFDIR | 0o700 and info.st_uid == os.getuid(), "Unsafe realm lease")
    file = path / "owner.json"
    info = file.lstat()
    require(info.st_uid == os.getuid() and info.st_nlink == 1 and
            info.st_mode == stat.S_IFREG | 0o600, "Unsafe realm membership")
    book = read_json(file)
    require(set(book) == {"shared_v1", "members", "digest"} and book["members"]
            and book["digest"] == fingerprint([book["shared_v1"], book["members"]]),
            "Unknown, damaged or legacy realm lease")
    return book


def persist(path, book):
    book["digest"] = fingerprint([book["shared_v1"], book["members"]])
    write_json(path / "owner.json", book, replace=True)


def owner_at(path, operation):
    # Single-operation legacy receipt verification remains read-only.
    data = read_json(path / "owner.json")
    if "shared_v1" not in data:
        return data if data.get("operation") == operation else None
    return manifest(path)["members"].get(operation, {}).get("owner")


def actual_resources(profiles, tasks):
    # Detect alias errors across separate private fixture directories. Tokens
    # never contain a raw account, character ID, item, input or private path.
    result = set()
    for p in profiles.values():
        result.add(fingerprint(["user", p["username"].casefold()]))
        result.add(fingerprint(["object", p["characterId"]]))

    def visit(v):
        if isinstance(v, dict):
            for k, value in v.items():
                if k in ("item", "inventory", "itemId", "surface", "input") and isinstance(value, str):
                    result.add(fingerprint([k if k in ("input", "surface") else "object", value]))
                else:
                    visit(value)
        elif isinstance(v, list):
            for row in v:
                visit(row)
    visit(tasks)
    return sorted(result)


def enter(path, owner, grant, profiles, tasks):
    group = hex_digest(grant["group"])
    key = owner["operation"]
    member = dict(owner=owner, attempt=grant["attempt"], world=grant["world"],
                  locks=grant["locks"], private=actual_resources(profiles, tasks))
    with gate(path):
        try:
            path.mkdir(mode=0o700)
        except FileExistsError:
            book = manifest(path)
            if book["shared_v1"] != group:
                raise FileExistsError("Different board, service generation or driver build")
            for other in book["members"].values():
                if (member["world"] or other["world"] or member["attempt"] == other["attempt"]
                        or set(other["locks"]).intersection(member["locks"])
                        or set(other["private"]).intersection(member["private"])):
                    raise FileExistsError("Conflicting held realm resources")
        else:
            book = dict(shared_v1=group, members={})
        require(key not in book["members"], "Duplicate supervisor")
        book["members"][key] = member
        persist(path, book)


def extend_item(path, owner, attempt, item, inventory):
    """Keep the fresh object's exact private locks through this member's release."""
    keys = {fingerprint(["object", value]) for value in (item, inventory)}
    with gate(path):
        book = manifest(path)
        current = book["members"].get(owner["operation"])
        require(current and current["owner"] == owner and current["attempt"] == attempt,
                "Lost exact realm membership")
        require(len(keys) == 2 and all(keys.isdisjoint(m["private"]) for m in book["members"].values()),
                "Item or inventory already reserved")
        current["private"] = sorted(keys.union(current["private"]))
        persist(path, book)


def leave(path, owner, attempt, *, recovery=False):
    with gate(path):
        if recovery and not path.exists():
            return
        book = manifest(path)
        key = owner["operation"]
        current = book["members"].get(key)
        if recovery and not current:
            require(not any(m["attempt"] == attempt for m in book["members"].values()),
                    "Driver operation mismatch")
            return
        require(current and current["owner"] == owner and current["attempt"] == attempt,
                "Lost exact realm membership")
        del book["members"][key]
        if book["members"]:
            persist(path, book)
        else:
            require(list(path.iterdir()) == [path / "owner.json"], "Unexpected files in lease")
            (path / "owner.json").unlink()
            path.rmdir()


def reconcile(path, job):
    # Only from the worker reconciliation path after verified cleanup. No
    # manager unlock, no automatic takeover and no signalling a process.
    owner = job["driver_owner"]
    try:
        os.kill(owner["pid"], 0)
    except ProcessLookupError:
        leave(path, owner, job["attempt"], recovery=True)
    else:
        raise ValueError("Driver process is still present")


def finish_observation(path, owner, job, digest):
    """Retire only the previously exited, detached observation, under the membership gate."""
    with gate(path):
        # A retry after interruption between lease removal and queue commit
        # must never affect a later occupant or any surviving peer.
        if not path.exists():
            return
        book = manifest(path)
        op = owner["operation"]
        member = book["members"].get(op)
        if not member:
            require(not any(m["attempt"] == job["attempt"] or set(m["locks"]) & set(job["locks"])
                            for m in book["members"].values()), "Different held observation")
            return
        require(member["owner"] == owner and member["attempt"] == job["attempt"]
                and member["world"] is False and member["locks"] == job["locks"]
                and fingerprint([book["shared_v1"],member]) == digest, "Changed observation membership")
        del book["members"][op]
        if book["members"]:
            persist(path, book)
        else:
            require(list(path.iterdir()) == [path / "owner.json"], "Unexpected files in lease")
            (path / "owner.json").unlink()
            path.rmdir()
