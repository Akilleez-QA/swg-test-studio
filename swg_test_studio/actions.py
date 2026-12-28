"""Typed, opt-in action fixtures. No user command, URL or executable fields."""
from copy import deepcopy
import re

from .model import exact


BAG = "object/tangible/inventory/shared_character_inventory.iff"
BOUQUET = "object/tangible/holiday/love_day/rewards_11/shared_love_day_prop_2011_flowers.iff"
TRADE = ("first", "second")
DUEL = ("attacker", "target")
CATALOG = {
    "trade_gift": ("trade", "gift", TRADE, "SWG-738/185 single item and return"),
    "trade_roundtrip": ("trade", "exchange", TRADE, "SWG-738/185 transfer control"),
    "trade_cancel": ("trade", "cancel_pre_accept", TRADE, "SWG-738/185 cancellation control"),
    "equip_return": ("equip", "equip", ("wearer",), "SWG-1087 right-hand control"),
    "equip_occupied": ("equip", "occupied_preflight", ("wearer",), "SWG-1087 no displacement"),
    "duel_clear": ("combat", "duel", DUEL, "SWG-859 eligibility control"),
    "duel_strike": ("combat", "strike", DUEL, "SWG-941 ground control"),
    "render_panel": ("graphical", "capture", ("viewer",), "SWG-726 rendered panel"),
    "close_panel": ("graphical", "escape", ("viewer",), "SWG-784 Examine overlay"),
}
SHA = re.compile("[0-9a-f]{64}")


def require(condition, reason):
    if not condition:
        raise ValueError(reason)


def sha(value):
    return isinstance(value, str) and SHA.fullmatch(value) and int(value, 16) != 0


def identifier(value):
    return (isinstance(value, str) and re.fullmatch("[1-9][0-9]{0,18}", value)
            and int(value) < 2**63)


def template(clients=4):
    example = {"schema_version": 1, "backend": "local-parity-node", "mode": "actions", "runs": [
        {"id": "trade_test", "suite": "trade_gift", "bindings": {"first":"alpha", "second":"beta"}},
        {"id": "duel_test", "suite": "duel_clear", "bindings": {"attacker":"alpha", "target":"beta"},
         "depends_on": ["trade_test"]},
        {"id": "equip_test", "suite": "equip_return", "bindings": {"wearer":"delta"}},
        {"id": "examine_view", "suite": "render_panel", "bindings": {"viewer":"gamma"}},
    ]}
    if clients < 4:
        example["runs"] = example["runs"][:2] if clients > 1 else []
        if clients != 2:
            slot = "gamma" if clients == 3 else "alpha"
            example["runs"].append({"id":"equip_test", "suite":"equip_return", "bindings":{"wearer":slot}})
    return example


def annotate(job):
    kind, case, roles, scope = CATALOG[job["suite"]["id"]]
    require(set(job["bindings"]) == set(roles), "Explicit action role assignments required")
    job.update(action=kind, intent=case, case=scope)


def control(job):
    kind = job["action"]
    members = {}
    for role, slot in job["bindings"].items():
        state = {"actor":""}
        if kind in ("trade", "equip"):
            state.update(inventory="", item="", parent="", arrangement=-1)
            state.update({"open":False} if kind == "trade" else {"hold_r":[]})
        elif kind == "combat":
            state.update(hp=0, combat=False, duels=[], queued=0, effects=0, auto=False)
        else:
            state.update(surface="", input="", panel="", keys_down=0, buttons_down=0, pending=0)
        members[role] = {"slot":slot, "consent_sha256":"", "baseline":state}
    options = {
        "trade": {"transferable":False, "empty":False, "return_capacity":False,
                  "items":{role:"" for role in members}, "templates":{},
                  "credits":{role:None for role in members}},
        "equip": {"unmodified_bouquet":False, "return_capacity":False, "templates":{}, "slots":{}},
        "combat": {"neutral":False, "ground_only":False, "no_interference":False,
                   "single_target_max_damage":0, "nonlethal":False, "weapon":None, "action_crc":None,
                   "no_followup":False, "no_other_targets":False},
        "graphical": {"platform":"", "binding":{}, "region":[], "tolerance":[0,0,0],
                      "max_same":0, "min_changed":1, "overlay_sha256":None,
                      "surface_approved":False, "overlay_approved":False},
    }[kind]
    if job["intent"] == "gift":
        members["second"]["baseline"]["item"] = None
        options["items"]["second"] = None
    return dict(suite=job["suite"]["id"], approved=False, dedicated=False, server_sha256="",
                evidence_sha256="", scene="", members=members, options=options)


def path(value):
    return isinstance(value, str) and bool(re.fullmatch(r"object/(?:[a-z0-9_-]+/)+[a-z0-9_-]+\.iff", value))


