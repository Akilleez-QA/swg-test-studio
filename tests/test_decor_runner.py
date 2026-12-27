"""Offline tests against parsed, synthetic agent_fixture and agent_scenario replies."""
import contextlib
import io
import json
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

from swg_test_studio import agent_fixture as af
from swg_test_studio.decor_runner import rehearse, validate_request

BUILDING = "61111111"
OWNER = "72222222"
SHELL = "object/building/player/player_house_tatooine_small_style_01.iff"
CHAIR = "object/tangible/furniture/all/frn_all_chair_wooden_s1.iff"
TABLE = "object/tangible/furniture/all/frn_all_table_wooden_s1.iff"
ROOM = "LivingRoom_1"
SCENARIO = "room_01"
ROLE = "builder"
PIECES = [[TABLE, "1.345", "0", "-3", "180"], [CHAIR, "2", "0.1", "-3.1", "-90"]]


def run(call, **kwargs):
    params = {"role": ROLE, "scenario": SCENARIO, "building": BUILDING, "cell": ROOM, "placements": PIECES}
    return rehearse(call, **(params | kwargs))


class Fixture:
    """All state lives here. Each probe reads what earlier calls actually did."""

    def __init__(self, fault=None):
        self.calls = []
        self.fault = fault
        self.open = "none"
        self.extra = [f"lobby,8146,{TABLE}"]
        self.pieces = {}

    @property
    def ops(self):
        return [c["op"] for c in self.calls]

    def __call__(self, options):
        af.validate(options, [ROLE])
        self.calls.append(options)
        op, args = options["op"], options["args"]
        family = af.REGISTRY.fixture_of[op]
        header = f"{family}=ok "
        if op == "inspect":
            text = (f"player={OWNER} scene=tatooine world_x=0 world_y=0 world_z=0 yaw=90 "
                    f"building={BUILDING} building_template={SHELL} cell=8111 cell_name={ROOM} "
                    "x=0 y=0 z=0 level=1 profession=trader god=false")
        elif op == "structure":
            text = f"structure={BUILDING} template={SHELL} owner={OWNER} bot_is_owner=true bot_is_admin=true"
        elif op == "cells":
            text = f"building={BUILDING} count=2 cells=lobby,{ROOM}"
        elif op == "contents":
            rows = [f"{ROOM},{OWNER},object/creature/player/human_male.iff", *self.extra]
            rows.extend(f"{ROOM},{oid},{row[0]}" for oid, row in self.pieces.items())
            text = f"building={BUILDING} " + self.rows(rows)
        elif op == "scenarioBaseline":
            text = f"version=1 player={OWNER} scene=tatooine open={self.open} test_vars=false snapshots=false"
        elif op == "scenarioList":
            rows = [f"{oid},{row[0]},building,6.5" for oid, row in self.pieces.items()]
            n = len(rows)
            text = (f"scenario={args[0]} open={self.open} count={n} created={n} live={n} "
                    f"scene=tatooine " + self.rows(rows))
        elif op == "scenarioBegin":
            self.open = args[0]
            text = f"scenario={self.open} already=false scene=tatooine cap=100"
        elif op == "createInCell":
            oid = str(9000 + len(self.pieces))
            self.pieces[oid] = args
            text = f"object={oid} template={args[0]} scenario={options['scenario']} building={args[1]} cell={args[2]}"
        elif op == "scenarioPose":
            scenario, oid = args
            template, building, cell, x, y, z, yaw = self.pieces[oid]
            text = (f"version=1 scenario={scenario} object={oid} template={template} "
                    f"building={building} cell={cell} x={x} y={y} z={z} yaw={float(yaw) % 360}")
        elif op == "scenarioEnd":
            text = (f"scenario={args[0]} destroyed={len(self.pieces)} with_container=0 failed=0 leaked=0 "
                    "leaked_ids=none truncated=false was_open=true open=none "
                    "test_vars_cleared=false snapshots_cleared=false scene=tatooine")
            self.open = "none"
            self.pieces.clear()
        else:
            raise AssertionError(op)
        reply = af.parse(header + text)
        if self.fault:
            self.fault(op, self.ops.count(op), reply)
        return reply

    @staticmethod
    def rows(values):
        return "".join(f"row={value} " for value in reversed(values)) + f"rows={len(values)} truncated=false"


def edit(op, index=1, **fields):
    def apply(name, n, reply):
        if (op, index) == (name, n):
            reply["fields"].update(fields)
    return Fixture(apply)


