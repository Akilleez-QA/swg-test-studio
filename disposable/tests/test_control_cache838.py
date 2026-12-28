"""In-memory lane and exact JS report shape. No files, peers or service."""
from copy import deepcopy
import json
from unittest import TestCase

from control_cache838 import Cache838
from swg_test_studio.pull_board import fingerprint
from test_legs838 import digest, start, wire
import legs838


class Lane:
    def __init__(self, imperial):
        self.row = start(imperial)
        self.request_sha = self.row["request_sha"]
        self.setup_sha = digest(self.raw(self.row))
        self.setup = legs838.setup(self.row, self.setup_sha)
        self.p = self.setup
        self.published = []
        self.reads = []
        self.bad = False
        points, n = self.p["approach"], self.p["arrival_count"]
        self.samples = points[:n] + [points[n-1]] + points[n:] + [points[-1]]

    def raw(self, row):
        return json.dumps(row, separators=(",", ":"))

    def self(self, n):
        self.reads.append(n)
        point = self.samples[n-1]
        return dict(index=n, local=point, world=point, observed_ms=self.p["observed_ms"]+n)

    def publish(self, step, arm):
        self.published.append(step)
        _, _, expected, row = wire(self.p)
        if arm != expected:
            raise AssertionError("unexpected arm")
        if self.bad:
            row["target"] = self.p["speaker"]
        self.answer = self.raw(row)
        return digest(arm)

    def receive(self, name):
        if name == "setup":
            return self.raw(self.row)
        return self.answer


