"""C838COMMON private paired projections. No IO or W3 internal step commands.

records = {actor: exact Medic JSON, partner: exact ally JSON}, ASCII str/bytes.
The synchronous verify(stage, data) must authenticate the original signed scope
and ongoing control. consume-arm exclusively spends the paired authorization,
including current selection/positions, and real cooldown/expiry before outside.
ready/end must recheck unchanged files, both .arm and .used equal to the exact
single arm, and genuine owner bindings. complete checks the same authenticated
two streams. Use stop() on uncertain dispatch; never reinstantiate for replay.
"""
import json
from copy import deepcopy
from hashlib import sha256
from math import dist, isfinite
from re import fullmatch

KEYS = ("actor", "partner")
ENVELOPE = set("actor status recipe attempt generation nonce request_sha observed_ms".split())
COMMAND = "me_hot_ae_1"
CRC = 1120184167


def _seal(*values):
    return sha256("|".join(map(str, values)).encode("utf-8")).hexdigest()


def _need(ok):
    if not ok:
        raise ValueError("Unverified paired Burst step")


def _hex(v, n=64):
    return type(v) is str and len(v) == n and fullmatch("[0-9a-f]+", v) and int(v, 16) > 0


def _number(v):
    return type(v) in (float, int) and isfinite(v)


