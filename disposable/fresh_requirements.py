"""C766AUTO prerequisites, independent of queue state and actor selection.

Each template describes a desired initial state and one observation. It never
attests that setup happened, authorizes an actor or awards a ticket verdict.
The caller binds each instance to one assignment and a new disposable actor.
"""

from swg_test_studio.pull_board import TESTERS


def _medic():
    # A729, A767. One complete tree allocation, never a partial training mix.
    expertise = [f"expertise_me_{skill}_{rank}"
                 for skill, count in (("hot_duration", 4), ("heal_damage", 4),
                                      ("enhance_duration", 3), ("enhancement_specialist", 1),
                                      ("reckless_stimulation", 1))
                 for rank in range(1, count + 1)]
    command = "me_reckless_stimulation_1"
    return dict(
        recipe="medic727", tester="W3", tickets=["SWG-727", "SWG-931"],
        setup=dict(profession="medic_1a", level=26, roadmap="class_medic_phase2_02",
                   cumulative_combat_xp=446500, base_skill="expertise", tree=17,
                   expertise=expertise, unspent_points=0, commands=[command],
                   posture=0, on_foot=True, isolated=True, clear_queue=True, no_target=True,
                   combat=False, sickness=False, clean_modifiers=True,
                   pools=dict(start_full=True, health_max_gt=1100, action_max_gt=1200,
                              health_regen=0, action_regen=0, action_deficit=1200,
                              verify_stable=True)),
        proof=dict(kind="self_cast", command=command, rank=1, count=1,
                   effective_data="combat_data.iff", immediate=True,
                   unchanged_maxima=True, no_regeneration=True, no_setup_writes=True,
                   health_delta=-1100, action_delta=1000, fields=[10, 11],
                   feedback="spam:plus_action", cooldown_group="me_reckless_stimulation",
                   cooldown_seconds=3,
                   pending=["other_ranks", "capped_gain", "low_health", "other_commands"]))


def _jedi():
    return dict(
        recipe="jedi89", tester="W2", tickets=["SWG-89", "SWG-90"],
        setup=dict(
            profession="force_sensitive_1a", starting_template="force_sensitive",
            level=24, alignment="neutral", posture=0, health="full", action="full",
            roadmap_learned=["class_forcesensitive_phase1_novice", "class_forcesensitive_phase1_02"],
            working_skill="class_forcesensitive_phase1_03", commands=["fs_dm_1", "fs_flurry_1"],
            buffs=[], immunity=False, clean_modifiers=True,
            saber=dict(template="object/weapon/melee/sword/crafted_saber/sword_lightsaber_training.iff",
                       level=24, slot="hold_r", color=0, crystals=1,
                       crystal="object/tangible/component/weapon/lightsaber/lightsaber_module_force_crystal.iff",
                       min=145, max=300, speed=1, cost=100, wound=1, range=[0, 5], type="energy"),
            npc=dict(row="corellia_chirq_kazic_pendre", count=1, level=90, weapon="pirate_pistol",
                     legal_hostile=True, static=True, initial_hate=0, health="full"),
            placement=dict(selector="jedi664Sample", center_xz=[-4883, -5028], indexes=[0, 32],
                           offset_xz=[0, 3], max_abs_height_difference_exclusive=0.4,
                           isolation_meters=64, range_meters=[2.5, 3.5], yaw=0)),
        proof=dict(kind="strike_flurry", count=1, same_actor=True, same_weapon=True, same_npc=True,
                   channels=["expertise_damage_line_fs_dm", "expertise_damage_line_fs_sweep",
                             "expertise_critical_line_fs_dm"],
                   windows=[["fs_flurry_1", 0, 0, 0], ["fs_dm_1", 2, 2, 1],
                            ["fs_flurry_1", 2, 2, 1]],
                   repeat_on_failure=False, flurry_rolls_per_window=3, include_misses=True,
                   per_roll=["invocation", "roll", "command", "weapon", "defender", "outcome",
                             "damage_line", "critical_line", "critical_chance", "critical_interval"],
                   per_hit=["pre_multiplier_damage", "expertise_sum", "multiplier", "damage"],
                   exacting_damage_points_per_point=2, strike_critical_points=1,
                   strike_bonus_applications=1,
                   pending=["SWG-90:delayed_shockwave_hate", "SWG-90:parried_reflect_hate"]))


