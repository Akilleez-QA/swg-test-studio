"""Linux replay leases. Only Studio's bounded gameplay paths accept inherited locks."""
from contextlib import contextmanager, ExitStack
import os
from pathlib import Path


@contextmanager
def _project(folder):
    # The Linux-native project directory is common to every source checkout.
    import fcntl
    fd = os.open(Path(folder).resolve(strict=True).parent, os.O_DIRECTORY | os.O_RDONLY)
    try:
        fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
        yield fd
    finally:
        os.close(fd)


@contextmanager
def coordinator_lock(deployment, folder):
    from service import operation_lock
    with operation_lock(deployment) as checkout, _project(folder) as project:
        _verify_exclusive(checkout, deployment / "management.lock")
        _verify_exclusive(project, Path(folder).resolve(strict=True).parent)
        yield checkout, project


def _verify_exclusive(fd, path):
    import fcntl
    if fd < 3 or not os.path.samestat(os.fstat(fd), path.lstat()):
        raise ValueError("Wrong Studio coordinator lock for " + str(path))
    # A separate open must conflict, while the *same open file description*
    # can reassert LOCK_EX. A filename, flag or independently opened fd fails.
    probe = os.open(path, os.O_RDONLY | os.O_NOFOLLOW)
    try:
        try:
            fcntl.flock(probe, fcntl.LOCK_SH | fcntl.LOCK_NB)
        except BlockingIOError:
            fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
        else:
            raise ValueError("Studio coordinator does not own " + str(path))
    finally:
        os.close(probe)


@contextmanager
def replay_lock(deployment, folder, locks=None, bots=()):
    from service import operation_lock
    if locks is None:
        with operation_lock(deployment), _project(folder):
            yield
        return

    import fcntl
    checkout, project = locks
    folder = Path(folder).resolve(strict=True)
    _verify_exclusive(checkout, deployment / "management.lock")
    _verify_exclusive(project, folder.parent)
    # Defense in depth against simultaneous reuse, including another worker
    # holding the same checkout/project lease. Never unlock the parent's fds.
    with ExitStack() as stack:
        for key in sorted(bots):
            path = folder / "protocol-driver" / (key + ".json")
            fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW)
            stack.callback(os.close, fd)
            fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
        yield
