"""One genuine regular gloves Confirm for one owner of a fresh A766 reward."""
import hashlib
import json
import fresh_dialog
from pathlib import Path
import re
import time

from swg_test_studio.pull_board import fingerprint, require

WORKER = Path(__file__).with_suffix(".mjs")
ERR = "Incomplete fresh Scout observation"
PIECE = "gloves_camo"
KEY = "armor_scouttrooper_gloves_camo_04_01"
_OWNER_REASONS = frozenset("""
    scene owner-lifetime owner-frame owner-admin owner-admin-unconfirmed owner-baseline-format
    owner-delta-before-base owner-delta-format owner-recreated owner-map-unbound owner-counter-invalid
    owner-command-gap owner-replay-conflict owner-replay-unbound owner-history-limit mode-missing
    inventory parent posture transfer combat-baseline combat-delta combat-conflict combat-active
    combat-missing not-bound stopped unavailable prompt prompt-choice prompt-consequential
    prompt-unknown prompt-stale prompt-changed prompt-associated prompt-unsupported
""".split())


def _digest(value):
    return type(value) is str and re.fullmatch("[0-9a-f]{64}", value) and int(value, 16)


def _id(value):
    return type(value) is str and re.fullmatch("[1-9][0-9]{0,18}", value) and 1 < int(value) < 2**63


def _stage(task, r, receipt):
    require(r["status"] == "ready" and r["recipe"] == "scout1002" and _digest(receipt)
            and all(r[k] == task[k] for k in ("attempt", "generation"))
            and all(_id(r[k]) for k in ("actor", "bag", "item"))
            and len({r["actor"], r["bag"], r["item"]}) == 3
            and fingerprint(["object", r["actor"]]) == task["actor_binding"]
            and r["key"] == KEY and r["pending"] is True and r["no_trade"] is True
            and all(type(r[k]) is int for k in ("level", "alignment", "pvp_type"))
            and (r["level"], r["alignment"], r["pvp_type"]) == (90, -615855020, 1), ERR)
    item = hashlib.sha256((task["attempt"] + ":" + r["item"]).encode("ascii")).hexdigest()
    return dict(piece=PIECE, action="setup", receipt=receipt, item=item, bag=r["bag"],
                type=r["pvp_type"], level=r["level"], faction=r["alignment"],
                pending=r["pending"], no_trade=r["no_trade"])


def _checkpoint(out, row):
    """Only categorical, post-transfer evidence can cross the private pipe."""
    if type(row) is not dict or row.get("event") != "step":
        return
    fields = {
        "checkpoint": ("entry", "transfer-send", "transfer-wait", "ownership", "prompt",
                       "answer-gate", "answer-send", "regular-parent", "worn-examine", "channel"),
        "detail": ("association", "callback", "buttons", "response", "sequence", "command",
                   "page-changed", "ownership", "lifetime", "unsafe", "pending", "wearer",
                   "incomplete", "authorization", "prompt-unrelated", "prompt-unsupported",
                   "prompt-stale", "unknown"),
        "command": ("accepted", "refused", "unknown"),
    }
    for key, allowed in fields.items():
        if type(row.get(key)) is str and row[key] in allowed:
            out["transfer_" + key] = row[key]
    if type(row.get("page_seen")) is bool:
        out["transfer_page_seen"] = row["page_seen"]


