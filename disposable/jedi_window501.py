"""One private W4 C442J observation window. No game commands or authority.

The caller supplies the authorized service-owner directory, checks the active
generation and clock, and waits for the end of effects before retirement.
Only the observer writes outcomes. The retained permit marks a spent scope.
"""
import fcntl
import hashlib
import os
import re
import secrets
import stat
from contextlib import contextmanager
from pathlib import Path

from jedi_feed501 import NATIVE, _ACTIONS


_ACTIVE = "active.permit"
_LEAF = re.compile(r"([0-9a-f]{64})\.(permit|hits\.json|parry\.json|origin|queued)")
_DIRECTORY = os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW


def _need(ok):
    if not ok:
        raise ValueError("Invalid private C442J window")


def _identity(value):
    return (type(value) is str and re.fullmatch("[1-9][0-9]{0,18}", value)
            and int(value) < 1 << 63)


def _permit(ticket, scope, actor, npc, weapon, action, start_ms, end_ms, build):
    _need(type(scope) is str and re.fullmatch("[0-9a-f]{64}", scope))
    _need(type(ticket) is str and ticket in _ACTIONS and build == NATIVE)
    _need(type(action) is str and re.fullmatch(_ACTIONS[ticket], action))
    _need(all(_identity(i) for i in (actor, npc, weapon)) and len({actor, npc, weapon}) == 3)
    _need(type(start_ms) is int and type(end_ms) is int and
          10**12 <= start_ms < end_ms < 10**13 and end_ms - start_ms <= 30000)
    return "|".join(("J442", ticket, scope, actor, npc, weapon, action,
                     str(start_ms), str(end_ms), build)).encode("ascii")


@contextmanager
def _locked(directory):
    fd = None
    try:
        path = Path(directory)
        _need(path.anchor == "/" and ".." not in path.parts and path.name == "studioJedi442")
        # Resolve each component separately. Never follow a swapped parent link.
        fd = os.open("/", _DIRECTORY)
        for part in path.parts[1:]:
            child = os.open(part, _DIRECTORY, dir_fd=fd)
            os.close(fd)
            fd = child
        fcntl.flock(fd, fcntl.LOCK_EX)
        info = os.fstat(fd)
        _need(info.st_uid == os.geteuid() and stat.S_IMODE(info.st_mode) == 0o700)
        yield fd
    except (OSError, UnicodeError, TypeError):
        raise ValueError("Unavailable private C442J window") from None
    finally:
        if fd is not None:
            os.close(fd)


def _stamp(info, links=1):
    _need(stat.S_ISREG(info.st_mode) and info.st_uid == os.geteuid() and
          stat.S_IMODE(info.st_mode) == 0o600 and info.st_nlink == links and
          0 < info.st_size <= 16384)
    return info.st_dev, info.st_ino, info.st_size, info.st_mtime_ns, info.st_ctime_ns


def _stat(fd, name):
    return os.stat(name, dir_fd=fd, follow_symlinks=False)


def _inventory(fd, scope, active):
    files = {}
    for name in os.listdir(fd):
        _need(name == _ACTIVE or _LEAF.fullmatch(name))
        files[name] = _stamp(_stat(fd, name))
    _need((_ACTIVE in files) == active and scope + ".permit" not in files)
    # A different scope must have been retired. Never open its private data.
    for name in files:
        if name != _ACTIVE:
            prefix = name[:64]
            _need((prefix == scope and active) or prefix + ".permit" in files)
    return files


def _read(fd, name, expected):
    leaf = os.open(name, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK, dir_fd=fd)
    try:
        _need(_stamp(os.fstat(leaf)) == expected)
        body = os.read(leaf, expected[2] + 1)
        _need(len(body) == expected[2] and body.isascii() and _stamp(os.fstat(leaf)) == expected)
        return body
    finally:
        os.close(leaf)


def _digest(body):
    return hashlib.sha256(body).hexdigest()


def _move(fd, source, target, stamp):
    # linkat is create-exclusive. Until the temporary second link is gone
    # the observer itself rejects the file, so it never consumes partial bytes.
    _need(_stamp(_stat(fd, source)) == stamp)
    os.link(source, target, src_dir_fd=fd, dst_dir_fd=fd, follow_symlinks=False)
    for name in (target, source):
        _need(_stamp(_stat(fd, name), 2)[:4] == stamp[:4])
    os.unlink(source, dir_fd=fd)
    _need(_stamp(_stat(fd, target))[:4] == stamp[:4])
    os.fsync(fd)


def arm(directory, *, ticket, scope, actor, npc, weapon, action, start_ms, end_ms, build):
    """Publish exactly one complete permit, returning only its SHA-256."""
    body = _permit(ticket, scope, actor, npc, weapon, action, start_ms, end_ms, build)
    with _locked(directory) as fd:
        _inventory(fd, scope, False)
        temp = ".arming-" + secrets.token_hex(16)
        leaf = os.open(temp, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW,
                       0o600, dir_fd=fd)
        try:
            _need(os.write(leaf, body) == len(body))
            os.fsync(leaf)
            stamp = _stamp(os.fstat(leaf))
            _need(_read(fd, temp, stamp) == body)
            _move(fd, temp, _ACTIVE, stamp)
        finally:
            # A failed publish may leave only this call's temporary inode.
            try:
                if os.path.samestat(os.fstat(leaf), _stat(fd, temp)):
                    os.unlink(temp, dir_fd=fd)
            except FileNotFoundError:
                pass
            finally:
                os.close(leaf)
    return _digest(body)


def _current(fd, expected, scope):
    _need(type(scope) is str and re.fullmatch("[0-9a-f]{64}", scope))
    files = _inventory(fd, scope, True)
    body = _read(fd, _ACTIVE, files[_ACTIVE])
    _need(_digest(body) == expected)
    p = body.decode("ascii").split("|")
    _need(len(p) == 10 and p[2] == scope and all(re.fullmatch("[0-9]{13}", n) for n in p[7:9]))
    _need(body == _permit(*p[1:7], int(p[7]), int(p[8]), p[9]))
    return files, body, p[6]


def collect(directory, expected_permit_hash, scope):
    """Read only this scope's stable receipts. The caller joins actual bytes."""
    with _locked(directory) as fd:
        files, permit, action = _current(fd, expected_permit_hash, scope)
        records = {}
        for name, signature in files.items():
            if name.startswith(scope + "."):
                body = _read(fd, name, signature)
                _need(body == _read(fd, name, signature))
                records[name[65:]] = body
        _need(_inventory(fd, scope, True) == files)
        reflect = action == "fs_saber_reflect_buff"
        origin = records.get("origin")
        if origin is not None:
            _need(origin.startswith(permit + b"|"))
            marker = origin[len(permit)+1:].decode("ascii")
            _need(marker == "buff" if reflect else
                  action.startswith("fs_dm_cc_crit_") and _identity(marker))
        if "queued" in records:
            _need(reflect and records["queued"] == permit and "parry.json" in records)
        _need(reflect or "parry.json" not in records)
        return dict(hits=records.get("hits.json"), parry=records.get("parry.json"))


def retire(directory, expected_permit_hash, scope):
    """Archive the exact active permit without changing any observer files."""
    with _locked(directory) as fd:
        files, _, _ = _current(fd, expected_permit_hash, scope)
        _move(fd, _ACTIVE, scope + ".permit", files[_ACTIVE])
