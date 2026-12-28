"""Private C727FLOW protocol hook. No enrollment, launch, grant or replay."""
import math
import re
import time
from swg_test_studio.pull_board import fingerprint, hex_digest, require

FAMILY = "me_reckless_stimulation"
COMMAND = FAMILY+"_1"
RANKS = {FAMILY+"_"+str(n): (n, gain, cost) for n,(gain,cost) in enumerate((
        (1000,1100), (1500,1300), (2000,1700), (2500,2200), (3000,2600), (3500,3000)), 1)}
ERR = "Unverified ranked Medic observation"
CHECKS = ("cleanModifiers", "noSickness", "cooldownReady", "uncontended")
CONDITIONS = ("ordinary", "live", "learned", "rank_one", "expertise", "not_in_combat",
              "posture_ok", "room", "health_above_cost", "pools")
FRAME_STAGES = ("envelope", "scene", "dialog", "owner-envelope", "skills-base", "skills-delta",
                "skills-profession", "skills-fields", "skills-sibling", "skills-armed",
                "skills-counter", "skills-op", "skills-name", "skills-replay", "skills-member", "skills-tail",
                "commands", "posture", "pools-base", "pools-delta", "owner-index", "gate")
GATE = {"actor", "sequence", "life", "health", "action", "maxHealth", "maxAction",
        "revision", "maxRevision", "attempt", "scope", "generation", "command"}


def _current(t):
    require(t["id"] == "Controller-P03-727" and t["plan_kind"] == "protocol"
            and ((t["tester"] == "W2" and t["slot"] in ("epsilon","delta") and t["command"] == COMMAND)
                 or (t["tester"] == "W3" and t["slot"] == "iota" and t["command"] == FAMILY))
            and t["kind"] == "ordinary" and t["mode"] == "medic725" and
            t["scene"] == "tatooine" and
            re.fullmatch("[a-f0-9]{32}", t["attempt"]) and t["attempt"] != "0"*32 and
            all(hex_digest(t[k]) != "0"*64 for k in ("scope", "generation", "digest", "profile",
                                                     "build", "setup", "player_utility"))
            and type(t["expires"]) is int and time.time() < t["expires"], ERR)


def _status(s, family):
    known = set(CONDITIONS)
    fields = {"issue", "eligible"}
    if family:
        fields.add("rank")
        # Historical E746 results have neither category. Do not reconstruct them.
        if "frame_stage" in s or "posture" in s:
            fields.update(("frame_stage", "posture"))
            require(fields.issubset(s) and (s["frame_stage"] in FRAME_STAGES
                    if s["issue"] == "frame" else s["frame_stage"] is None)
                    and s["posture"] in (None, "permitted", "seated", "other")
                    and s["posture_ok"] is (None if s["posture"] is None else s["posture"] == "permitted"), ERR)
        known.remove("rank_one")
        require(s["rank"] is None or type(s["rank"]) is int and 1 <= s["rank"] <= 6, ERR)
    require(type(s) is dict and set(s) == known | fields
            and all(s[k] is None or type(s[k]) is bool for k in known)
            and s["issue"] in (None, "stopped", "transfer", "logout", "dialog", "other-command",
                               "role", "owner-lifetime", "changed", "frame", "send-uncertain", "rejected")
            and type(s["eligible"]) is bool, ERR)
    if s["eligible"]:
        require(s["issue"] is None and all(s[k] is True for k in known) and (not family or s["rank"] is not None), ERR)
    return dict(s)


def _gate(task, row):
    _current(task)
    require(type(row) is dict and set(row)==GATE and row["command"] in RANKS and
            task["command"] in (FAMILY, row["command"]), ERR)
    _, gain, cost = RANKS[row["command"]]
    require(
            all(row[k] == task[k] for k in ("attempt", "scope", "generation"))
            and re.fullmatch("[1-9][0-9]{0,18}", row["actor"]) and 1 < int(row["actor"]) < 2**63
            and task["actor_binding"] in (None, fingerprint(["object", row["actor"]]))
            and all(type(row[k]) is int and 0 <= row[k] <= 0xffffffff
                    for k in GATE - {"actor", "command", "attempt", "scope", "generation"})
            and 0x40000000 < row["sequence"] < 0x80000000 and row["life"] > 0
            and cost < row["health"] <= row["maxHealth"]
            and row["maxAction"]-row["action"] >= gain, ERR)
    return dict(row)


def _measure(row, gate):
    # Only W2's typed receive projection enters the report. Reject extra
    # fields rather than copy invalid rows or any raw peer data.
    def numbers(v, keys):
        require(type(v) is dict and set(v) == set(keys.split())
                and all(type(x) in (int, float) and math.isfinite(x) for x in v.values()), ERR)
    rank = RANKS[gate["command"]][0]
    pools = "health action maxHealth maxAction"
    require(set(row) == set(("command requestedRank timerRank ack failed startRevision endRevision "
            "maxRevision cooldown feedback before changes after delta laterPoolWrites interference fault windowUs").split())
            and row["command"] == gate["command"] and type(row["requestedRank"]) is int and row["requestedRank"] == rank
            and (row["timerRank"] is None or type(row["timerRank"]) is int and row["timerRank"] == rank) and (row["failed"] is None or type(row["failed"]) is bool)
            and row["fault"] in (None, "ambiguous-or-incomplete-frame", "owner-context-changed",
                                 "pool-stream-discontinuity", "owner-context-unavailable")
            and row["interference"] in ("possible", "unknown") and all(type(row[k]) is int
                for k in ("startRevision", "endRevision", "maxRevision", "laterPoolWrites", "windowUs")), ERR)
    numbers(row["before"], pools)
    require(row["before"] == {k:gate[k] for k in pools.split()} and
            row["startRevision"] == gate["revision"] and row["maxRevision"] == gate["maxRevision"], ERR)
    for k, fields in (("ack","wait result detail us"), ("cooldown","current maximum us"),
                      ("delta","healthSpent actionGained"), ("after", pools)):
        if row[k] is not None:
            numbers(row[k], fields)
    if row["feedback"] is not None:
        value = dict(row["feedback"])
        key = value.pop("key")
        require(key in ("spam:plus_action", "spam:low_health", "spam:full_action_pool"), ERR)
        numbers(value, "gain us" if key == "spam:plus_action" else "us")
    require(type(row["changes"]) is list and len(row["changes"]) <= 2, ERR)
    for change in row["changes"]:
        value = dict(change)
        require(value.pop("field") in ("health", "action"), ERR)
        numbers(value, "value us")
    return row


