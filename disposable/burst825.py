"""Offline C766AUTO recipe for SWG-400. No queue, provisioning or measurement.

The caller supplies the W1-selected original case ID independently of the request.
Neither the plan nor the interaction descriptor is a signed admission or observation.
"""

from fresh_requirements import _matches
from swg_test_studio.pull_board import TESTERS, fingerprint, name, require

REFERENCE = "implementation/P09/TEST.md"
SOURCE_SHA = "ad19cbde5eadab9b83d288317f7d072ff283f1e49d847c075d41b7e744e098e5"
A770_SHA = "b497b16974ca8e105dab988bf21ce670752914538c6fa5d5e4d3d6a7b534fc3d"
COMMAND = "me_hot_ae_1"
ERROR = "Expected the single SWG-400 pair and its original two ordered windows."


def requirements(case, spec):
    """Expand a subset of the prerequisites. Never take an ID from spec."""
    require(type(case) is str and name(case) and type(spec) is dict, ERROR)
    tester = spec.get("tester", "W2")
    require(type(tester) is str and tester in TESTERS, ERROR)
    plan = dict(
        case=case, scope="C766AUTO", recipe="burst400", tickets=["SWG-400"],
        tester=tester, actors=2, scene="tatooine", ordinary=True, fresh=True,
        setup=dict(
            # The ally requires no special profession, skill or item.
            roles=dict(
                actor=dict(role="medic", profession="medic_1a", level=34,
                           roadmap_boxes=10, cumulative_combat_xp=913600, expertise=[],
                           roadmap="class_medic_phase2_04", working_skill="class_medic_phase2_05",
                           verify_learned=["me_hot_1", COMMAND], valid_weapon=True,
                           action_at_cast_min=675),
                partner=dict(role="ally", profession=None, commands=[], friendly_player=True)),
            both=dict(neutral=True, upright=True, on_foot=True, alive=True, stationary_at_cast=True,
                      combat=False, immunity=False, wounds=False, clean_modifiers=True),
            site=dict(exterior=True, isolated=True, clear=True, dry=True, level=True,
                      ground_each=True, fixed_caster=True),
            before_each=dict(deficit_target_each=720, preserve_positive_health=True,
                             unchanged_maxima=True, room_for_two_heals_and_regeneration=True,
                             other_healing=False, active_hot=False, mutual_sight=True,
                             can_help=True, can_attack=False, ready_group="me_hot")),
        proof=dict(
            kind="player_interaction", roles=["actor", "partner"], action=COMMAND,
            source_sha=SOURCE_SHA, recipe_source_sha=A770_SHA,
            count=1, rank=1, crc=1120184167, selected="partner", center="actor",
            radius_m=15, range_m=48, same_pair=True, same_generation=True,
            same_scene=True, distinct_sequences=True, retain_selected_after_precheck=True,
            wait_for_effect_end_before_reposition=True, repeat_on_failure=False,
            # These are desired offsets and strict 3D distance bounds, never world poses.
            windows=[
                dict(phase="inside", ally_offset_xz=[0, 10], distance_open_m=[0, 15],
                     recipients=["actor", "partner"]),
                dict(phase="outside", ally_offset_xz=[0, 20], distance_open_m=[15, 48],
                     recipients=["actor"], exclude_through_end=["partner"])],
            distinct_window_arms=True,
            per_cast=["selected_ally", "actual_recipients", "no_intervening_healing"],
            per_recipient=["application", "positive_later_tick", "termination"],
            per_heal=["source", "recipient", "elapsed_ms", "health_before", "health_after"],
            server_correlation_if_needed=True, complete_attribution=True))
    require(_matches(spec, plan), ERROR)
    return plan


def interaction(case, plan, source_sha):
    """Shape for fresh_capacity only, using an independently verified P09 reference.

    The signed caller must verify the parent case's SWG-400 linkage, original
    source and W1 assignment. The same tester owns the two distinct QA slots.
    """
    expected = requirements(case, plan)
    require(plan == expected and type(source_sha) is str and source_sha == SOURCE_SHA, ERROR)
    return dict(case=case, recipe=expected["recipe"], source_sha=SOURCE_SHA,
                proof_sha=fingerprint(expected["proof"]),
                owners={k: expected["tester"] for k in expected["proof"]["roles"]})
