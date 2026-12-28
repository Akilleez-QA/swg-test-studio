"""Atomic reservations shared by Studio coordinators on one machine.

Keep one database on local disk, including when a runner is remote. Use a
unique owner for each attempt. Reserve every resource in one acquire call.
An ordinary client takes one unit of the galaxy pool. Maintenance takes the
whole pool. A capacity of one gives an exclusive account or scene.

An expired lease means that the runner's state is unknown. Its units stay
reserved until an operator verifies cleanup and records a recovery reason.
"""
from contextlib import contextmanager
import hashlib
import json
import math
import os
from pathlib import Path
import secrets
import sqlite3
import stat
import time


_APP_ID = 0x53574743  # SWGC
_VERSION = 1
_SCHEMA = (
    """CREATE TABLE leases (
        owner TEXT PRIMARY KEY NOT NULL, fingerprint BLOB NOT NULL UNIQUE,
        acquired_at REAL NOT NULL, expires_at REAL NOT NULL,
        reason TEXT CHECK (reason IN ('expired', 'unclean'))
    )""",
    "CREATE INDEX expiry ON leases(expires_at) WHERE reason IS NULL",
    """CREATE TABLE pools (
        name TEXT PRIMARY KEY NOT NULL, capacity INTEGER NOT NULL CHECK (capacity > 0),
        used INTEGER NOT NULL DEFAULT 0 CHECK (used BETWEEN 0 AND capacity)
    )""",
    """CREATE TABLE allocations (
        owner TEXT NOT NULL REFERENCES leases(owner) ON DELETE CASCADE,
        name TEXT NOT NULL REFERENCES pools(name),
        units INTEGER NOT NULL CHECK (units > 0),
        PRIMARY KEY (owner, name)
    ) WITHOUT ROWID""",
    "CREATE INDEX occupants ON allocations(name)",
    # Keep admission cost proportional to the requested resources even when
    # thousands of clients share one pool. Cascade deletion returns all units.
    """CREATE TRIGGER reserve_units AFTER INSERT ON allocations BEGIN
        UPDATE pools SET used = used + NEW.units WHERE name = NEW.name;
    END""",
    """CREATE TRIGGER return_units AFTER DELETE ON allocations BEGIN
        UPDATE pools SET used = used - OLD.units WHERE name = OLD.name;
        DELETE FROM pools WHERE name = OLD.name AND used = 0;
    END""",
    """CREATE TABLE recoveries (
        owner TEXT NOT NULL, recovered_at REAL NOT NULL,
        reservation TEXT NOT NULL, reason TEXT NOT NULL
    )""",
)


def _text(value, field):
    if not isinstance(value, str) or not value or value.strip() != value or not value.isprintable():
        raise ValueError(f"{field} must be nonempty printable text without surrounding whitespace")
    return value


def _units(values, field):
    if not isinstance(values, dict) or not values:
        raise ValueError(f"{field} must be a nonempty resource map")
    copy = dict(values)
    for name, count in copy.items():
        _text(name, "Resource name")
        if type(count) is not int or not 0 < count < 2**63:
            raise ValueError(f"{field} requires positive integer units for {name}")
    return copy


def _deadline(now, ttl):
    if type(ttl) not in (int, float) or ttl <= 0:
        raise ValueError("TTL must be a positive finite number of seconds")
    try:
        end = now + ttl
    except OverflowError as exc:
        raise ValueError("TTL is too large") from exc
    if not math.isfinite(end) or end <= now:
        raise ValueError("TTL does not produce a representable deadline")
    return end


def _fingerprint(token):
    if not isinstance(token, str) or len(token) != 64 or not token.isascii():
        return None
    return hashlib.sha256(token.encode("ascii")).digest()


def _rows(db, owner=None):
    query = """SELECT l.owner, l.acquired_at, l.expires_at, l.reason, a.name, a.units, p.capacity
               FROM leases l JOIN allocations a USING (owner) JOIN pools p USING (name)"""
    if owner is not None:
        query += " WHERE l.owner = ?"
    rows = []
    for name, started, expires, reason, key, units, capacity in db.execute(
        query + " ORDER BY l.owner, a.name", () if owner is None else (owner,)
    ):
        if not rows or rows[-1]["owner"] != name:
            rows.append({"owner": name, "acquired_at": started, "expires_at": expires,
                         "state": "quarantined" if reason else "active", "reason": reason,
                         "resources": {}, "limits": {}})
        rows[-1]["resources"][key] = units
        rows[-1]["limits"][key] = capacity
    return rows


