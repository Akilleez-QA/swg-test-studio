"""One private W7 P09-68 control. The supervisor supplies the armed Lane,
one authenticated operation, a current guard and the foreground tester.
There is no operator selection, polling, journal inference or exit assertion here.
"""
from copy import deepcopy
from hashlib import sha256
from math import hypot
from threading import Lock
import re

import legs838
from swg_test_studio.model import loads
from swg_test_studio.pull_board import fingerprint


_ERROR = "Unverified Cache operation. Retain current evidence without replay."
_ROUTES = {"cache68imperial": "Imperial", "cache68rebel": "Rebel"}
_STAGES = ("entry arrival draci s_41 s_10 s_44 s_48 launch terminal progress return interval "
           "prompt removal reply complete").split()
_EDGES = ["approach", "arrived", "launched", "one-terminal", "removed"]
_MASKS = [(2, 1, None), (4, 3, None), (0x1f08, 7, 0), (0x1e08, 0x107, 1), (None, None, None)]
_LINES = ["s_41", "s_10", "s_44", "s_48"]
_SENT = ["converse", "reply", "reply", "reply", "use", "abandon", "converse"]
_ISSUES = set("""
scope arrival exchange confirmation interrupted unverified stale replay order timeout
binding owner actor owner-life control scene page trade entity self setup ground route peer
clock path dialog dispatch leg leg-target location target-life speaker speaker-life
speaker-combat speaker-range return-range terminal terminal-range terminal-life terminal-collision
menu stale-menu menu-stage menu-disabled menu-count menu-repeat menu-timeout dialog-order
dialog-timeout combat frame correction interleaved target facts unexpected-dialog unexpected-confirm
receipt rejected choices choice reply message final sequence selection current position-entry
position-terminal position-return origin journal history progress removal revision played prompt
abandon draci directed interval approach unsafe feedback blocked task-1 task-2 send spent proof
wrong-proof unknown status identity converse-menu
""".split())


def _need(ok):
    if not ok:
        raise ValueError(_ERROR)


def _pin(v, n=64):
    return type(v) is str and re.fullmatch("[0-9a-f]{%s}" % n, v) and int(v, 16) != 0


def _uint(v):
    return type(v) is int and 0 <= v < 2**32


def _sha(text):
    return sha256(text.encode("ascii")).hexdigest()


def _near(a, b):
    return (type(a) is list and len(a) == 3 and all(type(x) in (int, float) for x in a)
            and hypot(*(x-y for x, y in zip(a, b))) <= .12)


def _issue(value):
    return value if value is None or type(value) is str and value in _ISSUES else "unverified"


