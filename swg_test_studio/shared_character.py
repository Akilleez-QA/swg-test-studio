"""Typed operator adapter for an already registered, connected character."""
import base64
import hashlib
import json
import os
import re
import stat
import subprocess
import time
from dataclasses import dataclass
from pathlib import Path
from threading import Lock
from typing import Callable, Literal

from devtools.zones.character_options import catalog, profile

HEX = r'[0-9a-f]{64}'


def require(ok):
    if not ok:
        raise ValueError("Incompatible shared character request")


def digest(value):
    return hashlib.sha256(value.encode()).hexdigest()


def token(value, pattern=HEX):
    require(isinstance(value, str) and re.fullmatch(pattern, value))
    return value


@dataclass(frozen=True)
class Registered:
    characterId: str
    username: str
    name: str
    station: int
    body: str
    scene: str
    roadmap: str
    level: int


@dataclass(frozen=True)
class Scope:
    deployment: str   # immutable installation identifier
    assignment: str   # operator, tester, role, slot, generation, attempt, profile and grant
    session: str      # current authorized connected lifetime commitment
    worker: int
    issued: int
    expires: int
    use: str          # operator-generated single-use random 256-bit ID


@dataclass(frozen=True)
class Settings:
    level: int = None
    species: str = None
    sex: str = None
    profession: str = None
    through_skill: str = None
    faction: str = None
    gcw_rank: str = None
    items: tuple = ()
    skill_tree: str = None


@dataclass(frozen=True)
class Observation:
    subject: str
    session: str
    login: int
    level: int
    faction: str
    rank: int
    state: str
    satisfied: bool


def resolve(root, actor, settings):
    options = catalog(root)
    bodies = [(s, sex) for s, sexes in options['species'].items() for sex in sexes
              if actor.body == 'object/creature/player/'+s+'_'+sex+'.iff']
    require(len(bodies) == 1)
    species, sex = bodies[0]
    if settings.species is not None:
        species = settings.species.lower()
    require(sex in options['species'].get(species, ()))
    require(settings.sex is None or settings.sex.lower() == sex)
    primary, = [k for k, v in options['professions'].items() if v['roadmap'] == actor.roadmap]
    profession = primary if settings.profession is None else settings.profession.lower()
    tree = settings.skill_tree
    if profession in options['skill_trees']:
        require(tree is None)
        tree = profession
    else:
        primary = 'force_sensitive' if profession == 'jedi' else profession
        require(primary in options['professions'])
    require(tree is None or tree in options['skill_trees'])
    require(not settings.through_skill or tree)
    require(type(actor.level) is int and actor.level in options['levels'])
    level = actor.level if settings.level is None else settings.level
    require(type(level) is int and level in options["levels"])
    require(type(settings.items) is tuple)
    require(not settings.gcw_rank or settings.faction in ('imperial', 'rebel'))
    return profile(options, dict(level=level, profession=primary, species=species, sex=sex,
                                 skill_tree=tree, through_skill=settings.through_skill,
                                 faction=settings.faction, gcw_rank=settings.gcw_rank,
                                 items=list(settings.items)), root)


def envelope(root, actor, settings, scope, action, previous=None):
    require(action in ('baseline', 'apply', 'verify'))
    require(type(scope.worker) is int and 0 < scope.worker < 2**31)
    require(type(scope.issued) is int and type(scope.expires) is int and
            0 < scope.issued <= time.time() < scope.expires < 2**31)
    require(1 < int(token(actor.characterId, r'[1-9][0-9]{0,18}')) < 2**63)
    require(type(actor.station) is int and 0 < actor.station < 2**32)
    token(actor.username, r'[A-Za-z0-9_-]{1,64}')
    token(actor.scene, r'[a-z][a-z0-9_]{0,63}')
    plan = resolve(root, actor, settings)
    subject = digest(json.dumps([scope.deployment, scope.assignment, vars(actor), vars(settings)],
                                sort_keys=True, separators=(',', ':')))
    if action == 'baseline':
        require(previous is None)
    else:
        require(isinstance(previous, Observation) and previous.subject == subject)
        require(type(previous.login) is int and previous.login > 0)
        if action == 'apply':
            require(previous.session == scope.session and previous.level == actor.level and not previous.satisfied)
        else:
            require(previous.session != scope.session and previous.satisfied)
    def transition(old, new):
        return old if old == new else old + '>' + new

    original = actor.body.rsplit('/', 1)[1][:-4]
    fields = ['sc1', token(scope.deployment), token(scope.use), action, token(scope.assignment),
              token(scope.session), str(scope.issued), str(scope.expires), subject,
              actor.characterId, str(actor.station), digest(actor.username.lower()), digest(actor.name),
              actor.scene, transition(original, plan['body']), transition(actor.roadmap, plan['roadmap']),
              str(actor.level), str(plan['level']),
              plan['tree'], str(len(plan['skills'])), plan['faction'], str(plan['rank']),
              ','.join(plan['items']) or '-', str(previous.login if previous else 0),
              token(previous.state) if previous else '-', str(scope.worker),
              digest(','.join(plan['skills']))]
    return ':'.join(fields).encode('ascii')


