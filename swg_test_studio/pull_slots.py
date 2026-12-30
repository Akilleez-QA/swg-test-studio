"""Add disjoint, already enrolled identities without replacing a running setup."""
from pathlib import Path
from . import parity
from .model import exact
from .pull_board import fingerprint, hex_digest, require, verify


def roster(state):
    setup = state["setup"]
    require(setup and state.get("realm"), "No established shared service")
    return dict(epoch=state["epoch"], generation=state["realm"]["generation"],
                roster=fingerprint(setup["slots"]), registered=sorted(setup["slots"]))


def attest(root, state, worker, slot, directory):
    """Registration metadata only. The tester never grants a new playing slot."""
    from .pull import occupied
    scope = roster(state)
    who = worker["actor"]
    require("slot_proof" in worker["capabilities"] and slot in worker["slots"]
            and slot in parity.POOL and not any(j["tester"] == who for j in occupied(state)),
            "Need an idle named tester authorized for this exact profile")
    path = Path(directory).absolute()
    require(path.resolve() == path and path != root and root not in path.parents,
            "Use only the original private directory outside the board")
    profile = parity.profile_set(path, (slot,))[slot]
    binding = dict(profile=fingerprint(profile),
                   actor="actor_" + fingerprint(["object",profile["characterId"]]),
                   account="account_" + fingerprint(["user",profile["username"].casefold()]))
    original = state.get("original738", {})
    require(original.get("slot") != slot or original["profile"] == binding["profile"],
            "Original owner profile changed")
    evidence = dict(slot=slot, tester=who, binding=binding, epoch=scope["epoch"],
                    generation=scope["generation"], authorization=worker["authorization"])
    token = fingerprint(evidence)
    state.setdefault("slot_proofs", {})[token] = evidence
    return dict(slot=slot, proof=token, profile=binding["profile"])


def extend(root, state, data):
    from .pull import active, configure, names
    exact(data, ("epoch","generation","roster","disjoint","source","add"), "additive roster")
    current = roster(state)
    require(not state["paused"] and not state.get("fault") and data["disjoint"] is True
            and type(data["epoch"]) is int and all(current[k] == data[k] for k in ("epoch","generation","roster")),
            "Stale roster, unhealthy baseline or unverified disjoint identities")
    verify(root, data["source"], {"results","approvals","evidence"})
    additions = data["add"]
    require(isinstance(additions,dict) and additions, "No additions")
    conf = state["setup"]
    held = active(state) + list(state["holds"].values())
    from .pull_window import shared
    require(not any(h["world"] and not shared(h) for h in held), "Outstanding world reservation")
    locked = {k for h in held for k in h["locks"]}
    slots = dict(conf["slots"])
    original = state.get("original738", {})
    for slot, item in additions.items():
        exact(item, ("profile","roles","proof"), "verified new role")
        require(slot in parity.POOL and slot not in {s.casefold() for s in slots}
                and names(item["roles"]), "New dedicated slots only")
        digest = hex_digest(item["profile"])
        if item["proof"] == "original738":
            require(slot == original.get("slot") and digest == original["profile"],
                    "Not the already attested original")
            binding = dict(profile=digest, actor="original_" + digest, account="original_" + digest)
        else:
            token = hex_digest(item["proof"])
            proof = state.get("slot_proofs",{}).get(token)
            require(proof and fingerprint(proof) == token and proof["slot"] == slot
                    and proof["generation"] == data["generation"] and proof["epoch"] == data["epoch"]
                    and proof["binding"]["profile"] == digest, "Missing or stale tester proof")
            verify(root, proof["authorization"], {"results","approvals"})
            binding = proof["binding"]
        for alias, row in state.get("ordinary_profiles", {}).items():
            require(slot != alias and all(binding[k] != row["identity"][k]
                    for k in ("actor", "account", "profile")), "Dedicated ordinary profile")
        keys = {"slot:"+slot, "actor:"+binding["actor"], "account:"+binding["account"]}
        require(not keys.intersection(locked), "New role overlaps a protected resource")
        slots[slot] = dict(binding,roles=item["roles"])
    # Retain every existing alias, capability and reservation. No setup epoch change.
    configure(dict(conf, slots=slots))
    conf["slots"] = slots
    state.setdefault("roster_changes", []).append(data)
    return roster(state)
