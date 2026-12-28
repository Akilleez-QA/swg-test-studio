"""Offline, synthetic execution windows and anonymous adapter receipts."""
from copy import deepcopy
import json
from pathlib import Path
import random
import tempfile
import unittest
from unittest.mock import patch

from swg_test_studio.web_fleet import activity


BUILD = "0123456789abcdef" * 4
RUN = "ba09" * 8
PINS = {"expected_sha": BUILD, "expected_run": RUN}


def recording(n=2, *, shared=False):
    clients, jobs = [], []
    for i in range(1, n + 1):
        surface = 1 if shared else i
        clients.append(dict(actor=i, surface=surface, controller=surface, cases=[7],
                            started_ms=100, ready_ms=1000, logout_ms=50000, roster_ms=50500,
                            closed_ms=51000, clean=True, offline_ms=[52000, 53000]))
        proof = dict(run=RUN, sha256=BUILD, actor=i, index=1, case=7, surface=surface,
                     controller=surface, samples=[[1500, 0], [1600, 1]], observed_ms=1650,
                     passed=True, evidence_sha256=f"{i:064x}")
        jobs.append(dict(actor=i, index=1, queued_ms=300, eligible_ms=1100,
                         issued_ms=1400, completed_ms=1700, proof=proof))
    return dict(schema=activity.SCHEMA, sha256=BUILD, run=RUN, target=n,
                window=[1, 60001], uncertainty_ms=0, clients=clients, jobs=jobs)


def move(job, start, stop):
    job.update(issued_ms=start, completed_ms=stop)
    job["proof"].update(samples=[[start, 0], [stop, 1]], observed_ms=stop)


def summarize(data):
    return activity.summarize_activity(data, **PINS)


