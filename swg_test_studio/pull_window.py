"""One held outpost replay or single temporary bandolier helper deployment.

The worker performs the approved procedure. The queue checks authority,
observations and transitions. No launch commands or game messages are produced.
"""
from . import pull_realm as service
from .fixture738 import CASE as ITEM_CASE
from .model import exact
from .pull_board import fingerprint, hex_digest, require, verify
from .store import read_json

CASE = "W5-1185-outpost"
STEPS = ("stage", "reload", "restore")


def shared(job):
    """A window owns changes, not every connection to the accepted realm."""
    plan = job.get("plan", {})
    scoped = job.get("id") in (CASE, ITEM_CASE) and "window" in plan
    planned = plan.get("kind") == "maintenance" and not job.get("service_check")
    return ((scoped or planned) and plan["world"]
            and not job.get("pending") and job["status"] in ("ready", "assigned", "claimed", "running"))


def blockers(state, owner):
    """The same single service is affected by a physical transition."""
    from .pull import active, offline
    blocked = [j["id"] for j in active(state) if j["id"] != owner["id"]
               and not offline(j) and j["status"] != "parked"]
    blocked.extend("hold:" + key for key in state["holds"])
    return sorted(blocked)


def protect_overlap(con, state):
    """Keep older queue clients from issuing a change over a new assignment.

    Installed by W1 in the transaction that first needs mixed-version safety.
    An old before-change client cannot commit a transition over any peer.
    """
    from .pull import active, offline
    held = [j for j in active(state) if not offline(j)]
    if len(held) < 2 or not any(shared(j) for j in held):
        return
    # Keep the name of the original window guard for boards already using it.
    for name,condition in (
        ("studio_window_drain", "json_type(w.value,'$.pending')='object'"),
        ("studio_transition_drain", "json_type(w.value,'$.service_check')='object' "
                                    "AND json_extract(w.value,'$.plan.kind')='maintenance'"),
    ):
        con.execute(f"""
        CREATE TRIGGER IF NOT EXISTS {name}
        BEFORE UPDATE OF body ON board
        WHEN EXISTS (
            SELECT 1 FROM json_each(NEW.body, '$.jobs') AS w
            JOIN json_each(NEW.body, '$.jobs') AS peer ON peer.key <> w.key
            WHERE {condition}
              AND json_extract(w.value,'$.status') = 'running'
              AND json_extract(peer.value,'$.status') IN
                    ('assigned','claimed','running','quarantined','recovering','reconciled')
              AND json_extract(peer.value,'$.plan.kind') NOT IN ('offline','preflight')
        )
        BEGIN SELECT RAISE(ABORT, 'Coordinate active clients before service change'); END
    """)


def protect_checkpoint(con):
    # Old queue binaries don't recognize a parked status. A stale assignment
    # must still be unable to borrow its tester, actor, input or other locks.
    con.execute("""
        CREATE TRIGGER IF NOT EXISTS studio_parked_claim
        BEFORE UPDATE OF body ON board
        WHEN EXISTS (
            SELECT 1 FROM json_each(NEW.body,'$.jobs') AS a
            JOIN json_each(NEW.body,'$.jobs') AS b ON a.key <> b.key
            WHERE json_extract(a.value,'$.status')='parked'
              AND json_extract(b.value,'$.status') IN ('assigned','claimed','running')
              AND (json_extract(a.value,'$.tester')=json_extract(b.value,'$.tester')
                   OR EXISTS (SELECT value FROM json_each(a.value,'$.locks')
                              INTERSECT SELECT value FROM json_each(b.value,'$.locks')))
        )
        BEGIN SELECT RAISE(ABORT, 'Resource retained by paused tester'); END
    """)


