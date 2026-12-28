"""Pure comparisons of generated receipts. These are not client benchmarks."""
import json
import math
from pathlib import Path
import shutil
import tempfile
import unittest

from swg_test_studio.results import REPORT_LIMIT
from swg_test_studio.web_fleet.tuning import compare


class ComparisonTests(unittest.TestCase):
    def setUp(self):
        scratch = tempfile.TemporaryDirectory()
        self.addCleanup(scratch.cleanup)
        self.root = Path(scratch.name)
        self.number = 0

    def report(self, width=2, *, omit=(), **changes):
        self.number += 1
        path = self.root / str(self.number) / "fleet-summary.json"
        row = dict(schema_version=1, run_id=f"{self.number:032x}", kind="login",
                   wasm_sha256="3" * 64, workers=["zone_a"], planned_waves=1,
                   hold_s=10, stagger_ms=0, timeout_s=120, parallel_ceiling=width,
                   total=width, peak_clients=width, valid=width, passed=True,
                   cleanup_ok=True, elapsed_s=20, p95_start_ms=500)
        row.update(changes)
        for field in omit:
            del row[field]
        path.parent.mkdir()
        path.write_text(json.dumps(row), encoding="utf-8")
        return path

    def pair(self, width=2, **changes):
        return [self.report(width, **changes), self.report(width, **changes)]

    def test_verified_per_minute_pools_wall_time_and_keeps_the_narrower_tie(self):
        # Width two gives 60 * 4 / 60, tying width three. Averaging the
        # two single-run rates would have returned 4.5 per minute instead.
        runs = self.pair(3, elapsed_s=45) + [self.report(elapsed_s=20),
                                          self.report(elapsed_s=40)]
        result = compare(runs, p95_ms=500)
        self.assertEqual(result["widths"][0]["verified_per_minute"], 4)
        self.assertEqual([r["width"] for r in result["widths"]], [2, 3])
        self.assertEqual(result["peak_width"], 2)
        self.assertEqual(result["recommended_width"], 2)
        self.assertIsNone(result["stop_width"])
        self.assertEqual(result, compare(list(reversed(runs)), p95_ms=500))
        self.assertEqual(result, compare([r.parent for r in runs], p95_ms=500))

    def test_narrowest_sustained_95_percent_is_inclusive(self):
        result = compare(self.pair(4, elapsed_s=22.8) + self.pair(2, elapsed_s=12), p95_ms=500)
        self.assertEqual(result["peak_width"], 4)
        self.assertEqual(result["recommended_width"], 2)
        self.assertEqual(result["near_peak_fraction"], .95)
        below = compare(self.pair(4, elapsed_s=22.7999) + self.pair(2, elapsed_s=12), p95_ms=500)
        self.assertEqual(below["recommended_width"], 4)

    def test_latency_is_bounded_per_attempt_not_averaged_across_attempts(self):
        paths = (self.pair(8) + self.pair(2) + self.pair(4, p95_start_ms=20)
                 + [self.report(4, p95_start_ms=500.001)])
        result = compare(paths, p95_ms=500)
        self.assertEqual(result["stop_width"], 4)
        self.assertEqual(result["peak_width"], 2)
        self.assertEqual(result["recommended_width"], 2)
        first, blocked, higher = result["widths"]
        self.assertTrue(first["eligible"])
        self.assertEqual(blocked["worst_p95_start_ms"], 500.001)
        self.assertEqual(blocked["reasons"], ["startup_budget_exceeded"])
        self.assertEqual(higher["reasons"], ["above_stop_width"])
        self.assertIsNone(higher["verified_per_minute"])

    def test_preserves_failures_and_incomplete_holds(self):
        for reason, changes in (
            ("cleanup_unconfirmed", {"cleanup_ok": False}),
            ("incomplete_verdicts", {"valid": 1}),
            ("incomplete_overlap", {"peak_clients": 1}),
            ("startup_p95_missing", {"p95_start_ms": None}),
            ("run_failed_or_unconfirmed", {"passed": False}),
            ("run_failed_or_unconfirmed", {"interrupted": True}),
            ("elapsed_time_incomplete", {"elapsed_s": 9.9}),
            ("inconsistent_startup_time", {"p95_start_ms": 10001}),
        ):
            with self.subTest(changes=changes):
                result = compare(self.pair() + self.pair(3) + [self.report(**changes)], p95_ms=15000)
                self.assertEqual(result["stop_width"], 2)
                self.assertIsNone(result["recommended_width"])
                self.assertIsNone(result["peak_width"])
                self.assertIn(reason, result["widths"][0]["reasons"])
                self.assertEqual(result["widths"][1]["reasons"], ["above_stop_width"])

    def test_missing_evidence_makes_the_width_a_stop(self):
        for key in ("valid", "peak_clients", "passed", "p95_start_ms", "elapsed_s", "cleanup_ok"):
            with self.subTest(field=key):
                result = compare(self.pair(4) + [self.report(1, omit=(key,))], p95_ms=1000)
                self.assertEqual(result["stop_width"], 1)
                self.assertIsNone(result["recommended_width"])
                self.assertIn("insufficient_repeats", result["widths"][0]["reasons"])

    def test_repeats_are_counted_for_each_width_independently(self):
        paths = self.pair(8) + [self.report(2)] + self.pair(5) + [self.report(5)]
        result = compare(paths, p95_ms=1000, minimum_repeats=3)
        self.assertEqual(result["recommended_width"], 5)
        self.assertIsNone(result["stop_width"])
        self.assertEqual([r["runs"] for r in result["widths"]], [1, 3, 2])
        self.assertEqual(result["widths"][-1]["reasons"], ["insufficient_repeats"])
        self.assertIsNone(compare([paths[0]], p95_ms=1000)["recommended_width"])

    def test_same_report_or_duplicate_run_id_is_rejected_across_all_widths(self):
        first = self.report()
        copy = self.report()
        shutil.copyfile(first, copy)
        different = self.report(8, run_id=f"{1:032x}")
        for other in (first, first.parent, copy, different):
            with self.subTest(path=other), self.assertRaisesRegex(ValueError, "Duplicate run_id"):
                compare([first, other], p95_ms=500)

    def test_full_width_range_uses_only_measured_rates_below_the_stop(self):
        # A single missed budget at 101 keeps even passing widths 102–128
        # out of contention. The near-peak cutoff is exactly 95 here.
        paths = []
        for width in range(128, 0, -1):
            paths.extend(self.pair(width, p95_start_ms=501 if width == 101 else 500))
        result = compare(paths, p95_ms=500)
        self.assertEqual(result["runs"], 256)
        self.assertEqual(result["recommended_width"], 95)
        self.assertEqual(result["peak_width"], 100)
        self.assertEqual(result["stop_width"], 101)
        self.assertEqual([r["width"] for r in result["widths"] if r["eligible"]],
                         list(range(1, 101)))

    def test_only_one_worker_mode_build_and_timing_profile_at_a_time(self):
        baseline = self.report()
        for key, new in (("kind", "multi"), ("workers", ["zone_b"]), ("hold_s", 12),
                         ("wasm_sha256", "0" * 64), ("stagger_ms", 50), ("timeout_s", 140)):
            with self.subTest(key=key), self.assertRaisesRegex(ValueError, "different settings"):
                compare([baseline, self.report(**{key: new})], p95_ms=500)
        for change in (dict(kind="simulation"), dict(kind="import"), dict(kind="world-input"),
                       dict(workers=["zone_a", "zone_b"]), dict(workers=[]),
                       dict(workers="zone_a"), dict(planned_waves=2), dict(parallel_ceiling=3),
                       dict(timeout_s=11, stagger_ms=1000)):
            with self.subTest(change=change), self.assertRaises(ValueError):
                compare(self.pair(**change), p95_ms=500)

    def test_untrusted_fields_are_ignored_and_not_copied_to_the_result(self):
        private = "private console detail"
        paths = self.pair(kind="multi", log=private)
        before = [p.read_bytes() for p in paths]
        result = compare(paths, p95_ms=1000)
        self.assertEqual(result["kind"], "multi")
        self.assertEqual(result["recommended_width"], 2)
        payload = json.dumps(result, allow_nan=False)
        self.assertNotIn(private, payload)
        self.assertNotIn(f"{1:032x}", payload)
        self.assertNotIn(str(self.root), payload)
        self.assertEqual([p.read_bytes() for p in paths], before)
        self.assertEqual(len(list(self.root.rglob("*"))), 4)

    def test_rejects_wrong_types_nonfinite_metrics_and_invalid_bounds(self):
        for key, bad in (
            ("total", True), ("total", 129), ("valid", 3), ("peak_clients", 2.0),
            ("cleanup_ok", 1), ("passed", "true"), ("planned_waves", True),
            ("run_id", ""), ("run_id", "a/b"), ("wasm_sha256", "1" * 63),
            ("workers", ["test-zone"]), ("schema_version", True),
            ("elapsed_s", -1), ("elapsed_s", 10**400), ("elapsed_s", math.nan),
            ("p95_start_ms", math.inf), ("p95_start_ms", True),
        ):
            with self.subTest(field=key, bad=bad), self.assertRaises(ValueError):
                compare([self.report(**{key: bad})], p95_ms=500)
        paths = self.pair()
        for budget in (math.nan, math.inf, 10**400, "500", [], 0, -1, True):
            with self.subTest(budget=budget), self.assertRaises(ValueError):
                compare(paths, p95_ms=budget)
        for repeats in (1, 0, 2.0, True, -1):
            with self.subTest(repeats=repeats), self.assertRaises(ValueError):
                compare(paths, p95_ms=500, minimum_repeats=repeats)

    def test_bounded_unambiguous_documents_and_local_files_only(self):
        file = self.report()
        for content in (b"[]", b'{"kind":"login","kind":"multi"}', b'\xff',
                        b"[" * 2000 + b"]" * 2000, b" " * (REPORT_LIMIT + 1)):
            file.write_bytes(content)
            with self.assertRaises(ValueError):
                compare([file], p95_ms=500)
        linked = self.root / "linked"
        try:
            linked.symlink_to(file.parent, target_is_directory=True)
        except OSError:
            self.skipTest("Directory links unavailable")
        for paths in ([], [linked], [self.root / "batch-result.json"], [self.root]):
            with self.subTest(paths=paths), self.assertRaises(ValueError):
                compare(paths, p95_ms=500)


if __name__ == "__main__":
    unittest.main()