class ActivityTests(unittest.TestCase):
    def test_independent_actions_and_whole_run_denominator(self):
        data = recording(30)
        data["jobs"].reverse()
        original = deepcopy(data)
        s = summarize(data)
        self.assertEqual(data, original)
        self.assertTrue(s["passed"])
        self.assertEqual((s["surfaces"], s["peak_actions"], s["valid"]), (30, 30, 30))
        self.assertEqual(s["peak_actors"], list(range(1, 31)))
        self.assertEqual(s["peak_window_ms"], [1500, 1600])
        self.assertEqual(s["qualified_per_minute"], 30)
        self.assertEqual(s["cases"][0]["action_ms_per_job"], 100)
        self.assertEqual(s["p95_wait_ms"], 300)
        self.assertEqual(s["free_surface_wait_ms"], 9000)
        row = s["actors"][0]
        self.assertEqual(row["load_ms"], 900)
        self.assertEqual(row["ready_duration_ms"], 49000)
        self.assertEqual(row["eligible_wait_ms"], 300)
        self.assertEqual(row["service_ms"], 300)
        self.assertEqual(row["idle_ms"], 48400)
        self.assertEqual(row["action_ms"], 100)
        self.assertNotIn(RUN, json.dumps(s))
        self.assertNotIn("peak_world", s)
        self.assertNotIn("peak_clients", s)

    def test_contact_at_boundary_and_overlapping_service_do_not_count(self):
        data = recording(3)
        for job, start in zip(data["jobs"], (1500, 1550, 1600)):
            job["proof"]["samples"] = [[start, 0], [start + 50, 1]]
        s = summarize(data)
        self.assertEqual((s["passed_jobs"], s["peak_actions"]), (3, 1))
        self.assertFalse(s["passed"])
        self.assertEqual(s["peak_window_ms"], [1500, 1550])
        self.assertEqual(s["peak_actors"], [1])

    def test_overlap_must_survive_clock_error(self):
        data = recording()
        move(data["jobs"][1], 1550, 1650)
        data["uncertainty_ms"] = 24
        self.assertEqual(summarize(data)["peak_window_ms"], [1574, 1576])
        data["uncertainty_ms"] = 25
        self.assertEqual(summarize(data)["peak_actions"], 1)
        data["uncertainty_ms"] = 50
        s = summarize(data)
        self.assertFalse(s["passed"])
        self.assertEqual((s["peak_actions"], s["peak_window_ms"], s["verified_jobs"]), (0, [], 2))

    def test_one_surface_queue_deduplicates_free_wait_and_honors_service(self):
        data = recording(3, shared=True)
        move(data["jobs"][0], 1200, 1300)
        move(data["jobs"][1], 1300, 1400)
        move(data["jobs"][2], 1500, 1600)
        s = summarize(data)
        self.assertEqual(s["peak_actions"], 1)
        self.assertEqual(s["eligible_wait_ms"], 100 + 200 + 400)
        self.assertEqual(s["free_surface_wait_ms"], 200)
        self.assertEqual(s["p95_wait_ms"], 400)
        self.assertFalse(s["passed"])
        data["target"] = 1
        self.assertTrue(summarize(data)["passed"])

    def test_pacing_and_cleanup_stay_in_rate_but_do_not_inflate_queue_age(self):
        data = recording(20)
        data["window"][1] = 120001
        for i, job in enumerate(data["jobs"], 1):
            job["eligible_ms"] = 1400 - i
        s = summarize(data)
        self.assertEqual(s["p95_wait_ms"], 19)
        self.assertEqual(s["eligible_wait_ms"], 210)
        self.assertEqual(s["qualified_per_minute"], 10)
        self.assertEqual(s["cases"][0]["qualified_per_minute"], 10)

    def test_competing_controllers_and_partial_assignments_are_rejected(self):
        data = recording(shared=True)
        with self.assertRaisesRegex(ValueError, "Overlapping"):
            summarize(data)
        data["jobs"][1].update(proof=None, completed_ms=1800)
        with self.assertRaisesRegex(ValueError, "Overlapping"):
            summarize(data)
        data["clients"][1]["controller"] = 2
        with self.assertRaisesRegex(ValueError, "Competing"):
            summarize(data)

    def test_retries_cannot_erase_failure_or_pad_case_rate(self):
        data = recording(1)
        first = data["jobs"][0]
        data["clients"][0]["cases"].extend((7, 8))
        for i, case in ((2, 7), (3, 8)):
            retry = deepcopy(first)
            retry.update(index=i, eligible_ms=i * 1000)
            retry["proof"].update(index=i, case=case, evidence_sha256=f"{i:064x}")
            move(retry, i * 1000, i * 1000 + 200)
            data["jobs"].append(retry)
        self.assertEqual(summarize(data)["passed_outcomes"], 2)
        first["proof"]["passed"] = False
        s = summarize(data)
        self.assertFalse(s["passed"])
        self.assertEqual((s["passed_jobs"], s["failed_jobs"], s["useful_jobs"]), (2, 1, 2))
        self.assertEqual((s["qualified_outcomes"], s["passed_outcomes"]), (2, 1))
        self.assertEqual(s["qualified_per_minute"], 2)
        self.assertEqual(s["cases"][0]["action_ms_per_job"], 150)
        self.assertEqual(s["cases"][0]["passed_outcomes"], 0)
        self.assertEqual(s["cases"][1]["passed_outcomes"], 1)
        data["jobs"][2]["eligible_ms"] = 2199
        with self.assertRaises(ValueError):
            summarize(data)

    def test_failed_assertion_keeps_execution_missing_cleanup_withholds_credit(self):
        data = recording(4)
        data["clients"][0]["clean"] = False
        data["clients"][1]["offline_ms"].pop()
        data["clients"][2]["roster_ms"] = None
        data["jobs"][3]["proof"]["passed"] = False
        s = summarize(data)
        self.assertFalse(s["passed"])
        self.assertFalse(s["cleanup_ok"])
        self.assertEqual((s["peak_actions"], s["verified_jobs"], s["failed_jobs"]), (4, 4, 1))
        self.assertEqual((s["qualified_outcomes"], s["passed_outcomes"]), (1, 0))
        self.assertEqual((s["useful_jobs"], s["valid"], s["invalid"]), (0, 0, 4))

    def test_never_ready_ready_but_blocked_and_dispatched_without_proof(self):
        data = recording(4)
        data["clients"][0].update(ready_ms=None, logout_ms=None, roster_ms=None,
                                  clean=False, offline_ms=[])
        for job in data["jobs"][:3]:
            job.update(issued_ms=None, proof=None)
        data["jobs"][0]["eligible_ms"] = data["jobs"][1]["eligible_ms"] = None
        data["jobs"][3]["proof"] = None
        s = summarize(data)
        self.assertFalse(s["passed"])
        self.assertEqual((s["total"], s["ready_actors"], s["executed_actors"]), (4, 3, 0))
        self.assertEqual((s["blocked_jobs"], s["unverified_jobs"]), (3, 1))
        self.assertEqual((s["eligible_jobs"], s["eligible_wait_ms"]), (2, 900))
        self.assertEqual(s["free_surface_wait_ms"], 900)
        self.assertEqual(s["peak_actions"], 0)
        self.assertIsNone(s["actors"][0]["p95_wait_ms"])
        self.assertEqual(s["cases"][0]["action_ms_per_job"], 0)

    def test_proof_cannot_be_replayed_or_transferred(self):
        for key, value in dict(run="a" * 32, sha256="b" * 64, actor=1, surface=1, controller=1,
                               index=2, case=2, evidence_sha256=f"{1:064x}").items():
            with self.subTest(key=key), self.assertRaises(ValueError):
                data = recording()
                data["jobs"][1]["proof"][key] = value
                summarize(data)
        for field in ("expected_sha", "expected_run"):
            with self.subTest(field=field), self.assertRaises(ValueError):
                pins = dict(PINS)
                pins[field] = "a" * len(pins[field])
                activity.summarize_activity(recording(), **pins)

    def test_time_bounds_types_and_counter_constraints(self):
        for samples in ([], [[1500, 0]], [[1500, 0], [1500, 1]], [[1500, 1], [1600, 1]],
                        [[1500, 1], [1600, 0]], [[1500, 0], [1600, 1000001]],
                        [[1400, 0], [7401, 1]], [[1300, 0], [1600, 1]],
                        [[1500, 1], [1600, True]], [[1500, 1], [1600.0, 2]]):
            with self.subTest(samples=samples), self.assertRaises(ValueError):
                data = recording()
                data["jobs"][0].update(completed_ms=8000)
                data["jobs"][0]["proof"].update(samples=samples, observed_ms=8000)
                summarize(data)
        for position, field, value in (
            (0, "schema", "swg-world-v1"), (0, "target", True), (0, "uncertainty_ms", -1),
            (0, "window", [2, 52000]), (1, "ready_ms", None), (1, "roster_ms", 50000),
            (1, "offline_ms", [52000, 52000]), (1, "clean", 1), (1, "cases", [7, 8]),
            (2, "queued_ms", 1200), (2, "eligible_ms", 999), (2, "issued_ms", None),
            (2, "completed_ms", 50001), (2, "completed_ms", 1600), (3, "passed", 1),
            (3, "observed_ms", 1599), (3, "observed_ms", 1701), (3, "actor", True),
        ):
            with self.subTest(field=field, value=value), self.assertRaises(ValueError):
                data = recording()
                job = data["jobs"][0]
                (data, data["clients"][0], job, job["proof"])[position][field] = value
                summarize(data)

    def test_duplicate_jobs_missing_extra_fields_and_limits(self):
        data = recording()
        data["jobs"][1] = deepcopy(data["jobs"][0])
        with self.assertRaises(ValueError):
            summarize(data)
        for field, limit in (("MAX_SAMPLES", 3), ("MAX_JOBS", 1), ("MAX_ACTORS", 1)):
            with patch.object(activity, field, limit), self.assertRaises(ValueError):
                summarize(recording())
        data = recording()
        for row in (data, data["clients"][0], data["jobs"][0], data["jobs"][0]["proof"]):
            key = next(iter(row))
            old = row.pop(key)
            with self.assertRaises(ValueError):
                summarize(data)
            row[key] = old
            row["unexpected"] = "private"
            with self.assertRaisesRegex(ValueError, "^Unknown or missing activity fields$"):
                summarize(data)
            del row["unexpected"]

    def test_reader_rejects_ambiguous_or_redirected_files(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "trace.json"
            data = recording()
            raw = json.dumps(data)
            path.write_text(raw)
            self.assertEqual(activity.read_activity(path, **PINS), summarize(data))
            with patch.object(activity, "MAX_BYTES", 1), self.assertRaises(ValueError):
                activity.read_activity(path, **PINS)
            for broken in (raw[:-1], raw[:-1] + ',"target":1}', '{"time":NaN}', "[]"):
                path.write_text(broken)
                with self.assertRaisesRegex(ValueError, "^Unreadable or malformed activity recording$"):
                    activity.read_activity(path, **PINS)
            path.write_text(raw)
            link = path.with_name("alias.json")
            try:
                link.symlink_to(path)
            except (NotImplementedError, OSError):
                self.skipTest("Symlinks unavailable")
            with self.assertRaises(ValueError):
                activity.read_activity(link, **PINS)

    def test_independent_discrete_reference(self):
        rng = random.Random(2026)
        for _ in range(60):
            data = recording(12)
            error = data["uncertainty_ms"] = rng.randrange(4)
            occupied = [set() for _ in range(32)]
            for job in data["jobs"]:
                start = rng.randrange(31)
                stop = rng.randrange(start + 1, 33)
                move(job, 1200 + start, 1200 + stop)
                for t in range(start + error, stop - error):
                    occupied[t].add(job["actor"])
            s = summarize(data)
            self.assertEqual(s["peak_actions"], max(map(len, occupied)))
            self.assertEqual(s["peak_actions"], len(s["peak_actors"]))
            if s["peak_actions"]:
                start, stop = s["peak_window_ms"]
                for t in range(start, stop):
                    self.assertEqual(set(s["peak_actors"]), occupied[t - 1200])


if __name__ == "__main__":
    unittest.main()