class Cache838:
    """handle returns private IPC rows only. Only result is for public projection."""

    def __init__(self, task, lanes, guard, record, confirm):
        try:
            _need(task["id"] == "Controller-P09-68" and task["tester"] == "W7"
                  and task["recipe"] in _ROUTES and task["scene"] == "tatooine"
                  and _pin(task["authorization_sha"]) and _pin(task["generation"])
                  and _pin(task["attempt"], 32) and set(lanes) == {"actor"}
                  and all(set(task[k]) == {"actor"} for k in ("bindings", "profiles", "births")))
            profile, birth = task["profiles"]["actor"], task["births"]["actor"]
            self._actor = profile["characterId"]
            _need(profile["scene"] == "tatooine" and birth["status"] == "created"
                  and birth["slot"] == task["bindings"]["actor"] and birth["roster_confirmed"] is True
                  and birth["attempt"] == task["attempt"] and birth["profile"] == fingerprint(profile)
                  and birth["actor"] == "actor_" + fingerprint(["object", self._actor]))
            self._binding = {k: task[k] for k in ("attempt", "generation", "recipe")}
            self._route = _ROUTES[task["recipe"]]
            self._quest = "quest/legacy_button_" + ("reb_" if self._route == "Rebel" else "") + "darklighter"
            self._lane = lanes["actor"]
            self._guard, self._record, self._confirm = guard, record, confirm
            self._phase = "setup"
            self._lock = Lock()
            self._prior = None
            self._points = []
            self._issued = {}
            self._receipts = {}
            self._proofs = {}
            self._count = self._sequence = 0
        except Exception:
            raise ValueError(_ERROR) from None

    def _current(self):
        _need(self._guard() is True)

    def _reserve(self, step, facts):
        self._current()
        _need(step not in self._issued)
        sha = self._record(step, facts)
        _need(_pin(sha) and sha not in self._issued.values())
        self._issued[step] = sha
        self._current()
        return sha

    def handle(self, op, args):
        # Consume before crossing either a signed or private boundary. Nothing
        # after an uncertain operation permits a second publication or send.
        with self._lock:
            phase, self._phase = self._phase, None
            try:
                self._current()
                _need(type(args) is dict and phase is not None)
                value, future = self._step(phase, op, deepcopy(args))
                self._current()
                self._phase = future
                return deepcopy(value)
            except Exception:
                raise ValueError(_ERROR) from None

    def _step(self, phase, op, args):
        lane = self._lane
        if phase == "setup":
            _need(op == "setup" and not args)
            raw = lane.receive("setup")
            sha = _sha(raw)
            p = legs838.setup(loads(raw, max_bytes=4096), sha)
            _need(lane.setup_sha == sha and p["request_sha"] == lane.request_sha
                  and p["actor"] == self._actor and all(p[k] == v for k, v in self._binding.items()))
            self._prior = p
            self._receipts["setup"] = sha
            self._time = p["observed_ms"]
            points, n = p["approach"], p["arrival_count"]
            # approach838 sends exactly two additional stationary frames.
            self._points = points[:n] + [points[n-1]] + points[n:] + [points[-1]]
            return p, "arrival"
        prior = self._prior
        if phase == "arrival":
            _need(op == "arrival" and not args)
            self._reserve("arrival", dict(setup=prior["receipt"], recipe=prior["recipe"]))
            return True, "walk"
        if phase == "walk":
            _need(op == "self" and set(args) == {"index", "sequence"})
            n, sequence = args["index"], args["sequence"]
            _need(_uint(n) and n == self._count+1 <= len(self._points)
                  and _uint(sequence) and sequence > self._sequence)
            # Lane.self enforces the original A766 read SHA, one-use index,
            # owner, nonce, issue window, parent and posture on the real reply.
            row = lane.self(n)
            _need(row["index"] == n and row["observed_ms"] > self._time
                  and _near(row["world"], self._points[n-1]) and _near(row["local"], row["world"]))
            self._count, self._sequence, self._time = n, sequence, row["observed_ms"]
            self._last = row["world"][:]
            return row, "cave" if n == len(self._points) else "walk"
        if phase in ("cave", "return"):
            _need(op == "leg")
            # Validate the exact pending masks before recording the reservation.
            # Only the returned signed event digest goes in the actual arm.
            legs838.arm(prior, args, fingerprint(args))
            peer_sha = self._reserve(phase, args)
            arm = legs838.arm(prior, args, peer_sha)
            _need(lane.publish(phase, arm) == _sha(arm))
            self._current()
            raw = lane.receive(phase)
            p = legs838.landing(loads(raw, max_bytes=4096), _sha(raw), prior, args, peer_sha)
            _need(p["observed_ms"] > self._time and (phase == "cave" or _near(p["world"], self._last)))
            self._receipts[phase] = p["receipt"]
            self._proofs[phase] = args["revision"]
            self._prior, self._time = p, p["observed_ms"]
            return p, "return" if phase == "cave" else "abandon"
        _need(phase == "abandon" and op == "abandon" and set(args) == {"quest", "revision"}
              and args["quest"] == self._quest and _uint(args["revision"])
              and args["revision"] >= prior["revision"])
        # The setup lane has ended. No new self read or permit during waiting.
        _need(self._confirm(self._quest, args["revision"]) is True)
        self._reserve("abandon", dict(args, receipt=prior["receipt"]))
        self._proofs["abandon"] = args["revision"]
        return dict(args, confirmed=True), "done"

    def result(self, report):
        """Cross-check the final post-leave projection without asserting release."""
        with self._lock:
            try:
                return self._result(report)
            except Exception:
                raise ValueError(_ERROR) from None

    def _result(self, r):
        if type(r) is dict and set(r) == {"measured", "issue", "stage"}:
            # operator838 had no client projection. Neither a pending step
            # nor an ordinary logout supplies any of the missing observations.
            _need(r["measured"] is False and r["issue"] == "scope")
            early = ("actor", "state", "clock", "clock-timeout", "startup", "disconnected",
                     "world", "setup", "cache-owner", "controls", "leave")
            return dict(measured=False, issue="scope", stage=r["stage"] if r["stage"] in early else "unknown")
        _need(type(r) is dict and set(r) == set(
            "route stage issue measured response played_delta_s past_900 removed transitions spoken "
            "sent attempted journal approach".split()))
        _need(r["route"] == self._route and r["stage"] in _STAGES and type(r["measured"]) is bool)
        issue = _issue(r["issue"])
        for key, values in (("transitions", _EDGES), ("spoken", _LINES), ("sent", _SENT)):
            _need(type(r[key]) is list and r[key] == values[:len(r[key])])
        _need(r["attempted"] is None or r["attempted"] in _SENT)
        played = r["played_delta_s"]
        _need(played is None or _uint(played) and played % 30 == 0)
        _need(r["past_900"] is (None if played is None else played > 900))
        _need(type(r["journal"]) is list and len(r["journal"]) == len(r["transitions"]))
        journal = []
        for i, item in enumerate(r["journal"]):
            a, d, terminals = _MASKS[i]
            revision = item["revision"]
            row = dict(revision=revision, present=i < 4, active_mask=a, done_mask=d, terminals_completed=terminals)
            _need(_uint(revision) and (not journal or revision > journal[-1]["revision"])
                  and fingerprint(item) == fingerprint(row))
            journal.append(row)
        _need(r["removed"] is (True if len(journal) == 5 else None))
        steps = r["approach"]
        if steps is not None:
            _need(type(steps) is dict and set(steps) == {"steps", "sent", "reads", "complete", "arrival", "issue"}
                  and all(_uint(steps[k]) for k in ("steps", "sent", "reads"))
                  and steps["steps"] <= steps["reads"] <= steps["sent"] <= len(self._points)
                  and type(steps["complete"]) is bool and type(steps["arrival"]) is bool)
            steps = dict(steps, issue=_issue(steps["issue"]))
            if steps["complete"]:
                _need(steps["issue"] is None and steps["arrival"] and steps["sent"] == self._count
                      == steps["reads"] == steps["steps"]+2 == len(self._points) and self._count > 0)
        sent = len(r["sent"])
        if sent:
            _need("arrival" in self._issued and steps and steps["complete"] and len(journal) >= 2)
        if sent >= 5:
            _need("cave" in self._proofs and len(journal) >= 3 and
                  journal[2]["revision"] <= self._proofs["cave"])
        if sent >= 6:
            _need("abandon" in self._proofs and len(journal) >= 4 and played is not None and played >= 930
                  and self._proofs["cave"] < journal[3]["revision"] <= self._proofs["return"]
                  <= self._proofs["abandon"])
        if len(journal) == 5:
            _need(sent >= 6 and journal[4]["revision"] > self._proofs["abandon"])
        _need(r["measured"] == (issue is None) and r["response"] == ("s_20" if r["measured"] else None))
        if r["measured"]:
            _need(self._phase == "done" and r["stage"] == "complete" and sent == len(_SENT)
                  and r["spoken"] == _LINES and r["attempted"] is None and r["removed"] is True)
        return dict(route=self._route, stage=r["stage"], issue=issue, measured=r["measured"],
                    response=r["response"], played_delta_s=played, past_900=r["past_900"],
                    removed=r["removed"], transitions=_EDGES[:len(journal)], spoken=list(r["spoken"]),
                    sent=list(r["sent"]), attempted=r["attempted"], journal=journal, approach=steps)