class Rehearsal(unittest.TestCase):
    def test_order_proof_and_redaction(self):
        bot = Fixture()
        with patch.object(af, "run_live", side_effect=AssertionError("transport forbidden")) as live:
            result = run(bot)
            live.assert_not_called()
        self.assertTrue(result["ok"], result)
        self.assertEqual((result["requested"], result["created"], result["checked"]), (2, 2, 2))
        self.assertTrue(result["applied"] and result["pose_verified"] and result["restored"])
        self.assertEqual(result["cleanup"], {"attempted": True, "ok": True, "status": "verified", "destroyed": 2})
        for token in (OWNER, BUILDING, ROOM, SCENARIO, ROLE, CHAIR, "9000"):
            self.assertNotIn(token, json.dumps(result))
        self.assertEqual(bot.ops, [
            "inspect", "structure", "cells", "contents", "scenarioList", "scenarioBaseline",
            "scenarioBegin", "scenarioBaseline", "scenarioList", "createInCell", "scenarioPose",
            "createInCell", "scenarioPose", "scenarioList", "contents", "scenarioPose", "scenarioPose",
            "scenarioBaseline", "scenarioList", "inspect", "structure", "cells", "contents", "scenarioEnd",
            "scenarioBaseline", "scenarioList", "inspect", "structure", "cells", "contents"])
        for options in bot.calls:
            op = options["op"]
            self.assertEqual(options["role"], ROLE)
            if op in ("structure", "cells", "contents"):
                self.assertEqual(options["args"], [BUILDING])
            elif op in ("scenarioBegin", "scenarioEnd", "scenarioList"):
                self.assertEqual(options["args"], [SCENARIO])
            elif op == "createInCell":
                self.assertEqual(options["scenario"], SCENARIO)
            else:
                self.assertNotIn("scenario", options)
        self.assertEqual([call["args"] for call in bot.calls if call["op"] == "createInCell"],
                         [[row[0], BUILDING, ROOM, *row[1:]] for row in PIECES])
        self.assertEqual([call["args"] for call in bot.calls if call["op"] == "scenarioPose"],
                         [[SCENARIO, "9000"], [SCENARIO, "9001"]] * 2)
        self.assertEqual(bot.pieces, {})

    def test_inputs_all_validated_before_first_callback(self):
        invalid = [{"role": "x"}, {"role": "actor1"}, {"scenario": "none"}, {"scenario": "wrong id"},
                   {"building": 123}, {"building": "0"}, {"building": str(2**63)}, {"cell": "world"},
                   {"cell": "two words"}, {"cell": ""}, {"placements": ()}, {"placements": []},
                   {"placements": PIECES * 51}]
        for bad_row in [[CHAIR, "0"], [TABLE, "0", "0", "0", 0], [TABLE, "0", True, "0", "0"],
                        [TABLE, "0", "nan", "0", "0"], [TABLE, "0", "0", "-512.01", "0"],
                        [TABLE, "0", "0", "0", "361"], [TABLE, "0.0000001", "0", "0", "0"],
                        [TABLE, "1e2", "0", "0", "0"], [TABLE, {"from": {}}, "0", "0", "0"],
                        ["object/tangible/furniture/terminal/item.iff", "1", "0", "0", "0"],
                        ["object/building/new.iff", "1", "0", "0", "0"]]:
            invalid.append({"placements": [PIECES[0], bad_row]})
        for kwargs in invalid:
            with self.subTest(kwargs=kwargs):
                params = {"role": ROLE, "scenario": SCENARIO, "building": BUILDING, "cell": ROOM, "placements": PIECES}
                with self.assertRaises(ValueError):
                    validate_request(**(params | kwargs))
                call = Mock()
                with self.assertRaises(ValueError):
                    run(call, **kwargs)
                call.assert_not_called()
        with self.assertRaises(ValueError):
            run(None)

    def test_max_and_contents_size(self):
        bot = Fixture()
        bot.extra = [f"lobby,{100+i},{TABLE}" for i in range(99)]
        result = run(bot, placements=PIECES * 50)
        self.assertTrue(result["ok"], result)
        self.assertEqual(result["checked"], 100)
        bot.extra.append(f"lobby,199,{CHAIR}")
        bot.calls.clear()
        result = run(bot, placements=PIECES * 50)
        self.assertEqual(result["status"], "contents-cap")
        self.assertNotIn("scenarioBegin", bot.ops)

    def test_refuse_before_begin(self):
        cases = {
            "inspect": {"god": "true", "building": "none", "player": "0", "scene": "none", "cell_name": "Lobby"},
            "structure": {"owner": "7", "bot_is_owner": "false", "bot_is_admin": "false", "template": TABLE},
            "cells": {"count": "201", "cells": "lobby,attic", "building": "7"},
            "contents": {"truncated": "true", "rows": "1", "warning": "partial"},
            "scenarioList": {"open": SCENARIO, "count": "1", "live": "1", "created": "1", "truncated": "true"},
            "scenarioBaseline": {"open": "elsewhere", "player": "4", "test_vars": "true", "snapshots": "true", "version": "2"},
        }
        for op, changes in cases.items():
            for key, value in changes.items():
                with self.subTest(op=op, key=key):
                    bot = edit(op, **{key: value})
                    result = run(bot)
                    self.assertFalse(result["ok"], result)
                    self.assertFalse(result["cleanup"]["attempted"])
                    self.assertNotIn("scenarioBegin", bot.ops)
                    self.assertEqual(result["stage"], op)

    def test_dirty_or_ambiguous_inventory(self):
        for row in [f"{ROOM},7621,{CHAIR}", f"lobby,8146,{CHAIR}", f"missing,8373,{CHAIR}",
                    "lobby,1324,object/creature/player/rodian_male.iff", "bad,7832"]:
            with self.subTest(row=row):
                bot = Fixture()
                bot.extra.append(row)
                self.assertFalse(run(bot)["ok"])
                self.assertNotIn("scenarioBegin", bot.ops)

    def test_null_building_enumeration_is_not_a_clear_room(self):
        def empty(op, n, reply):
            if op == "contents":
                reply["rows"] = []
                reply["fields"]["rows"] = "0"
        bot = Fixture(empty)
        self.assertEqual(run(bot)["status"], "owner-absent")
        self.assertNotIn("scenarioBegin", bot.ops)

    def test_owner_in_another_room_cannot_witness_the_target(self):
        def lobby(op, n, reply):
            if op == "inspect":
                reply["fields"]["cell_name"] = "lobby"
            if op == "contents":
                reply["rows"] = [row.replace(f"{ROOM},{OWNER},", f"lobby,{OWNER},") for row in reply["rows"]]
        bot = Fixture(lobby)
        self.assertEqual(run(bot)["status"], "mismatch-cell_name")
        self.assertNotIn("scenarioBegin", bot.ops)

    def test_owner_in_target_required_in_both_independent_reads(self):
        def mismatch(op, n, reply):
            if op == "contents":
                reply["rows"] = [row.replace(f"{ROOM},{OWNER},", f"lobby,{OWNER},") for row in reply["rows"]]
        bot = Fixture(mismatch)
        self.assertEqual(run(bot)["status"], "misplaced-owner")
        self.assertNotIn("scenarioBegin", bot.ops)
        bot = edit("inspect", world_y="NaN")
        self.assertEqual(run(bot)["status"], "invalid-owner-pose")
        self.assertNotIn("scenarioBegin", bot.ops)

    def test_owner_state_and_original_membership_must_be_restored(self):
        for key in ("world_x", "world_y", "world_z", "x", "y", "z", "yaw", "level", "profession"):
            with self.subTest(changed=key):
                result = run(edit("inspect", 2, **{key: "82"}))
                self.assertEqual(result["cleanup"]["status"], "owner-state-changed")
                self.assertFalse(result["ok"] or result["restored"])
        for replacement in (f"lobby,9998,{TABLE}", f"lobby,8146,{CHAIR}", f"{ROOM},8146,{TABLE}"):
            def different(op, n, reply, replacement=replacement):
                if op == "contents" and n == 4:
                    reply["rows"][0] = replacement
            result = run(Fixture(different))
            self.assertEqual(result["cleanup"]["status"], "restoration-mismatch")
            self.assertFalse(result["ok"] or result["restored"])

    def test_reviewed_order_is_frozen_before_the_first_probe(self):
        placements = [row.copy() for row in PIECES]

        def alter_input(op, n, reply):
            if op == "inspect":
                placements[1][0] = "object/building/other.iff"
        bot = Fixture(alter_input)
        self.assertTrue(run(bot, placements=placements)["ok"])
        self.assertEqual([c["args"][0] for c in bot.calls if c["op"] == "createInCell"], [TABLE, CHAIR])

    def test_no_unconfirmed_or_adopted_scenario_end(self):
        for field in [{"already": "true"}, {"scenario": "other"}, {"already": None},
                      {"scene": "dathomir"}, {"warning": "scope"}]:
            bot = edit("scenarioBegin", **field)
            result = run(bot)
            self.assertFalse(result["ok"])
            self.assertFalse(result["cleanup"]["attempted"])
            self.assertNotIn("createInCell", bot.ops)
            self.assertNotIn("scenarioEnd", bot.ops)
        bot = edit("scenarioBegin", cap="200")
        result = run(bot)
        self.assertFalse(result["ok"])
        self.assertTrue(result["cleanup"]["ok"])
        self.assertNotIn("createInCell", bot.ops)

    def test_tolerances_and_wrap(self):
        for changes in [{"x": "1.346"}, {"z": "-3.001"}, {"y": "1.0E-3"}, {"yaw": "-179.99"}]:
            bot = edit("scenarioPose", **changes)
            self.assertTrue(run(bot)["ok"], changes)
        self.assertTrue(run(edit("scenarioPose", yaw="359.99"), placements=[[TABLE, "0", "0", "0", "0"]])["ok"])
        for changes in [{"x": "1.3459", "y": "0.0009"}, {"x": "1.346001"}, {"y": "-0.001001"}, {"z": "-3.002"}, {"yaw": "-179.989"},
                        {"x": "NaN"}, {"y": "Inf"}, {"yaw": "540"}, {"x": "1e99999999"},
                        {"cell": "lobby"}, {"template": CHAIR}, {"version": "2"}, {"object": "9"}]:
            with self.subTest(changes=changes):
                bot = edit("scenarioPose", **changes)
                result = run(bot)
                self.assertEqual((result["created"], result["checked"]), (1, 0))
                self.assertFalse(result["ok"])
                self.assertTrue(result["cleanup"]["ok"], result)

    def test_created_object_and_scope_membership(self):
        for bot in [edit("createInCell", object="8146"), edit("createInCell", object=OWNER),
                    edit("createInCell", 2, object="9000"), edit("createInCell", cell="lobby"),
                    edit("createInCell", scenario="other"), edit("createInCell", template=CHAIR),
                    edit("scenarioList", 2, live="1"), edit("scenarioList", 3, truncated="true"),
                    edit("scenarioList", 3, scene="naboo")]:
            result = run(bot)
            self.assertFalse(result["applied"] or result["restored"] or result["cleanup"]["attempted"])
            self.assertNotIn("scenarioEnd", bot.ops)
        bot = edit("contents", 2, rows="0")
        result = run(bot)
        self.assertFalse(result["applied"] or result["restored"])
        self.assertEqual(result["cleanup"]["status"], "unconfirmed-membership")
        self.assertNotIn("scenarioEnd", bot.ops)

    def test_another_player_or_changed_owner_blocks_cleanup(self):
        for index in (2, 3):
            def arrive(op, n, reply):
                if op == "contents" and n == index:
                    reply["rows"].append(f"{ROOM},75590,object/creature/player/human_male.iff")
                    reply["fields"]["rows"] = str(len(reply["rows"]))
            bot = Fixture(arrive)
            report = run(bot)
            self.assertFalse(report["ok"] or report["cleanup"]["attempted"])
            self.assertNotIn("scenarioEnd", bot.ops)
        bot = edit("inspect", 2, yaw="22")
        self.assertFalse(run(bot)["ok"])
        self.assertNotIn("scenarioEnd", bot.ops)

    def test_unknown_tag_blocks_end_as_soon_as_it_is_seen(self):
        for read in (2, 3, 4):  # newly open, arranged, pre-cleanup
            with self.subTest(read=read):
                bot = Fixture()

                def interference(options, bot=bot, read=read):
                    if options["op"] == "scenarioList" and bot.ops.count("scenarioList") == read - 1:
                        bot.pieces["777"] = [TABLE, BUILDING, ROOM, "1", "0", "2", "0"]
                    return bot(options)

                result = run(interference)
                self.assertFalse(result["ok"] or result["restored"] or result["cleanup"]["attempted"])
                self.assertNotIn("scenarioEnd", bot.ops)
                self.assertIn("777", bot.pieces)
                self.assertEqual(bot.ops.count("createInCell"), 0 if read == 2 else 2)
                self.assertEqual(bot.open, SCENARIO)

    def test_untrusted_tag_list_cannot_be_replaced_by_a_later_clean_read(self):
        for read in (3, 4):
            def substitute(op, n, reply, read=read):
                if op == "scenarioList" and n == read:
                    reply["rows"][0] = reply["rows"][0].replace("9001,", "777,")
            bot = Fixture(substitute)
            result = run(bot)
            self.assertFalse(result["ok"] or result["cleanup"]["attempted"])
            self.assertEqual(result["cleanup"]["status"], "unconfirmed-membership" if read == 3 else "tag-mismatch")
            self.assertNotIn("scenarioEnd", bot.ops)

    def test_second_piece_displaces_first_after_its_immediate_read(self):
        bot = Fixture()

        def move_first(options):
            reply = bot(options)
            if options["op"] == "createInCell" and len(bot.pieces) == 2:
                bot.pieces["9000"] = [TABLE, BUILDING, ROOM, "123", "0", "-3", "180"]
            return reply

        result = run(move_first)
        self.assertEqual((result["stage"], result["status"]), ("scenarioPose", "pose-x"))
        self.assertEqual((result["created"], result["checked"]), (2, 0))
        self.assertFalse(result["ok"] or result["pose_verified"] or result["applied"])
        self.assertTrue(result["restored"])
        self.assertEqual(bot.pieces, {})

    def test_last_pose_recheck_is_required(self):
        result = run(edit("scenarioPose", 4, yaw="180"))
        self.assertEqual(result["status"], "pose-yaw")
        self.assertEqual(result["checked"], 1)
        self.assertFalse(result["pose_verified"] or result["ok"])
        self.assertTrue(result["restored"])

    def test_row_identity_despite_equal_counts(self):
        for key, index, replacement in [
            ("scenarioList", 3, f"9001,{TABLE},building,5.2"),
            ("scenarioList", 3, f"9001,{CHAIR},carried,1.0"),
            ("contents", 2, f"lobby,9001,{CHAIR}"), ("contents", 3, f"lobby,8146,{CHAIR}"),
        ]:
            def alter(op, n, reply, key=key, index=index, replacement=replacement):
                if (op, n) == (key, index):
                    reply["rows"][0] = replacement
            result = run(Fixture(alter))
            self.assertFalse(result["ok"])
            self.assertFalse(result["restored"] or result["cleanup"]["attempted"])

    def test_lost_reply_cleanup_and_privacy(self):
        for point in ["inspect", "scenarioBegin", "createInCell", "scenarioPose", "scenarioEnd"]:
            def drop(op, n, reply, point=point):
                if op == point:
                    raise RuntimeError("should never appear in the report")
            bot = Fixture(drop)
            result = run(bot)
            self.assertFalse(result["ok"])
            self.assertNotIn("should never", json.dumps(result))
            self.assertEqual(bot.ops.count("scenarioEnd"), int(point in ("scenarioPose", "scenarioEnd")))
            self.assertEqual(result["restored"], point == "scenarioPose")
            self.assertLessEqual(bot.ops.count("createInCell"), 2 if point == "scenarioEnd" else 1)

    def test_disconnect_before_second_create_can_clean_exact_acknowledged_set(self):
        bot = Fixture()

        def disconnect(options):
            if options["op"] == "createInCell" and bot.pieces:
                raise ConnectionError
            return bot(options)

        result = run(disconnect)
        self.assertEqual(result["status"], "callback-error")
        self.assertFalse(result["ok"])
        self.assertTrue(result["restored"])
        self.assertEqual(result["cleanup"]["destroyed"], 1)
        self.assertEqual(bot.pieces, {})

    def test_interruption_also_ends_fresh_scenario(self):
        def interrupt(op, n, reply):
            if op == "scenarioPose":
                raise KeyboardInterrupt
        bot = Fixture(interrupt)
        with self.assertRaises(KeyboardInterrupt):
            run(bot)
        self.assertEqual(bot.open, "none")
        self.assertEqual(bot.pieces, {})

    def test_cleanup_ownership_and_interference(self):
        for changes in [{"player": "128"}, {"open": "other"}, {"scene": "lok"},
                        {"test_vars": "true"}, {"snapshots": "true"}]:
            bot = edit("scenarioBaseline", 3, **changes)
            result = run(bot)
            self.assertTrue(result["applied"])
            self.assertFalse(result["ok"] or result["cleanup"]["attempted"])
            self.assertNotIn("scenarioEnd", bot.ops)

    def test_cleanup_not_inferred_from_status_alone(self):
        faults = {"was_open": "false", "open": SCENARIO, "leaked": "1", "leaked_ids": "9000", "truncated": "true",
                      "failed": "1", "with_container": "1", "destroyed": "1", "snapshots_cleared": "true",
                      "test_vars_cleared": "true", "scene": "naboo", "scenario": "other"}
        for key, value in faults.items():
            result = run(edit("scenarioEnd", **{key: value}))
            self.assertEqual(result["status"], "cleanup-failed", key)
            self.assertFalse(result["cleanup"]["ok"] or result["restored"])
        for bot in [edit("scenarioList", 5, open=SCENARIO), edit("scenarioBaseline", 4, test_vars="true"),
                    edit("inspect", 2, scene="lok"), edit("structure", 2, owner="106")]:
            self.assertFalse(run(bot)["ok"])

    def test_independent_application_and_cleanup_errors(self):
        def both(op, n, reply):
            if op == "scenarioPose":
                reply["status"] = "out-of-scope"
            if op == "scenarioEnd":
                reply["status"] = "partial"
        result = run(Fixture(both))
        self.assertEqual(result["stage"], "scenarioPose")
        self.assertEqual(result["status"], "out-of-scope")
        self.assertEqual(result["cleanup"]["status"], "partial")
        self.assertFalse(result["ok"])

    def test_no_accepted_run_after_a_missing_or_untrusted_reply(self):
        reference = Fixture()
        self.assertTrue(run(reference)["ok"])
        for index, op in enumerate(reference.ops, 1):
            for problem in ("missing-field", "warning", "invalid-scope", "exception"):
                with self.subTest(at=index, op=op, problem=problem):
                    replies = []

                    def fault(name, n, reply, index=index, problem=problem, replies=replies):
                        replies.append(name)
                        if len(replies) != index:
                            return
                        if problem == "missing-field":
                            reply["fields"].popitem()
                        elif problem == "warning":
                            reply["fields"]["warning"] = "unsafe-scope"
                        elif problem == "invalid-scope":
                            reply["status"] = problem
                        else:
                            raise ValueError("adapter refused")

                    bot = Fixture(fault)
                    report = run(bot)
                    self.assertFalse(report["ok"], report)
                    self.assertLessEqual(bot.ops.count("scenarioEnd"), 1)
                    self.assertNotIn("createInCell", bot.ops[index:])
                    if index <= reference.ops.index("scenarioBegin") + 1:
                        self.assertNotIn("scenarioEnd", bot.ops)

    def test_malformed_and_wrong_family(self):
        for changes in [{"fixture": "agent_fixture"}, {"rows": [1]}, {"fields": None},
                        {"status": "warning"}, {"extra": "opaque"}, {"status": "malformed"}]:
            def invalid(op, n, reply, changes=changes):
                if op == "scenarioPose":
                    reply.update(changes)
            result = run(Fixture(invalid))
            self.assertFalse(result["ok"])
            self.assertTrue(result["restored"])