def render(public_der, deployment, directory):
    """Render an operator-local Java source. No signer or game credentials."""
    token(directory, r'/(?:[A-Za-z0-9_-]+/)*[A-Za-z0-9_-]+')
    require(256 < len(public_der) <= 1024)
    result = subprocess.run(['openssl', 'rsa', '-pubin', '-inform', 'DER', '-pubout', '-outform', 'DER'],
                            input=public_der, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)
    require(result.returncode == 0 and result.stdout == public_der)
    source = Path(__file__).with_name('studio_shared_character.java.inc').read_text()
    return (source.replace('@PUBLIC@', base64.b64encode(public_der).decode())
            .replace('@DEPLOYMENT@', token(deployment)).replace('@DIRECTORY@', directory))


Kind = Literal['permit', 'spent']
Method = Literal['challenge', 'runPermit', 'withdraw']


class OperatorPeer:
    """One serialized operator. Only the trusted transport has deployment access."""

    def __init__(self, create: Callable[[str, Kind, bytes], bytes],
                 read: Callable[[str, Kind], bytes],
                 console: Callable[[int, Method, str], bytes]):
        self._create = create
        self._read = read
        self._console = console
        self._pending = None
        self._lock = Lock()

    def challenge(self, payload, current):
        with self._lock:
            require(self._pending is None)
            self._pending = challenge(self, payload, current)
            return self._pending

    def withdraw(self, scope):
        with self._lock:
            require(self._pending is not None)
            original, self._pending = self._pending, None
            withdraw(self, self, scope, original)
            return True

    def execute(self, challenged, signature, current):
        with self._lock:
            require(type(challenged) is bytes and self._pending == challenged)
            self._pending = None
            return execute(self, self, challenged, signature, current)


def _key(name):
    use, kind = name.split('.')
    require(kind in ('permit', 'spent'))
    return token(use), kind


def _exact(result, expected):
    require(type(result) is bytes and result == expected)


def _exclusive(directory, name, data):
    """Called only in the protected local operator context."""
    if isinstance(directory, OperatorPeer):
        _exact(directory._create(*_key(name), data), data)
        return
    directory = Path(directory)
    require(directory.is_absolute() and directory.resolve() == directory)
    fd = os.open(directory, os.O_DIRECTORY | os.O_NOFOLLOW | os.O_RDONLY)
    try:
        meta = os.fstat(fd)
        require(meta.st_uid == os.geteuid() and stat.S_IMODE(meta.st_mode) == 0o700)
        dest = os.open(name, os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW | os.O_WRONLY, 0o600, dir_fd=fd)
        with os.fdopen(dest, 'wb') as stream:
            stream.write(data)
            stream.flush()
            os.fsync(stream)
            saved = os.fstat(stream.fileno())
        os.fsync(fd)
        check = os.open(name, os.O_RDONLY | os.O_NOFOLLOW, dir_fd=fd)
        with os.fdopen(check, 'rb') as stream:
            actual = os.fstat(check)
            require(os.path.samestat(saved, actual) and stat.S_ISREG(actual.st_mode) and
                    actual.st_uid == meta.st_uid and stat.S_IMODE(actual.st_mode) == 0o600 and
                    actual.st_nlink == 1 and stream.read(len(data)+1) == data)
    finally:
        os.close(fd)


def revoke(directory, use):
    _exclusive(directory, token(use)+'.spent', b'revoked')


def _call(console, worker, method, use):
    token(worker, r'[1-9][0-9]{0,9}')
    token(use)
    require(method in ('challenge', 'runPermit', 'withdraw'))
    if isinstance(console, OperatorPeer):
        require(0 < int(worker) < 2**31)
        response = console._console(int(worker), method, use)
        require(type(response) is bytes)
        return response
    cmd = f'game {worker} runScript test.studio_shared_character {method} {use}'
    return subprocess.run([str(console)], input=cmd.encode('ascii'), stdout=subprocess.PIPE,
                          stderr=subprocess.DEVNULL, check=True).stdout


