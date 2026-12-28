"""C766AUTO Medic. One authenticated, already observed peer. No login or cleanup."""
import json
import fresh_dialog
import math
import re
import time

import medic725 as medic
import fresh_peer as ordinary727
from swg_test_studio.pull_board import fingerprint, hex_digest, require


ERR = "Incomplete fresh Medic observation"
_POOLS = {"health":"health", "action":"action", "maxHealth":"max_health", "maxAction":"max_action"}


def _task(t):
    require(t["id"] == "Controller-P03-727" and t["scope766"] == "C766AUTO"
            and "scope756" not in t and "scope762" not in t
            and t["kind"] == "ordinary" and t["plan_kind"] == "protocol"
            and t["scene"] == "tatooine" and t["mode"] == "medic725"
            and t["command"] == medic.COMMAND and t["tester"] in ("W2","W3","W7","W8")
            and re.fullmatch(r"qa(?:0[1-9]|10)", t["slot"])
            and re.fullmatch("[0-9a-f]{32}", t["attempt"]) and int(t["attempt"], 16)
            and all(hex_digest(t[k]) != "0"*64 for k in ("scope", "digest", "generation", "profile",
                                                          "setup", "actor_binding", "player_utility", "build"))
            and type(t["expires"]) is int and t["expires"] > time.time(), ERR)


def _receipt(task, r, before=None):
    """The exchange verifies the files, the operator verifies the actual recipe and pair."""
    require(r["status"] == "ready" and r["recipe"] == "medic727"
            and r["profession"] == "medic_1a" and r["expertise"] == "expertise_me_reckless_stimulation_1"
            and r["command"] == task["command"] and r["level"] == 26
            and all(r[k] == task[k] for k in ("attempt","generation"))
            and re.fullmatch("[1-9][0-9]{0,18}", r["actor"]) and 1 < int(r["actor"]) < 2**63
            and fingerprint(["object", r["actor"]]) == task["actor_binding"]
            and all(type(r[k]) is int for k in ("level", "observed_ms", *_POOLS.values()))
            and all(type(r[k]) in (int, float) and math.isfinite(r[k])
                    for k in ("health_regen","action_regen"))
            and r["health"] == r["max_health"] > 1100 and r["max_action"] > 1200, ERR)
    if any(k in r for k in medic.CHECKS):
        require(all(r.get(k) is True for k in medic.CHECKS), ERR)
    if before is None:
        require(r["action"] == r["max_action"], ERR)
    else:
        require(all(r[k] == before[k] for k in ("actor","request_sha","nonce","max_health","max_action"))
                and r["observed_ms"] >= before["observed_ms"] and r["health_regen"] == r["action_regen"] == 0
                and r["action"] == r["max_action"]-1200, ERR)
    return r


def _gate(task, gate, receipt, previous=None):
    require(set(gate) == medic.GATE and gate["actor"] == receipt["actor"]
            and all(gate[k] == task[k] for k in ("attempt","scope","generation","command"))
            and all(type(gate[k]) is int and 0 <= gate[k] <= 0xffffffff
                    for k in medic.GATE - {"actor","attempt","scope","generation","command"})
            and gate["life"] > 0 and 0x40000000 < gate["sequence"] < 0x80000000
            and all(gate[k] == receipt[j] for k,j in _POOLS.items()), ERR)
    if previous is not None:
        require(gate == dict(previous,action=previous["action"]-1200,revision=previous["revision"]+1), ERR)
    return {k:gate[k] for k in ("command", *_POOLS)}


def _setup(row):
    # Only bounded categories from the same observation can leave the worker.
    issue = row["issue"]
    if "dialog" in row:
        require(issue in ("context-page", "context-page-order", "context-consequential"), ERR)
        dialog = fresh_dialog.project(row["dialog"])
        clean = dict(row)
        del clean["dialog"]
        return dict(_setup(clean), dialog=dialog)
    if issue in ("level","expertise-root","context-peer","context-choice","context-consequential",
                 "context-page-order","context-page"):
        require(row["phase"] == "blocked", ERR)
        medic._setup756(dict(row, issue=None))
    else:
        medic._setup756(row)
    require(row["phase"] in ("loading","blocked","learned") and row["posture"] is None
            and row["attempted"] is False and row["sent"] is False, ERR)
    return row


