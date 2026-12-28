"""One genuine regular gloves Confirm for one owner of a fresh A766 reward."""
import hashlib
import json
from pathlib import Path
import re
import time

from swg_test_studio.pull_board import fingerprint, require

WORKER = Path(__file__).with_suffix(".mjs")
ERR = "Incomplete fresh Scout observation"
PIECE = "gloves_camo"
KEY = "armor_scouttrooper_gloves_camo_04_01"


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

    def send(op, details):
        guard()
        peer.send("next " + json.dumps(dict(op=op, stage=details), separators=(",", ":")))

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
        send("status", None)
        row = peer.receive("step", 7)
        require(row["event"] == "step" and row["in_combat"] is False and all(row[k] is True for k in (
            "ordinary", "no_transfer", "no_open_prompts", "direct", "combat_known", "eligible")), ERR)
        send("worn", item)
        fixed = {k:t[k] for k in ("id","tester","slot","attempt","generation","build","expires")}
        fixed.update(event="scout_gate", action="worn", actorHash=t["actor_binding"], piece=PIECE,
                     item=item["item"], previous=item["receipt"])
        for stage, step in (("equip","transfer"), ("confirm","answer")):
            row = peer.receive(("scout_gate", "step"), 18)
            gate = dict(fixed, step=step)
            if step == "answer":
                require(_digest(row.get("page")), ERR)
                gate.update(page=row["page"], reply="Yes")
            require(row == gate, ERR)
            guard()
            require(record(stage, dict(item=item["item"], receipt=item["receipt"],
                                       step=step, page=gate.get("page"))) is not False, ERR)
            guard()
            out[stage+"_authorized"] = True
            if step == "transfer":
                out["pending"] = True
            peer.send("scout-yes")
        stage = "wear"
        row = peer.receive("step", 18)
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
    return out
