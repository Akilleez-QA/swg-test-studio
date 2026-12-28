"""End-to-end checks across the independently normalized role and server streams."""
from io import BytesIO
import json
import shutil
import unittest

import test_contact
import test_pair_trace
import test_release_trace
from swg_test_studio.capture import review_stream


def sample():
    server = test_contact.fixture()
    pilot, target, impact = test_pair_trace.fixture()
    for row in (pilot[0], target[0], impact):
        for key in ("attempt", "impact", "defender", "build"):
            row[key] = server[key]
        if "shooter" in row:
            row["shooter"] = server["callback"]["shooter"]
    cleanup = {}
    for role, actor in (("pilot", impact["shooter"]), ("target", impact["defender"])):
        cleanup[role] = test_release_trace.fixture(server["attempt"])
        for event in cleanup[role]:
            event.update(alias=role, actor=actor, authority="process-18-start-A" if role == "pilot" else "process-17-start-B")
    return dict(family="SWG-941-idle", build=server["build"], attempt=server["attempt"],
                evidence_sha256="b"*64, complete=True, data=dict(
                    pilot=pilot, target=target, impact=impact, server=server, cleanup=cleanup,
                    authorities={"pilot":"process-18-start-A", "target":"process-17-start-B",
                                 "drain":{"pid":17, "authority":"process-17-start-B"}}))


def review(row):
    return review_stream(BytesIO(json.dumps(row).encode()))


class CaptureTests(unittest.TestCase):
    def test_correlated_contact_needs_both_releases(self):
        row = sample()
        result = review(row)
        self.assertEqual(result["verdict"], "match")
        self.assertTrue(result["correlated"])
        self.assertNotIn("actor-", json.dumps(result))
        row["family"] = "SWG-941-active"
        self.assertEqual(review(row)["verdict"], "mismatch")
        row["data"]["server"]["drain"]["started_in_combat"] = True
        self.assertEqual(review(row)["verdict"], "match")
        for event in row["data"]["cleanup"]["target"]:
            event["actor"] = "actor-other"
        result = review(row)
        self.assertTrue(result["pilot_clear"])
        self.assertFalse(result["target_clear"])
        self.assertEqual(result["verdict"], "incomplete")

    def test_release_needs_independently_bound_role_authority(self):
        row = sample()
        self.assertEqual(review(row)["verdict"], "match")
        for event in row["data"]["cleanup"]["pilot"]:
            event["authority"] = "process-17-start-B"
        self.assertFalse(review(row)["pilot_clear"])
        self.assertEqual(review(row)["verdict"], "incomplete")
        del row["data"]["authorities"]
        self.assertEqual(review(row)["verdict"], "invalid")

    def test_target_authority_must_bind_first_drain(self):
        for update in ({"pid":19}, {"authority":"process-17-start-C"}):
            row = sample()
            row["data"]["authorities"]["drain"].update(update)
            self.assertEqual(review(row)["verdict"], "incomplete")

    def test_matching_times_do_not_bridge_two_impacts_or_builds(self):
        for path, value in ((("attempt",), "other"), (("build",), "f"*64),
                            (("data", "target", 0, "relay_stamp"), 7),
                            (("data", "server", "projectile_index"), 14),
                            (("data", "server", "callback", "shooter"), "other"),
                            (("data", "server", "queue"), {})):
            row = obj = sample()
            for key in path[:-1]:
                obj = obj[key]
            obj[path[-1]] = value
            self.assertFalse(review(row)["correlated"])

    def test_missing_and_malformed_evidence_is_not_echoed(self):
        self.assertEqual(review(dict(sample(), complete=False))["verdict"], "incomplete")
        for raw in (b'{"private":0,"private":1}', b'\xff', b' '*1048577, b'{}'):
            result = review_stream(BytesIO(raw))
            self.assertEqual(result["verdict"], "invalid")
            self.assertNotIn("private", str(result))

    @unittest.skipUnless(shutil.which("node"), "Offline reader needs Node")
    def test_javascript_receipts_emit_classifications_only(self):
        data = dict(gate=dict(axis="z", plane=2, min=-1, max=1, maxGapMs=100, maxStep=5, parent="0"),
                    samples=[dict(parent="0", position=[0, 1, z], sequence=z, timeMs=z) for z in (1, 3)])
        self.assertEqual(review(dict(sample(), family="SWG-965", data=data))["verdict"], "crossed")
        self.assertEqual(review(dict(sample(), family="SWG-1185", data=[]))["verdict"], "incomplete")
        missing = dict(holocron="17", recipient="34", messages=[])
        self.assertEqual(review(dict(sample(), family="SWG-726", data=missing))["verdict"], "incomplete")