def run(task, peer, exchange, record):
    """After the two ordinary clocks. The supervisor owns all lifecycle decisions."""
    t = dict(task)
    out = dict(mode="scout1002", piece=PIECE, measured=False, issue=None,
               equip_authorized=False, confirm_authorized=False, pending=None,
               confirmed=None, regular_slot=None, no_trade=None, wearer_matches=None)
    stage = "scope"

    def guard():
        peer.window.guard()
        require(task == t and peer.matched_clocks == 2 and t["expires"] > time.time() and peer.quiet(), ERR)

    try:
        require(t["id"] == "W3-1002-scout" and t["scope766"] == "C766AUTO" and t["kind"] == "ordinary"
                and t["mode"] == "scout1002" and t["plan_kind"] == "protocol" and t["scene"] == "tatooine"
                and re.fullmatch(r"qa(?:0[1-9]|10)",t["slot"]) and t["tester"] in ("W2", "W3", "W7", "W8")
                and re.fullmatch("[a-f0-9]{32}", t["attempt"]) and int(t["attempt"],16)
                and all(_digest(t[k]) for k in ("scope","actor_binding","generation","profile",
                                                "build","setup","digest","player_utility")), ERR)
        guard()
        stage = "setup"
        ready = exchange.setup()
        item = _stage(t, ready, exchange.setup_sha)
        stage = "owner"
        owner_step = "status-guard"
        guard()
        owner_step = "status-send"
        peer.send('next {"op":"status","stage":null}')
        owner_step = "status-receive"
        row = peer.receive("step", 7)
        owner_step = "status-check"
        require(type(row) is dict and row.get("event") == "step", ERR)
        if "dialog" in row:
            require(row.get("no_open_prompts") is False and row.get("eligible") is False, ERR)
            out["dialog"] = fresh_dialog.project(row["dialog"])
        for field in ("in_combat", "ordinary", "no_transfer", "no_open_prompts", "direct",
                      "combat_known", "eligible"):
            value = row.get(field)
            if value is not (field != "in_combat"):
                out["owner_field"] = field
                out["owner_value"] = ("missing" if field not in row else "unknown" if value is None
                                      else value if type(value) is bool else "invalid")
                why = row.get("reason")
                if type(why) is str and why in _OWNER_REASONS:
                    out["owner_reason"] = why
                raise ValueError(ERR)
        owner_step = "worn-guard"
        guard()
        owner_step = "worn-send"
        peer.send("next " + json.dumps(dict(op="worn", stage=item), separators=(",", ":")))
        fixed = {k:t[k] for k in ("id","tester","slot","attempt","generation","build","expires")}
        fixed.update(event="scout_gate", action="worn", actorHash=t["actor_binding"], piece=PIECE,
                     item=item["item"], previous=item["receipt"])
        for stage, step in (("equip","transfer"), ("confirm","answer")):
            pipe = "receive-gate"
            row = peer.receive(("scout_gate", "step"), 18)
            _checkpoint(out, row)
            pipe = "terminal" if row.get("event") == "step" else "gate-match"
            gate = dict(fixed, step=step)
            if step == "answer":
                require(_digest(row.get("page")), ERR)
                gate.update(page=row["page"], reply="Yes")
            require(row == gate, ERR)
            pipe = "guard"
            guard()
            pipe = "reserve"
            require(record(stage, dict(item=item["item"], receipt=item["receipt"],
                                       step=step, page=gate.get("page"))) is not False, ERR)
            out[stage+"_authorized"] = True
            pipe = "send-guard"
            guard()
            if step == "transfer":
                out["pending"] = True
            pipe = "send"
            peer.send("scout-yes")
        stage = "wear"
        pipe = "receive-wear"
        row = peer.receive("step", 18)
        _checkpoint(out, row)
        pipe = "wear-evidence"
        require(row["event"] == "step" and row.get("issue") is None and row["action"] == "worn"
                and row["piece"] == PIECE and row["item"] == item["item"] and row["previous"] == item["receipt"]
                and row["reply"] == "Yes" and row["page"] == gate["page"]
                and row["prompt_binding"] in ("correlated","object")
                and row["regular_slots"] == ["gloves"] and row["before"]["link"] == "pending"
                and row["after"]["link"] == "wearer" and row["before"]["no_trade"] is True
                and row["after"]["no_trade"] is True
                and all(row[k] is True for k in ("transfer_attempted","answer_attempted","wearer_matches",
                    "no_trade","no_open_prompts","no_transfer","exclusive_clean_ordinary")), ERR)
        out.update(measured=True, confirmed=True, regular_slot="gloves", no_trade=True,
                   wearer_matches=True, prompt_binding=row["prompt_binding"])
    except (ValueError, KeyError, TypeError, TimeoutError, OSError):
        out["issue"] = stage
        if stage in ("equip", "confirm", "wear"):
            out["control_step"] = pipe
        if stage == "owner":
            out["owner_step"] = owner_step
    return out
