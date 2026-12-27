"""Scoped rehearsal of a reviewed room on an exclusively held Studio fixture.

The caller binds one dedicated bot and supplies only the parsed fixture reply.
No transport, bot lookup, plan loading or persistence happens here. Replies
are evidence, never sources of further actions except for a newly created ID
passed to the read-only pose probe. Never resume an existing scenario.
"""
import re
from fractions import Fraction

from . import agent_fixture
from .fixture_ops.scenario import SCENARIO_CREATE_MAX, SCENES
from .model import ROLE

_MAX_ROWS = 200
_NONE = "none"
_FAILURES = ("refused", "partial", "invalid-scope", "invalid-identity", "out-of-scope",
             "not-here", "invalid-args", "malformed", "unrecognized")
_INSPECT = ("player scene world_x world_y world_z yaw building building_template cell cell_name "
            "x y z level profession god")
_COLUMNS = {
    "inspect": _INSPECT,
    "structure": "structure template owner bot_is_owner bot_is_admin",
    "cells": "building count cells",
    "contents": "building rows truncated",
    "scenarioBaseline": "version player scene open test_vars snapshots",
    "scenarioList": "scenario open count created live scene rows truncated",
    "scenarioBegin": "scenario already scene cap",
    "createInCell": "object template scenario building cell",
    "scenarioPose": "version scenario object building cell x y z yaw template",
    "scenarioEnd": ("scenario destroyed with_container failed leaked leaked_ids truncated was_open open "
                    "test_vars_cleared snapshots_cleared scene"),
}
_DECIMAL = re.compile(r"-?[0-9]{1,10}(?:\.[0-9]{1,16})?(?:[Ee][+-]?[0-9]{1,2})?")
_TEMPLATE = re.compile(r"object/(?:[A-Za-z0-9_-]+/)+[A-Za-z0-9_-]+\.iff")


class _Refused(Exception):
    """A bounded local explanation, safe to print without returning raw fixture text."""


def _require(condition, reason):
    if not condition:
        raise _Refused(reason)


def _oid(value):
    return (type(value) is str and re.fullmatch(agent_fixture.CORE_TYPES["oid"], value)
            and int(value) <= 2**63 - 1)


def _match(fields, **expected):
    for key, value in expected.items():
        _require(fields[key] == value, "mismatch-" + key)


def _options(role, op, args, scenario):
    options = {"role": role, "op": op, "args": list(args)}
    if op == "createInCell":
        options["scenario"] = scenario
    return options


def _plan(role, scenario, building, cell, placements):
    if (type(role) is not str or not ROLE.fullmatch(role)
            or type(scenario) is not str or scenario == _NONE or not re.fullmatch(agent_fixture.SCENARIO_RE, scenario)
            or not _oid(building) or type(cell) is not str or cell.lower() in (_NONE, "world")
            or not re.fullmatch(agent_fixture.CORE_TYPES["cell"], cell)):
        raise ValueError("Invalid fixture role, scenario, building or room")
    if type(placements) is not list or not 1 <= len(placements) <= SCENARIO_CREATE_MAX:
        raise ValueError(f"Rehearsal requires 1 to {SCENARIO_CREATE_MAX} reviewed placements")
    ordered = []
    for row in placements:
        if type(row) is not list or len(row) != 5 or any(type(s) is not str for s in row):
            raise ValueError("Each placement needs five literal strings")
        ordered.append((row[0], building, cell, *row[1:]))

    # Validate every literal, including the last row, before even a read.
    # The real pose argument will be the checked positive ID of the new item.
    checks = {"inspect": (), "structure": (building,), "cells": (building,), "contents": (building,),
              "scenarioBaseline": (), "scenarioBegin": (scenario,), "scenarioList": (scenario,),
              "scenarioPose": (scenario, "1"), "scenarioEnd": (scenario,)}
    for op, args in checks.items():
        agent_fixture.validate(_options(role, op, args, scenario), [role])
    for args in ordered:
        agent_fixture.validate(_options(role, "createInCell", args, scenario), [role])
    return ordered


