"""Operator-only outdoor measurements and reversible same-galaxy positioning."""
import base64
import hashlib
import json
import math
import re
import time
from dataclasses import asdict, dataclass, replace
from pathlib import Path

from . import shared_character as sc
from .shared_character import require, token, digest
from .connected_character import Connected, Subject, ReadGrant, Route, _request, _validate, route


def render(public_der, deployment, directory):
    """Use the existing key/path validation without changing the registered helper."""
    sc.render(public_der, deployment, directory)
    source = Path(__file__).with_name('studio_exterior.java.inc').read_text()
    return (source.replace('@PUBLIC@', base64.b64encode(public_der).decode())
            .replace('@DEPLOYMENT@', deployment).replace('@DIRECTORY@', directory))


@dataclass(frozen=True)
class ExteriorGrant:
    deployment: str
    assignment: str
    session: str
    issued: int
    expires: int
    use: str
    purpose: str


@dataclass(frozen=True)
class Point:
    scene: str
    x: float
    y: float
    z: float
    radius: float

    def __post_init__(self):
        token(self.scene, r'[a-z][a-z0-9_]{0,63}')
        require(all(type(n) in (int, float) and math.isfinite(n) for n in self.xyz + (self.radius,)))
        require(self.radius > 0)

    @property
    def xyz(self):
        return self.x, self.y, self.z


@dataclass(frozen=True)
class Clearance:
    # Center followed by eight perimeter samples starting at +X, toward +Z.
    heights: tuple
    max_radial_grade: float | None
    static_hits: tuple
    nearby_overlaps: int
    unresolved: int
    actor_radius: float | None
    posture: int | None
    moving_speed: float | None

    @property
    def stopped(self):
        return False if self.moving_speed is not None else None

    @property
    def loaded_coverage(self):
        return None  # No buildout or dynamic-world residency proof in this API.


def _clearance(extra, point, center, collision):
    version, heights, hits, nearby, actor = extra
    require(version == 'F2' and re.fullmatch('[01]{5}', hits))
    static = tuple(c == '1' for c in hits)
    require(static[0] == collision)
    values = tuple(None if h == '-' else float(h) for h in heights.split(','))
    require(len(values) == 9 and values[0] == center and
            all(h is None or math.isfinite(h) and h != 0 for h in values))
    grade = None
    if None not in values:
        grade = max(abs(h-center) for h in values[1:])/point.radius
        require(math.isfinite(grade))
    count, unresolved = (int(token(v, r'[0-9]{1,9}')) for v in nearby.split(','))
    radius = posture = moving = None
    if actor != '-':
        radius, posture, moving = actor.split(',')
        radius = None if radius == '-' else float(radius)
        posture = None if posture == '-' else int(token(posture, r'[0-9]{1,4}'))
        moving = None if moving == '-' else float(moving)
        require(all(v is None or math.isfinite(v) and v > 0 for v in (radius, moving)))
    return Clearance(values, grade, static, count, unresolved, radius, posture, moving)


@dataclass(frozen=True)
class Field:
    point: Point
    height: float | None
    collision: bool
    water: bool
    sight: bool | None
    regions: tuple | None
    worker: Route
    started_ms: int
    receipt: str
    clearance: Clearance | None = None


@dataclass(frozen=True)
class Origin:
    actor: Subject
    measured: Connected
    field: Field
    galaxy: str


@dataclass(frozen=True)
class Request:
    origin: Origin
    destination: Point
    purpose: str
    receipt: str


def _commit(value):
    return digest(json.dumps(asdict(value), sort_keys=True, separators=(',', ':'), allow_nan=False))


def _facts(point, worker, raw, receipt, expiry):
    start, ground, hit, wet, los, names, *extra = raw.decode('ascii').split(':')
    require(0 < int(token(start, r'[1-9][0-9]{0,13}')) < expiry*1000)
    height = None if ground == '-' else float(ground)
    require(height is None or (math.isfinite(height) and height != 0))
    require(hit in ('true', 'false') and wet in ('true', 'false') and los in ('true', 'false', '-'))
    regions = None if names == '-' else tuple(base64.b64decode(n, validate=True).decode() for n in names.split(','))
    require(regions is None or all(regions))
    clearance = _clearance(extra, point, height, hit == 'true') if extra else None
    if clearance is None:
        los = '-'  # Older helpers did not validate the sight endpoints.
    elif los != '-':
        require(height is not None and clearance.actor_radius is not None)
    return Field(point, height, hit == 'true', wet == 'true', None if los == '-' else los == 'true',
                 regions, worker, int(start), receipt, clearance)


