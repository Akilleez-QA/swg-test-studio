"""Single-subject operator read. No roster search, setup permission or game writes."""
import hashlib
import json
import math
import re
import time
from dataclasses import dataclass

from .shared_character import OperatorPeer, Scope, digest, require, token


@dataclass(frozen=True)
class Subject:
    characterId: str
    username: str
    name: str
    station: int
    scene: str


@dataclass(frozen=True)
class ReadGrant:
    deployment: str
    assignment: str
    session: str
    issued: int
    expires: int
    use: str


@dataclass(frozen=True)
class Route:
    gameProcessId: int
    pid: int
    endpoint: str


@dataclass(frozen=True)
class Connected:
    subject: str
    session: str
    scene: str
    body: str
    roadmap: str
    level: int
    login: int
    gameProcessId: int
    pid: int
    started_ms: int
    lifetime: str
    position: tuple | None
    yaw: float | None
    speed: float | None
    connected: bool = True
    ordinary: bool = True
    authoritative: bool = True


def route(rows, scene):
    """Parse only the stock Central game enumerate response. Never retain addresses."""
    token(scene, r'[a-z][a-z0-9_]{0,63}')
    require(type(rows) is bytes and 0 < len(rows) <= 65536 and rows.endswith(b'\n'))
    matches, workers = [], set()
    for line in rows[:-1].split(b'\n'):
        # Central's 256-byte row includes the LF and terminating NUL.
        require(0 < len(line) <= 254)
        match = re.fullmatch(rb'(0|[1-9][0-9]{0,9}), (0|[1-9][0-9]{0,9}), ([\x21-\x2b\x2d-\x7e]*), ([a-zA-Z0-9_.-]*)', line)
        require(match)
        worker, pid = int(match[1]), int(match[2])
        require(worker < 2**32 and pid < 2**32 and worker not in workers)
        workers.add(worker)
        if match[4] == scene.encode('ascii'):
            require(0 < worker < 2**31 and 0 < pid < 2**31 and match[3])
            matches.append(Route(worker, pid, hashlib.sha256(match[3]).hexdigest()))
    require(len(matches) == 1)
    return matches[0]


def _validate(actor, grant):
    require(type(actor) is Subject and type(grant) is ReadGrant)
    require(1 < int(token(actor.characterId, r'[1-9][0-9]{0,18}')) < 2**63)
    require(type(actor.station) is int and 0 < actor.station < 2**32)
    token(actor.username, r'[A-Za-z0-9_-]{1,64}')
    token(actor.scene, r'[a-z][a-z0-9_]{0,63}')
    require(type(actor.name) is str and 0 < len(actor.name) <= 127)
    require(type(grant.issued) is int and type(grant.expires) is int and
            0 < grant.issued <= time.time() < grant.expires < 2**31)
    for field in (grant.deployment, grant.assignment, grant.session, grant.use):
        token(field)


def _request(actor, grant, target):
    _validate(actor, grant)
    require(type(target) is Route)
    subject = digest(json.dumps([grant.deployment, grant.assignment, vars(actor)],
                                sort_keys=True, separators=(',', ':')))
    fields = ['sc1', token(grant.deployment), token(grant.use), 'observe', token(grant.assignment),
              token(grant.session), str(grant.issued), str(grant.expires), subject,
              actor.characterId, str(actor.station), digest(actor.username.lower()), digest(actor.name),
              actor.scene, str(target.pid), token(target.endpoint), *(['-']*9), str(target.gameProcessId), digest('observe')]
    return ':'.join(fields).encode('ascii')


def parse_connected(payload, response):
    x = payload.decode('ascii').split(':')
    require(len(x) == 28 and x[3] == 'observe' and token(x[15]) and x[16:25] == ['-']*9 and x[26] == digest('observe'))
    require(type(response) is bytes and len(response) <= 1024)
    parts = response.strip().split(b':')
    require(len(parts) in (10, 15) and parts[0] == b'SC1-connected' and
            parts[1] == hashlib.sha256(payload).hexdigest().encode() and parts[2] == x[13].encode())
    scene, body, road, level, login, pid, start, location = [v.decode('ascii') for v in parts[2:10]]
    token(body, r'object/creature/player/[a-z]+_(male|female)\.iff')
    token(road, r'[a-z][a-z0-9_]{0,47}')
    require(pid == x[14] and 1 <= int(token(level, r'[1-9][0-9]?')) <= 90)
    require(0 < int(token(login, r'[1-9][0-9]{0,9}')) < 2**31)
    require(0 < int(token(start, r'[1-9][0-9]{0,13}')) < int(x[7])*1000)
    position = yaw = speed = None
    if location == 'ground':
        require(len(parts) == 15)
        px, py, pz, heading, speed = (float(v) for v in parts[10:])
        require(all(math.isfinite(n) for n in (px, py, pz, heading, speed)) and abs(heading) <= 360 and speed >= 0)
        if speed == 0:  # Native lookup also returns zero without a controller.
            speed = None
        position, yaw = (px, py, pz), math.radians(heading)
    else:
        require(location == 'contained' and len(parts) == 10)
    lifetime = digest(':'.join((x[1], x[15], x[25], pid, start)))
    return Connected(x[8], x[5], scene, body, road, int(level), int(login), int(x[25]),
                     int(pid), int(start), lifetime, position, yaw, speed)


def observe_connected(peer, actor, grant, *, workers, current, authorize_once, signer):
    """workers() is the authenticated, fixed game-enumerate transport only.

    current(actor, grant) confirms external live authority, session continuity,
    registered ownership and no known conflicts. No prior worker is needed.
    This measures current attachment, not continuous transfer history.
    """
    require(isinstance(peer, OperatorPeer))
    _validate(actor, grant)
    require(current(actor, grant) is True)
    target = route(workers(), actor.scene)
    raw = _request(actor, grant, target)
    scope = Scope(grant.deployment, grant.assignment, grant.session, target.gameProcessId,
                  grant.issued, grant.expires, grant.use)

    def valid(payload):
        return (type(payload) is bytes and payload in (raw, challenged) and current(actor, grant) is True and
                grant.issued <= time.time() < grant.expires)

    challenged = None
    challenged = peer.challenge(raw, valid)
    try:
        require(valid(challenged) and challenged.startswith(raw+b':'))
        token(challenged[len(raw)+1:].decode('ascii'))
        require(authorize_once(actor, grant, target, challenged) is True)
        signature = signer(challenged)
        require(type(signature) is bytes and 256 <= len(signature) <= 512 and valid(challenged))
    except Exception:
        peer.withdraw(scope)
        raise
    observed = peer.execute(challenged, signature, valid)
    require(type(observed) is Connected and observed.gameProcessId == target.gameProcessId and
            observed.pid == target.pid and route(workers(), actor.scene) == target and valid(challenged))
    return observed


def movement_pose(observed, actor, scene, sequence, *, confirmed):
    """Adapt only an independent, causally ordered owner sample to readPose."""
    require(type(observed) is Connected and observed.position is not None and observed.authoritative
            and observed.connected and observed.ordinary and type(sequence) is int and 0 < sequence < 2**32)
    token(actor, r'[1-9][0-9]{0,18}')
    require(scene == 'terrain/'+observed.scene+'.trn')
    require(confirmed(observed, actor, sequence) is True)
    return dict(actor=actor, scene=scene, sequence=sequence, parent='0', authoritative=True,
                position=list(observed.position), yaw=observed.yaw, speed=observed.speed)
