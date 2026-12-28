"""Synthetic evidence only. Run with python3 -B -m unittest test_release_trace."""

from copy import deepcopy
from itertools import permutations
import unittest

from swg_test_studio.release_trace import released


def fixture(attempt="try-1"):
    binding = dict(alias="slot-a", attempt=attempt, actor="actor-1", authority="game-1")
    kinds = ("session_in", "pending", "session_out", "persisted", "released")
    rows = [dict(binding, kind=kind, seq=i * 3) for i, kind in enumerate(kinds)]
    rows[-1].update(complete=True, unload_originated=True, client_clear=True,
                    world_clear=True, pending_clear=True, transfer=False, reconnect=False)
    return rows


class ReleaseTraceTests(unittest.TestCase):
    def test_one_attempt_noncontiguous_source_order_and_no_mutation(self):
        rows = fixture()
        rows[-1]["seq"] = 2**63 - 1
        original = deepcopy(rows)
        self.assertIs(released(rows), True)
        self.assertIs(released(rows), True)
        self.assertEqual(rows, original)

    def test_reuse_requires_separate_complete_lifecycles(self):
        first, second = fixture(), fixture("try-2")
        for row in second:
            row["seq"] += 20
        self.assertIs(released(first), True)
        self.assertIs(released(second), True)
        self.assertIs(released(first + second), False)
        self.assertIs(released(first[:-1] + second[-1:]), False)

    def test_all_wrong_stage_orders_even_with_increasing_sequence(self):
        for order in permutations(range(5)):
            if order == tuple(range(5)):
                continue
            rows = fixture()
            shuffled = [dict(rows[i], seq=n) for n, i in enumerate(order)]
            self.assertIs(released(shuffled), False, order)

    def test_missing_duplicate_unknown_and_interrupted(self):
        rows = fixture()
        for i in range(5):
            self.assertIs(released(rows[:i] + rows[i + 1:]), False)
            self.assertIs(released(rows[:i + 1] + rows[i:]), False)
            for kind in ("transfer", "reconnect", "session_in", "forwarded", None, []):
                fault = dict(rows[i], kind=kind)
                if kind != rows[i]["kind"]:
                    self.assertIs(released(rows[:i] + [fault] + rows[i + 1:]), False)
                self.assertIs(released(rows[:i] + [fault] + rows[i:]), False)
        self.assertIs(released(rows + [dict(rows[0], seq=20)]), False)

    def test_no_missing_or_extra_field_at_any_position(self):
        for i, event in enumerate(fixture()):
            for key in event:
                rows = fixture()
                del rows[i][key]
                self.assertIs(released(rows), False, (i, key))
            rows = fixture()
            rows[i]["unrecognized"] = False
            self.assertIs(released(rows), False)
            rows = fixture()
            rows[i][b"kind"] = rows[i].pop("kind")
            self.assertIs(released(rows), False)

    def test_any_binding_change_or_invalid_uniform_binding(self):
        for key in ("alias", "attempt", "actor", "authority"):
            for i in range(5):
                rows = fixture()
                rows[i][key] = "other"
                self.assertIs(released(rows), False, (i, key))
            for value in (0, True, [], None, "", " ", "b x", "x\n", "ä", "../x", "a" * 129):
                rows = fixture()
                for row in rows:
                    row[key] = value
                self.assertIs(released(rows), False, key)

    def test_each_clearance_and_full_window_check_is_explicit(self):
        for key in ("complete", "unload_originated", "client_clear", "world_clear",
                    "pending_clear", "transfer", "reconnect"):
            for bad in (not fixture()[-1][key], 0, 1, None, "true", "false", []):
                rows = fixture()
                rows[-1][key] = bad
                self.assertIs(released(rows), False, key)

    def test_no_equal_reversed_or_ambiguous_order(self):
        for i in range(5):
            for value in (-1, 2**63, True, False, 0.5, float("nan"), "7", None):
                rows = fixture()
                rows[i]["seq"] = value
                self.assertIs(released(rows), False)
            if i:
                for offset in (-1, 0):
                    rows = fixture()
                    rows[i]["seq"] = rows[i - 1]["seq"] + offset
                    self.assertIs(released(rows), False)

    def test_malformed_containers_and_records(self):
        for bad in (None, {}, 1, "abcde", [], tuple(fixture()), iter(fixture())):
            self.assertIs(released(bad), False)
        for bad in (None, [], "abcde", 0, True, object()):
            rows = fixture()
            rows[2] = bad
            self.assertIs(released(rows), False)


if __name__ == "__main__":
    unittest.main()