def validate_request(*, role, scenario, building, cell, placements):
    """Validate all operation arguments offline. Raise ValueError on invalid input.

    No bot, server or artifact is resolved. Ownership, room state and cleanup
    require an actual rehearsal and are deliberately outside this check.
    """
    _plan(role, scenario, building, cell, placements)


class _Rehearsal:
    def __init__(self, call, role, scenario, building, cell, ordered):
        self.call, self.role, self.scenario = call, role, scenario
        self.building, self.cell, self.ordered = building, cell, ordered
        self.created = {}
        self.membership_uncertain = False
        self.fresh = False
        self.stage = "preflight"
        self.cleanup = {"attempted": False, "ok": False, "status": "not-opened", "destroyed": None}
        self.result = {"ok": False, "status": "pending", "stage": self.stage, "requested": len(ordered),
                       "created": 0, "checked": 0, "pose_verified": False, "applied": False,
                       "restored": False, "cleanup": self.cleanup}

    def request(self, op, *args):
        """Check a single parsed reply, including fixture family and row framing."""
        self.stage = op
        try:
            reply = self.call(_options(self.role, op, args, self.scenario))
        except Exception as error:  # noqa: BLE001 - keep arbitrary adapter details private.
            # run_live raises before returning an artifact for a refused operation.
            # Recover only its exact, known status for this fixture and operation.
            if type(error) is RuntimeError and len(error.args) == 1 and type(error.args[0]) is str:
                prefix = f"{agent_fixture.REGISTRY.fixture_of[op]} {op}: fixture status "
                for code in _FAILURES:
                    if error.args[0] == prefix + code:
                        raise _Refused(code) from None
            raise _Refused("callback-error") from None
        _require(type(reply) is dict and reply.get("fixture") == agent_fixture.REGISTRY.fixture_of[op],
                 "wrong-fixture")
        status = reply.get("status")
        if status != "ok":
            raise _Refused(status if type(status) is str and status in _FAILURES else "invalid-status")
        _require(set(reply) == {"fixture", "status", "fields", "rows"}, "unexpected-reply")
        fields, rows = reply["fields"], reply["rows"]
        _require(type(fields) is dict and all(type(v) is str for v in fields.values())
                 and type(rows) is list and all(type(row) is str for row in rows), "invalid-reply")
        if op == "scenarioBegin" and fields.get("already") == "true":
            raise _Refused("already-open")
        _require(fields.keys() == set(_COLUMNS[op].split()), "unexpected-fields")
        if "rows" in fields:
            _require(len(rows) <= _MAX_ROWS and fields["rows"] == str(len(rows)), "bad-row-count")
        else:
            _require(not rows, "unexpected-rows")
        _require(fields.get("truncated", "false") == "false", "truncated")
        return fields, rows

    def owner(self, *, first=False):
        info, _ = self.request("inspect")
        # Cross-check the owner's reported location against the independent
        # direct player row for this exact cell in contents().
        _match(info, building=self.building, cell_name=self.cell, god="false")
        _require(all(_DECIMAL.fullmatch(info[key]) for key in
                     ("world_x", "world_y", "world_z", "x", "y", "z", "yaw")), "invalid-owner-pose")
        _require(_oid(info["player"]) and _oid(info["cell"]) and info["scene"] in SCENES,
                 "unknown-owner-location")
        if first:
            self.player, self.scene = info["player"], info["scene"]
            self.owner_before = info.copy()
            self.shell = info["building_template"]
            self.owner_cell = info["cell"]
            _require(len({self.player, self.building, self.owner_cell}) == 3 and self.shell.startswith("object/building/")
                     and _TEMPLATE.fullmatch(self.shell), "invalid-structure")
        else:
            _require(info == self.owner_before, "owner-state-changed")
        structure, _ = self.request("structure", self.building)
        _match(structure, structure=self.building, template=self.shell, owner=self.player,
               bot_is_owner="true", bot_is_admin="true")
        fields, _ = self.request("cells", self.building)
        names = fields["cells"].split(",")
        _match(fields, building=self.building, count=str(len(names)))
        _require(len(names) == len({name.lower() for name in names}) <= _MAX_ROWS
                 and self.cell in names
                 and all(re.fullmatch(agent_fixture.CORE_TYPES["cell"], name) for name in names),
                 "unknown-room")
        if first:
            self.names = set(names)
        _require(set(names) == self.names, "rooms-changed")

    def contents(self):
        fields, rows = self.request("contents", self.building)
        _match(fields, building=self.building)
        found = {}
        for row in rows:
            parts = row.split(",")
            _require(len(parts) == 3, "malformed-contents")
            room, oid, template = parts
            _require(room in self.names and _oid(oid) and oid not in found and oid not in (self.building, self.owner_cell)
                     and _TEMPLATE.fullmatch(template), "invalid-contents")
            if oid == self.player:
                _require(room == self.cell and template.startswith("object/creature/player/"), "misplaced-owner")
            elif template.lower().startswith("object/creature/player/"):
                raise _Refused("other-player")
            found[oid] = room, template
        # An empty or incomplete enumeration cannot witness an occupied room.
        _require(self.player in found, "owner-absent")
        return found

    def baseline(self, opened):
        fields, _ = self.request("scenarioBaseline")
        _match(fields, version="1", player=self.player, scene=self.scene, open=opened,
               test_vars="false", snapshots="false")

    def tagged(self, opened, expected):
        # An inconsistent or incomplete list must block destructive cleanup
        # even if a subsequent read could appear clean.
        self.membership_uncertain = True
        fields, rows = self.request("scenarioList", self.scenario)
        n = str(len(expected))
        _match(fields, scenario=self.scenario, open=opened, scene=self.scene, count=n, created=n, live=n, rows=n)
        found = {}
        for row in rows:
            parts = row.split(",")
            _require(len(parts) == 4, "malformed-tag")
            oid, template, where, distance = parts
            _require(oid not in found and where == "building" and re.fullmatch(r"[0-9]{1,10}\.[0-9]", distance),
                     "invalid-tag")
            found[oid] = template
        _require(found == expected, "tag-mismatch")
        self.membership_uncertain = False

    def place(self, args):
        template, building, cell = args[:3]
        created, _ = self.request("createInCell", *args)
        _match(created, scenario=self.scenario, template=template, building=building, cell=cell)
        oid = created["object"]
        _require(_oid(oid) and oid not in (building, self.player, self.owner_cell) and oid not in self.original
                 and oid not in self.created, "invalid-object")
        self.created[oid] = template
        self.result["created"] += 1
        self.check_pose(oid, args)

    def check_pose(self, oid, args):
        template, building, cell, *coords = args
        pose, _ = self.request("scenarioPose", self.scenario, oid)
        _match(pose, version="1", scenario=self.scenario, object=oid, building=building,
               cell=cell, template=template)
        squared = 0
        for axis, wanted in zip(("x", "y", "z", "yaw"), coords):
            value = pose[axis]
            _require(_DECIMAL.fullmatch(value), "invalid-coordinate")
            measured = Fraction(value)
            difference = abs(measured - Fraction(wanted))
            if axis == "yaw":
                _require(abs(measured) <= 360, "invalid-yaw")
                delta = difference % 360
                _require(min(delta, 360 - delta) <= Fraction(1, 100), "pose-yaw")
            else:
                _require(difference <= Fraction(1, 1000), "pose-" + axis)
                squared += difference ** 2
        _require(squared <= Fraction(1, 1_000_000), "pose-distance")

    def apply(self):
        self.owner(first=True)
        self.original = self.contents()
        _require(all(oid == self.player or room != self.cell
                     for oid, (room, _) in self.original.items()), "room-occupied")
        _require(len(self.original) + len(self.ordered) <= _MAX_ROWS, "contents-cap")
        self.tagged(_NONE, {})
        self.baseline(_NONE)

        self.cleanup["status"] = "open-unconfirmed"
        begin, _ = self.request("scenarioBegin", self.scenario)
        _match(begin, scenario=self.scenario, already="false", scene=self.scene)
        self.fresh = True
        _match(begin, cap=str(SCENARIO_CREATE_MAX))
        self.baseline(self.scenario)
        self.tagged(self.scenario, {})
        for args in self.ordered:
            self.place(args)
        self.tagged(self.scenario, self.created)
        self.confirm_contents("applied-contents")
        # Later placements can displace earlier ones. Count each piece only
        # after its second read, in the same order as the acknowledged creates.
        for oid, args in zip(self.created, self.ordered, strict=True):
            self.check_pose(oid, args)
            self.result["checked"] += 1
        self.result["pose_verified"] = True
        self.result["applied"] = True

    def confirm_contents(self, reason):
        # An incomplete census or another player invalidates exclusive access.
        # Do not let a later successful tag lookup erase that uncertainty.
        self.membership_uncertain = True
        expected = {oid: (self.cell, template) for oid, template in self.created.items()}
        _require(self.contents() == self.original | expected, reason)
        self.membership_uncertain = False

    def finish(self):
        # scenarioEnd clears bot-wide vars and snapshots and destroys every
        # reachable tag for this name. Never adopt an unacknowledged ID, even
        # if the last create may have landed before a disconnect.
        _require(not self.membership_uncertain, "unconfirmed-membership")
        self.baseline(self.scenario)
        self.tagged(self.scenario, self.created)
        # A full pose pass may have elapsed since the last room census.
        self.owner()
        self.confirm_contents("pre-cleanup-contents")
        self.cleanup["attempted"] = True
        ended, _ = self.request("scenarioEnd", self.scenario)
        _match(ended, scenario=self.scenario, scene=self.scene, was_open="true", open=_NONE,
               failed="0", leaked="0", leaked_ids=_NONE, with_container="0",
               test_vars_cleared="false", snapshots_cleared="false")
        _require(ended["destroyed"] == str(len(self.created)), "destroyed-count")
        self.cleanup["destroyed"] = int(ended["destroyed"])
        self.baseline(_NONE)
        self.tagged(_NONE, {})
        self.owner()
        _require(self.contents() == self.original, "restoration-mismatch")
        self.result["restored"] = True
        self.cleanup.update(ok=True, status="verified")

    def run(self):
        try:
            self.apply()
        except _Refused as failure:
            self.result.update(stage=self.stage, status=str(failure))
        finally:
            if self.fresh:
                try:
                    self.finish()
                except _Refused as failure:
                    self.cleanup.update(stage=self.stage, status=str(failure))
                    if self.result["applied"]:
                        self.result.update(stage=self.stage, status="cleanup-failed")
        if self.result["applied"] and self.cleanup["ok"]:
            self.result.update(ok=True, stage="complete", status="verified")
        return self.result


def rehearse(call, *, role, scenario, building, cell, placements):
    """Arrange, measure and remove one already reviewed room in order.

    call(options) returns only the parsed reply of the dedicated fixture bot.
    Use a fresh scenario name. The owner must stay in the target room and
    appear in its contents. The target room may contain only the owner.
    Invalid inputs raise ValueError before any call. A returned report is JSON
    safe. Both placement and verified restoration are required for ok=True.
    Restoration compares direct room membership, the full owner inspection
    and bot fixture state. It cannot prove poses of pre-existing props,
    visual quality or durability.
    checked counts poses reverified after all creates. Reads are sequential.
    Cleanup requires complete matching membership immediately before ending.
    An unacknowledged addition requires inspection on the dedicated fixture.
    """
    if not callable(call):
        raise ValueError("Invalid fixture callback")  # noqa: TRY004 - public validation contract.
    ordered = _plan(role, scenario, building, cell, placements)
    return _Rehearsal(call, role, scenario, building, cell, ordered).run()
