"""C766AUTO Palace. A single already observed peer, no old quest channel or return leg."""
import json
import fresh_dialog
import math
import re
import time

from fresh_requirements import requirements
from swg_test_studio.pull_board import fingerprint, hex_digest, require


ERR = "Unverified disposable Palace observation"
CASE = "Controller-P01-77"
_SPEC = requirements(CASE, {})
_SPAWN, _PROOF = _SPEC["setup"]["spawn"], _SPEC["proof"]
_ROOMS = ("exterior foyer hall1 stairs1 office hall2 hall4 hall9 hall8 hall9 hall4 "
          "throneroom display stairs5 stairs6 garage2 garage1").split()
_ROUTE = {c: (name, str(int(_PROOF["building"])+c) if c else "0")
          for c, name in zip(_PROOF["cells"], _ROOMS)}
_FLAGS = {"jabba_credit", "jabba_active", "clone_relics_active", "clone_relics_completed", "legacy", "space"}
_ISSUES = set(("scope dialog-blocked dialog-pending self-ended self-scene origin inventory self-loading "
               "role-loading posture-loading combat-loading origin-loading inventory-loading ordinary "
               "posture-unsafe transfer dialog changed-lifetime parent-correction movement-correction "
               "packet palace cell unconfirmed-self self unexpected-cell walk-blocked sequence history "
               "clock unavailable history-changed warning self-frame role-frame role-elevated combat-frame "
               "posture-frame combat-active piloting ground-unsafe").split())


def _task(t):
    require(t["id"] == CASE and t["mode"] == "palace723" and t["scope766"] == "C766AUTO"
            and t["kind"] == "ordinary" and t["plan_kind"] == "protocol" and t["scene"] == "tatooine"
            and t["cohort"] == "unclassified" and not {"scope756", "scope762", "command"}.intersection(t)
            and t["tester"] in ("W2","W3","W7","W8") and re.fullmatch("qa(?:0[1-9]|10)", t["slot"])
            and re.fullmatch("[a-f0-9]{32}", t["attempt"]) and int(t["attempt"], 16)
            and all(hex_digest(t[k]) != "0"*64 for k in ("scope", "digest", "generation", "profile",
                                                          "setup", "actor_binding", "player_utility", "build"))
            and type(t["expires"]) is int and t["expires"] > time.time(), ERR)


def _receipt(t, r):
    require(r["status"] == "ready" and r["recipe"] == "palace77" and r["scene"] == "tatooine"
            and r["generation"] == t["generation"] and r["attempt"] == t["attempt"]
            and re.fullmatch("[1-9][0-9]{0,18}", r["actor"]) and 1 < int(r["actor"]) < 2**63
            and fingerprint(["object", r["actor"]]) == t["actor_binding"]
            and type(r["observed_ms"]) is int and type(r["posture"]) is int
            and type(r["theme_park_jabba"]) is type(r["space_access_jabba"]) is bool, ERR)


def _pose(task, setup, r, n, observed):
    _receipt(task, r)
    require(type(r["index"]) is int and r["index"] == n and
            all(setup[k] == r[k] for k in ("request_sha","nonce","actor"))
            and observed <= r["observed_ms"] < setup["observed_ms"] + 900000
            and hex_digest(r["read_sha"]) != "0"*64 and type(r["parent"]) is str
            and all(type(r[k]) is list and len(r[k]) == 3 for k in ("local","world"))
            and all(type(x) in (int,float) and math.isfinite(x) for x in (*r["local"],*r["world"],r["yaw"])), ERR)
    # The callback never returns an actor identifier, access payload or movement instruction.
    return dict(phase="SITE", scene="terrain/tatooine.trn", receipt=fingerprint(r),
                legacy="present-unknown" if r["theme_park_jabba"] else "absent",
                space="present-unknown" if r["space_access_jabba"] else "absent",
                **{k:r[k] for k in ("parent","local","world","yaw","posture")})


def _history(h):
    if h is None:
        return False
    require(set(h) == _FLAGS | {"revision","holiday","offers","old_warning"}
            and (h["revision"] is None or type(h["revision"]) is int and 0 <= h["revision"] <= 0xffffffff)
            and all(v is None or type(v) is bool for k,v in h.items() if k != "revision")
            and h["holiday"] is h["offers"] is None, ERR)
    return h["revision"] is not None and all(h[k] is False for k in _FLAGS) and h["old_warning"] is None


