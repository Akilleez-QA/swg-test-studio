"""Synthetic budgets only. No game or browser is required."""
import itertools
import json
import math
import unittest

from swg_test_studio.web_fleet.capacity import estimate_cpu, recommend, summarize_cohort


PLAN = dict(slots=64, cpu_cores=8, available_mib=20480, reserve_mib=4096,
            rss_per_client_mib=1024, cpu_per_client=.8)
COHORT = dict(parallel=10, elapsed_s=25, correct=100, p95_ms=360, failures=0)
INVALID = (False, True, None, "2", [], -1, math.nan, math.inf, -math.inf, 10**400)


class CpuTests(unittest.TestCase):
    def test_integrated_client_time_floor_and_multithreaded_load(self):
        self.assertEqual(estimate_cpu([(9, 6)]), 1.5)
        self.assertEqual(estimate_cpu([(0, 6)]), .05)
        self.assertEqual(estimate_cpu([(2, 1), (3, 4)]), .75)
        self.assertEqual(estimate_cpu([(8, 10), (50, 1), (3, 4)]), .8)

    def test_only_recent_windows_and_prior_control_the_estimate(self):
        samples = [(50, 1)] * 50 + [(8, 10), (3, 4), (2, 4)]
        self.assertEqual(estimate_cpu(iter(samples)), .75)
        self.assertEqual(estimate_cpu(samples, previous=1), .995)
        self.assertEqual(estimate_cpu([(2, 1)], previous=1), 2)
        plan = recommend(**dict(PLAN, cpu_per_client=estimate_cpu(samples, previous=2)))
        self.assertEqual(plan["capacity"], 6)
        self.assertEqual(plan["limiting"], "cpu")

    def test_empty_idle_and_invalid_windows_are_distinct(self):
        with self.assertRaises(ValueError):
            estimate_cpu([], previous=1)
        for sample in [(0, 0), (1e308, 5e-324), (1, 2, 3)]:
            with self.subTest(sample=sample), self.assertRaises(ValueError):
                estimate_cpu([sample])
        for value in INVALID:
            with self.subTest(cpu=value), self.assertRaises(ValueError):
                estimate_cpu([(value, 1)])
            with self.subTest(active=value), self.assertRaises(ValueError):
                estimate_cpu([(1, value)])
            if value is not None:
                with self.subTest(previous=value), self.assertRaises(ValueError):
                    estimate_cpu([(1, 1)], previous=value)