def _palace():
    # A460 and A767. Spawn on the approach, never inside a tested room.
    return dict(
        recipe="palace77", tester="W8", tickets=["SWG-77"],
        setup=dict(profession=None,
                   spawn=dict(parent="0", posture=0, stationary=True, on_foot=True,
                              world_xyz=[-5870.891087292323, 90.101901322603, -6204.990674668523],
                              tolerance_m=0.12),
                   eligibility=dict(admin=False, combat=False, jabba_active=False,
                                    jabba_credit=False, clone_relics_active=False,
                                    clone_relics_completed=False, theme_park_jabba="absent",
                                    space_access_jabba="absent")),
        proof=dict(kind="palace_walk", count=1, building="1177465",
                   guide="W8/a460/palace.json",
                   sha256="8c437e6bfa45784e91c02501f51db7f0234ca72445afac33de70dd03ab847625",
                   tracks=["entry", "hall8", "-hall8", "garage"],
                   entrance_portal=0, hall4_to_throneroom_portal=13,
                   cells=[0, 1, 2, 3, 4, 5, 9, 23, 16, 23, 9, 22, 36, 17, 18, 19, 34],
                   required_passages=[dict(cell=n, room=room, parent=parent)
                                      for n, room, parent in (
                                          (2, "hall1", "1177467"), (16, "hall8", "1177481"),
                                          (22, "throneroom", "1177487"), (36, "display", "1177501"),
                                          (19, "garage2", "1177484"), (34, "garage1", "1177499"))],
                   reject_warning_prefix="@theme_park_jabba/warning:",
                   reject_warning_keys=["ree_yees", "jabba", "barada", "porcellus"],
                   reject_bounce=True, reject_access_denial=True, reject_new_credit=True))


def _scout():
    return dict(
        recipe="scout1002", tester="W7", tickets=["SWG-1002"],
        setup=dict(profession=None, species="human", level=90, alignment="Imperial",
                   alignment_crc_signed=-615855020, pvp_type=1, faction_pending=False,
                   combat=False, regular_gloves_empty=True, appearance_gloves_empty=True,
                   no_matching_item=True, inventory_room=True,
                   item=dict(piece="gloves_camo", key="armor_scouttrooper_gloves_camo_04_01",
                             template="object/tangible/wearables/armor/scout_trooper/"
                                      "armor_scout_trooper_gloves_camo.iff",
                             quantity=1, destination="direct_inventory", can_equip=True,
                             pending=True, no_trade=True)),
        proof=dict(kind="regular_equip", count=1, arrangement=0, regular_slots=["gloves"],
                   confirmed_responses=1, same_item=True, parent_is_wearer=True,
                   appearance_unchanged=True, wearer_name_matches=True, no_trade=True))


_CASES = {"Controller-P03-727": _medic, "Controller-P02-89": _jedi,
          "Controller-P01-77": _palace, "W3-1002-scout": _scout}


def _matches(value, expected):
    # Reject Python's True == 1, and require lists (including action order) in full.
    if type(value) is not type(expected):
        return False
    if type(expected) is dict:
        return all(type(k) is str and k in expected and _matches(v, expected[k])
                   for k, v in value.items())
    if type(expected) is list:
        return len(value) == len(expected) and all(
            _matches(v, e) and v == e for v, e in zip(value, expected))
    return value == expected


def requirements(case, spec):
    """Expand {} or validate requested constraints against a single ticket plan.

    Only the proposed tester may differ from the default. W1 separately checks
    membership, protocol authorization, availability and resource conflicts.
    None of these four observations involves a second player.
    """
    if type(case) is not str or case not in _CASES or type(spec) is not dict:
        raise ValueError("unsupported fresh case or specification")
    plan = dict(case=case, scope="C766AUTO", actors=1, scene="tatooine",
                ordinary=True, fresh=True, **_CASES[case]())
    tester = spec.get("tester", plan["tester"])
    if type(tester) is not str or tester not in TESTERS:
        raise ValueError("invalid fresh tester")
    plan["tester"] = tester
    if not _matches(spec, plan):
        raise ValueError("fresh requirements mismatch")
    return plan
