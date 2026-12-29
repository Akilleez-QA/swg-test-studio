"""Owner-only configuration. No account, approval or session data."""
import json
import os
import re
import stat
from hashlib import sha256
from pathlib import Path


def require(condition):
    if not condition:
        raise ValueError("invalid local pair settings")


def unique(items):
    obj = dict(items)
    require(len(obj) == len(items))
    return obj


def read_private(path):
    path = Path(path)
    require(path.is_absolute() and path.resolve(strict=True) == path)
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    with os.fdopen(fd, 'rb') as stream:
        meta = os.fstat(fd)
        require(stat.S_ISREG(meta.st_mode) and meta.st_uid == os.geteuid()
                and stat.S_IMODE(meta.st_mode) == 0o600 and meta.st_nlink == 1)
        raw = stream.read(16385)
    require(len(raw) <= 16384)
    obj = json.loads(raw.decode('utf8'), object_pairs_hook=unique)
    require(type(obj) is dict)
    return obj, sha256(raw).hexdigest()


def load(path):
    obj, digest = read_private(path)
    require(set(obj) == set("clientRoot clientTable serverTable host loginPort worldPorts "
                            "galaxy logoutMs workerGraceMs parentGraceMs".split()))
    require(obj["host"] == "127.0.0.1" and type(obj["galaxy"]) is str and
            re.fullmatch(r"[a-zA-Z0-9 _.-]{1,64}", obj["galaxy"]) and obj["galaxy"].strip())
    require(type(obj["worldPorts"]) is list and 1 <= len(obj["worldPorts"]) <= 16)
    ports = [obj["loginPort"], *obj["worldPorts"]]
    require(all(type(p) is int and 1024 <= p <= 65535 for p in ports)
            and len(set(ports)) == len(ports))
    for key in ("clientRoot", "clientTable", "serverTable"):
        require(type(obj[key]) is str)
        p = Path(obj[key])
        require(p.is_absolute() and p.resolve(strict=True) == p and str(p) == obj[key])
        require(p.is_dir() if key == "clientRoot" else p.is_file())
    require(not os.path.samefile(obj["clientTable"], obj["serverTable"]))
    # Protocol minimum for the supported client. These timers only bound cleanup.
    for key, minimum, maximum in (("logoutMs", 65000, 120000),
                                  ("workerGraceMs", 1000, 10000),
                                  ("parentGraceMs", 2000, 10000)):
        require(type(obj[key]) is int and minimum <= obj[key] <= maximum)
    return obj, digest


def runtime(directory, source=None):
    binding, seal = read_private(Path(directory) / "pair.binding.local.json")
    require(seal == "@BINDING_DIGEST@")
    require(set(binding) == {"config", "digest"})
    cfg, digest = load(binding["config"])
    require(digest == binding["digest"])
    if source is not None:
        require(all(source[k] == cfg[v] for k, v in
                    (("root", "clientRoot"), ("server", "serverTable"), ("client", "clientTable"))))
    return cfg["logoutMs"] + cfg["workerGraceMs"] + cfg["parentGraceMs"]
