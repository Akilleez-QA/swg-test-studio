"""Local setup transport. Verify the working directory and exact private leaves."""
import os
import stat
import subprocess
from pathlib import Path
from swg_test_studio import parity
from swg_test_studio.pull_board import require, hex_digest
from swg_test_studio.store import read_json

_LIMIT=16384

def _descriptor(board):
    path=Path(os.environ["SWG_QA220_VOLUME"]).absolute()
    require(path.is_absolute() and path.resolve(strict=True)==path and board not in path.parents,
            "Use the private operator descriptor")
    target=read_json(parity.private(path),max_bytes=4096)
    require(set(target)=={"dev","ino","uid","cwd","generation"}
            and all(type(target[k]) is int and target[k]>=0 for k in ("dev","ino","uid"))
            and target["ino"]>0 and isinstance(target["cwd"],str)
            and target["cwd"].startswith("/") and not target["cwd"].startswith("//")
            and os.path.normpath(target["cwd"])==target["cwd"] and target["cwd"]!="/"
            and target["cwd"].isascii() and all(ord(c)>=32 for c in target["cwd"]),
            "Use the verified absolute game working directory and identity")
    hex_digest(target["generation"])
    return target


def _need(ok):
    if not ok:
        raise ValueError()


def _identity(s):
    _need(s.st_uid == os.geteuid())
    return [s.st_dev, s.st_ino]


def _directory(folder, fd):
    st = os.fstat(fd)
    _need(stat.S_ISDIR(st.st_mode) and stat.S_IMODE(st.st_mode) == 0o700)
    _need(os.path.samestat(st, os.stat(folder, follow_symlinks=False)))
    return _identity(st)


def _file(s):
    _need(stat.S_ISREG(s.st_mode) and s.st_nlink == 1 and stat.S_IMODE(s.st_mode) == 0o600
          and s.st_size <= _LIMIT)
    return _identity(s) + [s.st_size, s.st_mtime_ns, s.st_ctime_ns]


def _read(fd, name):
    try:
        before = os.stat(name, dir_fd=fd, follow_symlinks=False)
    except FileNotFoundError:
        return None, None
    version = _file(before)
    handle = os.open(name, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK, dir_fd=fd)
    with os.fdopen(handle, "rb") as stream:
        _need(_file(os.fstat(handle)) == version)
        raw = stream.read(_LIMIT+1)
        _need(len(raw) == before.st_size and _file(os.fstat(handle)) == version)
    _need(_file(os.stat(name, dir_fd=fd, follow_symlinks=False)) == version)
    return raw.decode("ascii"), version
