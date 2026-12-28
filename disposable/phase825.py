"""Bind pre-existing W1 intake to the standard signed disposable lifecycle.

The accepted QA member supplies its supported recipes. Old members have
no Burst or Cache dispatcher. This code neither starts a server nor selects
a replacement source, old actor, or unscheduled branch.
"""
from copy import deepcopy
import re
import time

import intake825
import fresh_capacity
import fresh_queue as q
from swg_test_studio.pull_board import audit, fingerprint, require, transaction, verify
from swg_test_studio.store import read_json

ERR = "Changed fresh 825 assignment or unsupported phase."
CASES = frozenset(intake825.SOURCES)


def source(root, state, case):
    require(case in CASES and case in state.get("fresh825", {}), ERR)
    return intake825.requested(root, state, state["fresh825"][case])


def _identity(request, index):
    step = request["sequence"][index]
    return dict(id=request["id"], requester=request["requester"], source=request["source"],
                parent=fingerprint(request), input=request["source"], request_sha=request["request_sha"],
                spec=step["spec"], tester=request["tester"], recipe=step["spec"]["recipe"],
                phase825=index, interaction=step.get("interaction"))


def _collected(root, row, expected):
    require(row["status"] == "submitted" and row["stage"] == "retired"
            and row["expected"] == expected == row["review"]["expected"]
            and row["review"]["reviewer"] == "W1" and row["review"]["outcome"] == row["outcome"]
            and row["action"] and not row["driver_active"] and not row.get("peer_uncertain")
            and not row["disposition"]["quarantined"], ERR)
    ref = verify(root, row["report"], {"evidence"})
    evidence = read_json(root / ref["path"])
    require(fingerprint(evidence) == expected and evidence["attempt"] == row["attempt"]
            and evidence["authorization"] == row["authorization_sha"]
            and evidence["events"] == row["events"] and evidence["recipe"] == row["recipe"], ERR)


def _validate(request, job, index):
    require(type(index) is int and 0 <= index < len(request["sequence"]), ERR)
    bound = _identity(request, index)
    require(fingerprint(bound) == fingerprint({k: job[k] for k in bound}), ERR)


def validate(root, state, job):
    request = source(root, state, job["id"])
    index = job["phase825"]
    _validate(request, job, index)
    if index:
        records = [h for h in job["history"] if "previous825" in h]
        require(len(records) == 1, ERR)
        old = records[0]["previous825"]
        _validate(request, old, 0)
        _collected(root, old, records[0]["expected"])
        require(request["sequence"][index]["after"] == old["recipe"]
                and old["attempt"] != job.get("attempt"), ERR)
    return job["spec"]


def materialize(root, state, case, expected):
    """Only a collected first branch can select the other requested branch."""
    request = source(root, state, case)
    rows = state.setdefault("fresh766", {})
    j = rows.get(case)
    if j is None:
        require(request["request_sha"] == expected, ERR)
        j = rows[case] = dict(_identity(request, 0), version=1, history=[], status="queued")
    elif (case == intake825.CACHE and j.get("phase825") == 0 and j.get("expected") == expected
          and j.get("status") == "submitted"):
        validate(root, state, j)
        _collected(root, j, expected)
        history = [dict(previous825=deepcopy(j), expected=expected)]
        j = rows[case] = dict(_identity(request, 1), version=j["version"], history=history, status="queued")
        expected = request["request_sha"]
    elif (case == intake825.CACHE and j.get("phase825") == 1 and j["status"] in q.BUSY
          and expected == j["history"][0]["expected"]):
        # A missed dispatch message must return the same unexpired offer.
        require(j["deadline"] > state["now"], ERR)
        expected = j["request_sha"]
    return j, expected


def supported(deployment, spec):
    # Supplied only by the measured common service projection. The C810
    # member lacks these dispatchers. An intake cannot add support to it.
    require(spec["recipe"] in deployment.get("recipes", ()),
            "The accepted common QA package does not implement this recipe")


def ticket(ctx, job, role):
    require(job["id"] in CASES and role in job["bindings"], ERR)
    setup = job["spec"]["setup"]
    if job["interaction"]:
        setup = setup["roles"][role]
    return dict(board=str(ctx[0]), id=job["id"], tester=job["tester"], slot=job["bindings"][role],
                attempt=job["attempt"], generation=job["generation"], build=job["baseline"]["build"],
                setup=job["baseline"]["setup"], expires=job["plan"]["expires"], role=role,
                profession=setup["profession"], authorization_sha=job["authorization_sha"], recipe=job["recipe"])


def birth(ctx, case, attempt, role, receipt, profile):
    """Commit the first actor even if creation of the second later fails."""
    from fresh_exchange import _id
    with transaction(*ctx) as (con, state):
        job = q._current(ctx, state, case, attempt)
        require(job["stage"] == "creating" and role in job["bindings"] and role not in job.get("births", {})
                and (role == "actor" or "actor" in job.get("births", {})), ERR)
        t = ticket(ctx, job, role)
        require(type(profile) is dict and set(profile) == {"characterId","username","scene"}
                and _id(profile["characterId"]) and profile["scene"] == job["spec"]["scene"]
                and type(profile["username"]) is str and re.fullmatch("qa[0-9a-z]{13}", profile["username"])
                and receipt["profile"] == fingerprint(profile)
                and receipt["actor"] == "actor_" + fingerprint(["object",profile["characterId"]])
                and receipt["account"] == "account_" + fingerprint(["user",profile["username"]])
                and type(receipt["created_ms"]) is int and 0 <= time.time_ns()//1000000 - receipt["created_ms"] <= 120000
                and receipt["created_ms"] >= job["issued"]*1000
                and "creation_receipt_sha" not in receipt, ERR)
        signed = dict(receipt, creation_receipt_sha=fingerprint([t, receipt, job["member"], job["serial"]]))
        book = state.setdefault("fresh_actors", {})
        seen, roster = fresh_capacity.ledger(state)
        pin = fresh_capacity.bind(job["spec"], job["bindings"], role, ctx[1], attempt,
                                  signed, seen, interaction=job["interaction"], roster=roster)
        record = attempt if role == "actor" else attempt + ":partner"
        require(record not in book, ERR)
        locks = sorted(job["locks"] + ["actor:"+signed["actor"], "account:"+signed["account"]])
        require(not q._resources(state,job)[1].intersection(locks), ERR)
        book[record] = signed
        job.setdefault("births", {})[role] = signed
        job.setdefault("commitments", {})[role] = pin
        ready = set(job["births"]) == set(job["bindings"])
        q.pull.change(job, "running", stage="created" if ready else "creating", locks=locks)
        audit(con, ctx[1], "fresh-birth", case, dict(attempt=attempt, role=role,receipt=signed["creation_receipt_sha"]))
        return deepcopy(job)


def ready(state, job):
    attempt = job["attempt"]
    for role in job["bindings"]:
        key = attempt if role == "actor" else attempt + ":partner"
        require(state["fresh_actors"][key] == job["births"][role], ERR)
    return fresh_capacity.ready(job["spec"], job["bindings"], attempt, job["births"],
                                job["commitments"], interaction=job["interaction"])


def provision(ctx, case, attempt, private_dir, library):
    from birth825 import provision as create
    def check(role):
        job = q.check(ctx, case, attempt)
        require(job["stage"] == "creating" and role not in job.get("births", {}), ERR)
        return ticket(ctx, job, role)
    return create(private_dir, library, check,
                  lambda role, result, profile: birth(ctx, case, attempt, role, result, profile))
