"""C766 slot arithmetic inside the signed queue transaction.

The caller checks membership, the assignment, the current pool and the receipt.
It persists the entire returned allocation with its locks before creating anyone.
No function here can assign a ticket, create an actor or release a lease.
"""
import re

from fresh_requirements import requirements
from swg_test_studio.pull_board import TESTERS, fingerprint, require

SLOTS = tuple(f"qa{i:02d}" for i in range(1, 11))
_IDENTITY = ("actor", "account", "profile")
_BIRTH = set("status attempt slot roster_confirmed created_ms creation_receipt_sha".split()) | set(_IDENTITY)
_ERROR = "Invalid fresh actor allocation or ownership"


def _hex(s, width=64):
    return type(s) is str and len(s) == width and re.fullmatch("[0-9a-f]+", s) and int(s, 16)


def _owners(spec, interaction):
    """An actor count, extra tester or request text alone cannot justify a pair.

    Burst binds both roles to the same tester and verified ticket source.
    Authorization for the pair remains in the signed board transaction.
    """
    require(type(spec) is dict and type(spec.get("actors")) is int and spec["actors"] in (1, 2)
            and spec.get("scope") == "C766AUTO" and spec.get("tester") in TESTERS
            and spec.get("ordinary") is True and spec.get("fresh") is True, _ERROR)
    if spec["actors"] == 1:
        if spec.get("case") == "Controller-P09-68":
            import cache825
            approved = cache825.requirements(spec["case"], {}, route=spec.get("route"))
        else:
            approved = requirements(spec.get("case"), spec)
        require(interaction is None and spec == approved, _ERROR)
        return {"actor": spec["tester"]}

    if spec.get("case") == "Controller-P09-400":
        import burst825
        approved = burst825.requirements(spec["case"], {})
        require(spec == approved and interaction == burst825.interaction(
            spec["case"], approved, burst825.SOURCE_SHA), _ERROR)
    require(spec.get("case") != "Controller-P09-68", _ERROR)
    # The four original single-player cases can never request a second slot.
    require(spec.get("case") not in ("Controller-P03-727", "Controller-P01-77",
                                     "W3-1002-scout", "Controller-P02-89")
            and spec.get("recipe") not in ("medic727", "palace77", "scout1002", "jedi89")
            and type(interaction) is dict
            and set(interaction) == {"case", "recipe", "source_sha", "proof_sha", "owners"}
            and all(type(spec.get(k)) is str and spec[k] and spec[k] == interaction[k]
                    for k in ("case", "recipe")), _ERROR)
    proof, owners = spec.get("proof"), interaction["owners"]
    require(type(proof) is dict and proof.get("kind") == "player_interaction"
            and type(proof.get("action")) is str and proof["action"].strip()
            and proof.get("roles") == ["actor", "partner"]
            and _hex(interaction["source_sha"]) and proof.get("source_sha") == interaction["source_sha"]
            and fingerprint(proof) == interaction["proof_sha"]
            and type(owners) is dict and set(owners) == {"actor", "partner"}
            and owners["actor"] == spec["tester"] and owners["partner"] in TESTERS, _ERROR)
    return {"actor": owners["actor"], "partner": owners["partner"]}


def reserve(spec, available, blocked, *, interaction=None):
    """Return a whole allocation or raise. Never retain a partial reservation.

    available is 10 minus current charged clients. blocked includes all reserved
    slots from holds and the registered roster, even when not charged as clients.
    """
    owners = _owners(spec, interaction)
    require(type(available) is int and len(owners) <= available <= len(SLOTS),
            "Insufficient current QA client capacity")
    require(not isinstance(blocked, (str, bytes)), _ERROR)
    excluded = set(blocked)
    require(all(type(k) is str for k in excluded), _ERROR)
    free = [s for s in SLOTS if s not in excluded and "slot:" + s not in excluded]
    require(len(free) >= len(owners), "Insufficient free QA slots for the complete allocation")
    return dict(zip(owners, free))


def _slots(bindings):
    require(type(bindings) is dict and set(bindings) in ({"actor"}, {"actor", "partner"})
            and all(s in SLOTS for s in bindings.values())
            and len(set(bindings.values())) == len(bindings), _ERROR)


