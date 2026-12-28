"""Synthetic normalized examples only. Nothing here establishes a live hit."""

from copy import deepcopy
import math
import unittest

from swg_test_studio.contact import assess


def fixture(active=False):
    """A fabricated one-shot receipt scoped to the published trial hash."""
    hit = dict(impact="event-1", source="hull-A", defender="actor-B")
    stage = dict(hit, pid=17, authoritative=True)
    return dict(
        hit, attempt="synthetic-1", handoff=False,
        weapon_index=0, projectile_index=12,
        build="c3e7cd45e1897b371e832bf8f65c10f2b0fb298858ec1b17a05539e47a325b08",
        callback=dict(stage, order=1, count=1, shooter="actor-A", weapon_index=0,
                      manual=True, eligible=True, distance_m=500.0, raw=13,
                      blocked=3, accepted=10),
        queue=dict(stage, order=2, count=1, entry="entry-1", weapon_id=0,
                   health_delta=-10),
        drain=dict(stage, order=3, entry="entry-1", first=True, received_from=0,
                   started_in_combat=active, ship_applies=1, other_applies=0,
                   health_damage=10, hp_before=100, hp_after=90, cleared=True),
    )


def forwarded():
    row = fixture(active=True)
    for stage in ("callback", "queue"):
        row[stage].update(pid=11, authoritative=False)
    row["drain"]["received_from"] = 11
    return row


class ContactTest(unittest.TestCase):
    def check_changes(self, section, patches, expected, factory=fixture):
        for patch in patches:
            with self.subTest(section=section, fields=tuple(patch)):
                record = factory()
                (record[section] if section else record).update(patch)
                self.assertEqual(assess(record), expected)

    def test_single_contact_does_not_mutate_input(self):
        for active, result in [(False, "idle"), (True, "active")]:
            row = fixture(active)
            original = deepcopy(row)
            self.assertEqual(assess(row), result)
            self.assertEqual(assess(row), result)
            self.assertEqual(original, row)

    def test_exact_boundary(self):
        self.check_changes("callback", [dict(distance_m=499.3205),
                                         dict(distance_m=500)], "idle")
        self.check_changes("callback", [dict(distance_m=500.00001)], "contradiction")

    def test_wrong_shape(self):
        for obj in (None, True, [], "redacted", 0, {}, [fixture()],
                    dict(fixture(), raw_log=None), dict(fixture(), callback=[{}])):
            self.assertEqual(assess(obj), "incomplete")

    def test_missing_extra_and_null_at_every_level(self):
        for section in (None, "callback", "queue", "drain"):
            sample = fixture()
            keys = sample[section] if section else sample
            for key in keys:
                for delete in (True, False):
                    with self.subTest(section=section, key=key, delete=delete):
                        record = fixture()
                        obj = record[section] if section else record
                        if delete:
                            del obj[key]
                        else:
                            obj[key] = None
                        self.assertEqual(assess(record), "incomplete")
            self.check_changes(section, [dict(unknown=False)], "incomplete")

    def test_numeric_and_boolean_types(self):
        for section in (None, "callback", "queue", "drain"):
            sample = fixture()
            for key, value in (sample[section] if section else sample).items():
                if type(value) is bool:
                    bad = (int(value), "false")
                elif type(value) in (float, int):
                    bad = (False, True, "1", math.nan, math.inf, -math.inf,
                           -(1 << 65), 1 << 65)
                    if type(value) is int:
                        bad += (float(value),)
                else:
                    bad = ([], "", " ", "a" * 65, "x\n", 0)
                self.check_changes(section, [{key: x} for x in bad], "incomplete")

    def test_invalid_values(self):
        self.check_changes(None, [dict(build="0" * 64), dict(handoff=True)], "incomplete")
        self.check_changes("callback", [dict(weapon_index=-1), dict(blocked=-1),
                                        dict(distance_m=-0.1), dict(accepted=-1),
                                        dict(order=0), dict(raw=-1)], "incomplete")
        self.check_changes("drain", [dict(pid=0), dict(received_from=-1),
                                     dict(hp_before=0), dict(hp_after=-1),
                                     dict(ship_applies=-1)], "incomplete")

    def test_cross_event_and_wrong_target(self):
        for section in (None, "callback", "queue", "drain"):
            self.check_changes(section, [{k: "unrelated"} for k in
                                         ("source", "defender", "impact")], "incomplete")
        self.check_changes("callback", [dict(shooter="actor-B"),
                                        dict(shooter="hull-A")], "incomplete")
        self.check_changes("queue", [dict(entry="entry-2")], "incomplete")

    def test_shared_index_contract(self):
        self.check_changes(None, [dict(weapon_index=1), dict(weapon_index=100),
                                  dict(projectile_index=-1), dict(projectile_index=128)],
                           "incomplete")
        self.check_changes("callback", [dict(weapon_index=1)], "incomplete")
        row = fixture()
        row["weapon_index"] = row["callback"]["weapon_index"] = 100
        self.assertEqual(assess(row), "incomplete")

    def test_missing_or_ambiguous_event(self):
        for part in ("callback", "queue"):
            self.check_changes(part, [dict(count=0), dict(count=2)], "incomplete")
        self.check_changes("queue", [dict(order=1), dict(order=4)], "incomplete")
        self.check_changes("drain", [dict(order=2), dict(first=False),
                                     dict(cleared=False)], "incomplete")

    def test_authority_is_not_inferred(self):
        for part in ("callback", "queue", "drain"):
            self.check_changes(part, [dict(authoritative=False), dict(pid=9)], "incomplete")
        self.check_changes("drain", [dict(received_from=17)], "incomplete")
        self.check_changes("queue", [dict(pid=11, authoritative=False)], "incomplete")

    def test_matching_forwarded_list_never_counts_as_local(self):
        self.assertEqual(assess(forwarded()), "forwarded")
        self.check_changes("drain", [dict(received_from=0), dict(received_from=19),
                                     dict(authoritative=False), dict(pid=11)],
                           "incomplete", forwarded)

    def test_no_inference_from_display_or_bracketing_samples(self):
        # Artificial data only. No native callback or first drain.
        for row in [dict(energy_before=200, energy_after=190, combat=False),
                    dict(attributes=[90, 87, 100], hp_before=100, hp_after=100)]:
            self.assertEqual(assess(row), "incomplete")

    def test_bad_accepted_hit(self):
        self.check_changes("callback", [dict(eligible=False), dict(manual=False),
                                        dict(blocked=14), dict(accepted=9)], "contradiction")
        self.check_changes("callback", [dict(accepted=0, blocked=13)], "incomplete")
        self.check_changes("queue", [dict(weapon_id=1), dict(health_delta=10),
                                     dict(health_delta=-8)], "contradiction")

    def test_wrong_application_or_hp(self):
        self.check_changes("drain", [dict(ship_applies=0, hp_after=100, health_damage=0),
                                     dict(ship_applies=2), dict(health_damage=11),
                                     dict(other_applies=1), dict(hp_after=95),
                                     dict(hp_after=100)], "contradiction")
        self.check_changes("drain", [dict(hp_after=0), dict(hp_before=10),
                                     dict(started_in_combat=True, other_applies=1)],
                           "incomplete")