# Complete synthetic console transcript, independent of the stateful fake above.
# Java enc() keeps "/" intact, escapes delimiters within values and emits
# "none" for an empty string. Lists separate rows/columns before encoding.
_INSPECT = (
    "agent_fixture=ok player=72222222 scene=tatooine world_x=2134.3125 world_y=1.085 world_z=-5057.25 "
    "yaw=-0.0 building=61111111 building_template=object/building/player/player_house_tatooine_small_style_01.iff "
    "cell=61111114 cell_name=r2 x=-0.25 y=0.12 z=1.875 level=5 profession=trader_1a god=false"
)
_OWNER = (
    "agent_fixture=ok structure=61111111 template=object/building/player/player_house_tatooine_small_style_01.iff "
    "owner=72222222 bot_is_owner=true bot_is_admin=true"
)
_ROOMS = "agent_fixture=ok building=61111111 count=2 cells=r1,r2"
_OCCUPANTS = (
    "agent_fixture=ok building=61111111 "
    "row=r1,61111118,object/tangible/terminal/terminal_player_structure.iff "
    "row=r2,72222222,object/creature/player/human_female.iff"
)
_BEFORE = _OCCUPANTS + " rows=2 truncated=false"
_AFTER = (_OCCUPANTS + " row=r2,99001,object/tangible/furniture/all/frn_all_chair_wooden_s1.iff "
          "rows=3 truncated=false")