class Controls(TestCase):
    def setup(self, imperial=True):
        self.lane = lane = Lane(imperial)
        row = lane.row
        profile = dict(characterId=row["actor"], scene="tatooine")
        birth = dict(status="created", roster_confirmed=True, slot="qa01", attempt=row["attempt"],
                     actor="actor_"+fingerprint(["object", row["actor"]]), profile=fingerprint(profile))
        self.task = dict(id="Controller-P09-68", generation=row["generation"],
                         profiles={"actor": profile}, births={"actor": birth}, scene="tatooine",
                         bindings={"actor": "qa01"}, attempt=row["attempt"], tester="W7",
                         recipe=row["recipe"], authorization_sha=digest("authorization"))
        self.calls, self.responses = [], []
        self.current = self.approved = True

        def record(step, value):
            self.assertNotIn("characterId", str(value))
            self.calls.append(step)
            return digest(step+"peer")

        def confirm(quest, revision):
            self.responses.append((quest, revision))
            return self.approved

        self.bind = lambda: Cache838(self.task, {"actor": lane}, lambda: self.current, record, confirm)
        self.c = self.bind()
        self.ready = self.c.handle("setup", {})
        self.assertEqual(self.ready["speaker"], row["speaker"])
        self.assertIs(self.c.handle("arrival", {}), True)

    def walk(self):
        for index, point in enumerate(self.lane.samples, 1):
            r = self.c.handle("self", dict(index=index, sequence=index+8))
            self.assertEqual(point, r["world"])

    def both(self):
        self.walk()
        for name in ("cave", "return"):
            pending, peer, _, row = wire(self.lane.p)
            result = self.c.handle("leg", pending)
            self.lane.p = legs838.landing(row, digest(self.lane.raw(row)), self.lane.p, pending, peer)
            self.assertEqual(result, self.lane.p)
            self.assertEqual(self.lane.p["speaker"], self.ready["speaker"])
        return dict(quest=self.ready["journal"]["normal_grant"], revision=12)

    def report(self, imperial=True):
        n = len(self.lane.samples)
        masks = [(2, 1, None), (4, 3, None), (7944, 7, 0), (7688, 263, 1), (None, None, None)]
        journal = [dict(revision=i+9, active_mask=a, done_mask=d, terminals_completed=t, present=i!=4)
                   for i, (a, d, t) in enumerate(masks)]
        return dict(route="Imperial" if imperial else "Rebel", stage="complete", issue=None,
                    measured=True, response="s_20", played_delta_s=930, past_900=True, removed=True,
                    transitions=["approach", "arrived", "launched", "one-terminal", "removed"],
                    spoken=["s_41", "s_10", "s_44", "s_48"], attempted=None, journal=journal,
                    sent=["converse", "reply", "reply", "reply", "use", "abandon", "converse"],
                    approach=dict(steps=n-2, sent=n, reads=n, complete=True, arrival=True, issue=None))

    def test_matching_original_lane_and_explicit_confirmation(self):
        for imperial in (True, False):
            self.setup(imperial)
            question = self.both()
            self.assertEqual(self.calls, ["arrival", "cave", "return"])
            self.assertEqual(self.c.handle("abandon", question), dict(question, confirmed=True))
            self.assertEqual(self.responses, [(question["quest"], 12)])
            self.assertEqual(self.calls, ["arrival", "cave", "return", "abandon"])
            self.assertEqual(self.lane.published, ["cave", "return"])
            self.assertEqual(self.lane.reads, list(range(1, 1+len(self.lane.samples))))
            report = self.report(imperial)
            self.assertEqual(self.c.result(report), report)
            with self.assertRaises(ValueError):
                self.c.handle("abandon", question)
            self.assertEqual(len(self.responses), 1)

    def test_no_leg_before_all_frames_and_no_stale_sequence_or_role(self):
        self.setup()
        with self.assertRaises(ValueError):
            self.c.handle("leg", wire(self.lane.p)[0])
        self.assertEqual(self.calls, ["arrival"])
        self.assertEqual(self.lane.published, [])
        self.setup()
        self.c.handle("self", dict(index=1, sequence=8))
        with self.assertRaises(ValueError):
            self.c.handle("self", dict(index=2, sequence=8))
        self.assertEqual(self.lane.reads, [1])
        self.task["tester"] = "W3"
        with self.assertRaises(ValueError):
            self.bind()

    def test_changed_owner_guard_and_uncertain_landing_retire(self):
        for bad in (False, True):
            self.setup()
            self.walk()
            self.lane.bad = bad
            self.current = bad
            for _ in range(2):
                with self.assertRaises(ValueError):
                    self.c.handle("leg", wire(self.lane.p)[0])
            self.assertEqual(self.lane.published, ["cave"] if bad else [])
            self.assertEqual(self.calls, ["arrival", "cave"] if bad else ["arrival"])

    def test_no_abandon_on_wrong_quest_stale_map_or_decline(self):
        for change in (dict(quest="other"), dict(revision=11), {}):
            self.setup(False)
            question = self.both()
            self.approved = bool(change)
            with self.assertRaises(ValueError):
                self.c.handle("abandon", dict(question, **change))
            self.assertEqual(len(self.responses), 0 if change else 1)
            self.assertNotIn("abandon", self.calls)
            with self.assertRaises(ValueError):
                self.c.result(self.report(False))

    def test_incomplete_evidence_is_not_success_and_cannot_leak(self):
        self.setup()
        self.c.handle("abandon", self.both())
        report = self.report()
        for change in (dict(played_delta_s=900), dict(response=None), dict(private="secret"),
                       dict(sent=report["sent"][:-1]), dict(stage="reply")):
            with self.assertRaises(ValueError):
                self.c.result(dict(report, **change))
        bad = deepcopy(report)
        bad["journal"][3]["terminals_completed"] = True
        with self.assertRaises(ValueError):
            self.c.result(bad)
        late = dict(report, measured=False, response=None, stage="reply", issue="private message")
        self.assertEqual(self.c.result(late), dict(late, issue="unverified"))
        self.setup()
        early = dict(report, stage="entry", issue="owner", measured=False, response=None,
                     played_delta_s=None, past_900=None, removed=None, sent=[], spoken=[],
                     transitions=[], journal=[], approach=None)
        self.assertEqual(self.c.result(early), early)
        with self.assertRaises(ValueError):
            self.c.result(report)

    def test_unobserved_startup_stays_partial(self):
        self.setup()
        early = dict(measured=False, issue="scope", stage="world")
        self.assertEqual(self.c.result(early), early)
        self.assertEqual(self.c.result(dict(early, stage="private")), dict(early, stage="unknown"))
        with self.assertRaises(ValueError):
            self.c.result(dict(early, measured=True))
