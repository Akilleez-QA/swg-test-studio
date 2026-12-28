"""Synthetic timing only. A drain observation never proves gameplay."""
from contextlib import redirect_stdout
from hashlib import sha256
from io import StringIO
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from swg_test_studio.cli import main
from swg_test_studio.web_fleet.activity import read_activity, summarize_activity
from test_web_fleet_activity import BUILD, RUN, PINS, move, recording


def cohort():
    data = recording(3, shared=True)
    data["target"] = 1
    rows = []
    for i, (c, job) in enumerate(zip(data["clients"], data["jobs"])):
        move(job, 1200 + 200 * i, 1400 + 200 * i)
        c.update(logout_ms=3000 + 1000 * i, roster_ms=7000 + 1000 * i)
        rows.append(dict(actor=i + 1, start_ms=c["logout_ms"] - 500,
                         stop_ms=c["roster_ms"], result="returned", background=[]))
    rows[0]["background"] = [[3500, 4000], [4400, 5100]]
    rows[1]["background"] = [[4500, 5000]]
    return data, rows


class DrainTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name).resolve()
        self.source = self.root / "activity.json"
        self.notes = self.root / "timing.json"
        self.data, self.rows = cohort()

    def record(self, **changes):
        raw = json.dumps(self.data).encode()
        self.source.write_bytes(raw)
        notes = dict(schema="swg-drain-v1", sha256=BUILD, run=RUN,
                     activity_sha256=sha256(raw).hexdigest(), exits=self.rows)
        notes.update(changes)
        self.notes.write_text(json.dumps(notes))

    def read(self):
        return read_activity(self.source, **PINS, drain=self.notes)

    def test_shared_surface_time_counts_once_and_respects_uncertainty(self):
        self.record()
        report = self.read()
        costs = report.pop("drain")
        self.assertEqual(report, summarize_activity(self.data, **PINS))
        self.assertEqual(costs["elapsed_ms"], 6500)
        self.assertEqual(costs["submit"], dict(count=3, ms=1500))
        self.assertEqual(costs["returned"], dict(count=3, ms=12000))
        self.assertEqual(costs["background"], dict(count=3, ms=1700))
        self.assertEqual(costs["submit_overlap_ms"], 1000)
        self.assertEqual(costs["clean_close"], dict(count=3, ms=129000))
        self.assertEqual(costs["unloaded"], dict(count=3, ms=6000))
        for error, expected in ((25, 900), (250, 0)):
            self.data["uncertainty_ms"] = error
            self.record()
            self.assertEqual(self.read()["drain"]["submit_overlap_ms"], expected)

    def test_timeout_hold_and_two_offline_observations_remain_independent(self):
        a, b, c = self.data["clients"]
        a.update(roster_ms=None)
        self.rows[0].update(result="timeout")
        b.update(roster_ms=None, logout_ms=None, clean=False, offline_ms=[])
        self.rows[1].update(result="held", background=[])
        c["offline_ms"].pop()
        self.record()
        report = self.read()
        costs = report.pop("drain")
        self.assertFalse(report["passed"])
        self.assertEqual(report["qualified_outcomes"], 0)
        self.assertEqual(report, summarize_activity(self.data, **PINS))
        self.assertEqual(costs["timeout"], dict(count=1, ms=4000))
        self.assertEqual(costs["held"], dict(count=1, ms=4500))
        self.assertEqual(costs["submit"], dict(count=2, ms=1000))
        self.assertEqual(costs["returned"], dict(count=1, ms=4000))
        self.assertEqual(costs["background"], dict(count=0, ms=0))
        self.assertEqual(costs["submit_overlap_ms"], 0)
        self.assertEqual(costs["unloaded"], dict(count=1, ms=2000))
        self.assertEqual(costs["unverified_unloads"], 2)

    def test_other_surfaces_and_touching_endpoints_prove_no_overlap(self):
        for i in (1, 2):
            self.data["clients"][i].update(surface=2, controller=2)
            self.data["jobs"][i]["proof"].update(surface=2, controller=2)
        self.rows[1]["background"] = [[4000, 4500]]
        self.record()
        self.assertEqual(self.read()["drain"]["submit_overlap_ms"], 0)

    def test_reject_inconsistent_lifecycle_wrong_actor_extra_data_and_bad_windows(self):
        for change in (dict(actor=True), dict(actor=2), dict(start_ms=1000), dict(start_ms=3001),
                       dict(stop_ms=8000), dict(result="held"), dict(result="timeout"),
                       dict(extra="untrusted"), dict(background=[[2999, 4000]]),
                       dict(background=[[4000, 7001]]), dict(background=[[4100, 4100]]),
                       dict(background=[[3500, 4500], [4400, 5000]])):
            self.record(exits=[dict(self.rows[0], **change), *self.rows[1:]])
            with self.assertRaises(ValueError):
                self.read()
        self.record(exits=self.rows[1:])
        with self.assertRaises(ValueError):
            self.read()

    def test_shared_input_cannot_overlap_another_submit_or_job(self):
        self.rows[1]["start_ms"] = 2900
        self.record()
        with self.assertRaisesRegex(ValueError, "Overlapping input"):
            self.read()
        self.rows[1]["start_ms"] = 3500
        move(self.data["jobs"][2], 2500, 3000)
        self.record()
        with self.assertRaisesRegex(ValueError, "Overlapping input"):
            self.read()

    def test_pins_and_recording_bytes_must_match(self):
        for change in (dict(schema="other"), dict(sha256="e" * 64), dict(run="e" * 32),
                       dict(activity_sha256="0" * 64), dict(extra=True)):
            self.record(**change)
            with self.assertRaisesRegex(ValueError, "does not match"):
                self.read()
        self.record()
        self.source.write_bytes(self.source.read_bytes() + b"\n")
        with self.assertRaisesRegex(ValueError, "does not match"):
            self.read()

    def test_read_only_cli_rejects_malformed_evidence_without_echoing_it(self):
        self.record()
        args = ["--workspace", str(self.root / "unused"), "web-fleet", "activity", str(self.source),
                "--expected-sha", BUILD, "--expected-run", RUN, "--drain", str(self.notes)]
        for invalid in (False, True):
            if invalid:
                self.notes.write_bytes(b'{"exits":[],"exits":"untrusted"}')
            before = {p: p.read_bytes() for p in self.root.iterdir()}
            out = StringIO()
            with redirect_stdout(out), patch("subprocess.Popen") as launch, \
                    patch("socket.create_connection") as connect:
                self.assertEqual(main(args), int(invalid))
            launch.assert_not_called()
            connect.assert_not_called()
            self.assertEqual(before, {p: p.read_bytes() for p in self.root.iterdir()})
            for secret in (RUN, "untrusted", str(self.root), "activity_sha256", "evidence_sha256"):
                self.assertNotIn(secret, out.getvalue())
            result = json.loads(out.getvalue())
            if invalid:
                self.assertEqual(result["event"], "error")
            else:
                self.assertEqual(result["drain"]["submit_overlap_ms"], 1000)