class CapacityTests(unittest.TestCase):
    def test_bounds_inputs_and_replay(self):
        plan = recommend(**PLAN)
        self.assertEqual(plan["bounds"], {"slots": 64, "cpu": 13, "memory": 12})
        self.assertEqual(plan["capacity"], 12)
        self.assertEqual(plan["limiting"], "memory")
        self.assertEqual(plan["bottlenecks"], ["memory"])
        self.assertEqual(plan["inputs"], dict(PLAN, memory_fraction=.75, cpu_headroom=1.25))
        saved = json.loads(json.dumps(plan, allow_nan=False))
        self.assertEqual(recommend(**saved["inputs"]), saved)

    def test_each_limit_can_reduce_admission_to_zero(self):
        for field, value, cause in (
            ("slots", 0, "slots"), ("cpu_cores", 0, "cpu"),
            ("cpu_per_client", 10.01, "cpu"), ("available_mib", 0, "memory"),
            ("reserve_mib", 20480, "memory"), ("reserve_mib", 20481, "memory"),
            ("rss_per_client_mib", 12289, "memory"),
        ):
            with self.subTest(field=field, value=value):
                plan = recommend(**{**PLAN, field: value})
                self.assertEqual(plan["capacity"], 0)
                self.assertEqual(plan["limiting"], cause)

    def test_thresholds_and_ties(self):
        plan = recommend(**dict(PLAN, slots=1, cpu_per_client=10, rss_per_client_mib=12288))
        self.assertEqual(plan["capacity"], 1)
        self.assertEqual(plan["bottlenecks"], ["slots", "cpu", "memory"])
        self.assertEqual(plan["limiting"], "slots")
        plan = recommend(**dict(PLAN, slots=2))
        self.assertEqual(plan["capacity"], 2)
        self.assertEqual(plan["limiting"], "slots")
        plan = recommend(**dict(PLAN, cpu_headroom=1, memory_fraction=1))
        self.assertEqual(plan["capacity"], 10)
        self.assertEqual(plan["limiting"], "cpu")
        self.assertEqual(plan["bounds"]["memory"], 16)

    def test_decimal_rounding_does_not_add_or_drop_a_client(self):
        # 0.14 / 0.01 rounds above 14 and 0.3 / 0.1 below 3 in binary.
        plan = recommend(slots=128, cpu_cores=.14, available_mib=.4, reserve_mib=.1,
                         rss_per_client_mib=.1, cpu_per_client=.01, cpu_headroom=1,
                         memory_fraction=1)
        self.assertEqual(plan["bounds"], {"slots": 128, "cpu": 14, "memory": 3})

    def test_nonfinite_numbers_booleans_and_invalid_domains_rejected(self):
        for field in (*PLAN, "cpu_headroom", "memory_fraction"):
            for value in INVALID:
                with self.subTest(field=field, value=value), self.assertRaisesRegex(ValueError, field):
                    recommend(**{**PLAN, field: value})
        for field in ("rss_per_client_mib", "cpu_per_client", "cpu_headroom", "memory_fraction"):
            with self.subTest(field=field), self.assertRaisesRegex(ValueError, field):
                recommend(**{**PLAN, field: 0})
        for field, value in (("slots", 1.0), ("slots", 2**63), ("memory_fraction", 1.000001)):
            with self.subTest(field=field), self.assertRaisesRegex(ValueError, field):
                recommend(**{**PLAN, field: value})

    def test_capacity_respects_three_bounds_across_a_budget_grid(self):
        # .75 and 1.25 are exact binary fractions for these integer inputs.
        for slots, cores, available, reserve, rss, usage in itertools.product(
                (0, 2, 128, 4096), (0, 4, 32), (0, 1000, 524288), (0, 512), (1, 16), (1, 8)):
            plan = recommend(slots=slots, cpu_cores=cores, available_mib=available,
                             reserve_mib=reserve, rss_per_client_mib=rss, cpu_per_client=usage)
            cpu_ratio = 1.25 * cores / usage
            width = plan["capacity"]
            self.assertIs(type(width), int)
            self.assertGreaterEqual(width, 0)
            self.assertLessEqual(width, slots)
            self.assertLessEqual(width * rss, max(0, available - reserve) * .75)
            self.assertLessEqual(width, math.ceil(cpu_ratio) if cpu_ratio >= 1 else 0)
            self.assertEqual(width, plan["bounds"][plan["limiting"]])

    def test_extreme_finite_inputs_have_no_intermediate_overflow(self):
        plan = recommend(**dict(PLAN, cpu_cores=1e308, cpu_headroom=2,
                                cpu_per_client=5e-324, rss_per_client_mib=5e-324))
        self.assertEqual(plan["capacity"], PLAN["slots"])
        json.dumps(plan, allow_nan=False)


class CohortTests(unittest.TestCase):
    def test_rate_counts_correct_cases_and_uses_wall_time(self):
        row = summarize_cohort(**COHORT)
        self.assertEqual(row, dict(COHORT, eligible=True, missing=0, correct_per_second=4))
        wider = summarize_cohort(**dict(COHORT, parallel=20, elapsed_s=40))
        self.assertGreater(row["correct_per_second"], wider["correct_per_second"])
        self.assertEqual(wider["p95_ms"], 360)

    def test_dirty_or_incomplete_observations_cannot_qualify(self):
        for change in (dict(missing=2), dict(failures=1), dict(correct=0), dict(p95_ms=None)):
            with self.subTest(change=change):
                row = summarize_cohort(**{**COHORT, **change})
                self.assertFalse(row["eligible"])
                self.assertEqual(row["correct_per_second"], row["correct"] / 25)
                self.assertTrue(change.items() <= row.items())

    def test_invalid_observations_rejected(self):
        for field in (*COHORT, "missing"):
            for value in INVALID:
                if field == "p95_ms" and value is None:
                    continue
                with self.subTest(field=field, value=value), self.assertRaisesRegex(ValueError, field):
                    summarize_cohort(**{**COHORT, field: value})
        for field, value in (("parallel", 0), ("elapsed_s", 0), ("elapsed_s", 5e-324),
                             ("correct", 1.5), ("failures", 0.2), ("missing", 1.0)):
            with self.subTest(field=field), self.assertRaisesRegex(ValueError, field):
                summarize_cohort(**{**COHORT, field: value})