class ClaimStore:
    """One connection per transaction, safe to use across threads and processes."""

    def __init__(self, path: Path):
        self.path = Path(path).absolute()
        self.path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
        if self.path.parent.is_symlink():
            raise ValueError("Refusing a symbolic-link claim directory")
        try:
            fd = os.open(self.path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
        except FileExistsError:
            pass
        else:
            os.close(fd)
        self._identity = self._file_identity()
        with self._transaction(initialize=True):
            pass

    def _file_identity(self):
        info = self.path.lstat()
        if not stat.S_ISREG(info.st_mode) or info.st_nlink != 1:
            raise ValueError("Claim store must be a regular local file without links")
        return info.st_dev, info.st_ino

    @contextmanager
    def _transaction(self, *, initialize=False):
        if self._file_identity() != self._identity:
            raise ValueError("The claim store was replaced")
        # mode=rw prevents a missing file from becoming a second, empty ledger.
        db = sqlite3.connect(self.path.as_uri() + "?mode=rw", uri=True, timeout=30,
                             isolation_level=None)
        try:
            db.execute("PRAGMA foreign_keys=ON")
            db.execute("PRAGMA synchronous=FULL")
            db.execute("BEGIN IMMEDIATE")
            app = db.execute("PRAGMA application_id").fetchone()[0]
            version = db.execute("PRAGMA user_version").fetchone()[0]
            if initialize and not app and not version and not db.execute(
                    "SELECT 1 FROM sqlite_master LIMIT 1").fetchone():
                for sql in _SCHEMA:
                    db.execute(sql)
                db.execute(f"PRAGMA application_id={_APP_ID}")
                db.execute(f"PRAGMA user_version={_VERSION}")
            elif (app, version) != (_APP_ID, _VERSION):
                raise ValueError("Unrecognized claim store or unsupported version")
            # Read the time after acquiring the write lock. A heartbeat may
            # already have missed its deadline while waiting on another writer.
            now = time.time()
            db.execute("UPDATE leases SET reason='expired' WHERE reason IS NULL AND expires_at<=?",
                       (now,))
            yield db, now
            db.commit()
        finally:
            db.close()  # Also rolls back an unfinished transaction.

    def acquire(self, owner: str, resources: dict[str, int], limits: dict[str, int], *,
                ttl: float = 120.0) -> str | None:
        """Reserve all units or return None for contention. Invalid policies raise ValueError."""
        _text(owner, "Owner")
        wanted = _units(resources, "Resources")
        capacities = _units(limits, "Limits")
        for name, units in wanted.items():
            if name not in capacities or units > capacities[name]:
                raise ValueError(f"Missing or insufficient capacity for {name}")
        with self._transaction() as (db, now):
            deadline = _deadline(now, ttl)
            full = False
            for name, units in wanted.items():
                pool = db.execute("SELECT capacity, used FROM pools WHERE name=?", (name,)).fetchone()
                if pool:
                    if capacities[name] != pool[0]:
                        raise ValueError(f"Conflicting capacity for {name}, currently {pool[0]}")
                    full |= units > pool[0] - pool[1]
            if full or db.execute("SELECT 1 FROM leases WHERE owner=?", (owner,)).fetchone():
                return None
            token = secrets.token_hex(32)
            db.execute("INSERT INTO leases(owner,fingerprint,acquired_at,expires_at) VALUES(?,?,?,?)",
                       (owner, _fingerprint(token), now, deadline))
            db.executemany("INSERT INTO pools(name,capacity) VALUES(?,?) ON CONFLICT(name) DO NOTHING",
                           ((name, capacities[name]) for name in wanted))
            db.executemany("INSERT INTO allocations(owner,name,units) VALUES(?,?,?)",
                           ((owner, name, units) for name, units in wanted.items()))
            return token

    def renew(self, token: str, *, ttl: float = 120.0) -> bool:
        """Extend a still-active reservation. A late heartbeat cannot resurrect it."""
        with self._transaction() as (db, now):
            result = db.execute("UPDATE leases SET expires_at=? WHERE fingerprint=? AND reason IS NULL",
                                (_deadline(now, ttl), _fingerprint(token)))
            return result.rowcount == 1

    def release(self, token: str, *, clean: bool = True) -> bool:
        """Release only after verified cleanup. clean=False retains the reservation for recovery."""
        if type(clean) is not bool:
            raise ValueError("Cleanup status must be a boolean")
        with self._transaction() as (db, _):
            action = "DELETE FROM leases" if clean else "UPDATE leases SET reason='unclean'"
            result = db.execute(action + " WHERE fingerprint=? AND reason IS NULL",
                                (_fingerprint(token),))
            return result.rowcount == 1

    def snapshot(self) -> list[dict]:
        """Return public reservations with UTC epoch timestamps, excluding tokens."""
        with self._transaction() as (db, _):
            return _rows(db)

    def recover(self, owner: str, *, reason: str) -> int:
        """Record the operator's verified cleanup and free one quarantined attempt, or none."""
        _text(owner, "Owner")
        _text(reason, "Recovery reason")
        with self._transaction() as (db, now):
            rows = _rows(db, owner)
            if not rows or rows[0]["state"] != "quarantined":
                return 0
            db.execute("INSERT INTO recoveries(owner,recovered_at,reservation,reason) VALUES(?,?,?,?)",
                       (owner, now, json.dumps(rows[0], sort_keys=True), reason))
            return db.execute("DELETE FROM leases WHERE owner=? AND reason IS NOT NULL",
                              (owner,)).rowcount
