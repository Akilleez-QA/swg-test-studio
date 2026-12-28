"""Synthetic view scheduling and server evidence. No clients or network."""
from copy import deepcopy
import json
from pathlib import Path
import random
import tempfile
import unittest
from unittest.mock import patch

from swg_test_studio.results import open_saved_report, result_steps
from swg_test_studio.web_fleet import coverage
from swg_test_studio.web_fleet.coverage import (
    import_coverage, summarize_coverage, validate_coverage_summary,
)


BUILD = "0123456789abcdef" * 4


def turn(actor, start, end=None, baseline=0, delta=5):
    end = start + 300 if end is None else end
    return {"actor": actor, "window": [start,end], "samples": [[start,baseline],[end,baseline+delta]]}


def tick(start, game, actors, process=1):
    return {"process":process, "game":game, "window":[start,start+100], "actors":list(actors)}


def recording(n=16, goal="selected", *, visits=None, independent=False):
    ids = range(1, n+1)
    clients = [dict(actor=i, surface=i if independent else 1, ready_ms=1000, logout_ms=120000,
                    roster_ms=121000, closed_ms=122000, clean=True, offline_ms=[123000,124000])
               for i in ids]
    return dict(schema=coverage.SCHEMA, sha256=BUILD, goal=goal, clients=clients,
                ticks=[tick(1500,2,ids), tick(116000,117,ids)],
                visits=[turn(1,3000), turn(n,4000)] if visits is None else visits)


