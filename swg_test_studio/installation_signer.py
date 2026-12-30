"""Mac operator-owned RSA signer for the existing SC1 authorization path."""
import hashlib
import os
from pathlib import Path
import pwd
import re
import stat
import subprocess
from contextlib import contextmanager
from dataclasses import dataclass

from .shared_character import token


def _check(ok):
    if not ok:
        raise ValueError("Unsafe or mismatched installation signer")


def _run(*args, data=b'', fds=()):
    result = subprocess.run(args, input=data, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
                            pass_fds=fds, env={'LC_ALL': 'C', 'PATH': '/usr/bin:/bin'})
    _check(result.returncode == 0)
    return result.stdout


def _home():
    return Path(pwd.getpwuid(os.getuid()).pw_dir)


def _private(path, info, mode):
    _check(info.st_uid == os.getuid() and info.st_mode == mode)
    # POSIX mode alone does not rule out inherited macOS ACLs.
    _check(len(_run('/bin/ls', '-lde', str(path)).splitlines()) == 1)


@contextmanager
def _key(deployment, creating=False):
    token(deployment)
    home = _home()
    _check(os.getuid() == os.geteuid() and home.resolve(strict=True) == home
           and home.stat().st_uid == os.getuid() and not home.stat().st_mode & 0o022)
    folder = home / '.studio-sc1'
    if creating:
        folder.mkdir(mode=0o700, exist_ok=True)
    _private(folder, folder.lstat(), stat.S_IFDIR | 0o700)
    if creating:
        _run('/usr/bin/tmutil', 'addexclusion', str(folder))
    _check(_run('/usr/bin/tmutil', 'isexcluded', str(folder)).startswith(b'[Excluded]'))
    directory = os.open(folder, os.O_DIRECTORY | os.O_NOFOLLOW | os.O_RDONLY)
    try:
        name = deployment + '.pem'
        if creating:
            fd = os.open(name, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW,
                         0o600, dir_fd=directory)
            with os.fdopen(fd, 'wb') as output:
                _private(folder/name, os.fstat(fd), stat.S_IFREG | 0o600)
                output.write(_run('/usr/bin/openssl', 'genrsa', '3072'))
                output.flush()
                os.fsync(fd)
            os.fsync(directory)
        with os.fdopen(os.open(name, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK,
                               dir_fd=directory), 'rb') as stream:
            info = os.fstat(stream.fileno())
            _private(folder/name, info, stat.S_IFREG | 0o600)
            _check(info.st_nlink == 1 and 0 < info.st_size < 8192)
            yield stream.fileno()
    finally:
        os.close(directory)


def _public(fd):
    result = _run('/usr/bin/openssl', 'rsa', '-in', f'/dev/fd/{fd}', '-passin', 'pass:',
                  '-pubout', '-outform', 'DER', fds=(fd,))
    text = _run('/usr/bin/openssl', 'rsa', '-pubin', '-inform', 'DER', '-text', '-noout', data=result)
    _check(re.search(rb'\(3072 bit[s]?\)', text.splitlines()[0]))
    return result


@dataclass(frozen=True)
class Signer:
    deployment: str
    public_der: bytes

    @property
    def pin(self):
        return hashlib.sha256(self.public_der).hexdigest()

    def sign(self, challenged):
        """Supply as the signer callback to shared_character.sign only."""
        _check(type(challenged) is bytes and len(challenged) < 8192 and
               re.fullmatch(rb'[!-~]+', challenged))
        fields = challenged.decode('ascii').split(':')
        _check(len(fields) == 28 and fields[:2] == ['sc1', self.deployment])
        token(fields[-1])
        with _key(self.deployment) as fd:
            _check(_public(fd) == self.public_der)
            os.lseek(fd, 0, os.SEEK_SET)
            signature = _run('/usr/bin/openssl', 'dgst', '-sha256', '-sign', f'/dev/fd/{fd}',
                             data=challenged, fds=(fd,))
            _check(len(signature) == 384)
            return signature


def create(deployment):
    """Explicit bootstrap only. An existing file, even an incomplete one, blocks creation."""
    with _key(deployment, True) as fd:
        return Signer(deployment, _public(fd))


def open_existing(deployment, expected_pin):
    token(expected_pin)
    with _key(deployment) as fd:
        signer = Signer(deployment, _public(fd))
        _check(signer.pin == expected_pin)
        return signer
