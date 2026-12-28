"""Typed local gameplay checks. Queue files contain no live identifiers or commands."""
from copy import deepcopy
import hashlib
import re

from .model import exact, loads


# Each assignment checks one step. No mutation, reward grant or assumption
# that an offered menu item is a successful gameplay transaction.
BANDOLIER = "W3-738-bandolier"
DEED = "W3-185-redeed"
BANNER = "W7-636-city-banners"
REMOVABLE = "eb1ca551a8038c0b34b14808265e0c41fbc5ac10103f152f4ba6a7a676756f98"
SCOUT = "e60633d4fa5864970b850ce5ffa7fc8bcf720da95ec01d2196aad49a32ab9166"
DECORATIONS = "77d387c86e47f21955e318090f30a3bb8362e5d9"
INSPECT = (7, "enabled")
CONTROL = {"fresh": (157, "absent"), "saved": (157, "enabled")}
CASES = {
    "peer_menu": ("studio_peer_check", None, {"first": INSPECT, "second": INSPECT}),
    "bandolier_pair": (BANDOLIER, REMOVABLE, CONTROL),
    "bandolier_fresh": (BANDOLIER, REMOVABLE, {"fresh": CONTROL["fresh"]}),
    "bandolier_saved": (BANDOLIER, REMOVABLE, {"saved": CONTROL["saved"]}),
    "deed_pair": (DEED, REMOVABLE, CONTROL),
    "deed_fresh": (DEED, REMOVABLE, {"fresh": CONTROL["fresh"]}),
    "deed_saved": (DEED, REMOVABLE, {"saved": CONTROL["saved"]}),
    "scout_inventory": ("W3-1002-scout", SCOUT, {"wearer": INSPECT}),
    "banner_place_menu": (BANNER, DECORATIONS, {"mayor": (111, "enabled")}),
}


def template():
    return {"schema_version": 1, "backend": "local-parity-node", "mode": "gameplay", "runs": [
        {"id": "first_pair", "suite": "peer_menu", "bindings": {"first": "alpha", "second": "beta"}},
        {"id": "second_pair", "suite": "peer_menu", "bindings": {"first": "gamma", "second": "delta"}},
        {"id": "swg_738", "suite": "bandolier_pair", "resources": ["trade_fixture"]},
        {"id": "swg_185", "suite": "deed_pair", "resources": ["trade_fixture"]},
        {"id": "swg_1002", "suite": "scout_inventory", "resources": ["master_item"]},
        {"id": "swg_636", "suite": "banner_place_menu", "resources": ["master_item", "city"]},
    ]}


def lookup(name):
    if name not in CASES:
        raise ValueError("Unknown gameplay check")
    return {"id": name, "roles": list(CASES[name][2])}


def describe(jobs):
    for job in jobs:
        case, pin, roles = CASES[job["suite"]["id"]]
        job.update(case=case, source=pin, menu={k: list(v) for k, v in roles.items()})
        if case in (BANNER, "W3-1002-scout"):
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


def fixture_template(queue):
    """Explicitly incomplete until W1 binds private actor and item controls."""
    fixtures = {}
    for job in queue.jobs:
        name = job["suite"]["id"]
        members = {}
        for role in job["suite"]["roles"]:
            target = {"slot": job["bindings"].get(role, ""), "characterId": ""}
            if name != "peer_menu":
                checks = fixture_template_for_role(role)
                target.update(itemId="", template="", templates={}, checks=checks)
            members[role] = target
        fixtures[job["id"]] = dict(suite=name, approved=False, server_sha256="", scene="",
                                   evidence_sha256="", source=job["source"], members=members)
    return fixtures


def require(ok, reason):
    if not ok:
        raise ValueError(reason)


def check_item(member, profiles):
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
    require(isinstance(fixture, dict) and fixture.get("approved") is True, "Awaiting W1 fixture approval")
    exact(fixture, ("suite", "approved", "server_sha256", "scene", "evidence_sha256", "source", "members"),
          "gameplay fixture")
    name = job["suite"]["id"]
    require(name == fixture["suite"] and fixture["server_sha256"] == permit["server_sha256"],
            "Fixture suite or loaded server differs")
    require(fixture["source"] == job["source"], "Required case source differs")
    proof = fixture["evidence_sha256"]
    require(isinstance(proof, str) and re.fullmatch("[0-9a-f]{64}", proof),
            "Provide W1 eligibility and artifact evidence")
    members = fixture["members"]
    exact(members, job["suite"]["roles"], "private roster")
    tasks, bound, items = {}, {}, set()
    for role, member in members.items():
        fields = ("slot", "characterId")
        if name != "peer_menu":
            fields += ("itemId", "template", "templates", "checks")
        exact(member, fields, "role control")
        slot = member["slot"]
        require(isinstance(slot, str) and slot in profiles and slot not in bound.values()
                and slot == job["bindings"].get(role, slot), "Ineligible or duplicate role binding")
        profile = profiles[slot]
        require(profile["scene"] == fixture["scene"] and profile["characterId"] == member["characterId"],
                "Scene or approved character differs")
        bound[role] = slot
        tasks[role] = {"kind": "peer" if name == "peer_menu" else "inventory", "menu": job["menu"][role]}
        if name != "peer_menu":
            check_item(member, profiles)
            required = fixture_template_for_role(role)
            require(all(c in member["checks"] for c in required), "Missing case-specific attribute assertion")
            require(member["itemId"] not in items, "Duplicate item within roster")
            items.add(member["itemId"])
            tasks[role].update({k: member[k] for k in ("itemId", "template", "templates", "checks")})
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
    prepared, tasks, claims = deepcopy(queue), {}, {}
    for job in prepared.jobs:
        key = job["id"]
        try:
            tasks[key] = bind_job(job, fixtures.get(key), permit, profiles, claims)
        except ValueError as exc:
            job["blocked"] = str(exc)
    return prepared, tasks