def bind(job, fixture, permit, profiles, claims):
    """The tester separately verifies actual loaded data, consent, ownership and isolation."""
    blank = control(job)
    require(isinstance(fixture, dict) and fixture.get("approved") is True, "Awaiting worker action approval")
    exact(fixture, blank, "action fixture")
    require(fixture["dedicated"] is True and fixture["suite"] == blank["suite"] and
            fixture["server_sha256"] == permit["server_sha256"] and sha(fixture["evidence_sha256"]),
            "Require a dedicated reversible fixture on this exact build")
    kind, case = job["action"], job["intent"]
    options, members = fixture["options"], fixture["members"]
    exact(members, blank["members"], "action roles")
    exact(options, blank["options"], "action controls")
    bound = job["bindings"]
    if len(bound) == 2:
        require(any(set(bound.values()) == set(pair) for pair in permit["visible_pairs"]),
                "No mutual visibility for the requested pair")
    roles, baseline, consent = {}, {}, set()
    for role, slot in bound.items():
        actor = profiles[slot]
        member = members[role]
        exact(member, blank["members"][role], "actor")
        row = member["baseline"]
        exact(row, blank["members"][role]["baseline"], "authoritative baseline")
        require(member["slot"] == slot and actor["scene"] == fixture["scene"] and
                row["actor"] == actor["characterId"], "Actor, slot or scene differs")
        proof = member["consent_sha256"]
        require(sha(proof) and proof not in consent, "Independent consent required for each role")
        consent.add(proof)
        roles[role], baseline[role] = row["actor"], row

    resources = set(job["resources"])
    def claim(category, value):
        alias = claims.setdefault(value, category + "_claim_" + str(len(claims) + 1))
        resources.add(alias)

    if kind in ("trade", "equip"):
        require(options["return_capacity"] is True, "Need capacity for reversible inventory changes")
        seen = {p["characterId"] for p in profiles.values()}
        for role, row in baseline.items():
            for key in ("inventory", "item"):
                value = row[key]
                if key == "item" and role == "second" and case == "gift":
                    require(value is None, "Gift recipient cannot offer an item")
                    continue
                require(identifier(value) and value not in seen, "Distinct real inventory and item bindings required")
                seen.add(value)
                claim("inventory", value)
            require(row["inventory"] == row["parent"] and type(row["arrangement"]) is int and
                    row["arrangement"] == -1, "Direct ownership required")
        mapping = options["templates"]
        require(isinstance(mapping, dict) and len(mapping) <= 256 and all(
            re.fullmatch("[1-9][0-9]{0,9}", crc) and int(crc) < 2**32 and path(v)
            for crc, v in mapping.items()), "Invalid verified template mapping")
        if kind == "trade":
            exact(options["items"], roles, "trade templates")
            exact(options["credits"], roles, "trade balances")
            require(all(type(v) is int and 0 <= v < 2**31 for v in options["credits"].values()),
                    "Verify each original cash balance")
            require(options["transferable"] is True and options["empty"] is True and
                    all(row["open"] is False for row in baseline.values()) and
                    all((value is None if case == "gift" and role == "second" else path(value))
                        for role, value in options["items"].items()),
                    "Only transferable empty test items and no open trade required")
        else:
            hand = baseline["wearer"]["hold_r"]
            require(options["unmodified_bouquet"] is True and
                    ((case == "equip" and hand == []) or (case == "occupied_preflight" and
                     isinstance(hand, list) and len(hand) == 1 and identifier(hand[0]) and hand[0] not in seen)),
                    "Verify bouquet and actual right hand occupancy")
            if hand:
                claim("inventory", hand[0])
            slots = options["slots"]
            require(isinstance(slots, dict) and 0 < len(slots) <= 256 and all(
                path(name) and isinstance(arrangements, list) and len(arrangements) <= 64 and
                all(isinstance(entry, list) and all(isinstance(key, str) and
                    re.fullmatch("[a-z0-9_]{1,64}", key) for key in entry) and len(entry) == len(set(entry)) for entry in arrangements)
                for name, arrangements in slots.items()) and len(slots.get(BOUQUET, [])) > 4 and
                slots[BOUQUET][4] == ["hold_r"] and any("inventory" in a and "hold_r" not in a for a in slots.get(BAG, [])), "Complete independently verified arrangement map required")
    elif kind == "combat":
        require(all(options[k] is True for k in ("neutral","ground_only","no_interference","nonlethal")),
                "Need consenting, non-hostile ground actors with nonlethal controls")
        for row in baseline.values():
            require(type(row["hp"]) is int and 0 < row["hp"] < 2**31 and row["combat"] is False and
                    row["auto"] is False and row["duels"] == [] and
                    all(type(row[k]) is int and row[k] == 0 for k in ("effects", "queued")),
                    "Combat baseline is not clear")
        weapon, crc = options["weapon"], options["action_crc"]
        if case == "strike":
            require(identifier(weapon) and weapon not in {p["characterId"] for p in profiles.values()}
                    and type(crc) is int and 0 < crc < 2**32 and options["no_followup"] is True
                    and options["no_other_targets"] is True, "No bounded single-action weapon and display binding")
            claim("inventory", weapon)
        else:
            require(weapon is None and crc is None, "Duel only. No attack binding permitted")
        damage = options["single_target_max_damage"]
        require(type(damage) is int and (damage == 0 if case == "duel" else
                0 < damage < min(row["hp"] for row in baseline.values())), "Unbounded strike")
    else:
        from .graphical import check
        check(options, baseline["viewer"], case)
        claim("surface", "surface_" + baseline["viewer"]["surface"])
        claim("desktop", "desktop_" + options["binding"].get("desktop", "macos").casefold())
        claim("process", "process_" + str(options["binding"]["pid"]))
    job["resources"] = sorted(resources)
    return dict(kind=kind, case=case, roles=roles, baseline=baseline, options=deepcopy(options),
                build=fixture["server_sha256"], job=job["id"])


def tasks(plan, expires):
    """Each peer receives only this fixed role and its preapproved test controls."""
    return {role:dict(kind="action", action=plan["kind"], intent=plan["case"], role=role,
                      actors=plan["roles"], baseline=plan["baseline"], options=plan["options"],
                      bouquet=BOUQUET, expires=expires) for role in plan["roles"]}
