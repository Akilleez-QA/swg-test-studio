"""One private, time-bounded JSON pipe per host. No shell, user profiles or stored stdout."""
from __future__ import annotations

import json
import os
import selectors
import signal
import subprocess
import time

from .plan import decode

MAX_LINE = 128 * 1024
MAX_STREAM = 4 * 1024 * 1024
# Allow a 12s SSH connection, up to 15s of browser teardown and scheduling
# headroom. The probe and proof still enforce the client's own timeout.
_TRANSPORT_GRACE_S = 36
_CANCEL_GRACE_S = 16
_ERROR_GRACE_S = 14


class ProtocolError(ValueError):
    pass


def _signal(process, force=False):
    if process.poll() is not None:
        return
    try:
        if force:
            # start_new_session created this specific process group.
            os.killpg(process.pid, signal.SIGKILL)
        else:
            process.terminate()  # give Node time to close its browser and profile
    except ProcessLookupError:
        pass


def exchange(argv, request, cancel, accept):
    """Yield validated JSON objects to a private callback while watching for cancellation.

    An EOF without a valid terminal receipt, or losing an SSH connection,
    is never by itself evidence of cleanup. The caller retains the claim.
    """
    if os.name != "posix":
        raise ValueError("Live workers need a Linux or macOS coordinator")
    payload = (json.dumps(request, separators=(",", ":"), allow_nan=False) + "\n").encode("ascii")
    if len(payload) > 4096:
        raise ValueError("Request too large")
    stop = None
    done = False
    pending = bytearray()
    total = 0
    env = os.environ.copy()
    for key in ("NODE_OPTIONS", "NODE_PATH"):
        env.pop(key, None)
    if cancel.is_set():
        return None
    deadline = time.monotonic() + request["timeout_s"] + _TRANSPORT_GRACE_S
    with subprocess.Popen(argv, shell=False, start_new_session=True, close_fds=True,
                          stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                          stderr=subprocess.DEVNULL, env=env, bufsize=0) as child:
        try:
            with child.stdin as sink:
                if sink.write(payload) != len(payload):
                    raise ProtocolError("Worker input interrupted")
            with selectors.DefaultSelector() as watch:
                watch.register(child.stdout, selectors.EVENT_READ)
                eof = False
                while not eof or child.poll() is None:
                    now = time.monotonic()
                    if stop is None and (now > deadline or cancel.is_set()):
                        _signal(child)
                        stop = now + _CANCEL_GRACE_S
                    if stop is not None and now >= stop:
                        raise ProtocolError("Worker did not confirm shutdown")
                    if eof:
                        time.sleep(.04)
                        continue
                    if not watch.select(.15):
                        continue
                    buf = os.read(child.stdout.fileno(), 65536)
                    if not buf:
                        eof = True
                        if pending or not done:
                            raise ProtocolError("Incomplete worker stream")
                        continue
                    total += len(buf)
                    if total > MAX_STREAM:
                        raise ProtocolError("Worker output exceeded the batch limit")
                    pending.extend(buf)
                    while (cut := pending.find(b"\n")) != -1:
                        if done or not 0 < cut <= MAX_LINE:
                            raise ProtocolError("Unexpected worker frame")
                        row = decode(pending[:cut].decode("utf-8"))
                        del pending[:cut + 1]
                        if not isinstance(row, dict):
                            raise ProtocolError("Expected a worker object")
                        accept(row)
                        done = row.get("event") == "complete"
                    if len(pending) > MAX_LINE:
                        raise ProtocolError("Worker frame too large")
            code = child.wait(timeout=2)
            if stop is not None and not cancel.is_set():
                raise ProtocolError("Worker exceeded deadline")
            return code
        finally:
            if child.poll() is None:
                if stop is None:
                    _signal(child)
                    remaining = _ERROR_GRACE_S
                else:
                    # Do not restart the grace period after cancellation.
                    remaining = max(0, stop - time.monotonic())
                try:
                    child.wait(timeout=remaining)
                except subprocess.TimeoutExpired:
                    _signal(child, force=True)
