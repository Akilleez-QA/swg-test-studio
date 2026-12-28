"""Single-use control of two already armed exchange838.Lanes and one pair838 peer.

handle() is private. Only result() is a publishable observation. The authenticated
host supplies the original immutable task, both lanes, a current signed guard
and fresh_queue.record bound to this attempt. It owns both peers and their exits.
"""
import json
import time
from copy import deepcopy
from hashlib import sha256
from math import dist

from steps825 import COMMAND, CRC, KEYS, Steps825, _hex, _need, _number


def _now():
    return int(time.time() * 1000)


def _digest(value):
    raw = json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False)
    return sha256(raw.encode("ascii")).hexdigest()


def _uint(x):
    return type(x) is int and 0 <= x <= 0xffffffff


def _snapshot(row):
    _need(type(row) is dict and set(row) == set(
        "life xyz health maxHealth action maxAction revision maxRevision positions".split()))
    _need(type(row["xyz"]) is list and len(row["xyz"]) == 3 and all(map(_number, row["xyz"])))
    _need(all(_uint(row[k]) for k in row if k != "xyz") and row["life"] and row["positions"]
          and 0 < row["health"] <= row["maxHealth"] and row["action"] <= row["maxAction"])


def _sample(h, maximum):
    _need(type(h) is dict and set(h) == set(
        "elapsed_ms source health_before health_after heal_delta capped".split()))
    _need(h["source"] == "owner-pool+medical+fly" and h["capped"] is False
          and _number(h["elapsed_ms"]) and 0 <= h["elapsed_ms"] <= 180000
          and all(_uint(h[k]) for k in ("health_before", "health_after", "heal_delta"))
          and 0 < h["health_before"] < h["health_after"] < maximum
          and h["heal_delta"] == h["health_after"] - h["health_before"])


def _window(row, ready, outside):
    """Whitelist the actual W2 projection, including unexpected outside inclusion."""
    _need(type(row) is dict and set(row) == set(
        "window_m distance_m rank command sequence selected pre_area applied excluded complete players limitations".split()))
    _need(_uint(row["sequence"]) and row["sequence"] == ready["sequence"]
          and _uint(row["rank"]) and row["rank"] == 1 and row["command"] == COMMAND
          and row["selected"] == row["pre_area"] == "ally"
          and row["complete"] is True and row["limitations"] == []
          and row["window_m"] == (20 if outside else 10)
          and _number(row["distance_m"]) and abs(row["distance_m"] - ready["distance"]) <= .5
          and (15 < row["distance_m"] < 48 if outside else 0 < row["distance_m"] < 15))
    roles = ("medic", "ally")
    applied = row["applied"]
    _need(type(applied) is list and len(applied) == len(set(applied)) and "medic" in applied
          and (outside or "ally" in applied) and set(applied) <= set(roles)
          and row["excluded"] == [k for k in roles if k not in applied]
          and type(row["players"]) is dict and set(row["players"]) == set(roles))
    for role in roles:
        p = row["players"][role]
        _need(type(p) is dict and set(p) == set(
            "before max after initial tick direct_initial direct_later pool_possibly_mixed".split()))
        _need(all(_uint(p[k]) for k in ("before", "after", "max")) and
              p["before"] == ready[role+"_health"] and p["max"] == ready[role+"_max"]
              and p["before"] <= p["after"] <= p["max"] and p["pool_possibly_mixed"] is False)
        if role in applied:
            for k, direct in (("initial", "direct_initial"), ("tick", "direct_later")):
                _sample(p[k], p["max"])
                _sample(p[direct], p["max"])
                _need(p[k] == p[direct])
            _need(p["initial"]["elapsed_ms"] < p["tick"]["elapsed_ms"]
                  and p["initial"]["health_before"] == p["before"]
                  and p["initial"]["health_after"] == p["tick"]["health_before"]
                  and p["tick"]["health_after"] <= p["after"])
        else:
            _need(p["after"] == p["before"] and all(p[k] is None for k in
                  ("initial", "tick", "direct_initial", "direct_later")))