class CoverageTests(unittest.TestCase):
    def test_one_surface_and_two_foreground_visits(self):
        data = recording()
        original = deepcopy(data)
        result = summarize_coverage(data, expected_sha=BUILD)
        self.assertTrue(result["passed"])
        self.assertEqual((result["sampled_residents"], result["surfaces"]), (16, 1))
        self.assertEqual((result["advanced_actors"],result["peak_foreground"]), (2, 1))
        self.assertEqual(result["never_selected"], list(range(2,16)))
        self.assertEqual(result["never_returned"], list(range(1,17)))
        self.assertEqual(result["trusted_checks"], 2)
        self.assertEqual(result["residence_windows_ms"], [[1500,1600],[116000,116100]])
        self.assertEqual(result["focus_window_ms"], [3000,4300])
        self.assertNotIn("peak_world", result)
        self.assertNotIn("peak_clients", result)
        self.assertEqual(data, original)
        for stronger in ("round_robin", "simultaneous"):
            result = summarize_coverage(dict(data, goal=stronger))
            self.assertFalse(result["passed"])
            self.assertEqual(result["trusted_checks"], 0)

    def test_48_views_must_each_return_with_new_progress(self):
        visits = [turn(i % 48 + 1, 2500 + 500*i, baseline=i*500) for i in range(96)]
        data = recording(48, "round_robin", visits=visits[::-1])
        result = summarize_coverage(data)
        self.assertTrue(result["passed"])
        self.assertEqual(result["peak_foreground"], 1)
        self.assertEqual(result["returned_actors"], 48)
        self.assertTrue(all(r["increments"] == 10 and r["returns"] == 1 for r in result["actors"]))
        visits[-1]["samples"][-1][1] = visits[-1]["samples"][0][1]
        result = summarize_coverage(data)
        self.assertFalse(result["passed"])
        self.assertEqual(result["never_returned"], [48])
        self.assertEqual(result["trusted_checks"], 0)

    def test_split_visits_or_activity_on_another_surface_are_not_returns(self):
        visits = [turn(1,3000), turn(1,3500), turn(2,4000), turn(1,4500)]
        data = recording(2, "round_robin", visits=visits, independent=True)
        result = summarize_coverage(data)
        self.assertEqual(result["returned_actors"], 0)
        data["clients"][1]["surface"] = 1
        result = summarize_coverage(data)
        self.assertEqual(result["returned_actors"], 1)
        self.assertEqual(result["never_returned"], [2])
        self.assertFalse(result["passed"])

    def test_new_counter_baseline_per_turn_excludes_background_motion(self):
        visits = [turn(1,3000,baseline=31,delta=0), turn(2,4000),
                  turn(1,40000,baseline=5000,delta=0)]
        result = summarize_coverage(recording(2, visits=visits))
        self.assertEqual(result["never_advanced"], [1])
        self.assertEqual(result["never_selected"], [])
        self.assertEqual(result["actors"][0]["increments"], 0)
        self.assertEqual(result["trusted_checks"], 0)
        visits[-1] = turn(1,40000,baseline=0,delta=1)
        result = summarize_coverage(recording(2, visits=visits))
        self.assertEqual(result["actors"][0]["increments"], 1)
        self.assertEqual(result["returned_actors"], 0)

    def test_shared_surface_rejects_overlapping_foreground_ownership(self):
        visits = [turn(1,3000,5000), turn(2,4000,6000)]
        with self.assertRaises(ValueError):
            summarize_coverage(recording(2, visits=visits))
        result = summarize_coverage(recording(2, "simultaneous", visits=visits, independent=True))
        self.assertTrue(result["passed"])
        self.assertEqual(result["peak_window_ms"], [4000,5000])
        self.assertEqual(result["peak_actors"], [1,2])
        visits[1] = turn(2,5000,6000)
        result = summarize_coverage(recording(2, "simultaneous", visits=visits, independent=True))
        self.assertFalse(result["passed"])
        self.assertEqual(result["peak_foreground"], 1)
        self.assertEqual(result["trusted_checks"], 0)

    def test_stalls_and_long_gaps_break_simultaneous_evidence(self):
        visits = [turn(1,3000,12000), turn(2,5000,6000)]
        data = recording(2, "simultaneous", visits=visits, independent=True)
        result = summarize_coverage(data)
        self.assertEqual(result["never_advanced"], [1])
        self.assertEqual(result["peak_foreground"], 1)
        visits[0]["samples"] = [[3000,0],[4000,3],[6500,3],[12000,5]]
        result = summarize_coverage(data)
        self.assertEqual(result["advanced_actors"], 2)
        self.assertEqual(result["actors"][0]["progress_ms"], 6500)
        self.assertEqual(result["peak_foreground"], 1)
        self.assertFalse(result["passed"])
        visits[0]["samples"][2][1] = 4
        self.assertTrue(summarize_coverage(data)["passed"])

    def test_presence_requires_whole_group_on_one_advancing_authority(self):
        before, after = recording(2)["ticks"]
        for ticks in ([], [before], [after], [before, dict(after,process=2)],
                      [before, dict(after,game=2)], [tick(2950,1,[1,2]),after],
                      [before,tick(4250,5,[1,2])]):
            result = summarize_coverage(dict(recording(2),ticks=ticks))
            self.assertEqual(result["sampled_residents"], 0)
            self.assertEqual(result["trusted_checks"], 0)
            self.assertFalse(result["passed"])
        separate = [tick(at,g,[n],process=n) for at,g in ((1500,1),(8000,8)) for n in (1,2)]
        result = summarize_coverage(dict(recording(2),ticks=separate))
        self.assertEqual(result["sampled_residents"], 1)
        self.assertFalse(result["passed"])

    def test_nearest_and_intervening_reads_cannot_be_cherry_picked(self):
        for at in (2000,3500,7000):
            data = recording(2)
            data["ticks"].insert(1,tick(at,3,[1]))
            result = summarize_coverage(data)
            self.assertEqual(result["sampled_residents"], 1)
            self.assertFalse(result["actors"][1]["resident"])
            self.assertEqual(result["trusted_checks"], 0)
        data = recording(2)
        data["clients"][1]["ready_ms"] = 2000
        self.assertEqual(summarize_coverage(data)["sampled_residents"], 1)

    def test_missing_focus_and_cleanup_cannot_earn_trusted_checks(self):
        for samples in ([],[[3000,1]],[[3000,1],[3300,1]]):
            one = dict(turn(1,3000), samples=samples)
            result = summarize_coverage(recording(2,visits=[one]))
            self.assertEqual((result["advanced_actors"],result["valid"],result["trusted_checks"]), (0,0,0))
        self.assertFalse(summarize_coverage(recording(2,visits=[]))["passed"])
        for change in (dict(clean=False),dict(offline_ms=[]),dict(offline_ms=[123000])):
            data = recording(16)
            data["clients"][4].update(change)
            result = summarize_coverage(data)
            self.assertFalse(result["cleanup_ok"] or result["passed"])
            self.assertEqual(result["trusted_checks"], 0)

    def test_boundary_capacity_and_fresh_overlaps(self):
        visits = [turn(i,3000+i,7000+i) for i in range(1,129)]
        result = summarize_coverage(recording(128,"simultaneous",visits=visits,independent=True))
        self.assertTrue(result["passed"])
        self.assertEqual(result["peak_foreground"], 128)
        self.assertEqual(result["peak_window_ms"], [3128,7001])
        self.assertEqual(result["trusted_checks"], 2)

    def test_randomized_peaks_against_discrete_time(self):
        rng = random.Random(3488)
        for _ in range(150):
            visits = []
            for actor in range(1, 10):
                start = 3000 + rng.randrange(40)
                visits.append(turn(actor, start, start + rng.randrange(1, 30)))
            rng.shuffle(visits)
            result = summarize_coverage(recording(9,"simultaneous",visits=visits,independent=True))
            validate_coverage_summary(result)
            count = max(sum(v["window"][0] <= ms < v["window"][1] for v in visits)
                        for ms in range(3000,3070))
            self.assertEqual(result["peak_foreground"], count)
            left, right = result["peak_window_ms"]
            self.assertLess(left, right)
            group = sorted(v["actor"] for v in visits if v["window"][0] <= left < right <= v["window"][1])
            self.assertEqual(group, result["peak_actors"])

    def test_rejects_ambiguous_or_impossible_sessions(self):
        changes = {
            "clients": [dict(actor=2), dict(surface=False), dict(surface=0), dict(ready_ms=120000),
                        dict(logout_ms=121000), dict(roster_ms=130000), dict(clean=1),
                        dict(offline_ms=[121999,124000]), dict(offline_ms=[124000,124000])],
            "ticks": [dict(process=0), dict(game=True), dict(window=[1500,1500]),
                      dict(actors=[1,1]), dict(actors=[False]), dict(actors=[3])],
            "visits": [dict(actor=3), dict(window=[500,600]),
                       dict(samples=[[3000,0],[3000,1]]), dict(samples=[[3000,2],[3100,1]]),
                       dict(samples=[[3000,-1]]), dict(samples=[[3000,True]]),
                       dict(samples=[[2999,1]]), dict(samples=[[3301,1]])],
        }
        for field, cases in changes.items():
            for change in cases:
                doc = recording(2)
                doc[field][0].update(change)
                with self.subTest(field=field, change=change), self.assertRaises(ValueError):
                    summarize_coverage(doc)
        for row in (tick(130000,130,[1]),tick(116200,5,[1]),tick(116050,117,[2])):
            doc = recording(2)
            doc["ticks"].append(row)
            with self.assertRaises(ValueError):
                summarize_coverage(doc)

    def test_public_example_matches_the_claimed_coverage(self):
        doc = (Path(__file__).resolve().parents[1] / "docs" / "WEB-COVERAGE.md").read_text(encoding="utf8")
        data = json.loads(doc.split("```json\n", 1)[1].split("\n```", 1)[0])
        result = summarize_coverage(data)
        self.assertEqual((result["sampled_residents"], result["advanced_actors"],
                          result["peak_foreground"], result["trusted_checks"]), (3,2,1,2))
        self.assertEqual(result["never_selected"], [2])