def _report(r, prior, legs, parents):
    """Only bounded evidence may leave the private transport."""
    if "dialog" in r:
        require(r.get("issue") == "dialog-blocked", ERR)
        dialog = fresh_dialog.project(r["dialog"])
        clean = dict(r)
        del clean["dialog"]
        return dict(_report(clean, prior, legs, parents), dialog=dialog)
    require(set(r) == {"stage","cohort","before","after","issue","phase","rooms","warnings","last","entered"}
            and r["stage"] in ("approach","walk","done") and r["cohort"] in ("unclassified","fresh")
            and r["phase"] in (None,"SITE") and (r["issue"] is None or r["issue"] in _ISSUES)
            and (not prior or r["before"] == prior["before"] and r["rooms"][:legs-1] == prior["rooms"])
            and len(r["rooms"]) <= legs and len(r["warnings"]) <= 8, ERR)
    fresh, final = _history(r["before"]), _history(r["after"])
    for w in r["warnings"]:
        require(set(w) == {"key","stage","leg","serial"} and w["key"] in _PROOF["reject_warning_keys"]
                and w["stage"] in ("approach","walk") and type(w["leg"]) is int and 0 <= w["leg"] <= legs
                and type(w["serial"]) is int and 0 <= w["serial"] <= len(parents), ERR)
    last = r["last"]
    if last is not None:
        require(set(last) == {"room","cell","serial"} and type(last["serial"]) is int
                and 1 <= last["serial"] <= len(parents)
                and (last["room"] is last["cell"] is None or
                     type(last["cell"]) is int and _ROUTE[last["cell"]][0] == last["room"]), ERR)
    serial, entered = 0, []
    for i,row in enumerate(r["rooms"], 1):
        cell = _PROOF["cells"][i]
        name,parent = _ROUTE[cell]
        require(set(row) == {"room","cell","serial","returning","parent"} and row["returning"] is False
                and type(row["cell"]) is int and row["cell"] == cell and row["room"] == name
                and type(row["serial"]) is int and serial < row["serial"] <= len(parents)
                and parents[row["serial"]-1] == row["parent"] == parent, ERR)
        serial = row["serial"]
        if name in {p["room"] for p in _PROOF["required_passages"]}:
            entered.append(name)
    require(entered == r["entered"], ERR)
    if r["issue"] is None:
        require(fresh and r["cohort"] == "fresh" and not r["warnings"] and r["phase"] == "SITE"
                and last and last["serial"] == len(parents) and len(r["rooms"]) == legs
                and last["cell"] == _PROOF["cells"][legs] and parents[-1] == _ROUTE[last["cell"]][1]
                and (serial == len(parents) if legs else len(parents) == 1)
                and (r["stage"] == "done" and final if legs == 16 else
                     r["stage"] == "walk" and r["after"] is None), ERR)
    return r


def run(task, peer, exchange, record):
    """A766 pre-entry is already armed. One walk after actual fresh eligibility only."""
    _task(task)
    task = dict(task)
    progress, parents = None, []
    reading = ended = False
    stage, issue = "setup", None

    def guard():
        peer.window.guard()
        require(peer.matched_clocks == 2 and task["expires"] > time.time() and peer.quiet(), ERR)

    try:
        guard()
        setup = exchange.setup()
        _receipt(task, setup)
        xyz = [setup[k] for k in "xyz"]
        require(setup["parent"] == "0" and setup["posture"] == 0
                and not setup["theme_park_jabba"] and not setup["space_access_jabba"]
                and all(type(x) in (int,float) and math.isfinite(x) for x in xyz)
                and math.dist(xyz, _SPAWN["world_xyz"]) <= _SPAWN["tolerance_m"], ERR)
        observed = setup["observed_ms"]
        for legs in range(len(_PROOF["cells"])):
            stage = "walk" if legs else "approach"
            guard()
            if legs == 1:
                require(record("walk", dict(cohort="fresh",cell=0,parent="0")) is not False, ERR)
                guard()
            peer.send("next "+json.dumps(dict(op=stage)))
            while True:
                packet = peer.receive(("quest_step","step"), 32)
                event = packet.pop("event")
                guard()
                if event == "step":
                    progress = _report(packet, progress, legs, parents)
                    issue = progress["issue"]
                    break
                n = len(parents)+1
                require(event == "quest_step" and set(packet) == {"action","serial"}
                        and packet["action"] == "self" and type(packet["serial"]) is int
                        and packet["serial"] == n <= 2048, ERR)
                reading = False
                row = exchange.self(n)
                pose = _pose(task, setup, row, n, observed)
                observed, reading = row["observed_ms"], True
                guard()
                parents.append(pose["parent"])
                peer.send("quest-reply "+json.dumps(dict(serial=n,pose=pose),separators=(",",":"),allow_nan=False))
            if issue:
                break
    except Exception:
        issue = stage+"-unverified"
    if reading:
        try:
            peer.window.guard()
            exchange.end()
            ended = True
        except Exception:
            issue = issue or "reader-end-unverified"
    # "Measured" records a completed observation, including direct contrary
    # evidence. Neither loss of a callback nor an unknown flag is a verdict.
    measured = bool(ended and progress and progress["cohort"] == "fresh" and (
        progress["stage"] == "done" and issue is None or
        issue == "warning" and any(w["stage"] == "walk" for w in progress["warnings"]) or
        issue == "history-changed" and any((progress["after"] or {}).get(k) is True for k in _FLAGS)))
    return dict(mode="palace723", progress=progress, reads=len(parents), reader_ended=ended,
                issue=issue, measured=measured)