class Pair838:
    def __init__(self, task, lanes, guard, record):
        _need(set(lanes) == set(KEYS) and lanes["actor"] is not lanes["partner"])
        self._guard, self._record, self._lanes = guard, record, dict(lanes)
        self._task, self._pin = task, _digest(task)
        self._next, self._last, self._issues = "setup", None, 0
        self._phase, self._records = "inside", []
        self._check()
        self._members = {k: self._lanes[k].member() for k in KEYS}
        self._steps = Steps825(task, self._members, self._verify, _now)
        for lane in self._lanes.values():
            lane.pair(self._members)

    def _check(self):
        _need(self._guard() is True and _digest(self._task) == self._pin)

    def _verify(self, stage, data):
        self._check()
        if stage == "consume-arm":
            # Persist exactly one irreversible authorization per window before
            # either publication. A lost first or second reply cannot re-arm.
            _need(len(self._records) == int(self._phase == "outside"))
            event = {k: data[k] for k in ("sequence", "arm_sha", "peer_sha")}
            stamp = self._record(self._phase, event)
            _need(_hex(stamp) and stamp not in self._records)
            self._records.append(stamp)
            self._check()
        elif stage in ("setup", "end"):
            self._parents = data["hashes"]
        return True

    def _both(self, name):
        # Lane.receive rechecks the exact prior files, permits, .arm and .used
        # under each lane's lock, and returns the original bytes for Steps825.
        rows = {}
        for k in KEYS:
            self._check()
            rows[k] = self._lanes[k].receive(name)
        if name != "setup":
            chain = self._lanes["actor"].chain()
            _need(len(chain) == (14 if self._phase=="inside" else 24)
                  and chain == self._lanes["partner"].chain())
        return rows

    def _arm(self, args):
        outside = self._phase == "outside"
        n = args["sequence"]
        t = self._task
        _need(_uint(n) and 0x40000000 < n < 0x80000000 and (not outside or n > self._ready["sequence"]))
        self._fixed = dict(phase=self._phase, actor=self._members["actor"]["actor"],
                           target=self._members["partner"]["actor"], command=COMMAND, crc=CRC,
                           sequence=n, attempt=t["attempt"], generation=t["generation"],
                           scope=t["authorization_sha"], step="ready-out" if outside else "ready-in")
        _need(set(args) == set(self._fixed) | {"medic", "ally"}
              and all(args[k] == v for k, v in self._fixed.items()))
        for role in ("medic", "ally"):
            p = args[role]
            _snapshot(p)
            if outside:
                _need(dist(p["xyz"], self._ready[role+"_xyz"]) <= .25
                      and p["maxHealth"] == self._ready[role+"_max"])
        peer = _digest([args, self._parents, self._records])
        arm = self._steps.arm(n, peer)
        expected = sha256(arm.encode("ascii")).hexdigest()
        for k in KEYS:
            self._check()
            _need(self._lanes[k].publish(self._phase, arm) == expected)
        rows = self._both(self._phase)
        self._check()
        go = self._lanes["actor"].receive("goout" if outside else "goin")
        self._ready = self._steps.ready(rows, go)
        self._next = "issue"
        return deepcopy(self._ready)

    def _issue(self, args):
        r = self._ready
        # stamp is the private owner-frame commitment. The JS meter recomputes
        # it synchronously immediately before its sole permitted send.
        expected = dict(self._fixed, pair=r["pair"], intent=r["intent"], receipt=r["receipt_sha"],
                        arm_sha=r["arm_sha"], peer_sha=r["peer_sha"], stamp=args["stamp"])
        _need(_hex(args["stamp"]) and _digest(args) == _digest(expected)
              and self._issues + 1 == len(self._records))
        for k in KEYS:
            _need(self._lanes[k].member() == self._members[k])
        self._next = "effects"
        return True

    def _complete(self, report):
        _need(type(report) is dict and set(report) == set(
            "recipe stage issue attempted sent measured casts issue_uncertain".split()))
        _need(report["recipe"] == "burst400" and _uint(report["attempted"]) and _uint(report["sent"])
              and type(report["casts"]) is list and len(report["casts"]) == self._issues
              and report["casts"][:-1] == (self._last["casts"] if self._last else []))
        _window(report["casts"][-1], self._ready, self._phase == "outside")
        self._steps.complete(report)
        self._last = deepcopy(report)
        if self._phase == "inside":
            self._phase, self._next = "outside", "arm"
        else:
            self._next = "done"
        return {k: report[k] for k in ("stage", "issue", "measured")}

    def handle(self, op, args):
        """Private RPC. A failure consumes this controller even before a reply."""
        expected, self._next = self._next, None
        try:
            self._check()
            _need(type(args) is dict and op == expected and op in ("setup", "arm", "issue", "effects", "complete"))
            if op == "setup":
                _need(not args)
                self._steps.setup(self._both("setup"))
                self._next, reply = "arm", True
            else:
                _need(args["phase"] == self._phase and _now() < min(m["expires_ms"] for m in self._members.values()))
                if op == "arm":
                    reply = self._arm(args)
                elif op == "issue":
                    reply = self._issue(args)
                elif op == "effects":
                    _need(set(args) == {"phase"})
                    reply = self._steps.end(self._both("endin" if self._phase == "inside" else "endout"))
                    self._next = "complete"
                else:
                    _need(set(args) == {"phase", "report"})
                    reply = self._complete(args["report"])
            self._check()
            _need(_now() < min(m["expires_ms"] for m in self._members.values()))
            if op == "issue":
                self._issues += 1
            return reply
        except Exception:
            self._steps.stop()
            self._next = None
            raise ValueError("Unverified paired operation") from None

    def result(self, report):
        """Seal progress without trusting arbitrary peer diagnostics or raw IDs."""
        done, self._next = self._next == "done", None
        self._steps.stop()
        if done and type(report) is dict:
            try:
                if _digest(report) == _digest(self._last):
                    return deepcopy(self._last)
            except (TypeError, ValueError, OverflowError):
                pass
        rows = deepcopy(self._last["casts"]) if self._last else []
        minimum = len(rows)
        attempted = sent = minimum if minimum == self._issues else None
        uncertain = attempted is None
        issue = "pair-incomplete"
        if type(report) is dict and report.get("recipe") == "burst400":
            a, s, u = (report.get(k) for k in ("attempted", "sent", "issue_uncertain"))
            if _uint(a) and _uint(s) and type(u) is bool and minimum <= s <= a <= self._issues and a == s + int(u):
                attempted, sent, uncertain = a, s, u
            reason = report.get("issue")
            if type(reason) is str and reason in (
                "pair-arrival", "pair-arm", "pair-placement", "pair-issue", "pair-effects", "pair-complete",
                "owner-frame", "interrupted", "reservation", "arrival", "authority", "issue", "coverage",
                "closed", "stopped", "unverified-ready", "delivery-unknown", "unverified-arm",
                "stream-interrupted", "out-of-order", "incomplete-evidence"):
                issue = reason
        return dict(recipe="burst400", stage=("inside", "outside", "done")[minimum], measured=False,
                    issue=issue, attempted=attempted, sent=sent, issue_uncertain=uncertain, casts=rows)