def _setup756(s):
    require(type(s) is dict and set(s)==set("phase medic level unspent eligible rank issue attempted sent posture ground".split())
            and s["phase"] in ("loading","learned","blocked","available","pending")
            and s["eligible"] is (s["phase"]=="available")
            and s["posture"] in (None,"available","pending","stood")
            and s["issue"] in (None,"profession-frame","skills-frame","lifetime","expired","context","changed",
                  "readback","inconsistent","collision","profession","points","posture","send-uncertain")
            and all(s[k] is None or type(s[k]) is bool for k in ("medic","ground","sent"))
            and type(s["attempted"]) is bool
            and all(s[k] is None or type(s[k]) is int and 0<=s[k]<=n
                    for k,n in (("rank",6),("level",90),("unspent",90))), ERR)
    if s["phase"]=="available" or s["attempted"]:
        if s["phase"]!="blocked":
            require(s["medic"] is True and s["level"] and s["level"]>=26,ERR)
    if s["phase"]=="available":
        require(not s["attempted"] and s["sent"] is False and s["rank"] is None and
                type(s["unspent"]) is int and s["unspent"]>=13,ERR)
    return dict(s)


def run(task, peer, approve):
    """Already signed, checked, connected, two-clock peer. Caller always leaves."""
    _current(task)
    out = dict(mode="medic725", status=None, attempted=False, sent=False, measurement=None, issue=None)
    gate = None
    def reply(request):
        nonlocal gate
        require(gate is None, ERR)
        gate = _gate(task, request)
        require(RANKS[gate["command"]][0] == out["status"].get("rank", 1), ERR)
        evidence = approve(dict(gate))
        require(type(evidence) is dict and set(evidence) == set(CHECKS)
                and all(evidence[k] is True for k in CHECKS), ERR)
        _current(task)
        return dict(gate, **evidence)

    try:
        setup=task.get("scope756") is not None
        if setup:
            require(task["scope756"]=="C741POOL-A729" and task["tester"]=="W3" and task["slot"]=="iota",ERR)
        deadline = time.monotonic()+8
        prepared=set()
        while True:
            status = out["status"] = _status(peer.step("status"), task["command"] == FAMILY)
            if setup and not status["issue"]:
                x=out["setup756"]=_setup756(peer.setup("setup"))
                if x["phase"]=="loading" or x["posture"]=="pending" or x["phase"]=="pending":
                    if time.monotonic()>=deadline:
                        out["issue"]="setup-incomplete"
                        return out
                    time.sleep(.15)
                    continue
                if x["ground"] is not True:
                    out["issue"]="footing"
                    return out
                if x["posture"]=="available" or x["phase"]=="available":
                    action="stand" if x["posture"]=="available" else "expertise"
                    require(action not in prepared and "expertise" not in prepared and
                            all(status[k] is True for k in ("ordinary","live","pools","not_in_combat")),ERR)
                    if action=="stand":
                        require(status.get("posture")=="seated" and (x["phase"]=="learned" or
                                x["phase"]=="blocked" and x["issue"]=="posture" and x["medic"] is True
                                and x["unspent"] is not None and x["unspent"]>=13),ERR)
                    else:
                        require(status["posture_ok"] and status["learned"] is status["expertise"] is False,ERR)
                    prepared.add(action)
                    out["setup756"]=_setup756(peer.setup(action))
                    deadline=time.monotonic()+8
                    continue
                if x["phase"]!="learned" or ("expertise" in prepared and x["sent"] is not True):
                    out["issue"]="setup"
                    return out
                require(x["rank"]==status["rank"] and x["rank"] is not None and
                        (not prepared or "stand" not in prepared or x["posture"]=="stood"),ERR)
            if status["eligible"]:
                break
            if status["issue"] or any(status.get(k) is False for k in CONDITIONS if k not in ("live","pools")) or time.monotonic() >= deadline:
                out["issue"] = status["issue"] or "setup"
                return out
            time.sleep(.15)
        _current(task)
        out.update(attempted=None, sent=None)
        send = peer.step("cast", approve=reply)
        require(type(send) is dict and set(send)=={"attempted","sent"} and type(send["attempted"]) is bool, ERR)
        if not send["attempted"]:
            require(send["sent"] is False, ERR)
            out.update(attempted=False, sent=False, issue="withheld")
            return out
        require(gate and (send["sent"] is True or send["sent"] is None), ERR)
        out.update(send)
        # The raw observer remains active continuously, independent of this
        # wait. It retains the first writes and counts any later pool ticks.
        time.sleep(3.25)
        measured = _measure(peer.step("finish"), gate)
        out.update(measurement=measured, issue=measured["fault"] if send["sent"] else "send-uncertain")
    except Exception:
        out["issue"] = "unverified"
    return out