class CoverageSummaryTests(unittest.TestCase):
    def test_round_trip_success_and_honest_failures_without_mutation(self):
        visits = [turn(i % 48 + 1, 2500 + 500*i) for i in range(96)]
        combined = [turn(i, 3000+i, 6000+i) for i in range(1,129)]
        incomplete = recording()
        incomplete["clients"][3]["clean"] = False
        for data in (recording(), recording(48, "round_robin", visits=visits),
                     recording(128, "simultaneous", visits=combined, independent=True),
                     recording(2, "simultaneous"), recording(2, "round_robin"),
                     recording(visits=[]), recording(visits=[turn(1, 3000, delta=0)]),
                     dict(recording(), ticks=[]), incomplete):
            source = summarize_coverage(data)
            saved = json.loads(json.dumps(source, sort_keys=True))
            self.assertIsNone(validate_coverage_summary(saved))
            self.assertEqual(coverage.coverage_cases(saved), coverage.coverage_cases(source))
            self.assertEqual(saved, source)

    def test_canonical_case_order_text_and_validation(self):
        source = summarize_coverage(recording(2, "simultaneous"))
        saved = json.loads(json.dumps(source, sort_keys=True))
        first, second, goal = coverage.coverage_cases(saved)
        self.assertEqual([first["id"], second["id"], goal["id"]],
                         ["actor_001", "actor_002", "coverage_goal"])
        self.assertEqual(first["log"],
                         "actor = 1\nsurface = 1\nresident = True\nclean = True\nvisits = 1\n"
                         "productive = 1\nreturns = 0\nprogress_ms = 300\nincrements = 5\n"
                         "valid = True\nissue = \n")
        self.assertEqual(goal["log"],
                         "goal = simultaneous\nsampled_residents = 2\nadvanced_actors = 2\n"
                         "returned_actors = 0\npeak_foreground = 1\ntrusted_checks = 0\n")
        self.assertFalse(goal["passed"])
        self.assertEqual(goal["error"], "The cohort did not satisfy the requested coverage goal")
        saved["actors"][0]["issue"] = "private-placeholder"
        with self.assertRaises(ValueError) as exc:
            coverage.coverage_cases(saved)
        self.assertNotIn("private-placeholder", str(exc.exception))

    def test_closed_schema_and_strict_types(self):
        source = summarize_coverage(recording(2))
        for scope in ("summary", "row"):
            def target(data):
                return data if scope == "summary" else data["actors"][0]

            for key, value in target(source).items():
                replacements = [None]
                if type(value) is int:
                    replacements.extend((float(value), bool(value)))
                if type(value) is bool:
                    replacements.append(int(value))
                for replacement in replacements:
                    saved = deepcopy(source)
                    if replacement is None:
                        del target(saved)[key]
                    else:
                        target(saved)[key] = replacement
                    with self.subTest(scope=scope, key=key, replacement=replacement), \
                            self.assertRaises(ValueError):
                        validate_coverage_summary(saved)
            saved = deepcopy(source)
            target(saved)["extra"] = "private-placeholder"
            with self.assertRaises(ValueError) as exc:
                validate_coverage_summary(saved)
            self.assertNotIn("private-placeholder", str(exc.exception))

    def test_changed_totals_ordinal_lists_and_verdicts(self):
        source = summarize_coverage(recording(3))
        for key, value in dict(id="other", kind="world", goal="login", sha=BUILD[:8],
                               schema_version=2, cohorts=2, total=4, surfaces=2, sampled_residents=2,
                               advanced_actors=3, returned_actors=1, peak_foreground=2,
                               never_selected=[], never_advanced=[2.0], never_returned=[True,2,3],
                               passed=False, cleanup_ok=False, invalid=1, valid=2, trusted_checks=3).items():
            with self.subTest(key=key), self.assertRaises(ValueError):
                validate_coverage_summary(dict(source, **{key: value}))
        failed = summarize_coverage(recording(2, "simultaneous"))
        self.assertEqual(failed["valid"], failed["total"])
        for changes in (dict(passed=True), dict(trusted_checks=2), dict(passed=True, trusted_checks=2)):
            with self.subTest(changes=changes), self.assertRaises(ValueError):
                validate_coverage_summary(dict(failed, **changes))

    def test_inconsistent_actor_progress_and_issue_text(self):
        for changes in (dict(actor=2), dict(surface=129), dict(resident=False), dict(clean=False),
                        dict(visits=0), dict(productive=2), dict(returns=1), dict(valid=False),
                        dict(issue="private-placeholder"), dict(increments=0), dict(progress_ms=0),
                        dict(increments=300_000_001), dict(visits=65_536)):
            saved = summarize_coverage(recording(3))
            saved["actors"][0].update(changes)
            with self.subTest(changes=changes), self.assertRaises(ValueError) as exc:
                validate_coverage_summary(saved)
            self.assertNotIn("private-placeholder", str(exc.exception))
        saved = summarize_coverage(recording(3))
        saved["actors"][1].update(progress_ms=1, increments=1)
        with self.assertRaises(ValueError):
            validate_coverage_summary(saved)

    def test_witnesses_must_fit_foreground_and_bracketed_presence(self):
        source = summarize_coverage(recording(3))
        for changes in (dict(focus_window_ms=[]), dict(focus_window_ms=[3000,3400]),
                        dict(residence_windows_ms=[]), dict(residence_windows_ms=[[2200,3001],[5000,6000]]),
                        dict(residence_windows_ms=[[1000,2000],[4299,6000]]),
                        dict(peak_window_ms=[]), dict(peak_window_ms=[3000,3000]),
                        dict(peak_window_ms=[2999,3200]), dict(peak_window_ms=[4200,4301]),
                        dict(peak_window_ms=[3000,3301]), dict(peak_window_ms=[True,3300]),
                        dict(peak_actors=[True]), dict(peak_actors=[2]), dict(peak_actors=[4]),
                        dict(peak_actors=[1,3], peak_foreground=2), dict(peak_actors=[1,1], peak_foreground=2),
                        dict(peak_actors=[], peak_foreground=0, peak_window_ms=[])):
            with self.subTest(changes=changes), self.assertRaises(ValueError):
                validate_coverage_summary(dict(source, **changes))
        empty = summarize_coverage(recording(visits=[]))
        for key in ("focus_window_ms", "residence_windows_ms", "peak_window_ms"):
            with self.subTest(key=key), self.assertRaises(ValueError):
                validate_coverage_summary(dict(empty, **{key: source[key]}))

    def test_rejects_coordinated_forgery_of_surface_and_overlap_counts(self):
        visits = [turn(1,3000), turn(2,3500), turn(1,4000), turn(2,4500)]
        saved = summarize_coverage(recording(2, "round_robin", visits=visits))
        self.assertTrue(saved["passed"])
        saved["actors"][1]["surface"] = saved["surfaces"] = 2
        with self.assertRaises(ValueError):
            validate_coverage_summary(saved)
        saved = summarize_coverage(recording(2, visits=[turn(1,3000), turn(2,3000)], independent=True))
        saved.update(peak_foreground=1, peak_actors=[1])
        with self.assertRaises(ValueError):
            validate_coverage_summary(saved)


