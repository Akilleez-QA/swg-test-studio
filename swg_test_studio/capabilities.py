"""Typed, ticket-independent inputs for the local parity backend.

Only queue requirements are public. Actual actors and setup evidence stay in
the approved fixture. No module names, scripts or commands come from a queue.
"""
from copy import deepcopy
import re
from pathlib import Path
import json

from . import actions
from .model import exact


def require(ok, reason):
    if not ok:
        raise ValueError(reason)


def catalog():
    from . import gameplay
    return {"suites": {name: {"roles": gameplay.lookup(name)["roles"],
                              "mode": "actions" if name in actions.CATALOG else "gameplay"}
                       for name in sorted(set(gameplay.CASES) | set(actions.CATALOG))},
            "character_fields": ["level", "profession", "species", "sex", "base_profession", "skill_tree", "through_skill", "faction", "gcw_rank", "items"],
            "protocol_inspections": ["city", "ship"]}


def example(mode, clients):
    presets = json.loads(Path(__file__).with_name("queue_examples.json").read_text(encoding="utf8"))
    return dict(schema_version=1, backend="local-parity-node", mode=mode,
                runs=presets[mode][min(clients, len(presets[mode])) - 1])


def compose(entries, clients):
    """Return an unapproved queue only. No fixture reads, actor selection or execution."""
    from . import parity
    require(isinstance(entries, list) and all(isinstance(row, dict)
            and isinstance(row.get("suite"), str) for row in entries), "Supply an array of runs")
    mode = "actions" if any(row["suite"] in actions.CATALOG for row in entries) else "gameplay"
    draft = dict(schema_version=1, backend=parity.BACKEND, mode=mode, clients=clients,
                 runs=deepcopy(entries))
    parity.prepare_data(draft)
    return draft


def setup_requests(queue):
    """Describe independent setup requests for the tester's approved fixture provider."""
    from .parity import preview
    requests = []
    for job in queue.jobs:
        if "characters" not in job:
            continue
        require(set(job["bindings"]) == set(job["characters"]),
                "Bind each requested character to a separate profile before setup")
        for role, spec in job["characters"].items():
            requests.append(dict(run=job["id"], role=role, slot=job["bindings"][role],
                                 requirements=deepcopy(spec)))
    require(requests, "No character requirements in this queue")
    return dict(queue_sha256=preview(queue)["queue_sha256"], requests=requests)


def attach(jobs, entries):
    """Validate before hashing the preview. Apply to both actions and observations."""
    by_id = {entry["id"]: entry for entry in entries}
    for job in jobs:
        entry = by_id[job["id"]]
        if "characters" in entry:
            profiles = entry["characters"]
            require(isinstance(profiles, dict) and set(profiles) == set(job["suite"]["roles"]),
                    "Describe each character role separately")
            for spec in profiles.values():
                require(isinstance(spec, dict) and spec and
                        spec.keys() <= {"level", "profession", "species", "sex", "base_profession", "skill_tree", "through_skill", "faction", "gcw_rank", "items"}, "Unknown character requirement")
                if "level" in spec:
                    require(type(spec["level"]) is int and 1 <= spec["level"] <= 90,
                            "Level must be an integer from 1 to 90")
                if "sex" in spec:
                    require(spec["sex"] in ("male", "female"), "Invalid character sex")
                if "items" in spec:
                    require(isinstance(spec["items"],list) and len(spec["items"])<=32 and all(
                        isinstance(i,str) and re.fullmatch(r"object/(tangible|weapon|armor|clothing)/[a-z0-9_/]+[.]iff",i)
                        for i in spec["items"]), "Use inventory template paths")
                if "faction" in spec:
                    require(spec["faction"] in ("imperial","rebel"), "Invalid faction")
                for field in ("profession", "species", "base_profession", "skill_tree", "through_skill", "gcw_rank"):
                    if field in spec:
                        require(isinstance(spec[field], str) and re.fullmatch("[a-z][a-z0-9_]{0,63}", spec[field]),
                                "Use a game data key for " + field)
            job["characters"] = deepcopy(profiles)
        if job["suite"]["id"] == "inventory_menu":
            rule = entry.get("inspection")
            require(isinstance(rule, dict), "Provide the inventory inspection")
            exact(rule, ("menu", "expected", "source_sha256"), "inventory inspection")
            require(type(rule["menu"]) is int and 1 <= rule["menu"] <= 65534 and
                    rule["expected"] in ("enabled", "disabled", "absent") and
                    (rule["menu"] != 7 or rule["expected"] == "enabled") and
                    actions.sha(rule["source_sha256"]), "Invalid inventory inspection")
            job["menu"] = {"holder": (rule["menu"], rule["expected"])}
            job["source"] = rule["source_sha256"]
        else:
            require("inspection" not in entry, "Inspection requires inventory_menu")


def template(job, fixture):
    if "characters" in job:
        fixture["observations"] = {
            role: dict(characterId="", evidence_sha256="", values=dict.fromkeys(spec))
            for role, spec in job["characters"].items()
        }
    return fixture


def verified_fixture(job, fixture, profiles):
    """Check the tester's readbacks against each bound profile, without exporting them."""
    if "characters" not in job:
        return fixture
    require(isinstance(fixture, dict) and isinstance(fixture.get("members"), dict)
            and isinstance(fixture.get("observations"), dict), "Missing character readbacks")
    observations = fixture["observations"]
    exact(observations, job["characters"], "character observations")
    for role, requested in job["characters"].items():
        row = observations[role]
        exact(row, ("characterId", "values", "evidence_sha256"), "character observation")
        member = fixture["members"].get(role)
        require(isinstance(member, dict) and isinstance(member.get("slot"), str)
                and member["slot"] in profiles
                and row["characterId"] == profiles[member["slot"]]["characterId"]
                and actions.sha(row["evidence_sha256"]), "Missing or mismatched character evidence")
        values = row["values"]
        exact(values, requested, "observed character fields")
        require(all(type(values[k]) is type(v) and values[k] == v for k, v in requested.items()),
                "Character setup differs from the requested role")
    return {k: v for k, v in fixture.items() if k != "observations"}