def sign(root, actor, settings, scope, action, previous, challenged, authorize_once, signer):
    """External operator only. authorize_once must atomically persist the issuance off-game."""
    payload = envelope(root, actor, settings, scope, action, previous)
    require(challenged.startswith(payload+b':'))
    token(challenged[len(payload)+1:].decode('ascii'))
    require(authorize_once(scope, action, challenged) is True)
    signature = signer(challenged)
    require(isinstance(signature, bytes) and 256 <= len(signature) <= 512)
    return signature


def _confirm(directory, name, expected):
    if isinstance(directory, OperatorPeer):
        _exact(directory._read(*_key(name)), expected)
        return
    path = Path(directory)/name
    with os.fdopen(os.open(path, os.O_RDONLY | os.O_NOFOLLOW), 'rb') as stream:
        info = os.fstat(stream.fileno())
        require(info.st_uid == os.geteuid() and stat.S_ISREG(info.st_mode)
                and stat.S_IMODE(info.st_mode) == 0o600 and info.st_nlink == 1
                and stream.read(len(expected)+1) == expected)


def challenge(console, payload, current):
    """Return the bytes to be revalidated and signed outside the game."""
    fields = payload.decode('ascii').split(':')
    require(len(fields) == 27 and current(payload) is True)
    response = _call(console, fields[25], 'challenge', fields[2])
    prefix = b'SC1-open:'+fields[2].encode()+b':'
    matches = re.findall(rb'(?<!\S)'+prefix+rb'([a-f0-9]{64})(?!\S)', response)
    require(len(matches) == 1)
    return payload+b':'+matches[0]


def withdraw(directory, console, scope, challenged):
    """Only a successful withdrawal of both gates proves cancellation."""
    fields = challenged.decode('ascii').split(':')
    require(len(fields) == 28 and fields[0] == 'sc1' and fields[1] == scope.deployment
            and fields[2] == scope.use and fields[4] == scope.assignment and fields[5] == scope.session
            and fields[25] == str(scope.worker))
    expected = f'SC1-withdrawn:{scope.use}:{digest(token(fields[27]))}'
    revoke(directory, scope.use)
    response = _call(console, str(scope.worker), 'withdraw', scope.use)
    require(response.strip() == expected.encode('ascii'))


def execute(directory, console, payload, signature, current):
    """Protected local peer. Caller must retain exclusive live authority through response."""
    fields = payload.decode('ascii').split(':')
    require(len(fields) == 28 and token(fields[27]) and fields[0] == 'sc1' and fields[3] in ('baseline', 'apply', 'verify', 'observe'))
    use = token(fields[2])
    worker = token(fields[25], r'[1-9][0-9]{0,9}')
    require(len(payload) < 8192 and b'\n' not in payload and 256 <= len(signature) <= 512)
    require(current(payload) is True and int(fields[6]) <= time.time() < int(fields[7]))
    record = payload+b'\n'+base64.b64encode(signature)
    try:
        _exclusive(directory, use+'.permit', record)
        require(current(payload) is True and time.time() < int(fields[7]))
        response = _call(console, worker, 'runPermit', use)
        _confirm(directory, use+'.spent', hashlib.sha256(record).hexdigest().encode())
        _confirm(directory, use+'.permit', record)
        if fields[3] == 'observe':
            from .connected_character import parse_connected
            observed = parse_connected(payload, response)
        else:
            observed = parse(payload, response)
        require(current(payload) is True)
        return observed
    except BaseException:
        try:
            revoke(directory, use)
        except FileExistsError:
            pass  # Already consumed or invalidated. Keep the original failure.
        else:
            _call(console, worker, 'withdraw', use)
        raise


def parse(payload, response):
    fields = payload.decode('ascii').split(':')
    rows = re.findall(rb'(?<!\S)SC1:([a-f0-9]{64}):([1-9]\d{0,9}):([1-9]\d?):'
                      rb'(none|imperial|rebel):(\d{1,2}):([a-f0-9]{64}):([01])(?!\S)', response)
    require(len(rows) == 1)
    receipt, login, level, faction, rank, state, ok = [x.decode() for x in rows[0]]
    require(receipt == hashlib.sha256(payload).hexdigest())
    require(int(level) <= 90 and int(rank) <= 12)
    require(level == (fields[16] if fields[3] == 'baseline' else fields[17]))
    if fields[3] != 'baseline' or ok == '1':
        require(ok == '1' and level == fields[17] and fields[20] in ('none', faction)
                and fields[21] in ('0', rank))
    if fields[3] == 'verify':
        require(int(login) > int(fields[23]) and state == fields[24])
    if fields[3] == 'apply':
        require(login == fields[23])
    return Observation(fields[8], fields[5], int(login), int(level), faction, int(rank), state, ok == '1')