class Exterior:
    """One fixed cluster, registered identity and operator transport. No autonomous retries."""

    def __init__(self, actor, galaxy, *, deployment, assignment, create, read, console, workers, observe, current,
                 grant, authorize_once, signer, safe, arrived):
        require(type(actor) is Subject)
        self.actor, self.galaxy = actor, token(galaxy)
        self.deployment, self.assignment = token(deployment), token(assignment)
        self.transport = create, read, console
        self.workers, self.observe, self.current = workers, observe, current
        self.grant, self.authorize_once, self.signer = grant, authorize_once, signer
        self.safe, self.arrived = safe, arrived

    def _sample(self, scene, origin=None):
        if origin is not None:
            require(type(origin) is Origin and origin.actor == self.actor and origin.galaxy == self.galaxy)
        subject = replace(self.actor, scene=scene)
        token(scene, r'[a-z][a-z0-9_]{0,63}')
        sample = self.observe(subject)
        expected = digest(json.dumps([self.deployment, self.assignment, vars(subject)],
                                     sort_keys=True, separators=(',', ':')))
        require(type(sample) is Connected and sample.subject == expected and
                sample.scene == scene and sample.ordinary is True and
                sample.connected is True and sample.authoritative is True and sample.position is not None and
                sample.yaw is not None and sample.login > 0)
        if origin is not None:
            old = origin.measured
            require((sample.session, sample.login, sample.body, sample.roadmap, sample.level) ==
                    (old.session, old.login, old.body, old.roadmap, old.level))
        return sample

    def _send(self, sample, point, purpose, origin=None, survey=None):
        subject = replace(self.actor, scene=sample.scene)
        grant = self.grant(subject, purpose, point, origin)
        require(type(grant) is ExteriorGrant and grant.session == sample.session and grant.purpose == purpose)
        require(grant.deployment == self.deployment and grant.assignment == self.assignment)
        # Reuse the identity encoding only. A read grant cannot authorize this path.
        identity = ReadGrant(grant.deployment, grant.assignment, grant.session,
                             grant.issued, grant.expires, grant.use)
        _validate(subject, identity)
        scene = point.scene if purpose == 'survey' else sample.scene

        def current():
            return (grant.issued <= time.time() < grant.expires and
                    self.current(subject, grant, purpose, point, origin) is True)

        require(current())
        rows = self.workers()
        source, worker = route(rows, sample.scene), route(rows, scene)
        dest = route(rows, point.scene)
        if survey is not None:
            require(dest == survey.worker and survey.point == point)
        fields = _request(subject, identity, worker).decode().split(':')
        require(fields[8] == sample.subject and sample.gameProcessId == source.gameProcessId and
                sample.pid == source.pid and sample.lifetime == digest(':'.join((grant.deployment,
                source.endpoint, str(source.gameProcessId), str(source.pid), str(sample.started_ms)))))
        fields[3] = purpose
        fields[16:25] = [self.galaxy, ','.join(map(str, (*sample.position, math.degrees(sample.yaw)))),
                         point.scene, ','.join(map(str, (*point.xyz, point.radius))), str(sample.login),
                         str(sample.started_ms), survey.receipt if survey else '-',
                         str(math.degrees(origin.measured.yaw)) if purpose == 'heading' else
                         str(survey.started_ms) if survey else '-', _commit(origin) if origin else '-']
        fields[26] = digest('studio_exterior/'+purpose)
        raw = ':'.join(fields).encode('ascii')
        peer = sc.OperatorPeer(*self.transport)
        challenged = peer.challenge(raw, lambda value: value == raw and current())
        scope = sc.Scope(grant.deployment, grant.assignment, grant.session, worker.gameProcessId,
                         grant.issued, grant.expires, grant.use)
        use = grant.use
        try:
            require(current() and self.authorize_once(subject, grant, worker, challenged, origin, survey) is True)
            signature = self.signer(challenged)
            require(type(signature) is bytes and 256 <= len(signature) <= 512 and current())
            record = challenged+b'\n'+base64.b64encode(signature)
            sc._exclusive(peer, use+'.permit', record)
            before = self.workers()
            require(route(before, sample.scene) == source and route(before, point.scene) == dest and current())
        except BaseException:
            peer.withdraw(scope)
            raise
        # Once submitted, never retry or infer completion from a missing response.
        raw_reply = sc._call(peer, str(worker.gameProcessId), 'runPermit', use)
        sc._confirm(peer, use+'.spent', hashlib.sha256(record).hexdigest().encode())
        sc._confirm(peer, use+'.permit', record)
        prefix = b'EX1:'+hashlib.sha256(challenged).hexdigest().encode()+b':'
        require(len(raw_reply) <= 8192 and raw_reply.startswith(prefix))
        result = raw_reply[len(prefix):].strip()
        receipt = hashlib.sha256(raw_reply).hexdigest()
        if purpose == 'survey':
            after = self.workers()
            require(route(after, sample.scene) == source and route(after, point.scene) == dest and current())
            field = _facts(point, worker, result, receipt, grant.expires)
            if point.scene != sample.scene:
                require(field.sight is None and (field.clearance is None or
                        (field.clearance.actor_radius, field.clearance.posture,
                         field.clearance.moving_speed) == (None, None, None)))
            if point.scene == sample.scene:
                require(field.started_ms == sample.started_ms)
            return field
        require(result == b'requested' and current())
        return Request(origin, point, purpose, receipt)

    def measure(self, scene, point):
        return self._send(self._sample(scene), point, 'survey')

    def capture(self, radius):
        sample = self._sample(self.actor.scene)
        point = Point(sample.scene, *sample.position, radius)
        field = self._send(sample, point, 'survey')
        self._check(field)
        require(self.safe(sample, field, 'origin') is True)
        return Origin(self.actor, sample, field, self.galaxy)

    def move(self, origin, destination):
        sample = self._sample(origin.actor.scene, origin)
        require(sample == origin.measured)
        return self._warp(sample, origin, destination, 'outbound')

    def restore(self, origin, current_scene):
        return self._warp(self._sample(current_scene, origin), origin, origin.field.point, 'return')

    @staticmethod
    def _check(field):
        data = field.clearance
        require(data is not None and not field.collision and not field.water and
                not any(data.static_hits) and data.nearby_overlaps == 0 and
                data.posture in (None, 0) and data.moving_speed is None)
        # The operator must independently resolve unknowns including residency,
        # motion, travel bounds, upright dimensions and any unresolved objects.

    def _warp(self, sample, origin, point, purpose):
        require(type(point) is Point and type(origin) is Origin)
        require(origin.field.point.xyz == origin.measured.position and
                origin.field.point.scene == origin.measured.scene == origin.actor.scene)
        field = self._send(sample, point, 'survey')
        self._check(field)
        require(self.safe(sample, field, purpose) is True)
        return self._send(sample, point, purpose, origin, field)

    def confirm(self, request):
        require(type(request) is Request and request.purpose in ('outbound', 'return', 'heading') and
                request.origin.actor == self.actor and
                request.origin.galaxy == self.galaxy and self.arrived(request) is True)
        sample = self._sample(request.destination.scene, request.origin)
        require(math.dist(sample.position, request.destination.xyz) <= 0.01)
        if request.purpose in ('heading', 'return'):
            require(request.destination == request.origin.field.point)
            require(abs(math.remainder(sample.yaw-request.origin.measured.yaw, math.tau)) <= 0.001)
        return sample

    def restore_heading(self, request):
        require(type(request) is Request and request.purpose == 'return' and
                request.destination == request.origin.field.point and self.arrived(request) is True)
        sample = self._sample(request.destination.scene, request.origin)
        require(math.dist(sample.position, request.destination.xyz) <= 0.01)
        return self._send(sample, request.destination, 'heading', request.origin)
