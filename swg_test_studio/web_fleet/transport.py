"""Explicit operator bindings and a single-request, guarded Linux worker.

Only operator-supplied aliases select an SSH destination. No plan data is
interpolated into the remote command. The worker revalidates the JSON request
against local limits before replacing itself with the packaged probe.
"""
import json
import os
from pathlib import Path
import re
import select
import shutil
import stat
import sys
import time

from ..model import exact, identifier, loads
from .plan import MAX_SLOTS, validate_server


_PROBES = {"login": "login_probe.mjs", "multi": "multi_probe.mjs"}
_ALIAS = re.compile(r"[a-z][a-z0-9_-]{0,62}")
_LIMIT = 4096
_SSH = ("ssh", "-T", "-oBatchMode=yes", "-oStrictHostKeyChecking=yes",
        "-oStdinNull=no", "-oForkAfterAuthentication=no", "-oUpdateHostKeys=no",
        "-oClearAllForwardings=yes", "-oForwardAgent=no", "-oForwardX11=no",
        "-oPermitLocalCommand=no", "-oControlPath=none", "-oRemoteCommand=none",
        "-oConnectTimeout=12", "-oServerAliveInterval=10", "-oServerAliveCountMax=3")


def _target(value):
    if not isinstance(value, str) or not _ALIAS.fullmatch(value):
        raise ValueError("Expected local or a lowercase SSH alias with no user, address, port or options")
    return value


def parse_targets(bindings: list[str], host_ids: list[str]) -> dict[str, str]:
    """Bind each declared host to exactly one distinct operator-approved target."""
    if not isinstance(host_ids, (list, tuple)) or not isinstance(bindings, (list, tuple)):
        raise ValueError("Expected a list of hosts and their explicit bindings")
    hosts = [identifier(host) for host in host_ids]
    if not hosts or len(hosts) != len(set(hosts)):
        raise ValueError("Expected distinct plan host IDs")
    targets = {}
    for binding in bindings:
        if not isinstance(binding, str) or binding.count("=") != 1:
            raise ValueError("Expected host_id=local or host_id=ssh_alias")
        host, value = binding.split("=")
        if host not in hosts or host in targets or value in targets.values():
            raise ValueError("Each declared host and each worker must occur exactly once")
        targets[host] = _target(value)
    if len(targets) != len(hosts):
        raise ValueError("Explicitly bind every plan host")
    return {host: targets[host] for host in hosts}


def command(kind: str, target: str) -> list[str]:
    """Return an argument vector for subprocesses with shell=False and piped stdin."""
    if not isinstance(kind, str) or kind not in _PROBES:
        raise ValueError("Unknown web worker mode")
    if _target(target) != "local":
        return [*_SSH, "--", target, "swg-test-web-worker", kind]
    node = shutil.which("node")
    script = Path(__file__).resolve().with_name(_PROBES[kind])
    if not node or not os.path.isabs(node) or not script.is_file():
        raise ValueError("Install Node 22+ on an absolute PATH and the packaged web probes")
    return [node, str(script)]


def _integer(n, low, high):
    if type(n) is not int or not low <= n <= high:
        raise ValueError("Worker limit violated")


def _pin(values):
    _integer(values["port"], 1024, 65535)
    digest = values["wasm_sha256"]
    if not isinstance(digest, str) or not re.fullmatch("[0-9a-f]{64}", digest):
        raise ValueError("Invalid digest")


def _budgeted(record, required, pair, label):
    """The old shape or the entire pair is allowed, never a partial budget."""
    present = isinstance(record, dict) and any(name in record for name in pair)
    exact(record, (*required, *pair) if present else required, label)
    return present


def _authorize(kind, policy, request):
    exact(policy, ("enabled", "server", "modes"), "worker policy")
    server = validate_server(policy["server"])
    modes = policy["modes"]
    if (policy["enabled"] is not True or not isinstance(modes, dict) or
            kind not in modes or modes.keys() - _PROBES.keys()):
        raise ValueError("Worker mode disabled")
    for rules in modes.values():
        if _budgeted(rules, ("port", "wasm_sha256", "slots", "max_seconds", "max_timeout_s",
                             "min_stagger_ms"), ("min_reserve_mib", "min_rss_per_client_mib"), "mode"):
            _integer(rules["min_reserve_mib"], 2048, 2**31 - 1)
            _integer(rules["min_rss_per_client_mib"], 1, 2**31 - 1)
        _pin(rules)
        _integer(rules["slots"], 1, MAX_SLOTS)
        _integer(rules["max_seconds"], 1, 1500)
        _integer(rules["max_timeout_s"], 2, 1740)
        _integer(rules["min_stagger_ms"], 0, 60000)
    limits = modes[kind]
    if _budgeted(request, ("port", "wasm_sha256", "server", "seconds", "clients", "stagger_ms",
                           "timeout_s"), ("reserve_mib", "rss_per_client_mib"), "worker request"):
        _integer(request["reserve_mib"], limits.get("min_reserve_mib", 2048), 2**31 - 1)
        _integer(request["rss_per_client_mib"], limits.get("min_rss_per_client_mib", 1), 2**31 - 1)
    elif "min_reserve_mib" in limits:
        raise ValueError("Worker requires a memory budget")
    _pin(request)
    if request["server"] != server or any(request[k] != limits[k] for k in ("port", "wasm_sha256")):
        raise ValueError("Worker target mismatch")
    _integer(request["clients"], 1, limits["slots"])
    _integer(request["seconds"], 1, limits["max_seconds"])
    _integer(request["stagger_ms"], limits["min_stagger_ms"], 60000)
    _integer(request["timeout_s"], 2, limits["max_timeout_s"])
    rollout = (request["clients"] - 1) * request["stagger_ms"]
    if request["seconds"] * 1000 + rollout >= request["timeout_s"] * 1000:
        raise ValueError("Insufficient launch budget")


