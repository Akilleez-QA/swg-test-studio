"""Private worker evidence inbox. No client, log scraping, auto-approval or game access."""
import os
import secrets

from . import action_guard, actions, parity
from .actions import require
from .graphical import digest
from .model import exact, loads, NAME
from .store import read_json, write_json

STAGES = ("ready", "worn", "stored", "pending", "mutual", "recovered", "received", "returned")
CLEANUP = ("release","final")
ENVELOPE = ("job", "attempt", "stage", "nonce")


def read(path):
    return read_json(parity.private(path))


def owner(root):
    parity.private(root, directory=True)
    local = read(root / "owner.json")
    require(local["operation"] == root.name and local == parity.driver_claim.owner_at(parity.LEASE, root.name),
            "Missing or retired operator window")
    parity.check_receipt(local["operation"])


def pending(root):
    """Read the current challenges. Never expose proposed answers in the discovery output."""
    owner(root)
    for folder in sorted(root.iterdir()):
        if not NAME.fullmatch(folder.name) or not folder.is_dir():
            continue
        parity.private(folder, directory=True)
        path = folder / "action-request.json"
        if not path.exists() or (folder / "result.json").exists():
            continue
        request = read(path)
        require(request["operation"] == root.name and request["job"] == folder.name,
                "Wrong action window")
        for stage in (*STAGES, *CLEANUP):
            if stage not in CLEANUP and any(p.exists() for p in
                    (root / "cancel", folder / "reconcile.json", folder / "final-request.json")):
                continue
            roles = request["roles"] if stage == "release" else [None]
            for role in roles:
                base = folder
                if role and request["kind"] != "graphical":
                    base = root / (folder.name + "-" + role)
                challenge = base / (stage + "-request.json")
                dest = base / ("action-receipt.json" if stage == "final" else stage + ".json")
                if dest.exists() or not challenge.exists():
                    continue
                parity.private(base, directory=True)
                ask = read(challenge)
                require(ask["operation"] == root.name and ask["job"] == base.name, "Wrong stage window")
                if stage != "release":
                    require(ask["attempt"] == request["attempt"] and ask["stage"] == stage,
                            "Wrong stage challenge")
                tag = dict(job=folder.name, attempt=request["attempt"], stage=stage, nonce=ask["nonce"])
                if role:
                    tag.update(role=role, slot=ask["slot"])
                # A revision is a correlation marker, never hand or item evidence.
                if request["kind"] == "equip" and stage in STAGES:
                    view = ask["state"]["view"]
                    tag.update(generation=view["generation"], revision=view["revision"])
                yield tag, request, ask, dest


def challenges(root):
    return dict(operation=root.name, pending=[t for t, *_ in pending(root)])


def match(row, entry):
    tag, expected, ask, dest = entry
    exact(row, (*ENVELOPE, "build", "roles", "kind", "case", "data", "evidence_sha256"), "worker evidence")
    require(all(action_guard._same(row[k],tag[k]) for k in ENVELOPE)
            and all(action_guard._same(row[k],expected[k]) for k in ("build","roles","kind","case"))
            and actions.sha(row["evidence_sha256"]), "Different action or missing proof")
    data = row["data"]
    stage = tag["stage"]
    if stage == "release":
        # Independent operator records. Save, removal and idle/exit evidence
        # are distinct from the action itself and remain per authenticated role.
        role = tag["role"]
        facts = dict(role=role, slot=tag["slot"], actor=expected["roles"][role],
                     saved=True, removed=True, no_pending=True, exited=True)
        if expected["kind"] == "graphical":
            facts.update(worker_exited=True, input_idle=True)
        require(action_guard._same(data,facts), "Incomplete role release")
        result = dict(ask)
    elif stage == "final":
        require(type(data) is dict, "Missing independent final evidence")
        keys = ["baseline","outcome","action","final","settled","order"]
        if expected["kind"] == "trade":
            keys.append("credits")
        exact(data,keys,"settlement")
        result = dict(expected, **data)
        validation = dict(result)
        if expected["kind"] == "trade":
            credits = validation.pop("credits")
            ready = dest.parent / "ready-request.json"
            if ready.exists():
                initial = read(ready)["state"]["credits"]
            else:
                # No stage was issued. Only an aborted recovery may settle,
                # using the balances bound by Attempt before launching roles.
                require(data["outcome"] == "aborted" and data["action"] is None,
                        "No trade approval was requested")
                initial = ask["initial_credits"]
            require(action_guard._same(credits, initial), "Changed trade balance")
        require(action_guard.restored(validation,expected) and
                (data["outcome"] == "aborted" or action_guard.observed(validation,expected)),
                "Unverified action or recovery")
        result["nonce"] = tag["nonce"]
    else:
        require(action_guard._same(data,ask["state"]), "Independent observation differs")
        # Use only data from the tester for the observed portion. Ask supplies the
        # envelope and original baseline binding, never the measured state.
        result = dict(ask,state=data)
    return dict(result,evidence_sha256=row["evidence_sha256"])


def install(path, receipt):
    """Readers see a complete file. Never overwrite another operator's answer."""
    temp = path.with_name("." + secrets.token_hex(16))
    write_json(temp,receipt)
    try:
        os.link(temp,path)
    finally:
        temp.unlink()


def submit(root, path, approval=None):
    parity.private(path.parent, directory=True)
    with parity.private(path).open("rb") as source:
        raw = source.read(262145)
    require(len(raw) <= 262144, "Oversized observer input")
    if approval is not None:
        require(actions.sha(approval) and digest(raw) == approval, "Reviewed observation bytes changed")
    doc = loads(raw.decode())
    exact(doc, ("operation","observations"),"observer batch")
    rows = doc["observations"]
    require(doc["operation"] == root.name and type(rows) is list and 1 <= len(rows) <= 16,
            "Expected one operation with 1 to 16 independent observations")
    require(all(type(r) is dict and actions.sha(r.get("evidence_sha256")) and
                type(r.get("nonce")) is str for r in rows), "Invalid evidence binding")
    for field in ("nonce","evidence_sha256"):
        require(len({r[field] for r in rows}) == len(rows), "Repeated challenge or proof")
    results = []
    for i,row in enumerate(rows):
        try:
            candidates = [e for e in pending(root) if e[0]["nonce"] == row["nonce"]]
            require(len(candidates)==1,"No single current challenge")
            entry = candidates[0]
            receipt = match(row,entry)
            if approval is not None:
                owner(root)
                install(entry[3],receipt)
            status = "submitted" if approval is not None else "matched"
        except (ValueError, OSError, TypeError, KeyError):
            # A non-matching record must not strand an unrelated waiting team.
            status = "blocked"
        results.append(dict(index=i,status=status))
    return dict(event="action_evidence",submitted=sum(r["status"]=="submitted" for r in results), results=results,
                passed=all(r["status"] != "blocked" for r in results))