def validate(root, state, job, plan):
    item = job["id"] == ITEM_CASE
    require(plan.get("designated") and plan["world"] and state.get("realm")
            and plan.get("generation") == job.get("initial_generation", state["realm"]["generation"]),
            "Need the named worker and current original service")
    window = plan["window"]
    if item:
        require(plan["kind"] == "node" and "fixture738" in plan and not plan.get("sequence")
                and not plan["surface"], "Only the single approved Node item session")
        exact(window, ("target", "approval", "rollback", "helper"), "temporary item helper")
        hex_digest(window["helper"])
    else:
        require(job["id"] == CASE and plan["kind"] in {"manual", "gui"} and plan.get("sequence"),
                "Only the authorized sequential outpost assignment")
        exact(window, ("target", "approval", "rollback", "registry"), "outpost window")
    for key, group in (("approval", "approvals"), ("rollback", "procedures")):
        verify(root, window[key], {group})
    target = window["target"]
    exact(target, service.BASE, "window target")
    service.validate_setup(target)
    if item:
        require(target["realm"] == state["setup"]["realm"]
                and target["scenes"] == state["setup"]["scenes"] and "tatooine" in target["scenes"],
                "Only the temporary helper on the same realm and scenes")
        return
    hex_digest(window["registry"])
    require(target["realm"] == state["setup"]["realm"]
            and {"tatooine", "endor"} == set(plan["scenes"]) <= set(target["scenes"]),
            "Require both approved scenes on the original service")
    require(len(plan["roles"]) == 1, "Sequential control requires one playing role")


def initialise(job):
    job.update(initial_generation=job["realm"]["generation"], phase="stage", transitions=[],
               pending=None, checked=None, interrupted=False)


def observed(root, state, job, ref):
    verify(root, ref, {"evidence"})
    require(ref["path"].startswith("evidence/" + job["attempt"] + "/"), "Wrong evidence directory")
    doc = read_json(root / ref["path"])
    require(all(doc.get(k) == job[k] for k in ("id", "attempt", "tester"))
            and doc["phase"] == job["phase"] and doc["instance"] == state["instance"]
            and type(doc["observed"]) is int and job["started"] <= doc["observed"] <= state["now"]
            and state["now"] - doc["observed"] < service.HEALTH_AGE,
            "Stale or unrelated window proof")
    return doc


def before(root, state, job, ref):
    """A fresh authorization is required for each operation, including rollback."""
    busy = blockers(state, job)
    require(not busy, "Coordinate before service change: " + ", ".join(busy))
    doc = observed(root, state, job, ref)
    stage = job["phase"]
    require(stage in STEPS and not job["pending"] and not state.get("fault"),
            "Transition already issued or uncertain")
    require(doc["generation"] == state["realm"]["generation"] and
            all(doc.get(k) is True for k in (*service.CHECKS, "drained", "rollback_verified",
                                            "actors_ordinary", "sessions_closed")),
            "Verify effective generation, rollback, ordinary state and full drain")
    item = job["id"] == ITEM_CASE
    if item:
        require(not job["driver_active"], "Cannot change service while the client is active")
        context = job.get("temporary738")
        if context:
            require(context["next"] == "complete" or "issue" not in context["permits"],
                    "Finish the actual issued item before changing service")
    early = doc.get("rollback_only") is True
    if stage != "stage" and not item:
        require(job.get("checked") or early, "Verify playable phase before requesting its next transition")
        require(doc.get("switch_count") == len(job["switches"]) and
                doc.get("bindings") == job["bindings"], "Wrong sequential actor or step")
    require(not early or stage == "reload", "Early rollback only from staged service")
    action = "restore" if early else stage
    job.update(checked=None, interrupted=early, pending=dict(action=action, before=ref,
               previous=doc["generation"], issued=state["now"]))
    state["fault"] = "Exclusive service transition in progress"
    return dict(action=action, previous=doc["generation"], attempt=job["attempt"],
                target=target(job, action), retained=True)


def target(job, action):
    return job["baseline"] if action == "restore" else job["plan"]["window"]["target"]


