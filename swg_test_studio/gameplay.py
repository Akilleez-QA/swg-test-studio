"""Typed local gameplay checks. Queue files contain no live identifiers or commands."""
from copy import deepcopy
import hashlib
import re

from . import actions, capabilities
from .model import exact, loads


# Each assignment checks one step. No mutation, reward grant or assumption
# that an offered menu item is a successful gameplay transaction.
BANDOLIER = "bandolier"
DEED = "ship_deed"
BANNER = "city_banner"
REMOVABLE = "eb1ca551a8038c0b34b14808265e0c41fbc5ac10103f152f4ba6a7a676756f98"
SCOUT = "e60633d4fa5864970b850ce5ffa7fc8bcf720da95ec01d2196aad49a32ab9166"
DECORATIONS = "77d387c86e47f21955e318090f30a3bb8362e5d9"
INSPECT = (7, "enabled")
CONTROL = {"fresh": (157, "absent"), "saved": (157, "enabled")}
OWNER_PAIR = {"owner": CONTROL, "partner": None}
WEARABLES = "object/tangible/wearables/"
CHASSIS = "object/tangible/ship/crafted/chassis/"
ITEMS = {
    BANDOLIER: {"item_event_lifeday_bandolier": WEARABLES + "bandolier/shared_lifeday_08_bandolier.iff"},
    DEED: {CHASSIS + "yt2400_deed.iff": CHASSIS + "shared_yt2400_deed.iff"},
    BANNER: {f"item_pgc_{side}_banner": f"object/tangible/furniture/decorative/shared_banner_{side}.iff"
             for side in ("jedi", "sith")},
    "scout_armor": {
        f"armor_scouttrooper_{piece}_04_01":
            WEARABLES + f"armor/scout_trooper/shared_armor_scout_trooper_{piece}.iff"
        for piece in ("bicep_camo_r", "bracer_camo_l", "bracer_camo_r", "helmet_camo",
                      "chest_plate_camo", "gloves_camo")},
}
CASES = {
    "inventory_menu": ("inventory", None, {"holder": INSPECT}),
    "peer_menu": ("studio_peer_check", None, {"first": INSPECT, "second": INSPECT}),
    "bandolier_pair": (BANDOLIER, REMOVABLE, OWNER_PAIR),
    "bandolier_fresh": (BANDOLIER, REMOVABLE, {"fresh": CONTROL["fresh"]}),
    "bandolier_saved": (BANDOLIER, REMOVABLE, {"saved": CONTROL["saved"]}),
    "deed_pair": (DEED, REMOVABLE, OWNER_PAIR),
    "deed_fresh": (DEED, REMOVABLE, {"fresh": CONTROL["fresh"]}),
    "deed_saved": (DEED, REMOVABLE, {"saved": CONTROL["saved"]}),
    "scout_inventory": ("scout_armor", SCOUT, {"wearer": INSPECT}),
    "banner_place_menu": (BANNER, DECORATIONS, {"mayor": (111, "enabled")}),
}


def template(clients=4):
    from .capabilities import example
    return example("gameplay", clients)


def lookup(name):
    if name in actions.CATALOG:
        return {"id": name, "roles": list(actions.CATALOG[name][2])}
    if name not in CASES:
        raise ValueError("Unknown gameplay check")
    return {"id": name, "roles": list(CASES[name][2])}


def describe(jobs):
    for job in jobs:
        if job["suite"]["id"] in actions.CATALOG:
            actions.annotate(job)
            continue
        case, pin, roles = CASES[job["suite"]["id"]]
        job.update(case=case, source=pin, menu=deepcopy(roles))
        if case in ITEMS:
            job["items"] = ITEMS[case]
        if case in (BANNER, "scout_armor"):
            job["resources"] = sorted(set(job["resources"]) | {"master_item"})
        if case == BANNER:
            job["resources"] = sorted(set(job["resources"]) | {"city"})


def fixture_template_for_role(role):
    checks = []
    if role == "fresh":
        checks = [{"key": key, "absent": True} for key in
                  ("no_trade", "no_trade_removable", "no_trade_shared")]
    elif role == "saved":
        checks = [{"key": "no_trade", "value": ""}, {"key": "no_trade_removable", "value": ""}]
    elif role == "wearer":
        checks = [{"key": "no_trade", "value": ""},
                  {"key": "bio_link", "value": "@obj_attr_n:bio_link_pending"}]
    return checks


