"""Synthetic, offline comparisons of direct sightings, dispatch and return."""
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
from test_web_fleet_activity import BUILD, RUN, PINS, recording, move


def sample(game, start, *actors, process=1):
    return dict(process=process, game=game, window=[start, start + 10], actors=list(actors))


def cohort(n=4):
    data = recording(n)
    for i, (client, job) in enumerate(zip(data["clients"], data["jobs"])):
        surface = i // 2 + 1
        client.update(surface=surface, controller=surface)
        job["proof"].update(surface=surface, controller=surface)
        move(job, 2000 + i * 200, 2200 + i * 200)
    data.update(target=1)
    return data


class ReadinessTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name).resolve()
        self.file = self.root / "activity.json"
        self.observations = self.root / "readiness.json"

    def record(self, data, ticks, **changes):
        self.file.write_bytes(json.dumps(data).encode())
        extra = dict(schema="swg-readiness-v1", sha256=BUILD, run=RUN,
                     activity_sha256=sha256(self.file.read_bytes()).hexdigest(), ticks=ticks)
        extra.update(changes)
        self.observations.write_bytes(json.dumps(extra).encode())

    def read(self):
        return read_activity(self.file, **PINS, readiness=self.observations)

    def test_first_group_includes_latest_actor_and_zero_leads(self):
        data = cohort()
        data["uncertainty_ms"] = 50
        self.record(data, [sample(1, 1000, 1, 3), sample(2, 1100, 1, 2, 3),
                           sample(3, 1300, 1, 2, 3, 4), sample(4, 1450, 3, 4)])
        result = self.read()
        timing = result.pop("readiness")
        self.assertEqual(result, summarize_activity(data, **PINS))
        self.assertTrue(result["passed"])
        self.assertEqual(timing["complete_surfaces"], 2)
        self.assertEqual(timing["timed_actors"], 4)
        self.assertEqual(timing["earlier_actors"], 1)  # 100 ms equals the combined uncertainty.
        self.assertEqual(timing["median_lead_ms"], 50)
        self.assertEqual(timing["max_lead_ms"], 300)
        self.assertEqual([a["lead_ms"] for a in timing["actors"]], [100, 0, 300, 0])
        self.assertEqual(timing["actors"][0], dict(
            actor=1, surface=1, first_seen_ms=1010, full_group_ms=1110, lead_ms=100,
            first_issue_ms=2000, first_progress_ms=2200, return_held=False))

    def test_separate_calls_or_authorities_never_complete_a_surface(self):
        for ticks in ([], [sample(1, 1100, 1), sample(2, 1300, 2)],
                      [sample(1, 1100, 1), sample(1, 1100, 2, process=2)]):
            self.record(cohort(), ticks)
            result = self.read()
            timing = result["readiness"]
            self.assertEqual(timing["observed_actors"], len(ticks))
            self.assertEqual(timing["timed_actors"], 0)
            self.assertEqual(timing["complete_surfaces"], 0)
            self.assertIsNone(timing["median_lead_ms"])
            self.assertIsNone(timing["max_lead_ms"])
            self.assertTrue(all(a["lead_ms"] is None for a in timing["actors"]))
            self.assertTrue(result["passed"])  # Passive coverage is independent of execution.

    def test_partial_surface_missing_actors_and_distinct_holds(self):
        data = cohort()
        data["jobs"][0].update(issued_ms=None, proof=None)
        data["jobs"][1].update(proof=None)
        data["clients"][2].update(roster_ms=None)
        data["jobs"][3]["proof"].update(passed=False)
        data["jobs"].reverse()
        self.record(data, [sample(1, 1100, 1, 2, 3)])
        result = self.read()
        timing = result.pop("readiness")
        self.assertEqual(result, summarize_activity(data, **PINS))
        self.assertEqual((result["qualified_outcomes"], result["passed_outcomes"]), (1, 0))
        self.assertEqual((timing["timed_actors"], timing["observed_actors"]), (2, 3))
        self.assertEqual(timing["observed_without_issue"], 1)
        self.assertEqual(timing["issued_without_progress"], 1)
        self.assertEqual(timing["return_holds"], 1)
        a, b, c, d = timing["actors"]
        self.assertIsNone(a["first_issue_ms"])
        self.assertIsNone(b["first_progress_ms"])
        self.assertTrue(c["return_held"])
        self.assertIsNone(c["full_group_ms"])
        self.assertIsNone(d["first_seen_ms"])
        self.assertEqual(d["first_progress_ms"], 2800)

    def test_first_sightings_across_independent_groups(self):
        for n, width in ((30, 5), (128, 8)):
            data = cohort(n)
            ticks = []
            for i, (client, job) in enumerate(zip(data["clients"], data["jobs"])):
                surface = i // width + 1
                client.update(surface=surface, controller=surface)
                job["proof"].update(surface=surface, controller=surface)
                count = i % width + 1
                ticks.append(sample(count, 1000 + count * 100,
                                    *range(i + 2 - count, i + 2), process=surface))
            self.record(data, ticks)
            timing = self.read()["readiness"]
            self.assertEqual(timing["complete_surfaces"], n // width)
            self.assertEqual(timing["earlier_actors"], n - n // width)
            self.assertEqual(timing["median_lead_ms"], (width - 1) * 50)

    def test_readiness_cannot_replace_an_invalid_receipt(self):
        data = cohort()
        data["jobs"][0]["proof"]["samples"][1][1] = 0
        self.record(data, [sample(1, 1100, 1, 2, 3, 4)])
        with self.assertRaisesRegex(ValueError, "progress"):
            self.read()

    def test_inconsistent_windows_actors_and_clocks_are_rejected(self):
        first = sample(5, 1100, 1)
        for ticks in ([sample(1, 999, 2)], [sample(1, 49991, 1)], [sample(1, 1200, 2, 2)],
                      [sample(1, 1200, 5)], [sample(1, 1200, True)], [sample(False, 1200, 1)],
                      [first, sample(6, 1200, 1, process=2)], [first, sample(5, 1200, 1)],
                      [first, sample(6, 1105, 2)], [dict(first, extra=1)], [first] * 4097):
            self.record(cohort(), ticks)
            with self.assertRaises(ValueError):
                self.read()
        data = cohort()
        data["clients"][1].update(ready_ms=None, logout_ms=None, roster_ms=None)
        data["jobs"][1].update(eligible_ms=None, issued_ms=None, proof=None)
        self.record(data, [sample(1, 1200, 1, 2)])
        with self.assertRaisesRegex(ValueError, "active window"):
            self.read()

    def test_independent_pins_and_exact_activity_bytes(self):
        for changes in (dict(run="c" * 32), dict(sha256="c" * 64), dict(activity_sha256="0" * 64),
                        dict(schema="other"), dict(extra=True)):
            self.record(cohort(), [], **changes)
            with self.assertRaisesRegex(ValueError, "does not match"):
                self.read()
        self.record(cohort(), [])
        self.file.write_bytes(self.file.read_bytes() + b"\n")
        with self.assertRaisesRegex(ValueError, "does not match"):
            self.read()

    def test_cli_is_read_only_and_does_not_echo_local_details(self):
        self.record(cohort(), [sample(1, 1100, 1, 2)])
        arguments = ["--workspace", str(self.root / "unused"), "web-fleet", "activity",
                     str(self.file), "--expected-run", RUN, "--expected-sha", BUILD,
                     "--readiness", str(self.observations)]
        for status in (0, 1):
            if status:
                self.observations.write_bytes(b'{"ticks":[],"ticks":"untrusted"}')
            before = {p: p.read_bytes() for p in self.root.iterdir()}
            output = StringIO()
            with redirect_stdout(output), patch("subprocess.Popen") as launch, \
                    patch("socket.create_connection") as connect:
                self.assertEqual(main(arguments), status)
            launch.assert_not_called()
            connect.assert_not_called()
            self.assertEqual(before, {p: p.read_bytes() for p in self.root.iterdir()})
            for forbidden in (RUN, "untrusted", str(self.root), "evidence_sha256", "activity_sha256"):
                self.assertNotIn(forbidden, output.getvalue())
            result = json.loads(output.getvalue())
            if status:
                self.assertEqual(result["event"], "error")
            else:
                self.assertEqual(result["readiness"]["complete_surfaces"], 1)
