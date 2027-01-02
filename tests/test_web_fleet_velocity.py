"""Unit tests for web_fleet.velocity and the `web-fleet velocity` CLI subcommand."""
from contextlib import redirect_stdout
import io
import json
from pathlib import Path
import tempfile
import unittest

from swg_test_studio import cli
from swg_test_studio.web_fleet.velocity import (
    classify_ticket,
    evaluate_recycle_policy,
    get_recycle_policies,
    partition_fleet_queue,
    summarize_operator_profile,
)


class TestWebFleetVelocity(unittest.TestCase):
    def test_classify_and_partition_separates_tiers_without_leaks(self):
        items = [
            {"key": "T-1", "epic": "E-1", "summary": "Verify static item furniture painting examine"},
            {"key": "T-2", "epic": "E-1", "summary": "Verify static item statue trophy appearance"},
            {"key": "T-3", "epic": "E-2", "summary": "Verify Expertise window tooltip text"},
            {"key": "T-4", "epic": "E-2", "summary": "Verify slash command /map UI message"},
            {"key": "T-5", "epic": "E-3", "summary": "Verify vendor terminal catalog greeting"},
            {"key": "T-6", "epic": "E-4", "summary": "Apply four guild squad PvP rank and cloning rules"},
            {"key": "T-7", "epic": "E-4", "summary": "Require 20 fatigue ticks followed by turn-in"},
            {"key": "T-8", "epic": "E-5", "summary": "Fishing pole chum bait catch rate test"},
            {"key": "T-9", "epic": "E-6", "summary": "Already verified", "audit_state": "closed_done"},
            {"key": "T-10", "epic": "E-6", "summary": "Already done", "status": "Done"},
            {"key": "T-11", "epic": "E-7", "summary": "Verify static item lamp decor"},
            {"key": "T-11", "epic": "E-7", "summary": "Duplicate copy of T-11"},
        ]
        self.assertEqual(classify_ticket(items[0])[0], "TIER1")
        self.assertEqual(classify_ticket(items[5])[0], "TIER2")
        self.assertEqual(classify_ticket(items[0], deferred_keys={"T-1"})[0], "DEFERRED")

        report = partition_fleet_queue(
            items,
            rigs=("a", "b", "c"),
            tier2_rigs=("b",),
            deferred_keys={"T-11"},
            cluster_size=4,
        )
        self.assertEqual(report["schema"], "swg-fleet-queue-partition-v1")
        self.assertEqual(report["skipped_closed"], 2)
        self.assertEqual(report["duplicates"], 0)
        self.assertEqual(report["total_items"], 9)
        self.assertEqual(report["unique_items"], 9)
        self.assertEqual(
            report["tier_counts"],
            {"TIER1": 5, "TIER2": 3, "DEFERRED": 1},
        )
        # Specialist rig B gets zero Tier-1 items and zero fast clusters.
        self.assertEqual(report["fast_clusters"]["b"], [])
        self.assertTrue(all(x["tier"] != "TIER1" for x in report["queues"]["b"]))
        # Zero Tier-2 or deferred items ever leak into fast_clusters.
        t2_or_def = {"T-6", "T-7", "T-8", "T-11"}
        for clusters in report["fast_clusters"].values():
            for cluster in clusters:
                self.assertEqual(cluster["tier"], "TIER1")
                self.assertTrue(t2_or_def.isdisjoint(cluster["keys"]))
        # Deferred item lands strictly at the tail of its assigned rig queue.
        def_positions = [
            (r, idx, len(q))
            for r, q in report["queues"].items()
            for idx, item in enumerate(q)
            if item["key"] == "T-11"
        ]
        self.assertEqual(len(def_positions), 1)
        _rig, idx, length = def_positions[0]
        self.assertEqual(idx, length - 1)

    def test_evaluate_recycle_policy_operator_and_coordinator(self):
        policies = get_recycle_policies()
        self.assertEqual(policies["coordinator"]["watchdog_interval_seconds"], 900)
        self.assertEqual(policies["operator"]["max_batches"], 5)

        ops = evaluate_recycle_policy(
            [
                {"id": "op-ok", "steps": 12, "max_tokens": 18000, "idle_seconds": 30, "completed_batches": 2},
                {"id": "op-quota", "steps": 20, "max_tokens": 22000, "idle_seconds": 10, "completed_batches": 5},
                {"id": "op-steps", "steps": 35, "max_tokens": 25000, "idle_seconds": 10, "completed_batches": 1},
                {"id": "op-stall", "steps": 10, "max_tokens": 15000, "idle_seconds": 210, "completed_batches": 1},
            ],
            role="operator",
        )
        self.assertTrue(ops["recycle_needed"])
        self.assertEqual([x["id"] for x in ops["healthy"]], ["op-ok"])
        due_reasons = {x["id"]: x["reasons"] for x in ops["due"]}
        self.assertEqual(due_reasons["op-quota"], ["work_quota"])
        self.assertEqual(due_reasons["op-steps"], ["steps_limit"])
        self.assertEqual(due_reasons["op-stall"], ["stall_timeout"])

        coords = evaluate_recycle_policy(
            [
                {"id": "c-ok", "steps": 80, "max_tokens": 30000, "idle_seconds": 20, "resolved_count": 4},
                {"id": "c-tok", "steps": 100, "max_tokens": 85000, "idle_seconds": 15, "resolved_count": 3},
                {"id": "c-self", "steps": 50, "max_tokens": 20000, "idle_seconds": 5, "resolved_count": 15, "ready_for_recycle": True},
                {"id": "c-steps", "steps": 160, "max_tokens": 40000, "idle_seconds": 400, "resolved_count": 2},
            ],
            role="coordinator",
        )
        self.assertTrue(coords["recycle_needed"])
        c_reasons = {x["id"]: x["reasons"] for x in coords["due"]}
        self.assertEqual(c_reasons["c-tok"], ["tokens_limit"])
        self.assertEqual(c_reasons["c-self"], ["self_signal", "work_quota"])
        self.assertEqual(c_reasons["c-steps"], ["steps_limit", "stall_timeout"])

    def test_summarize_operator_profile_flags_bottlenecks(self):
        slow = summarize_operator_profile(
            [
                {"wall_s": 856, "llm_s": 120, "tool_calls": 27, "image_reads": 21, "resolved_tickets": 0},
                {"wall_s": 480, "llm_s": 75, "tool_calls": 18, "image_reads": 14, "resolved_tickets": 1},
            ]
        )
        self.assertEqual(slow["schema"], "swg-operator-profile-v1")
        self.assertGreater(slow["tool_share"], 0.8)
        self.assertEqual(slow["images_per_resolved"], 35.0)
        self.assertIn("uncapped_operator_slog", slow["bottlenecks"])
        self.assertIn("image_read_ping_pong", slow["bottlenecks"])
        self.assertIn("low_yield_queue", slow["bottlenecks"])
        self.assertNotIn("llm_context_bloat", slow["bottlenecks"])

        fast = summarize_operator_profile(
            [
                {"wall_s": 90, "llm_s": 18, "tool_calls": 4, "image_reads": 2, "resolved_tickets": 3},
                {"wall_s": 100, "llm_s": 20, "tool_calls": 5, "image_reads": 2, "resolved_tickets": 2},
            ]
        )
        self.assertEqual(fast["bottlenecks"], [])
        self.assertEqual(fast["images_per_resolved"], 0.8)
        self.assertGreater(fast["cards_per_hour"], 90.0)

    def test_cli_velocity_subcommands(self):
        with tempfile.TemporaryDirectory() as tmp:
            tpath = Path(tmp)
            # --policy
            buf = io.StringIO()
            with redirect_stdout(buf):
                rc = cli.main(["--workspace", tmp, "web-fleet", "velocity", "--policy"])
            self.assertEqual(rc, 0)
            self.assertEqual(json.loads(buf.getvalue())["schema"], "swg-recycle-policy-v1")

            # --check-recycle (triggers exit code 1 when due)
            sess_file = tpath / "sessions.json"
            sess_file.write_text(
                json.dumps([{"id": "op-1", "steps": 40, "max_tokens": 10000, "idle_seconds": 10, "completed_batches": 1}]),
                encoding="utf-8",
            )
            buf = io.StringIO()
            with redirect_stdout(buf):
                rc = cli.main(
                    ["--workspace", tmp, "web-fleet", "velocity", "--check-recycle", str(sess_file), "--role", "operator"]
                )
            self.assertEqual(rc, 1)
            self.assertTrue(json.loads(buf.getvalue())["recycle_needed"])

            # --partition
            backlog = tpath / "backlog.json"
            backlog.write_text(
                json.dumps([
                    {"key": "A-1", "summary": "Verify static item plaque examine"},
                    {"key": "A-2", "summary": "PvP guild war squad cloning test"},
                ]),
                encoding="utf-8",
            )
            deferred = tpath / "deferred.jsonl"
            deferred.write_text("", encoding="utf-8")
            buf = io.StringIO()
            with redirect_stdout(buf):
                rc = cli.main(
                    [
                        "--workspace", tmp, "web-fleet", "velocity",
                        "--partition", str(backlog),
                        "--rigs", "a,b",
                        "--tier2-rigs", "b",
                        "--deferred", str(deferred),
                    ]
                )
            self.assertEqual(rc, 0)
            part = json.loads(buf.getvalue())
            self.assertEqual(part["duplicates"], 0)
            self.assertEqual(part["tier_counts"]["TIER1"], 1)
            self.assertEqual(part["tier_counts"]["TIER2"], 1)

            # --profile
            passes = tpath / "passes.json"
            passes.write_text(
                json.dumps([{"wall_s": 90, "llm_s": 15, "tool_calls": 4, "image_reads": 2, "resolved_tickets": 2}]),
                encoding="utf-8",
            )
            buf = io.StringIO()
            with redirect_stdout(buf):
                rc = cli.main(["--workspace", tmp, "web-fleet", "velocity", "--profile", str(passes)])
            self.assertEqual(rc, 0)
            self.assertEqual(json.loads(buf.getvalue())["bottlenecks"], [])


if __name__ == "__main__":
    unittest.main()