def controls(job, role):
    if job["suite"]["id"] == "peer_menu" or role == "partner":
        return {}
    return CONTROL if role == "owner" else {role: job["menu"][role]}


def item_template(case, control):
    choices = ITEMS.get(case, {})
    key = next(iter(choices)) if len(choices) == 1 else ""
    result = dict(itemId="", key=key, template=choices.get(key, ""), templates={},
                  checks=fixture_template_for_role(control))
    if case == BANNER:
        # A menu on a placed banner can itself cause recovery to inventory.
        result.update(city_id=None, buildable=False, unplaced=False)
    if case == BANDOLIER:
        result.update(empty=False)
    return result


def fixture_template(queue):
    """Explicitly incomplete until the tester binds private actor and item controls."""
    fixtures = {}
    for job in queue.jobs:
        if "action" in job:
            fixtures[job["id"]] = actions.control(job)
            continue
        name = job["suite"]["id"]
        members = {}
        for role in job["suite"]["roles"]:
            target = {"slot": job["bindings"].get(role, ""), "characterId": ""}
            names = controls(job, role)
            if names:
                target["controls"] = {k: item_template(job["case"], k) for k in names}
            members[role] = target
        fixtures[job["id"]] = dict(suite=name, approved=False, server_sha256="", scene="",
                                   evidence_sha256="", source=job["source"], members=members)
    for job in queue.jobs:
        capabilities.template(job, fixtures[job["id"]])
    return fixtures


def require(ok, reason):
    if not ok:
        raise ValueError(reason)


def check_item(member, profiles, case, control):
    exact(member, item_template(case, control), "item control")
    if case == "inventory":
        require(isinstance(member["key"], str) and re.fullmatch(r"[a-z0-9_./-]{1,180}", member["key"]),
                "Provide a game item key")
        require(all(member["template"] not in items.values() and member["key"] not in items
                    for items in ITEMS.values()), "Use the dedicated safety checks for this item")
    else:
        require(isinstance(member["key"], str) and member["key"] in ITEMS[case] and
                ITEMS[case][member["key"]] == member["template"], "Item key or shared template differs")
    if case == BANNER:
        require(type(member["city_id"]) is int and member["city_id"] == 0 and
                member["buildable"] is True and member["unplaced"] is True,
                "Only verified unplaced banners on buildable ground are safe")
    if case == BANDOLIER:
        require(member["empty"] is True, "Need empty bandoliers")
    target = member["itemId"]
    require(isinstance(target, str) and re.fullmatch("[1-9][0-9]{0,18}", target)
            and int(target) < 2**63 and all(target != p["characterId"] for p in profiles.values()),
            "Private item binding required")
    def template_name(value):
        return isinstance(value, str) and re.fullmatch(r"object/(?:[a-z0-9_-]+/)+[a-z0-9_-]+\.iff", value)
    require(template_name(member["template"]), "Need the authorized shared item template")
    mapping = member["templates"]
    require(isinstance(mapping, dict) and len(mapping) <= 16 and all(
        re.fullmatch("[1-9][0-9]{0,9}", k) and int(k) < 2**32 and template_name(v)
        for k, v in mapping.items()), "Use verified numeric template mappings")
    checks = member["checks"]
    require(isinstance(checks, list) and 1 <= len(checks) <= 12, "Need 1–12 Examine assertions")
    keys = set()
    anchored = False
    for check in checks:
        require(isinstance(check, dict) and set(check) in ({"key", "value"}, {"key", "absent"}),
                "Unknown Examine assertion")
        key, value = check["key"], check.get("value")
        require(isinstance(key, str) and re.fullmatch(r"[A-Za-z0-9_.:@-]{1,96}", key)
                and key not in keys, "Need distinct attribute keys")
        keys.add(key)
        if "value" in check:
            require(isinstance(value, str) and len(value) <= 160 and value.isprintable(),
                    "Need bounded exact attribute value")
            anchored = True
        else:
            require(check["absent"] is True, "Invalid absence assertion")
    require(anchored, "Need a positive Examine anchor")