def ledger(state):
    """Keep optional legacy roster columns separate from mandatory creation proofs."""
    from swg_test_studio import pull
    pull.configure(state["setup"])
    roster = list(state["setup"]["slots"].values())
    for entry in state.get("ordinary_profiles", {}).values():
        roster.append(dict(entry["identity"], roles=entry["roles"]))
    for entry in state.get("ordinary_accounts", {}).values():
        if entry["status"] != "bound":
            roster.append(dict(account=entry["account"]))
    seen = list(state.get("fresh_actors", {}).values())
    require(all(type(row) is dict and set(_IDENTITY) <= set(row) for row in seen),
            "Incomplete signed creation identity")
    return seen, roster


def bind(spec, bindings, role, who, attempt, birth, seen, *, interaction=None, roster=()):
    """Check one authenticated creation against the assignment and all prior births.

    seen includes retired identities and any already created
    role. Store the returned commitment alongside the signed birth. Never use a
    slot as a long-lived actor ID.
    """
    owners = _owners(spec, interaction)
    _slots(bindings)
    require(set(bindings) == set(owners) and role in owners and owners[role] == who
            and _hex(attempt, 32) and type(birth) is dict and set(birth) == _BIRTH
            and birth["attempt"] == attempt and birth["slot"] == bindings[role]
            and birth["status"] == "created" and birth["roster_confirmed"] is True
            and type(birth["created_ms"]) is int and 10**12 <= birth["created_ms"] < 10**13
            and _hex(birth["creation_receipt_sha"]) and _hex(birth["profile"])
            and all(type(birth[k]) is str and birth[k].startswith(k + "_")
                    and _hex(birth[k][len(k)+1:]) for k in ("actor", "account")), _ERROR)
    # pull.configure accepts older manual slots with only actor, account and
    # roles. Compare every published identifier, including any profile digest.
    # This does not allow a missing field on a signed creation receipt.
    for slot in roster:
        if type(slot) is dict and set(slot) == {"account"}:
            require(re.fullmatch("account_[a-f0-9]{64}", slot["account"]) and
                    slot["account"] != birth["account"], "Reserved account")
            continue
        require(type(slot) is dict and set(slot) in ({"actor", "account", "roles"},
                                                    {"actor", "account", "roles", "profile"})
                and all(slot[k].casefold() != birth[k].casefold() for k in _IDENTITY if k in slot),
                "Existing roster actor, account or profile")
    for prior in seen:
        require(type(prior) is dict and all(k in prior and prior[k] != birth[k] for k in _IDENTITY)
                and prior.get("creation_receipt_sha") != birth["creation_receipt_sha"]
                and (prior.get("attempt"), prior.get("slot")) != (attempt, bindings[role]),
                "Existing actor, account, profile or spent role")
    return fingerprint([spec, interaction, bindings, role, who, attempt, birth])


def ready(spec, bindings, attempt, births, commitments, *, interaction=None):
    """Recheck every owner and identity together before the first interaction."""
    owners = _owners(spec, interaction)
    require(type(births) is dict and type(commitments) is dict
            and set(owners) == set(births) == set(commitments), _ERROR)
    seen = []
    for role, who in owners.items():
        expected = bind(spec, bindings, role, who, attempt, births[role], seen, interaction=interaction)
        require(expected == commitments[role], _ERROR)
        seen.append(births[role])
    return True


def disposition(bindings, exits):
    """Separate local slot retirement from verified ordinary logout.

    Caller supplies authenticated same-attempt end records by role. Missing or
    unresolved local ends protect just those slots. Never infer remote logout,
    delete births or return any character to the pool.
    """
    _slots(bindings)
    require(type(exits) is dict and set(exits) <= set(bindings), _ERROR)
    retired, quarantined, logout = {}, {}, {}
    for role, slot in bindings.items():
        row = exits.get(role)
        require(row is None or type(row) is dict, _ERROR)
        ended = row is not None and row.get("process_ended") is True
        (retired if ended else quarantined)[role] = slot
        logout[role] = (row["ordinary_logout"] if ended and type(row.get("ordinary_logout")) is bool else None)
    return dict(retired=retired, quarantined=quarantined, ordinary_logout=logout)
