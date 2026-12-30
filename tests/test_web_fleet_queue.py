"""Queue previews exercise no clients, controllers or reservation stores."""
import argparse
from hashlib import sha256
import json
from pathlib import Path
import tempfile
import unittest

from swg_test_studio.web_fleet import cli
from swg_test_studio.web_fleet.dispatch import MAX_ACTORS, MAX_JOBS, preview_queue, read_queue


RUN, SHA = "a" * 32, "b" * 64
PINS = dict(expected_run=RUN, expected_sha=SHA)


def seat(name, surface, *ready, **changes):
    row = dict(role=name, surface=surface, eligible=True, active=None,
               ready=list(ready), blocked=[], finished=[])
    return {**row, **changes}


def snapshot(*rows):
    return dict(schema="swg-queue-v1", run=RUN, sha256=SHA, roles=list(rows))


def with_inputs(*rows):
    return {**snapshot(*rows), "schema": "swg-queue-v2"}


class QueueTest(unittest.TestCase):
    def test_skips_holds_and_preserves_a_late_busy_owner(self):
        data = snapshot(seat("a", 1, 8, blocked=[1], finished=[2]),
                        seat("b", 2, 3, 4, 5), seat("c", 2, 6, active=7, eligible=False),
                        seat("d", 3, blocked=[9]), seat("e", 4, 10, active=11))
        before = json.dumps(data)
        report = preview_queue(data, **PINS)
        self.assertEqual(report["proposals"], [dict(surface=1, role="a", case=8)])
        self.assertEqual(report["refill"], {"a": 2, "d": 3, "e": 1})
        self.assertEqual(report["idle_after_proposals"], 1)
        for field, n in dict(cases=11, ready=5, parked=1, assigned=2, blocked=2, finished=1).items():
            self.assertEqual(report[field], n, field)
        self.assertNotIn("passed", report)
        self.assertEqual(before, json.dumps(data))

    def test_fair_order_and_depth_tiebreak(self):
        rows = [seat("a", 1, 8, 6, 4, finished=[2]), seat("c", 1, 7, 3),
                seat("b", 1, 5, 1), seat("d", 1, 9)]
        for order in (rows, rows[::-1]):
            self.assertEqual(preview_queue(snapshot(*order), **PINS)["proposals"],
                             [dict(role="b", surface=1, case=5)])
        # Simulate the coordinator retiring each pick. The shared input stays busy.
        picked = []
        for _ in range(8):
            choice, = preview_queue(snapshot(*rows), **PINS)["proposals"]
            row = next(r for r in rows if r["role"] == choice["role"])
            self.assertEqual(row["ready"].pop(0), choice["case"])
            row["finished"].append(choice["case"])
            picked.append(choice["case"])
        self.assertEqual(picked, [5, 7, 9, 8, 1, 3, 6, 4])
        self.assertEqual(preview_queue(snapshot(*rows), **PINS)["proposals"], [])

    def test_independent_surfaces_fill_without_replay(self):
        for width in (10, 20, 30, MAX_ACTORS):
            rows = [seat(f"seat-{i}", i, i, width + i, 2 * width + i) for i in range(1, width + 1)]
            report = preview_queue(snapshot(*rows), **PINS)
            self.assertEqual([p["case"] for p in report["proposals"]], list(range(1, width + 1)))
            self.assertEqual(report["refill"], {})
            for row in rows:
                row["active"] = row["ready"].pop(0)
            self.assertEqual(preview_queue(snapshot(*rows), **PINS)["proposals"], [])

    def test_timeout_before_first_input_does_not_cost_a_turn(self):
        rows = [seat("a", 1, 2, 3, 4, finished=[1]),
                seat("b", 1, 9, 8, finished=[5, 6], blocked=[7]),
                seat("c", 2, 10, finished=[11])]
        self.assertEqual([p["case"] for p in preview_queue(snapshot(*rows), **PINS)["proposals"]], [2, 10])
        for row, case in zip(rows, (1, None, 11)):
            row["first_input_case"] = case
        for order in (rows, rows[::-1]):
            report = preview_queue(with_inputs(*order), **PINS)
            self.assertEqual([p["case"] for p in report["proposals"]], [9, 10])
            self.assertEqual(report["cases"], 11)
        rows[1].update(active=9, ready=[8], eligible=False)
        self.assertEqual(preview_queue(with_inputs(*rows), **PINS)["proposals"],
                         [dict(surface=2, role="c", case=10)])
        rows[1].update(active=None, eligible=True, first_input_case=9, finished=[5, 6, 9])
        self.assertEqual([p["case"] for p in preview_queue(with_inputs(*rows), **PINS)["proposals"]], [2, 10])

    def test_first_input_requires_own_finished_case_even_when_parked(self):
        a = seat("a", 1, 2, finished=[1], first_input_case=1)
        b = seat("b", 2, 3, active=4, blocked=[5], finished=[6], eligible=False)
        for bad in [b] + [dict(b, first_input_case=v) for v in (1, 3, 4, 5, 7, 6.0, False, "6", [])]:
            with self.assertRaises(ValueError):
                preview_queue(with_inputs(a, bad), **PINS)
        with self.assertRaises(ValueError):
            preview_queue(snapshot(a), **PINS)

    def test_all_ready_roles_get_input_before_repeats_on_each_shared_surface(self):
        for surfaces, width in ((4, 5), (1, 10)):
            rows = [seat(f"seat-{i}", i // width + 1, 3*i+1, 3*i+2, 3*i+3, first_input_case=None)
                    for i in range(surfaces * width)]
            by_role = {row["role"]: row for row in rows}
            for turn in range(width):
                picks = preview_queue(with_inputs(*rows), **PINS)["proposals"]
                self.assertEqual([p["surface"] for p in picks], list(range(1, surfaces + 1)))
                for pick in picks:
                    row = by_role[pick["role"]]
                    self.assertIsNone(row["first_input_case"])
                    self.assertEqual(row["ready"].pop(0), pick["case"])
                    row["finished"].append(pick["case"])
                    row["first_input_case"] = pick["case"]
            self.assertTrue(all(len(row["ready"]) == 2 for row in rows))

    def test_invalid_state_rejected_as_a_whole(self):
        for bad in (seat("same", 2), seat("b", 1, active=9), seat("b", 2, 3),
                    seat("b", 2, 7, blocked=[7]), seat("b", 2, active=4),
                    seat("b", 2, True), seat("b", 2, 0), seat("b", 2, eligible=1),
                    seat("b", 2, command="private"), seat("b", True), seat("../b", 2),
                    seat("b", 2, blocked="bad"), seat("b", 2, ready=list(range(10, MAX_JOBS + 10)))):
            with self.assertRaises(ValueError):
                preview_queue(snapshot(seat("same", 1, 2, active=3, finished=[4]), bad), **PINS)
        data = snapshot(seat("a", 1, 2))
        for key, wrong in (("run", "0" * 32), ("sha256", "0" * 64), ("roles", []), ("schema", 1)):
            with self.assertRaises(ValueError):
                preview_queue({**data, key: wrong}, **PINS)

    def test_cli_pins_exact_bytes_and_refuses_duplicate_fields(self):
        parser = argparse.ArgumentParser()
        cli.register(parser.add_subparsers())
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "snapshot.json"
            raw = json.dumps(snapshot(seat("a", 1, 4))).encode() + b"\n"
            path.write_bytes(raw)
            args = parser.parse_args(["web-fleet", "queue", str(path),
                                      "--expected-sha", SHA, "--expected-run", RUN])
            reports = []
            self.assertEqual(cli.execute(args, None, reports.append), 0)
            self.assertEqual(reports[0]["snapshot_sha256"], sha256(raw).hexdigest())
            self.assertEqual(path.read_bytes(), raw)
            path.write_bytes(b'{"run":"private",' + raw[1:])
            with self.assertRaises(ValueError) as error:
                read_queue(path, **PINS)
            self.assertNotIn("private", str(error.exception))