_CLEAN = (
    "agent_scenario=ok version=1 player=72222222 scene=tatooine open=none test_vars=false snapshots=false"
)
_OPEN = _CLEAN.replace("open=none", "open=room_01")
_EMPTY = (
    "agent_scenario=ok scenario=room_01 open=none count=0 created=0 live=0 scene=tatooine rows=0 truncated=false"
)
_TAG = (
    "agent_scenario=ok scenario=room_01 open=room_01 count=1 created=1 live=1 scene=tatooine "
    "row=99001,object/tangible/furniture/all/frn_all_chair_wooden_s1.iff,building,4.6 rows=1 truncated=false"
)
_BEGIN = "agent_scenario=ok scenario=room_01 already=false scene=tatooine cap=100"
_CREATE = (
    "agent_scenario=ok object=99001 template=object/tangible/furniture/all/frn_all_chair_wooden_s1.iff "
    "scenario=room_01 building=61111111 cell=r2"
)
_POSE = (
    "agent_scenario=ok version=1 scenario=room_01 object=99001 "
    "template=object/tangible/furniture/all/frn_all_chair_wooden_s1.iff "
    "building=61111111 cell=r2 x=-4.371139E-8 y=0.120000005 z=-2.65 yaw=270.0"
)
_END = (
    "agent_scenario=ok scenario=room_01 destroyed=1 with_container=0 failed=0 leaked=0 leaked_ids=none "
    "truncated=false was_open=true open=none test_vars_cleared=false snapshots_cleared=false scene=tatooine"
)
_INITIAL = [_INSPECT, _OWNER, _ROOMS, _BEFORE, _EMPTY, _CLEAN]
_ARRANGE = [_BEGIN, _OPEN, _EMPTY.replace("open=none", "open=room_01"), _CREATE]
_CONFIRM = [_OPEN, _TAG, _INSPECT, _OWNER, _ROOMS, _AFTER]
_PRE_END = [*_INITIAL, *_ARRANGE, _POSE, _TAG, _AFTER, _POSE, *_CONFIRM]
_RESTORE = [_END, _CLEAN, _EMPTY, _INSPECT, _OWNER, _ROOMS, _BEFORE]
_WIRE = [*_PRE_END, *_RESTORE]