def after(root, state, job, ref):
    pending = job["pending"]
    require(pending and "after" not in pending, "No pending transition or proof already submitted")
    doc = observed(root, state, job, ref)
    action = pending["action"]
    require(doc.get("action") == action and doc["previous"] == pending["previous"]
            and doc["observed"] >= pending["issued"], "Wrong transition evidence")
    require(all(doc.get(k) == v for k,v in target(job,action).items()) and
            all(doc.get(k) is True for k in (*service.HEALTH, "local_only", "guards_checked")),
            "Unexpected effective service, flags, health or scenes")
    stamp = doc["started_utc"]
    require(isinstance(stamp,str) and stamp.strip()
            and doc["generation"] == fingerprint([state["instance"],stamp]),
            "Wrong service identity or start time")
    if job["id"] == ITEM_CASE and doc["generation"] == pending["previous"]:
        # A scoped class reload on the same process is allowed only when
        # actually supported. Replacing bytes alone cannot certify the load.
        require(doc.get("class_reload_verified") is True, "Need the effective loaded class")
    else:
        require(doc["generation"] not in {job["initial_generation"],
                    *(t["generation"] for t in job["transitions"])},
                "Need a genuinely new, non-replayed process generation")
    if job["id"] == ITEM_CASE:
        if action == "stage":
            require(doc.get("loaded_helper") == job["plan"]["window"]["helper"]
                    and doc.get("source") == job["plan"]["fixture738"],
                    "Wrong loaded single-item helper or source")
        else:
            require(doc.get("original_configuration_restored") is True and
                    doc.get("original_class_restored") is True and doc.get("temporary_files_removed") is True,
                    "Original class and configuration must be restored")
    elif action == "restore":
        require(doc.get("original_configuration_restored") is True
                and doc.get("prior_absences_restored") is True and doc.get("event_clear") is True,
                "Unverified rollback or event state")
    else:
        require(doc["registry"] == job["plan"]["window"]["registry"]
                and doc.get("effective_read") is True and doc.get("callbacks_checked") is True,
                "Need actual resolved registry read and callback safeguards")
    pending.update(after=ref, generation=doc["generation"], observed=doc["observed"])
    return {"action": action, "review_sha256": ref["sha256"], "retained": True}


def review(root, state, job, digest, reason):
    pending = job["pending"]
    require(pending and pending.get("after",{}).get("sha256") == digest, "Review exact worker proof")
    for label in ("before", "after"):
        verify(root, pending[label], {"evidence"})
    require(state["realm"]["generation"] == pending["previous"], "Generation changed during review")
    action = pending["action"]
    realm = dict(target(job, action), generation=pending["generation"], instance=state["instance"],
                 observed=pending["observed"], receipt=pending["after"])
    job["transitions"].append(dict(pending,review=reason))
    after_stage = "restore" if job["id"] == ITEM_CASE else "reload"
    job.update(pending=None, realm=realm, phase={"stage":after_stage,"reload":"restore","restore":"done"}[action])
    state.update(realm=realm, fault=None)
    if action == "restore":
        state["epoch"] += 1
        job["epoch"] = state["epoch"]
    return dict(phase=job["phase"], retained=True, generation=realm["generation"])


def complete(root, job, outcome):
    if outcome in ("blocked", "aborted") and not job["pending"] and not job["transitions"]:
        return
    require(job["phase"] == "done" and not job["pending"], "Continuous hold until baseline verified")
    if job["id"] == ITEM_CASE:
        require([r["action"] for r in job["transitions"]] == ["stage", "restore"]
                and not job["driver_active"], "Incomplete helper rollback")
    elif outcome == "pass":
        require(not job["interrupted"] and [r["action"] for r in job["transitions"]] == list(STEPS)
                and job["switches"], "Incomplete replay cannot pass")
    for row in job["transitions"]:
        for key in ("before", "after"):
            verify(root,row[key],{"evidence"})


def rollback_record(root, state, job, ref):
    """Accept only independently verified, already performed rollback after an interruption.

    This path cannot authorize a new service operation, login or replay.
    """
    require(job["status"] == "quarantined" and job["phase"] != "done"
            and (job["transitions"] or job["pending"]), "No interrupted maintenance to reconcile")
    doc = observed(root, state, job, ref)
    require(all(doc.get(k) == v for k,v in job["baseline"].items())
            and all(doc.get(k) is True for k in (*service.HEALTH, *service.CHECKS, "rollback_verified",
                "original_configuration_restored", "prior_absences_restored", "event_clear",
                "actors_ordinary", "sessions_closed", "drained", "guards_checked")),
            "Independent restoration of the complete original baseline required")
    require(doc["generation"] == fingerprint([state["instance"],doc["started_utc"]])
            and isinstance(doc["started_utc"], str) and doc["started_utc"].strip(),
            "Wrong recovered service identity")
    job.update(rollback_proof=ref, recovered_realm=dict(job["baseline"], generation=doc["generation"],
               observed=doc["observed"], receipt=ref, instance=state["instance"]))
    state["fault"] = "Interrupted window restoration awaits W1 review"
    return dict(review_sha256=ref["sha256"], retained=True)
