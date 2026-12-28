"""One local Enter World action for an already selected W3 beta assignment.

The declaration labels the operator. Only the foreground terminal itself
can supply the Return byte. A tty cannot attest physical key provenance.
This control neither reports activity nor starts a client.
"""
import os
import select
import signal
import stat
import sys
import termios
import time


_ERROR = "Enter World requires one fresh Return on the same foreground operator terminal."
_PROMPT = b"W3 beta | Enter World: press Return within 20 seconds. Any other key cancels.\n"
_SIGNALS = {signal.SIGHUP, signal.SIGINT, signal.SIGQUIT, signal.SIGTERM,
            signal.SIGTSTP, signal.SIGTTIN, signal.SIGTTOU}


def _need(ok):
    if not ok:
        raise ValueError(_ERROR)


def _terminal():
    _need(sys.stdin is sys.__stdin__ and sys.stderr is sys.__stderr__
          and sys.stdin.fileno() == 0 and sys.stderr.fileno() == 2)
    group = os.getpgrp()
    for fd in (0, 2):
        _need(os.isatty(fd) and os.tcgetpgrp(fd) == group)
    i, e = os.fstat(0), os.fstat(2)
    _need(stat.S_ISCHR(i.st_mode) and stat.S_ISCHR(e.st_mode)
          and (i.st_dev, i.st_ino, i.st_rdev) == (e.st_dev, e.st_ino, e.st_rdev))
    return group, i.st_dev, i.st_ino, i.st_rdev


def _ready(timeout=0):
    readable, _, exceptional = select.select([0], [], [0], timeout)
    _need(not exceptional)
    return bool(readable)


def enter(source, guard):
    """Return None on a new foreground Return only. A stale guard cancels."""
    try:
        _need(type(source) is str and source in ("tester", "manual") and callable(guard))
        _need(not any(os.getenv(k) for k in ("SSH_TTY", "SSH_CLIENT", "SSH_CONNECTION")))
        identity = _terminal()
        deadline = time.monotonic() + 20
        _need(guard() is not False and _terminal() == identity and not _ready())
        original = termios.tcgetattr(0)
        mode = original[:]
        mode[6] = original[6][:]
        mode[0] &= ~(termios.ICRNL | termios.INLCR | termios.IGNCR | termios.ISTRIP |
                     termios.IXON | termios.IXOFF | termios.PARMRK)
        mode[3] &= ~(termios.ICANON | termios.ECHO | termios.ECHONL | termios.IEXTEN)
        # A competing reader cannot turn a ready indication into a blocking read.
        mode[6][termios.VMIN], mode[6][termios.VTIME] = 0, 1
        # Keep ISIG and original handlers. Deliver pending terminal signals
        # after restoring the terminal, without changing global handlers.
        prior = signal.pthread_sigmask(signal.SIG_BLOCK, _SIGNALS)
        try:
            def current():
                _need(time.monotonic() < deadline and _terminal() == identity
                      and not signal.sigpending().intersection(_SIGNALS))

            current()
            try:
                termios.tcsetattr(0, termios.TCSANOW, mode)
                # A partial canonical line may only become readable now.
                _need(not _ready())
                current()
                _need(os.write(2, _PROMPT) == len(_PROMPT))
                while True:
                    current()
                    remaining = deadline - time.monotonic()
                    _need(remaining > 0)
                    if _ready(min(0.2, remaining)):
                        current()
                        _need(os.read(0, 1) == b"\r" and not _ready())
                        _need(guard() is not False)
                        current()
                        _need(not _ready())
                        break
                    _need(guard() is not False)
            finally:
                termios.tcsetattr(0, termios.TCSANOW, original)
        finally:
            signal.pthread_sigmask(signal.SIG_SETMASK, prior)
    except Exception:
        raise ValueError(_ERROR) from None