class WireReplies(unittest.TestCase):
    """Keep command, framing, parser and run_live checks real. Mock all I/O."""

    def replay(self, transcript):
        driver = Mock()
        driver.fixture.return_value = ("synthetic", "unused", {})
        driver.bot_query.return_value = {"worker": 8}
        bot = {"player": OWNER, "station": "7", "character": "Capabcdefghijkl"}
        env = {"folder": str(Path(__file__).parent)}
        frames = [af.pack(line + "\r\n") for line in transcript]
        # send normally strips the leading uint32 frame length before unpack().
        replies = [af.unpack(frame[4:]) for frame in frames]

        def call(options):
            artifact = af.run_live(options, env, "tester", {ROLE: "tester"}, accept=("ok", "partial"))
            return artifact["reply"]

        with (
            patch("swg_test_studio.backend.driver_modules", return_value=(driver, None)),
            patch.object(af, "_registered_bot", return_value=bot),
            patch.object(af, "central_host", return_value="synthetic"),
            patch.object(af, "send", side_effect=replies) as send,
            contextlib.redirect_stdout(io.StringIO()),
        ):
            result = run(call, cell="r2", placements=[[CHAIR, "0", "0.12", "-2.65", "-90"]])
        self.assertEqual(send.call_count, len(transcript), result)
        self.assertNotIn(OWNER, json.dumps(result))
        return result, [entry.args[1].split()[4:] for entry in send.call_args_list]

    def test_dry_request_performs_no_io(self):
        with patch.object(af, "run_live") as live, patch.object(af, "send") as send:
            result = validate_request(role=ROLE, scenario=SCENARIO, building=BUILDING, cell=ROOM, placements=PIECES)
            self.assertIsNone(result)
            live.assert_not_called()
            send.assert_not_called()

    def test_complete_java_reply_sequence(self):
        result, commands = self.replay(_WIRE)
        self.assertTrue(result["ok"], result)
        self.assertEqual(result["checked"], 1)
        self.assertEqual(result["cleanup"]["destroyed"], 1)
        # After the operation and synthetic identity, actual argument order matters.
        self.assertEqual(commands[9][0], "createInCell")
        self.assertEqual(commands[9][2:], [SCENARIO, CHAIR, BUILDING, "r2", "0", "0.12", "-2.65", "-90"])
        self.assertEqual(commands[10][0], "scenarioPose")
        self.assertEqual(commands[10][2:], [SCENARIO, "99001"])
        self.assertEqual(commands[13], commands[10])
        self.assertEqual(commands[15][0], "scenarioList")
        self.assertEqual([row[0] for row in commands[16:20]], ["inspect", "structure", "cells", "contents"])
        self.assertEqual(commands[20][0], "scenarioEnd")
        self.assertEqual(commands[20][2:], [SCENARIO])

    def test_opaque_percent_encoded_fields_stay_literal(self):
        encoded = _INSPECT.replace("trader_1a", "craft%2Btest%20role%2C1")
        self.assertEqual(af.parse(encoded)["fields"]["profession"], "craft%2Btest%20role%2C1")
        result, _ = self.replay([encoded if frame == _INSPECT else frame for frame in _WIRE])
        self.assertTrue(result["ok"], result)
        result, _ = self.replay([_INSPECT, _OWNER, _ROOMS.replace("r1,r2", "r1%2Cr2")])
        self.assertEqual(result["stage"], "cells")
        self.assertFalse(result["ok"])

    def test_early_denials_do_not_open_or_clear(self):
        for transcript, status in [
            (["agent_fixture=invalid-identity"], "invalid-identity"),
            ([_INSPECT.replace("god=false", "god=true")], "mismatch-god"),
            ([_INSPECT, _OWNER.replace("admin=true", "admin=false")], "mismatch-bot_is_admin"),
            ([_INSPECT, _OWNER, _ROOMS, "agent_fixture=refused reason=unreadable-cell"], "refused"),
            ([*_INITIAL, "agent_scenario=ok scenario=room_01 already=true"], "already-open"),
            ([*_INITIAL, "agent_scenario=refused reason=other-scenario-open open=other"], "refused"),
            ([*_INITIAL, _BEGIN + " cap=101"], "malformed"),
        ]:
            with self.subTest(status=status):
                result, _ = self.replay(transcript)
                self.assertFalse(result["ok"] or result["cleanup"]["attempted"])
                self.assertEqual(result["status"], status)

    def test_failure_after_tagging_holds_unacknowledged_addition(self):
        # setYaw can fail after tag() but before the create acknowledgement.
        failed = "agent_scenario=refused reason=orientation-failed"
        result, commands = self.replay([*_INITIAL, *_ARRANGE[:-1], failed, _OPEN, _TAG])
        self.assertEqual((result["stage"], result["status"]), ("createInCell", "refused"))
        self.assertEqual(result["created"], 0)
        self.assertEqual(result["cleanup"]["status"], "mismatch-count")
        self.assertFalse(result["ok"] or result["cleanup"]["attempted"] or result["restored"])
        self.assertNotIn("scenarioEnd", [command[0] for command in commands])

    def test_wrong_or_omitted_pose_evidence(self):
        for pose, status in [
            (_POSE.replace(" cell=r2", ""), "unexpected-fields"),
            (_POSE.replace(" cell=r2", " cell=r2%2C1"), "mismatch-cell"),
            (_POSE.replace("agent_scenario", "agent_fixture"), "unrecognized"),
            ("agent_scenario=out-of-scope reason=not-loaded object=99001", "out-of-scope"),
        ]:
            with self.subTest(status=status):
                result, _ = self.replay([*_INITIAL, *_ARRANGE, pose, *_CONFIRM, *_RESTORE])
                self.assertNotEqual(result["status"], "verified")
                self.assertEqual(result["status"], status)
                self.assertTrue(result["restored"])

    def test_partial_or_incomplete_end_is_never_a_pass(self):
        partial = (
            "agent_scenario=partial scenario=room_01 destroyed=0 with_container=0 failed=0 leaked=1 "
            "leaked_ids=99001 truncated=false was_open=true open=room_01 test_vars_cleared=false "
            "snapshots_cleared=false scene=tatooine"
        )
        for end, status in [
            (partial, "partial"),
            (_END.replace(" leaked_ids=none", ""), "unexpected-fields"),
            (_END.replace("snapshots_cleared=false", "snapshots_cleared=true"), "mismatch-snapshots_cleared"),
            (_END.replace("leaked_ids=none", "leaked_ids=99001%2C99002"), "mismatch-leaked_ids"),
        ]:
            with self.subTest(status=status):
                result, _ = self.replay([*_PRE_END, end])
                self.assertTrue(result["applied"])
                self.assertFalse(result["ok"] or result["restored"])
                self.assertEqual(result["cleanup"]["status"], status)
                self.assertNotIn("99001", json.dumps(result))


if __name__ == "__main__":
    unittest.main()