def run(task, peer, exchange, record):
    """Record only the measured command/pools at each irreversible boundary."""
    _task(task)
    task = dict(task)
    output = dict(mode="medic725",status=None,setup756=None,attempted=False,sent=False,
                  measurement=None,issue=None)
    gate = None
    stage = "setup"

    def guard():
        peer.window.guard()
        require(peer.matched_clocks == 2 and task["expires"] > time.time() and peer.quiet(), ERR)

    def request(op):
        guard()
        peer.send("next "+json.dumps(dict(op=op)))
        row = peer.receive("step", 5)
        require(row.pop("event") == "step", ERR)
        guard()
        return row

    def observe(armed):
        # A short wait for ordinary client frames, never a second helper call.
        end = time.monotonic()+8
        while True:
            s = output["status"] = medic._status(request("status"), True)
            if s["issue"] or s["ordinary"] is False or s["not_in_combat"] is False:
                return False
            x = output["setup756"] = _setup(request("setup"))
            if (x["phase"] == "learned" and x["issue"] is None and x["medic"] is True
                and x["level"] == 26 and x["rank"] == s["rank"] == 1 and x["unspent"] == 0
                and x["ground"] is True and s["posture"] == "permitted"
                and all(s[k] is True for k in medic.CONDITIONS if k not in ("rank_one","room"))
                and s["eligible"] is armed and s["room"] is armed):
                return True
            if (time.monotonic() >= end or x["issue"] not in
                (None,"level","readback","expertise-root","inconsistent","posture")):
                return False
            time.sleep(.1)

    def approve(row):
        nonlocal gate
        guard()
        require(gate is None, ERR)
        public = _gate(task, row, live, arm)
        gate = dict(row)
        require(record("cast", public) is not False, ERR)
        guard()
        # A lost reply after the authorization write leaves dispatch unknown.
        output.update(attempted=None,sent=None)
        return dict(gate, **checks)

    try:
        guard()
        setup = _receipt(task, exchange.setup())
        if not observe(False):
            return dict(output,issue=output["status"]["issue"] or "setup")
        stage = "arm"
        arm = request("arm")
        public = _gate(task, arm, setup)
        require(record("arm", public) is not False, ERR)
        guard()
        live = _receipt(task, exchange.cast(dict(arm)), setup)
        if not observe(True):
            return dict(output,issue=output["status"]["issue"] or "pool-readback")
        stage = "controls"
        if any(k in live for k in medic.CHECKS):
            checks = {k:live[k] for k in medic.CHECKS}
        else:
            checks = ordinary727._current_flags(task, dict(output["status"]))
        require(set(checks) == set(medic.CHECKS) and all(v is True for v in checks.values()), ERR)
        guard()
        stage = "cast"
        pipe = ordinary727.Steps(peer, lambda status: guard())
        pipe.status = output["status"]
        result = pipe.step("cast", approve=approve)
        require(set(result) == {"attempted","sent"} and type(result["attempted"]) is bool, ERR)
        if result["attempted"] is False:
            require(result["sent"] is False, ERR)
            return dict(output,attempted=False,sent=False,issue="withheld")
        require(gate is not None and (result["sent"] is True or result["sent"] is None), ERR)
        output.update(result)
        stage = "observation"
        time.sleep(3.25)
        guard()
        measurement = medic._measure(pipe.step("finish"), gate)
        output.update(measurement=measurement,issue=measurement["fault"] if result["sent"] else "send-uncertain")
    except Exception:
        output["issue"] = stage+"-unverified"
    return output