def _read_request(fd, timeout=15.0):
    # Wait for EOF, including when the first line fits in a single read. This
    # rejects pipelined commands and protects against an indefinitely open pipe.
    deadline = time.monotonic() + timeout
    data = bytearray()
    while len(data) <= _LIMIT:
        remaining = deadline - time.monotonic()
        if remaining <= 0 or not select.select([fd], [], [], remaining)[0]:
            raise ValueError("Worker input timeout")
        block = os.read(fd, _LIMIT + 1 - len(data))
        if not block:
            if data.count(b"\n") != 1 or not data.endswith(b"\n"):
                raise ValueError("Expected one JSON line")
            return loads(data.decode("utf-8"), max_bytes=_LIMIT)
        data.extend(block)
    raise ValueError("Worker input too long")


def _trusted(info):
    if not stat.S_ISREG(info.st_mode) or info.st_uid not in (os.geteuid(), 0) or info.st_mode & 0o022:
        raise ValueError("Worker file must be controlled by the operator")


class _Busy(Exception):
    pass


def _dispatch(kind, request):
    import fcntl  # Worker only. Keep command construction importable elsewhere.

    path = Path(os.environ.get("SWG_WEB_WORKER_POLICY", ""))
    guard = Path.home() / ".local/bin/chromium-automation"
    if not path.is_absolute() or not guard.is_absolute() or not os.access(guard, os.X_OK):
        raise ValueError("Missing worker setup")
    _trusted(guard.lstat())
    fd = os.open(path, os.O_RDONLY | os.O_NONBLOCK | os.O_NOFOLLOW)
    try:
        info = os.fstat(fd)
        _trusted(info)
        if not 0 < info.st_size <= _LIMIT:
            raise ValueError("Invalid worker policy size")
        try:
            fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError as exc:
            raise _Busy from exc
        raw = os.read(fd, _LIMIT + 1)
        if len(raw) != info.st_size:
            raise ValueError("Worker policy changed while reading")
        policy = loads(raw.decode("utf-8"), max_bytes=_LIMIT)
        _authorize(kind, policy, request)
        argv = command(kind, "local")
        env = os.environ.copy()
        for key in ("NODE_OPTIONS", "NODE_PATH", "SWG_WEB_WORKER_POLICY"):
            env.pop(key, None)
        # The worker owns its pin. Neither the remote request nor inherited
        # variables select the galaxy for the independently validating probe.
        env["SWG_WEB_TEST_SERVER"] = policy["server"]
        env["SWG_CHROMIUM"] = str(guard)
        # The exact schema bounds this canonical request well below PIPE_BUF.
        # exec keeps the process ID, streams, signals, exit code and file lock.
        data = (json.dumps(request, separators=(",", ":")) + "\n").encode("ascii")
        incoming, outgoing = os.pipe()
        try:
            if os.write(outgoing, data) != len(data):
                raise OSError("Worker input transfer failed")
            os.dup2(incoming, 0)
        finally:
            os.close(incoming)
            os.close(outgoing)
        os.set_inheritable(fd, True)
        os.execve(argv[0], argv, env)
    finally:
        os.close(fd)


def worker_main() -> int:
    """Linux console entry. A refusal happens before launching any client."""
    try:
        if (os.getenv("SWG_PULL_BOARD") or sys.platform != "linux" or
                len(sys.argv) != 2 or sys.argv[1] not in _PROBES):
            raise ValueError("Unsupported invocation")
        _dispatch(sys.argv[1], _read_request(0))
    except _Busy:
        code, error = 75, "worker already busy"
    except (OSError, ValueError, RuntimeError):
        code, error = 78, "worker admission refused"
    else:
        raise RuntimeError("Worker failed to replace itself")
    print(json.dumps({"event": "complete", "clean": True, "results": [],
                      "error": error, "guard_exit": code}), flush=True)
    return code
