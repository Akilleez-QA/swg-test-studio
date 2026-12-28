"""C838 Cache wire and private measured locations. No I/O or operation authority.

The authenticated exchange owns raw bytes, H(raw), the A766 envelope, original
180 s window, freshness, one-use publication, identical .used, and peer_sha.
Only pass its decoded ready rows and matching receipt digests to this module.
Keep every return value private. Only the ordinary client observes gameplay.
"""
from hashlib import sha256
from math import hypot, isfinite
import re

_BASE = set("status recipe actor attempt generation nonce request_sha observed_ms".split())
_POSE = set("x y z cell posture cleared world_xyz".split())
_LEG = set("leg arm_sha parent_sha peer_sha active_mask done_mask target distance line_of_sight".split())
_SESSION = "recipe actor attempt generation nonce request_sha".split()
_BRANCH = {"cache68imperial": (-304, -6940, -288, "quest/legacy_button_"),
           "cache68rebel": (-260, -6930, -276, "quest/legacy_button_reb_")}
_NEXT = {"entry": ("terminal", "cave", "1f08", "0007"),
         "terminal": ("return", "return", "1e08", "0107")}
_CAVE = "object/building/tatooine/cave_tatooine_legacy_darklighter.iff"
_PAD = "object/tangible/quest/legacy_darklighter_pallet1_datapad.iff"


def _check(ok):
    if not ok:
        raise ValueError("Unverified C838 Cache evidence")


def _pin(s, n=64):
    return type(s) is str and len(s) == n and re.fullmatch("[a-f0-9]+", s) and int(s, 16)


def _id(s):
    return type(s) is str and re.fullmatch("[1-9][0-9]{0,18}", s) and 1 < int(s) < 2**63


def _number(x):
    return type(x) in (float, int) and abs(x) < 2**128 and isfinite(x)


def _vector(v):
    _check(type(v) is list and len(v) == 3 and all(map(_number, v)))
    return v.copy()


def _distance(a, b):
    return hypot(*(x-y for x, y in zip(_vector(a), _vector(b))))


def _pose(row, receipt_sha, *, entry):
    fields = {"approach", "journal", "speaker"} if entry else _LEG
    _check(type(row) is dict and set(row) == _BASE | _POSE | fields
           and row["status"] == "ready" and type(row["recipe"]) is str and row["recipe"] in _BRANCH
           and _id(row["actor"]) and _pin(row["attempt"], 32) and _pin(row["nonce"], 32)
           and row["nonce"] != row["attempt"] and _pin(row["generation"]) and _pin(row["request_sha"])
           and _pin(receipt_sha) and type(row["observed_ms"]) is int and 10**12 <= row["observed_ms"] < 10**13
           and row["cleared"] is True and type(row["posture"]) is int and row["posture"] == 0)
    local = _vector([row["x"], row["y"], row["z"]])
    world = _vector(row["world_xyz"])
    parent = row["cell"]
    _check(_distance(local, world) <= .12 if parent == "0" else _id(parent) and parent != row["actor"])
    # C838 c838Clear and c838Pose include ground or interior floor verification.
    return dict({k: row[k] for k in _SESSION}, scene="tatooine", parent=parent,
                posture=row["posture"], clear=True, floor=True, world=world, local=local,
                receipt=receipt_sha, observed_ms=row["observed_ms"])


def _path(start, values, x, z, entry_x):
    # c838Approach emits two straight XZ segments with measured heights,
    # excluding the initial pose. Account for float32 rounding near |Z|=6940.
    _check(type(values) is list and 2 <= len(values) <= 64)
    points = [_vector(p) for p in values]
    prev = start
    split = None
    for i, p in enumerate(points, 1):
        run = hypot(p[0]-prev[0], p[2]-prev[2])
        _check(0 < run <= 1.501 and p[1] != 0 and abs(p[1]-prev[1]) <= run + .001)
        if split is None and hypot(p[0]-entry_x, p[2]-z) <= .001:
            split = i
        prev = p
    _check(split is not None and 1 <= split <= 32 and 1 <= len(points)-split <= 32)
    for origin, samples in ((start, points[:split]), (points[split-1], points[split:])):
        end = samples[-1]
        run = hypot(end[0]-origin[0], end[2]-origin[2])
        _check((len(samples)-1)*1.5 - .001 < run <= len(samples)*1.5 + .001)
        for n, p in enumerate(samples, 1):
            _check(all(abs(p[i] - (origin[i]+(end[i]-origin[i])*n/len(samples))) <= .001
                       for i in (0, 2)))
    # Draci is resolved within 8 m of the A769 marker. Final ground sample
    # is 3 m east. This bounds the input but never identifies a speaker.
    _check(hypot(start[0]-x, start[2]-z) > 20 and hypot(start[0]+282, start[2]-z) <= .251
           and hypot(points[-1][0]+301.11, points[-1][2]+6940.35) <= 8.001)
    return points, split