def bind_job(job, fixture, permit, profiles, claims):
    require(isinstance(fixture, dict) and fixture.get("approved") is True, "Awaiting worker fixture approval")
    exact(fixture, ("suite", "approved", "server_sha256", "scene", "evidence_sha256", "source", "members"),
          "gameplay fixture")
    name = job["suite"]["id"]
    require(name == fixture["suite"] and fixture["server_sha256"] == permit["server_sha256"],
            "Fixture suite or loaded server differs")
    require(fixture["source"] == job["source"], "Required case source differs")
    proof = fixture["evidence_sha256"]
    require(isinstance(proof, str) and re.fullmatch("[0-9a-f]{64}", proof) and int(proof, 16),
            "Provide worker eligibility and artifact evidence")
    members = fixture["members"]
    exact(members, job["suite"]["roles"], "private roster")
    tasks, bound, items = {}, {}, set()
    for role, member in members.items():
        fields = ("slot", "characterId")
        needed = controls(job, role)
        if needed:
            fields += ("controls",)
        exact(member, fields, "role control")
        slot = member["slot"]
        require(isinstance(slot, str) and slot in profiles and slot not in bound.values()
                and slot == job["bindings"].get(role, slot), "Ineligible or duplicate role binding")
        profile = profiles[slot]
        require(profile["scene"] == fixture["scene"] and profile["characterId"] == member["characterId"],
                "Scene or approved character differs")
        bound[role] = slot
        if name == "peer_menu":
            tasks[role] = dict(kind="peer", menu=job["menu"][role])
        elif role == "partner":
            tasks[role] = dict(kind="witness")
        else:
            exact(member["controls"], needed, "item controls")
            targets = {}
            mapping = {}
            for key, menu in needed.items():
                item = member["controls"][key]
                check_item(item, profiles, job["case"], key)
                require(all(c in item["checks"] for c in fixture_template_for_role(key)),
                        "Missing case-specific attribute assertion")
                require(item["itemId"] not in items, "Duplicate item within roster")
                items.add(item["itemId"])
                for crc, path in item["templates"].items():
                    require(mapping.setdefault(crc, path) == path, "Inconsistent template resolution")
                targets[key] = dict(menu=menu, itemId=item["itemId"], template=item["template"],
                                    checks=item["checks"])
            tasks[role] = dict(kind="inventory", controls=targets, templates=mapping)
    if len(bound) == 2:
        require(any(set(bound.values()) == set(pair) for pair in permit["visible_pairs"]), "Pair needs verified mutual visibility")
        for role in bound:
            other = next(k for k in bound if k != role)
            tasks[role]["partnerId"] = profiles[bound[other]]["characterId"]
    # Non-identifying aliases are consistent across the window. Private item
    # IDs never enter a public preview or result, even for conflicting jobs.
    resources = set(job["resources"])
    for item in sorted(items):
        resources.add(claims.setdefault(item, "inventory_claim_" + str(len(claims) + 1)))
    job.update(bindings=bound, resources=sorted(resources))
    return tasks


def eligible(queue, path, permit, profiles):
    """One invalid case is a blocked row. A mismatched whole manifest stops the window."""
    with path.open("rb") as stream:
        raw = stream.read(262145)
    require(hashlib.sha256(raw).hexdigest() == permit["fixtures_sha256"], "Private fixture digest differs")
    try:
        fixtures = loads(raw.decode())
    except ValueError:
        raise ValueError("Invalid private fixture manifest") from None
    require(isinstance(fixtures, dict) and set(fixtures) <= {job["id"] for job in queue.jobs},
            "Unknown private fixture job")
    prepared, tasks, claims, consents = deepcopy(queue), {}, {}, {}
    blocked = set()
    for job in prepared.jobs:
        key = job["id"]
        try:
            require(not blocked.intersection(job["depends_on"]), "Prerequisite is blocked")
            fixture = capabilities.verified_fixture(job, fixtures.get(key), profiles)
            if "action" in job:
                require(permit.get("authorized_actions", {}).get(key) == job["suite"]["id"],
                        "No action-specific operator approval")
                plan = actions.bind(job, fixture, permit, profiles, claims)
                proofs = {member["consent_sha256"]: plan["roles"][role]
                          for role, member in fixtures[key]["members"].items()}
                require(all(consents.get(proof,actor) == actor for proof,actor in proofs.items()),
                        "Consent was already assigned to another actor")
                consents.update(proofs)
                tasks[key] = plan
            else:
                members = bind_job(job, fixture, permit, profiles, claims)
                require(all(prepared.clients[s]["kind"] == "protocol" for s in job["bindings"].values()),
                        "A graphical actor cannot be assigned to a protocol session")
                tasks[key] = members
            require(set(job["bindings"].values()) <= set(permit.get("approved_slots", profiles)),
                    "A required slot has not been admitted")
        except ValueError as exc:
            tasks.pop(key, None)
            blocked.add(key)
            job["blocked"] = str(exc)
    return prepared, tasks