class CoverageReports(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.source = Path(tmp.name) / "observations.json"
        self.out = Path(tmp.name) / "batch"

    def save(self, data):
        self.source.write_text(json.dumps(data), encoding="utf8")
        return self.source

    def test_portable_batch_has_anonymous_per_actor_and_joint_results(self):
        self.save(recording())
        original = self.source.read_bytes()
        with patch("subprocess.Popen", side_effect=AssertionError("Unexpected process")), \
                patch("socket.create_connection", side_effect=AssertionError("Unexpected network")):
            summary = import_coverage(self.source, self.out, expected_sha=BUILD)
        self.assertEqual(self.source.read_bytes(), original)
        self.assertEqual(summary["kind"], "coverage")
        self.assertTrue(summary["passed"])
        self.assertEqual(summary, json.loads((self.out / "fleet-summary.json").read_text()))
        self.assertTrue((self.out / "batch-junit.xml").is_file())
        with self.assertRaises(FileExistsError):
            import_coverage(self.source, self.out)
        moved = self.out.rename(self.out.with_name("moved"))
        source, = open_saved_report(moved / "batch-result.json").values()
        cases = result_steps(source)
        self.assertEqual(len(cases), 17)
        self.assertTrue(all(s.status == "Passed" for s in cases))
        for file in moved.rglob("*"):
            if file.is_file():
                self.assertNotIn(str(self.source.parent), file.read_text(encoding="utf8"))

    def test_actor_success_does_not_mask_a_failed_joint_goal(self):
        summary = import_coverage(self.save(recording(2,"simultaneous")), self.out)
        self.assertEqual((summary["valid"], summary["trusted_checks"]), (2,0))
        self.assertFalse(summary["passed"])
        source, = open_saved_report(self.out / "batch-result.json").values()
        self.assertEqual([s.status for s in result_steps(source)], ["Passed","Passed","Failed"])

    def test_malformed_build_shape_and_untrusted_fields_do_not_publish(self):
        for key in ("root","ticks","visits","clients"):
            doc = recording(2)
            target = doc if key == "root" else doc[key][0]
            target["unexpected"] = "private-placeholder"
            with self.assertRaises(ValueError) as e:
                import_coverage(self.save(doc), self.out)
            self.assertNotIn("private-placeholder", str(e.exception))
        for doc in (dict(recording(),sha256=BUILD[:8]), dict(recording(),goal="login"),
                    dict(recording(),schema="swg-world-v1"), recording(129), recording(0)):
            with self.assertRaises(ValueError):
                import_coverage(self.save(doc), self.out)
        with self.assertRaises(ValueError):
            import_coverage(self.save(recording()), self.out, expected_sha="a"*64)
        self.assertFalse(self.out.exists())

    def test_duplicate_nonfinite_truncated_or_oversized_json_is_refused(self):
        for raw in (b'{"x":1,"x":1}', b'{"x":NaN}', b'{"x":1e900}', b'{', b'[]', b'\xff'):
            self.source.write_bytes(raw)
            with self.assertRaises(ValueError):
                import_coverage(self.source, self.out)
        with patch.object(coverage,"MAX_BYTES",12), self.assertRaises(ValueError):
            import_coverage(self.save(recording()), self.out)
        self.assertFalse(self.out.exists())