def setup(row, receipt_sha):
    """Return the private start and samples. Pause after arrival_count for actual task 2."""
    p = _pose(row, receipt_sha, entry=True)
    x, z, entry_x, stem = _BRANCH[p["recipe"]]
    j = row["journal"]
    _check(_id(row["speaker"]) and row["speaker"] != p["actor"]
           and p["parent"] == "0" and type(j) is dict and type(j.get("grant_count")) is int
           and j == dict(completed=stem+"valarian", normal_grant=stem+"darklighter",
                         grant_count=1, other_cache_absent=True, terminal_credit=False)
           and j["other_cache_absent"] is True and j["terminal_credit"] is False)
    samples, count = _path(p["world"], row["approach"], x, z, entry_x)
    return dict(p, speaker=row["speaker"], kind="entry", previous=None, journal=j.copy(), approach=samples, arrival_count=count)


def arm(prior, pending, peer_sha):
    """Encode the one exact ASCII line, without LF. Never publish or consume it."""
    _check(type(prior) is dict and type(prior.get("kind")) is str and prior["kind"] in _NEXT
           and _pin(peer_sha) and peer_sha != prior.get("peer_sha")
           and _pin(prior.get("request_sha")) and _pin(prior.get("nonce"), 32)
           and _pin(prior.get("receipt")) and prior.get("recipe") in _BRANCH)
    kind, channel, active, done = _NEXT[prior["kind"]]
    _check(type(pending) is dict and set(pending) == {
        "kind", "recipe", "previous", "revision", "active_mask", "done_mask"}
        and pending["kind"] == kind and pending["recipe"] == prior["recipe"]
        and pending["previous"] == prior["receipt"]
        and type(pending["revision"]) is int and 0 <= pending["revision"] < 2**32
        and (kind == "terminal" or pending["revision"] > prior["revision"])
        and type(pending["active_mask"]) is int and pending["active_mask"] == int(active, 16)
        and type(pending["done_mask"]) is int and pending["done_mask"] == int(done, 16))
    return "|".join(("C838", prior["request_sha"], prior["nonce"], channel,
                     prior["receipt"], active, done, peer_sha))


def landing(row, receipt_sha, prior, pending, peer_sha):
    """Check reply lineage and return a private landing awaiting independent client corroboration."""
    raw = arm(prior, pending, peer_sha)
    kind, channel, active, done = _NEXT[prior["kind"]]
    p = _pose(row, receipt_sha, entry=False)
    _check(all(p[k] == prior[k] for k in _SESSION) and p["observed_ms"] > prior["observed_ms"]
           and receipt_sha not in (prior["receipt"], prior["previous"])
           and row["leg"] == channel and row["arm_sha"] == sha256(raw.encode("ascii")).hexdigest()
           and row["parent_sha"] == prior["receipt"] and row["peer_sha"] == peer_sha
           and row["active_mask"] == active and row["done_mask"] == done
           and _id(row["target"]) and row["target"] not in (p["actor"], p["parent"], prior.get("target"))
           and (row["target"] == prior["speaker"]) == (kind == "return")
           and _number(row["distance"]) and 0 < row["distance"] < 5
           and row["line_of_sight"] is True and (p["parent"] == "0") == (kind == "return"))
    return dict(p, speaker=prior["speaker"], kind=kind, previous=prior["receipt"], peer_sha=peer_sha,
                revision=pending["revision"], target=row["target"], sight=True, distance=row["distance"])


def project(checked, current):
    """Join the measured client facts for cache_route825.verifyPosition, privately.

    current is the ordinary observation supplied to action825, plus the current
    journal revision, terminal building ID/template or Draci world position.
    JS still checks actual lifetimes and the return to the remembered exterior.
    """
    p, c = checked, current
    _check(type(p) is dict and type(c) is dict and p.get("kind") in ("entry", "terminal", "return")
           and c.get("ordinary") is True and c.get("combat") is False
           and c.get("actor") == p["actor"] and c.get("scene") == "tatooine"
           and type(c.get("posture")) is int and c["posture"] == 0 and c.get("parent") == p["parent"]
           and type(c.get("revision")) is int and 0 <= c["revision"] < 2**32
           and _distance(c.get("world"), p["world"]) <= .12)
    out = {k: v for k, v in p.items() if k not in ("approach", "arrival_count", "peer_sha")}
    if p["kind"] == "entry":
        return dict(out, revision=c["revision"])
    _check(c["revision"] >= p["revision"])
    if p["kind"] == "terminal":
        t = c.get("terminal")
        _check(type(t) is dict and t.get("id") == p["target"] and t.get("parent") == p["parent"]
               and type(c.get("cell")) is int and c["cell"] == 11 and type(t.get("cell")) is int
               and t["cell"] == 11 and t.get("template") == _PAD and t.get("building_template") == _CAVE
               and _id(t.get("building")) and t["building"] not in (p["actor"], p["target"], p["parent"])
               and _distance(c.get("local"), p["local"]) <= .12
               and _distance(t.get("local"), [44.5428, -81.0157, -236.401]) < .15)
        out.update(cell=t["cell"], building=t["building"], building_template=t["building_template"],
                   target_template=t["template"])
        distance = _distance(t["local"], c["local"])
    else:
        d = c.get("draci")
        _check(type(d) is dict and d.get("id") == p["target"] and d.get("in_range") is True
               and d.get("combat") is False)
        distance = _distance(d.get("world"), c["world"])
    _check(0 < distance < 5 and abs(distance-p["distance"]) <= .15)
    return out
