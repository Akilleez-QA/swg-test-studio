"""Synthetic fixtures only. No game data, sessions, clocks or file access."""

from copy import deepcopy
import unittest

from swg_test_studio.pair_trace import correlate


def fixture():
    """A synthetic one-shot bridge with two different synchronization stamps."""
    common = dict(build="a" * 64, attempt="test-batch", impact="bolt-1",
                  source="hull-A", defender="ground-B", weapon_index=0,
                  projectile_index=12)
    shot = dict(shooter="pilot-A", component_crc=123456, fire_stamp=987)
    relay = dict(ship_id=17, relay_stamp=4567)
    fire = dict(common, **shot, kind="manual_fire", at_us=100000, uncertainty_us=500)
    receive = dict(common, **relay, kind="received", at_us=180000, uncertainty_us=750)
    contact = dict(common, **shot, **relay, kind="impact", at_us=800000,
                   uncertainty_us=1000, matches=1, window_us=3000000)
    return [fire], [receive], contact


class PairTraceTests(unittest.TestCase):
    def test_unique_correlated_different_stamps_and_no_mutation(self):
        rows = fixture()
        before = deepcopy(rows)
        self.assertIs(correlate(*rows), True)
        self.assertEqual(rows, before)

    def test_late_receipt_is_independent_of_contact_time(self):
        pilot, target, impact = fixture()
        target[0]["at_us"] = 900000
        self.assertIs(correlate(pilot, target, impact), True)

    def test_reject_swapped_duplicate_or_missing_observers_and_impacts(self):
        p, t, i = fixture()
        for args in ((t, p, i), (p, p, i), ([], t, i), (p, [], i),
                     (p + p, t, i), (p, t + t, i), (p, t, [i]), (p, t, [i, i]),
                     (p[0], t, i), (p, tuple(t), i), (p, t, None),
                     (p, [None], i), (None, t, i)):
            self.assertIs(correlate(*args), False)

    def test_no_shared_identifier_can_be_replaced_by_timing(self):
        changes = dict(build="b" * 64, attempt="other", impact="bolt-2",
                       shooter="other-pilot", source="other-hull", defender="other-target",
                       weapon_index=1, projectile_index=13, component_crc=654321,
                       fire_stamp=4567, ship_id=18, relay_stamp=987)
        for key, new in changes.items():
            for position in range(3):
                p, t, i = fixture()
                row = (p[0], t[0], i)[position]
                if key in row:
                    row[key] = new
                    self.assertIs(correlate(p, t, i), False, key)

    def test_hp_vectors_or_packet_alone_cannot_supply_a_bridge(self):
        p, t, i = fixture()
        self.assertIs(correlate(p, t, {"kind": "hp", "at_us": 800000}), False)
        self.assertIs(correlate(p, t, dict(i, kind="received")), False)
        for count in (0, 2, True, 1.0, None):
            self.assertIs(correlate(p, t, dict(i, matches=count)), False)

    def test_missing_extra_and_untyped_fields(self):
        for pos in range(3):
            p, t, i = fixture()
            row = (p[0], t[0], i)[pos]
            for key in tuple(row):
                value = row.pop(key)
                self.assertIs(correlate(p, t, i), False, key)
                for bad in (None, True, False, {}, [], float("nan")):
                    row[key] = bad
                    self.assertIs(correlate(p, t, i), False, key)
                row[key] = value
            row["extra"] = 1
            self.assertIs(correlate(p, t, i), False)

    def test_invalid_values_even_when_all_rows_agree(self):
        for key, bad in (
            ("build", ["0" * 64, "a" * 63, "G" * 64]),
            ("attempt", ["", "same\n", "x" * 65]),
            ("impact", ["", "not an alias"]),
            ("source", ["ground-B", "pilot-A"]),
            ("shooter", ["ground-B", "hull-A"]),
            ("defender", ["", " "]),
            ("weapon_index", [-1, 100, 0.0]),
            ("projectile_index", [-1, 128]),
            ("component_crc", [0, 2**32]),
            ("fire_stamp", [-1, 2**32]),
            ("ship_id", [-1, 4096]),
            ("relay_stamp", [-1, 2**32]),
            ("at_us", [-1, 4000001]),
            ("uncertainty_us", [-1, 4000001]),
            ("window_us", [0, 4000001]),
        ):
            for value in bad:
                p, t, i = fixture()
                for row in (p[0], t[0], i):
                    if key in row:
                        row[key] = value
                self.assertIs(correlate(p, t, i), False, key)

    def test_legal_zero_and_wrap_values_are_compared_as_identifiers(self):
        p, t, i = fixture()
        p[0]["fire_stamp"] = i["fire_stamp"] = 2**32 - 1
        t[0]["relay_stamp"] = i["relay_stamp"] = 0
        t[0]["ship_id"] = i["ship_id"] = 0
        self.assertIs(correlate(p, t, i), True)

    def test_strict_order_for_entire_uncertainty_interval(self):
        for pos in (1, 2):
            p, t, i = fixture()
            row = (p[0], t[0], i)[pos]
            for lower in (90000, 100499, 100500, 100501):
                row["at_us"] = lower + row["uncertainty_us"]
                self.assertIs(correlate(p, t, i), lower > 100500)

    def test_all_intervals_inside_capture_including_edges(self):
        p, t, i = fixture()
        p[0]["at_us"] = p[0]["uncertainty_us"]
        i["window_us"] = i["at_us"] + i["uncertainty_us"]
        self.assertIs(correlate(p, t, i), True)
        p[0]["at_us"] -= 1
        self.assertIs(correlate(p, t, i), False)
        p[0]["at_us"] += 1
        i["window_us"] -= 1
        self.assertIs(correlate(p, t, i), False)
        i["window_us"] += 1
        t[0]["at_us"] = i["window_us"]
        self.assertIs(correlate(p, t, i), False)


if __name__ == "__main__":
    unittest.main()
