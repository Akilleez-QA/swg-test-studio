"""P09-68 proposal for fresh_requirements. No board, actor or execution.

W1 supplies the case ID. Bind its one route in the case dispatcher, e.g. with
lambda: _cache("Imperial"), so tester-only reconstruction selects the same
recipe. The two proposed recipe keys also distinguish the A766 permit bytes.
Neither key is implemented by the existing four-recipe server.
"""
import re


def _cache(route):
    """One C659 observation, conditional on the actual A769 starting state."""
    if type(route) is not str or route not in ("Imperial", "Rebel"):
        raise ValueError("one Cache route required")
    imperial = route == "Imperial"
    prefix = "quest/legacy_button_" + ("" if imperial else "reb_")
    valarian = prefix + "valarian"
    cache = prefix + "darklighter"
    return dict(
        recipe="cache68imperial" if imperial else "cache68rebel",
        tester="W7", tickets=["SWG-68"], route=route,
        setup=dict(
            profession=None,
            spawn=dict(parent="0", safe_ground=True, outside_arrival=True,
                       arrival_xz=[-304, -6940] if imperial else [-260, -6930],
                       arrival_radius_m=20),
            journal=dict(completed=valarian, normal_grant=cache, grant_count=1,
                         other_cache_absent=True, terminal_credit=False,
                         overlapping_operation=False)),
        proof=dict(
            kind="cache_timeout_and_deletion", count=1,
            procedure="implementation/P09-68/TEST.md",
            sha256="cfea65260d98047d4774933e45ce8d635d0b83f18be1669eadc7bca0c01e2656",
            uninterrupted_peer=True, actual_arrival=True, arrival_task=1, after_arrival_active=2,
            speaker="Draci", conversation="conversation/legacy_darklighter_guard",
            launch=["s_41", "s_8", "s_10", "s_43", "s_44", "s_47", "s_48"],
            preserve_estimate=True, launch_masks=dict(active=0x1f08, done=0x0007),
            terminal=dict(task=8, cell=11,
                          template="object/tangible/quest/legacy_darklighter_pallet1_datapad.iff",
                          max_distance_m=5, server_notified_use=21, count=1),
            retained=dict(task=3, active=0x1e08, done=0x0107, completed_terminals=[8],
                          unfinished_terminals=[9, 10, 11, 12], continuous=True),
            played_time=dict(start_after_progress=True, minimum_delta_s=901,
                             play3_anchor="next_fresh_tick", play3_minimum_delta_s=930),
            abandon=dict(quest=cache, count=1, newer_owner_map=True,
                         both_caches_absent=True, valarian_retained=True),
            reply=dict(same_speaker=True, out_of_combat=True, directed_chat="s_20"),
            pending=["old_saved_callback"]))


def _matches(value, expected):
    # Match fresh_requirements' typed subset rule. Never shorten action lists.
    if type(value) is not type(expected):
        return False
    if type(expected) is dict:
        return all(type(k) is str and k in expected and _matches(v, expected[k])
                   for k, v in value.items())
    if type(expected) is list:
        return len(value) == len(expected) and all(
            _matches(v, e) and v == e for v, e in zip(value, expected))
    return value == expected


def requirements(case, spec, *, route):
    """Standalone expansion only. The caller owns exact signed ID admission."""
    if (type(case) is not str or not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_-]{0,94}", case)
            or type(spec) is not dict):
        raise ValueError("invalid fresh case or specification")
    plan = dict(case=case, scope="C766AUTO", actors=1, scene="tatooine",
                ordinary=True, fresh=True, **_cache(route))
    tester = spec.get("tester", plan["tester"])
    if type(tester) is not str or tester not in ("W2", "W3", "W7", "W8"):
        raise ValueError("invalid fresh tester")
    plan["tester"] = tester
    if not _matches(spec, plan):
        raise ValueError("fresh requirements mismatch")
    return plan