class Steps825:
    def __init__(self, task, members, verify, now_ms):
        x, z = 2484, 4775
        self._verify, self._now = verify, now_ms
        _need(task["id"] == "Controller-P09-400" and task["tester"] == "W2" and
              task["scene"] == "tatooine" and _hex(task["attempt"], 32) and
              _hex(task["generation"]) and _hex(task["authorization_sha"]))
        keys = KEYS
        _need(all(set(d) == set(keys) for d in
                  (members, task["bindings"], task["profiles"], task["births"])))
        m, a = (members[k] for k in keys)
        for k, p in zip(keys, (m, a)):
            b = task["births"][k]
            _need(p["actor"] == task["profiles"][k]["characterId"] and
                  fullmatch("[1-9][0-9]{0,18}", p["actor"]) and 1 < int(p["actor"]) < 2**63 and
                  p["recipe"] == "burst400" and all(p[f] == task[f] for f in ("attempt", "tester", "generation")) and
                  b["slot"] == task["bindings"][k] and b["attempt"] == task["attempt"] and
                  b["status"] == "created" and b["roster_confirmed"] is True and
                  p["created_ms"] == b["created_ms"] and _hex(p["nonce"], 32) and p["nonce"] != task["attempt"] and
                  _hex(p["permit_sha"]) and _hex(p["proof_sha"]))
            birth, lo, hi = (p[f] for f in ("created_ms", "issued_ms", "expires_ms"))
            _need(all(type(t) is int and 10**12 <= t < 10**13 for t in (birth, lo, hi)) and
                  0 <= lo-birth <= 120000 and 0 < hi-lo <= 180000 and hi-birth <= 300000)
        _need(all(m[f] != a[f] for f in ("actor", "permit_sha", "nonce", "proof_sha")) and
              all(task["births"]["actor"][f] != task["births"]["partner"][f]
                  for f in ("slot", "account", "actor", "profile")))
        self._actors = (m["actor"], a["actor"])
        pair = _seal("B825", m["permit_sha"], a["permit_sha"], x, z)
        self._scope = dict(attempt=task["attempt"], generation=task["generation"],
                           authorization_sha=task["authorization_sha"], x=x, z=z, pair=pair,
                           medicSHA=m["permit_sha"], allySHA=a["permit_sha"],
                           issued_ms=max(m["issued_ms"], a["issued_ms"]),
                           expires_ms=min(m["expires_ms"], a["expires_ms"]))
        self._members = deepcopy(members)
        self._inside, self._ended, self._sequence = True, "-", 0
        self._peer, self._casts, self._last = None, [], {}
        self._check("bind", dict(scope=self._scope, members=members, births=task["births"]))
        self._phase = "setup"

    def _clock(self):
        now = self._now()
        _need(type(now) is int and self._scope["issued_ms"] <= now < self._scope["expires_ms"])
        return now

    def _check(self, stage, data):
        self._clock()
        _need(self._verify(stage, deepcopy(data)) is True)
        self._clock()

    def _enter(self, phase):
        previous, self._phase = self._phase, "stopped"
        _need(previous == phase)
        self._clock()

    def stop(self):
        self._phase = "stopped"

    def _read(self, k, text):
        def unique(entries):
            obj = dict(entries)
            _need(len(obj) == len(entries))
            return obj
        if type(text) is bytes:
            text = text.decode("ascii")
        _need(type(text) is str and text.isascii() and 0 < len(text) <= 2048 and
              text.startswith("{") and text.endswith("}") and "\n" not in text and "\r" not in text)
        r = json.loads(text, object_pairs_hook=unique, parse_constant=lambda _: _need(False))
        m, now = self._members[k], self._clock()
        _need(r["status"] == "ready" and r["request_sha"] == m["permit_sha"] and
              all(r[f] == m[f] for f in ("recipe","generation","actor","attempt","nonce")))
        t = r["observed_ms"]
        _need(type(t) is int and self._last.get(k,m["issued_ms"]) <= t <= now)
        self._last[k] = t
        return {key:r[key] for key in r.keys()-ENVELOPE}, _seal(text)

    def _both(self, records, parents=None):
        _need(set(records) == set(KEYS))
        rows, hashes = [], []
        for i,k in enumerate(KEYS):
            row, sha = self._read(k, records[k])
            if parents:
                _need(row.pop("parent_sha") == parents[i])
            rows.append(json.dumps(row,sort_keys=True,allow_nan=False))
            hashes.append(sha)
        _need(rows[0] == rows[1])
        return json.loads(rows[0]), hashes

    def setup(self, records):
        self._enter("setup")
        row, self._parents = self._both(records)
        _need(row.get("paired") is True)
        self._check("setup", dict(hashes=self._parents))
        self._phase = "arm"

    def arm(self, sequence, peer_sha):
        """Only one identical ASCII string (no newline) for both destinations."""
        self._enter("arm")
        _need(type(sequence) is int and 0 < sequence <= 0xffffffff and self._sequence != sequence and
              _hex(peer_sha) and peer_sha != self._peer)
        step = "inside" if self._inside else "outside"
        s = self._scope
        self._arm = "|".join(["B838", s["medicSHA"], s["allySHA"], step, *self._parents,
                              str(sequence), peer_sha])
        self._sequence, self._peer = sequence, peer_sha
        self._link = dict(sequence=sequence, peer_sha=peer_sha, arm_sha=_seal(self._arm))
        self._check("consume-arm", dict(arm=self._arm, **self._link))
        self._phase = "ready"
        return self._arm

    def ready(self, records, go):
        """Return the exact JS begin() input only after both replies and the Medic marker."""
        self._enter("ready")
        r, self._hashes = self._both(records)
        g, go_sha = self._read("actor", go)
        _need(type(g["sequence"]) is int and g == dict(sequence=self._sequence,
              arm_sha=self._link["arm_sha"], medic_ready_sha=self._hashes[0], ally_ready_sha=self._hashes[1]))
        index, step, offset = (6, "ready-in", 10) if self._inside else (11, "ready-out", 20)
        s = self._scope
        _need(type(r["sequence"]) is int and all(r[k] == v for k,v in self._link.items()) and
              (r["medic"], r["ally"]) == self._actors and r["step"] == step and r["pair"] == s["pair"] and
              _hex(r["prior"]) and r["ended"] == self._ended and
              r["intent"] == _seal(s["pair"], index, step, r["prior"], self._ended))
        m, a = r["medic_xyz"], r["ally_xyz"]
        for pos, dz in ((m,0),(a,offset)):
            _need(type(pos) is list and len(pos) == 3 and all(map(_number,pos)) and
                  dist((pos[0],pos[2]), (s["x"],s["z"]+dz)) <= .25)
        d = r["distance"]
        _need(_number(d) and all(0 < n < 15 if self._inside else 15 < n < 48 for n in (d,dist(m,a))) and
              type(r["rank"]) is int and r["rank"] == 1 and r["command"] == COMMAND and
              r["radius"] == 15 and r["max_range"] == 48 and type(r["action"]) is int and r["action"] >= 675)
        for k in ("medic", "ally"):
            h, maximum, rate = (r[k+suffix] for suffix in ("_health", "_max", "_health_regen"))
            _need(type(h) is type(maximum) is int and h == maximum-720 > 0 and _number(rate) and rate == 0)
        fixed = m, r["medic_max"], r["ally_max"]
        _need(self._inside or fixed == self._fixed)
        self._fixed = fixed
        self._check("ready", dict(arm=self._arm, hashes=self._hashes, go_sha=go_sha))
        self._phase = "end"
        return {**r, **s, "go":g, "receipt_sha":go_sha}

    def end(self, records):
        """Authenticate the two matching b835Take results before JS finish()."""
        self._enter("end")
        r, self._parents = self._both(records, self._hashes)
        _need(type(r["sequence"]) is int and all(r[k] == v for k,v in self._link.items()))
        c = r["coverage"]
        _need(c["kind"] == "coverage" and c["generation"] == self._scope["generation"] and
              c["scene"] == "tatooine" and type(c["sequence"]) is int and c["sequence"] == self._sequence and
              c["crc"] == CRC and (c["caster"],c["selected"]) == self._actors and c["preArea"] == self._actors[1]
              and c["radius"] == 15 and c["maxRange"] == 48 and _number(c["distance"]) and
              (0 < c["distance"] < 15 if self._inside else 15 < c["distance"] < 48) and
              all(c[k] is True for k in ("lineOfSight","friendlyEligible","complete","terminated","noOtherHealing")))
        self._applied = c["applied"]
        _need(type(self._applied) is list and len(self._applied) == len(set(self._applied)) and
              set(self._applied).issubset(self._actors))
        self._check("end", dict(arm=self._arm, hashes=self._parents, ready=self._hashes))
        self._phase = "complete"
        proof = dict(server=c)
        if self._inside:
            proof["ended"] = _seal("E838", *self._parents)
        return deepcopy(proof)

    def complete(self, report):
        """Commit first expiry only after both actual owner streams and first effects match."""
        self._enter("complete")
        n = 1 if self._inside else 2
        _need(report["stage"] == ("outside" if self._inside else "done") and
              report["measured"] is (not self._inside) and report["issue"] is None and
              report["issue_uncertain"] is False and report["attempted"] == report["sent"] ==
              len(report["casts"]) == n and report["casts"][:-1] == self._casts)
        row = report["casts"][-1]
        _need(row["sequence"] == self._sequence and row["complete"] is True and
              row["selected"] == row["pre_area"] == "ally" and row["command"] == COMMAND and
              row["limitations"] == [] and row["excluded"] is not None and "medic" in row["applied"] and
              self._applied == [self._actors[("medic","ally").index(k)] for k in row["applied"]] and
              (not self._inside or "ally" in row["applied"]))
        self._check("complete", dict(arm=self._arm, hashes=self._parents, report=report))
        self._casts = deepcopy(report["casts"])
        if self._inside:
            self._ended = _seal("E838", *self._parents)
            self._inside, self._phase = False, "arm"
        else:
            self._phase = "done"
