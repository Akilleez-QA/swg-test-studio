"""Transactionally assign one scoped procedure to one authenticated tester.

The queue is local and cooperative. It never acquires game credentials, starts
a VM, interprets shell text from a request or clears an underlying driver lock.
"""
from itertools import product
from pathlib import Path
import secrets
import os

from .model import exact
from .retained import retained, client_demand
from . import pull_realm as service, pull_window
from .pull_board import (HELD, MANAGER, TESTERS, audit, case_name, fingerprint,
                         hex_digest, identity, name, pinned, require, transaction, verify)
from .store import read_json

TTL = 900
# A requester receipt is optional. Neither status holds a tester or a resource.
COLLECTED = frozenset({"collected", "acknowledged"})
MODES = service.OFFLINE | service.SERVICE | service.PLAY
RELEASE = ("sessions_closed", "saved_or_unchanged", "actors_restored",
           "items_restored", "input_released", "setup_restored", "leases_clear")
MANAGEMENT = {"close-ticket", "detach", "roster", "extend", "review-change", "assign", "idle", "withdraw", "authorize", "configure", "pause", "resume", "ready", "block",
              "collect", "recover", "hold", "unhold", "advance"}
WORK = {"arm-636", "prepare-636", "checkpoint", "attest-exit", "protocol-spec", "protocol-launch", "protocol-check", "slot-proof", "prepare-738", "fixture-738", "bind-738", "rollback-proof", "begin-change", "end-change", "claim", "start", "heartbeat", "finish", "abandon", "reconcile", "node-launch", "node-ended", "node-proof", "node-check", "node-738", "fault", "hold-proof", "inspect-service", "refresh", "switch"}


def message(value):
    require(isinstance(value, str) and 0 < len(value.strip()) <= 2000, "Missing or excessive detail")
    return value.strip()


def names(items):
    require(isinstance(items, list) and len(items) <= 100, "Expected a bounded list")
    checked = [name(item) for item in items]
    require(len(set(checked)) == len(items), "Repeated name")
    return checked


def active(state):
    # A disposable phase owns a separate attempt. Its earlier ticket record
    # can still protect historical property under the same case id.
    return [j for records in (state["jobs"], state.get("fresh766", {}))
            for j in records.values() if j["status"] in HELD or retained(state, j)]


def occupied(state):
    """Human occupancy only. All resource checks still use active()."""
    accounts = [h for h in state.get("holds", {}).values() if h.get("ordinary_account") or h.get("ordinary_participant")]
    return accounts + [j for j in active(state) if j["tester"] is not None and not retained(state, j)
            and not (j["status"] in {"quarantined", "reconciled"}
                                           and j.get("tester_detached"))]


def change(job, status, **values):
    job.update(status=status, version=job["version"] + 1, **values)


def configure(data):
    exact(data, (*service.BASE, "slots", "surfaces"), "setup")
    service.validate_setup(data)
    slots = data["slots"]
    require(isinstance(slots, dict) and len(slots) <= 10, "Configure up to 10 distinct slots")
    for slot, binding in slots.items():
        name(slot)
        if "profile" in binding:
            hex_digest(binding["profile"])
        exact(binding, ("actor", "account", "roles", *({"profile"} & set(binding))), "slot")
        name(binding["actor"])
        name(binding["account"])
        require(names(binding["roles"]), "No allowed slot roles")
    profiles = [v["profile"] for v in slots.values() if "profile" in v]
    require(len(profiles) == len(set(profiles)), "Duplicate profile")
    for key in ("actor", "account"):
        require(len({s[key].casefold() for s in slots.values()}) == len(slots),
                "Slot aliases must identify distinct actors and accounts")
    require(isinstance(data["surfaces"], dict), "Expected a surface-to-input mapping")
    for surface, desktop in data["surfaces"].items():
        name(surface)
        name(desktop)
    return data


def authorize(root, state, data):
    exact(data, ("actor", "fingerprint", "capabilities", "slots", "surfaces", "authorization"), "member")
    who = identity(data["actor"])
    require(who != MANAGER, "W1 is the manager only")
    value = hex_digest(data["fingerprint"])
    require(value != state["manager"] and not any(w != who and m["fingerprint"] == value
            for w, m in state["members"].items()), "Credential reuse")
    require(not any(j["tester"] == who for j in occupied(state)), "Cannot rebind a held tester")
    if any(j["tester"] == who for j in active(state)):
        prior = state["members"][who]
        require(prior["fingerprint"] == value and all(set(prior[k]) <= set(data[k])
                for k in ("capabilities", "slots", "surfaces")), "Keep original recovery identity and scope")
    caps = names(data["capabilities"])
    names(data["slots"])
    names(data["surfaces"])
    if caps:
        require(who != "Controller", "Controller cannot test")
        verify(root, data["authorization"], {"results", "approvals"})
        if who not in TESTERS:
            require(data["authorization"]["path"].startswith("approvals/"),
                    "Additional tester requires explicit authorization")
    else:
        require(data["authorization"] is None, "Requester needs no execution credentials")
    state["members"][who] = data
    return {"registered": who}


def member_ok(root, state, actor):
    profile = state["members"].get(actor)
    require(actor != MANAGER and profile and profile["capabilities"], "Authorized tester only")
    verify(root, profile["authorization"], {"results", "approvals"})
    return profile


def accepted(state, plan):
    # The original configuration remains the rollback target. Other sessions
    # must use the currently accepted build, even during a temporary window.
    if "window" not in plan and plan["kind"] in service.PLAY | {"health"} and state.get("realm"):
        return state["realm"]
    return state["setup"]


def validate_plan(root, state, job, data):
    extras = {"ship_templates", "inspection", "interaction", "necessity", "sequence", "generation", "scenes", "target", "designated", "fixtures", "rollback", "approval", "admission", "window", "fixture738"}
    exact(data, ("procedure", "setup", "kind", "roles", "requires", "resources", "surface",
                 "world", "depends", "expires", "node", *(extras & set(data))), "procedure plan")
    conf = state["setup"]
    require(conf and (data["setup"] == accepted(state, data)["setup"] or (offline(job) and job.get("plan") == data)), "Wrong galaxy setup")
    require(type(data["expires"]) is int and data["expires"] > state["now"], "Expired plan")
    require(type(data["world"]) is bool and data["kind"] in MODES, "Invalid procedure mode")
    if "amendment" in job:
        verify(root, job["amendment"], {"approvals"})
    verify(root, job["source"], {"inbox", "assignments", "returns"})
    verify(root, data["procedure"], {"procedures"})
    for field in ("requires", "resources", "depends"):
        names(data[field])
    require(all(k in state["jobs"] and k != job["id"] for k in data["depends"]), "Bad dependency")
    roles = data["roles"]
    require(isinstance(roles, dict), "Expected role choices")
    if "fixture738" in data:
        from . import fixture738
        fixture738.check_plan(state,job,data)
    if "window" in data:
        pull_window.validate(root, state, job, data)
    else:
        service.check_plan(state, job, data)
    if data["kind"] == "maintenance":
        verify(root, data["rollback"], {"procedures"})
        verify(root, data["approval"], {"approvals"})
    if "ship_templates" in data:
        require(data.get("inspection") == "ship", "Ship templates require a ship inspection")
    if "inspection" in data:
        from .protocol_read import validate_inspection
        validate_inspection(job["id"], data)
    if "designated" in data:
        require(identity(data["designated"]) in state["members"], "Unknown designated tester")
    if len(roles) == 2:
        require(all(isinstance(data.get(k), str) and len(data[k].strip()) >= 12
                    for k in ("interaction", "necessity")) and data["interaction"] != data["necessity"],
                "Specify the two-player interaction and why one or sequential players cannot prove it")
        source = job.get("amendment", job["source"])
        request = (root / source["path"]).read_text()
        if "amendment" in job:
            request = read_json(root / source["path"])["scope"]
        require(all(data[k] in request for k in ("interaction", "necessity")),
                "The request or reviewed phase must specify the interaction and necessity")
    if "sequence" in data:
        sequence = names(data["sequence"])
        require(data["kind"] in {"gui", "manual", "protocol"} and len(sequence) == 2
                and len(roles) == 1 and list(roles.values()) == [sequence[:1]]
                and all(slot in conf["slots"] and next(iter(roles)) in conf["slots"][slot]["roles"]
                        for slot in sequence), "Sequential roles use one playing slot at a time")
    if job["id"] == pull_window.CASE and data["kind"] in service.PLAY:
        require("sequence" in data and data["world"], "Outpost requires sequential protected actors")
    for role, choices in roles.items():
        require(name(role) and names(choices) and all(slot in conf["slots"] and
                role in conf["slots"][slot]["roles"] for slot in choices), "Ineligible role or slot")
    require(any(len(set(x)) == len(x) for x in product(*roles.values())), "Pair needs two distinct slots")
    if data["surface"] is not None or data["kind"] == "gui":
        require(data["surface"] in conf["surfaces"], "An approved surface and input are required")
    if data["kind"] == "node":
        from .parity import prepare_node, preview
        ref = verify(root, data["node"], {"procedures"})
        plan = preview(prepare_node(root / ref["path"]))
        require(len(plan["runs"]) == 1 and len(plan["clients"]) == len(roles),
                "One Node job with the exact reserved client count required")
        run = plan["runs"][0]
        require((plan["mode"] == "view738") == ("fixture738" in data),
                "The single-session observer requires the approved one-item procedure")
        if plan["mode"] == "view738":
            require("admission" not in data and "fixtures" not in data and data["surface"] is None,
                    "No extra login, fixture list or desktop for the one-session observer")
        require(run["suite"] not in {"bandolier_pair", "deed_pair"},
                "A passive witness does not justify a second playing client")
        require(not run["exclusive"] or data["world"], "Exclusive Node operation needs a world claim")
        require(set(run["resources"]) <= set(data["resources"]), "Missing Node resource reservations")
        if plan["mode"] in ("actions", "gameplay"):
            hex_digest(data.get("fixtures"))
        if "admission" in data:
            from .parity import admission
            ref = verify(root, data["admission"], {"procedures"})
            require(plan["mode"] != "admit" and read_json(root / ref["path"]) == admission(plan["clients"]),
                    "Only the exact same slots may be admitted for this job")
        require(all("profile" in conf["slots"][slot] for slot in plan["clients"]),
                "Register an exact private profile digest for every Node slot")
        bindings = run["bindings"]
        require(roles == {role: [slot] for role, slot in bindings.items()}
                and set(bindings.values()) == set(plan["clients"]), "Pin the exact Node roles to slots")
        require(not any(c["kind"] == "graphical" for c in plan["clients"].values())
                or data["surface"] is not None, "Missing graphical reservation")
        return plan["queue_sha256"]
    require(data["node"] is None, "Node manifest only for Node jobs")
    return None


def offline(job):
    return job.get("plan", {}).get("kind") in service.OFFLINE


def match(state, worker, job):
    plan = job["plan"]
    conf = state["setup"]
    if any(h.get("id") == job["id"] and (h.get("ordinary_account") or
            h.get("ordinary_participant") and (job["status"]=="ready" or
            h["ordinary_participant"] != job.get("attempt"))) for h in state["holds"].values()):
        return None, "account enrollment in progress"
    needed = {plan["kind"], *plan["requires"]}
    if plan.get("designated", worker["actor"]) != worker["actor"]:
        return None, "reserved for designated worker"
    if "window" in plan:
        needed.add("maintenance")
    if plan["kind"] in service.PLAY | {"health"} and any(j.get("pending") for j in active(state)):
        return None, "service change awaiting W1 review"
    if plan["kind"] in service.PLAY:
        if not service.healthy(state):
            return None, state.get("fault") or "shared generation health expired"
        if plan["world"]:
            needed.add("world")
    locks = {"resource:" + x.casefold() for x in plan["resources"]}
    if plan["surface"]:
        needed.add("gui")
        surface = plan["surface"]
        if surface not in worker["surfaces"]:
            return None, "unavailable GUI surface"
        locks.update({"surface:" + surface.casefold(), "input:" + conf["surfaces"][surface].casefold()})
    missing = needed.difference(worker["capabilities"])
    if missing:
        return None, "requires " + ", ".join(sorted(missing))
    if plan["kind"] in service.SERVICE and any(j["status"] == "submitted" and
            j["plan"]["kind"] in service.SERVICE for j in state["jobs"].values()):
        return None, "pending shared service review"
    occupied = set()
    for other in active(state) + list(state["holds"].values()):
        if plan["kind"] == "maintenance" and retained(state, other):
            occupied.update(other["locks"])
            continue
        if not offline(job) and not offline(other) and (other["world"] or plan["world"]):
            compatible = ((pull_window.shared(other) and not plan["world"])
                          or (pull_window.shared(job) and not other["world"] and "plan" in other))
            if not compatible:
                return None, "exclusive world conflict with " + other.get("id", "legacy hold")
        occupied.update(other["locks"])
    if plan["kind"] in ("node", "protocol") and "driver:local-node" in occupied:
        return None, "legacy driver hold"
    if locks & occupied:
        return None, "busy " + ", ".join(sorted(locks & occupied))
    dedicated = state.get("ordinary_profiles", {})
    if (dedicated or state.get("ordinary_accounts")) and plan["roles"]:
        rows = active(state) + list(state["holds"].values())
        charged = sum(client_demand(state, j) for j in rows)
        if charged + len(plan.get("sequence", plan["roles"])) > 10:
            return None, "client capacity exceeded"
    conflicts = set()
    for choice in product(*plan["roles"].values()):
        protect = plan.get("sequence", choice)
        if len(set(choice)) != len(choice) or not set(protect).issubset(worker["slots"]):
            continue
        resources = set(locks)
        if any(slot in dedicated for slot in protect):
            row = dedicated.get(choice[0])
            if not (row and plan["kind"] == "protocol" and len(choice) == len(protect) == 1
                    and not plan["surface"] and not plan["world"] and "window" not in plan
                    and next(iter(plan["roles"])) in row["roles"] and worker["actor"] == row["tester"]
                    and state.get("ordinary_selection") == fingerprint(row)):
                continue
            resources.update(k+":"+row["identity"][k] for k in ("actor", "account"))
        for slot in protect:
            resources.add("slot:" + slot.casefold())
            for key in ("actor", "account"):
                resources.add(key + ":" + conf["slots"][slot][key].casefold())
        if not resources & occupied:
            return {"bindings": dict(zip(plan["roles"], choice)), "locks": sorted(resources)}, "eligible"
        conflicts.update(resources & occupied)
    return None, "held " + ", ".join(sorted(conflicts)) if conflicts else "no authorized eligible slots"


def choices(root, state, worker):
    actor = worker["actor"]
    for job in sorted(state["jobs"].values(), key=lambda j: j["priority"]):
        if job["status"] not in ("ready", "blocked"):
            continue
        why = None
        if job["status"] == "blocked":
            why = job["reason"]
        elif state["paused"]:
            why = state["paused"]
        elif actor == job["requester"]:
            why = "own request"
        elif any(j["tester"] == actor for j in occupied(state)):
            why = "tester holds another case"
        if why:
            yield job, None, why
            continue
        try:
            check_current(root, state, job)
            allocation, why = match(state, worker, job)
        except (ValueError, OSError) as err:
            allocation, why = None, str(err)
        yield job, allocation, why


def assign(root, state, data):
    """All named offers commit together or none do. Every version is mandatory."""
    require(not state["paused"] and isinstance(data, dict) and data, "Need an open board and named offers")
    offers = {}
    for actor, selected in data.items():
        worker = member_ok(root, state, actor)
        exact(selected, ("id", "version"), "assignment")
        job = state["jobs"][selected["id"]]
        require(job["status"] == "ready" and type(selected["version"]) is int
                and job["version"] == selected["version"], "Stale or duplicate assignment")
        require(actor != job["requester"], "No self-assignment")
        require(not any(j["tester"] == actor for j in occupied(state)), "Tester already holds work")
        check_current(root, state, job)
        allocation, why = match(state, worker, job)
        require(allocation, why)
        change(job, "assigned", **allocation, tester=actor, attempt=secrets.token_hex(16),
               world=job["plan"]["world"], deadline=state["now"] + TTL,
               baseline=service.baseline(accepted(state, job["plan"])), realm=state.get("realm") if
               job["plan"]["kind"] in service.PLAY else None, switches=[],
               started=None, report=None, node_started=False, driver_active=False, reason="")
        if "window" in job["plan"]:
            pull_window.initialise(job)
        offers[actor] = {k:job[k] for k in ("id", "attempt", "deadline", "bindings", "version")}
    return offers


def check_current(root, state, job):
    require(offline(job) or job["epoch"] == state["epoch"], "Setup changed, renew readiness")
    if job["plan"]["kind"] in service.PLAY | {"health"}:
        verify(root, state["realm"]["receipt"], {"evidence"})
        if "window" not in job["plan"] and job.get("active_build"):
            require(job["active_build"] == service.baseline(state["realm"]),
                    "Active build or scene set changed, renew readiness")
    require(validate_plan(root, state, job, job["plan"]) == job["node_digest"], "Stale Node plan")
    for dep in job["plan"]["depends"]:
        other = state["jobs"][dep]
        require(other["status"] in COLLECTED and other["report"]["outcome"] == "pass",
                "requires collected pass for " + dep)
        verify(root, other["report"]["evidence"], {"evidence"})
        if "release" in other["report"]:
            verify(root, other["report"]["release"], {"evidence"})


def validate_result(root, state, job, data, actor, recovery=False):
    # Normal finish declares the assigned client(s) closed and scoped work
    # complete. An actual outstanding change or active client must stay held.
    legacy = "cleanup" in data or "release" in data
    fields = ("id", "attempt", "tester", "bindings", "build", "outcome", "summary", "limits", "evidence")
    exact(data, fields + (("release", "cleanup") if legacy else ()), "worker report")
    require(data["id"] == job["id"] and data["attempt"] == job["attempt"]
            and data["tester"] == actor and data["bindings"] == job["bindings"]
            and data["build"] == job["baseline"]["build"], "Stale or mismatched worker report")
    require(data["outcome"] in (("aborted",) if recovery else ("pass", "partial", "fail", "blocked")),
            "Invalid result")
    message(data["summary"])
    message(data["limits"])
    if "fixture738" in job["plan"]:
        from .fixture738 import settlement
        settlement(root,job,data)
    if "window" in job["plan"] and not recovery:
        pull_window.complete(root, job, data["outcome"])
    elif job["plan"]["kind"] in service.PLAY and data["outcome"] == "pass":
        require(job.get("checked"), "No fresh shared generation observation")
        verify(root, job["checked"], {"evidence"})
        if job["plan"].get("sequence"):
            require(job["switches"], "Missing sequential release proof")
            for ref in job["switches"]:
                verify(root, ref, {"evidence"})
    if job["plan"]["kind"] == "node" and data["outcome"] == "pass":
        require(job["node_started"] and job.get("node_passed"), "No passing Node invocation")
    if not legacy:
        ref = verify(root, data["evidence"], {"evidence"})
        require(ref["path"].startswith("evidence/" + job["attempt"] + "/"),
                "Use the current attempt's evidence directory")
        require(not recovery, "Outstanding operations require explicit reconciliation")
        return True
    exact(data["cleanup"], RELEASE, "release checks")
    require(all(type(v) is bool for v in data["cleanup"].values()), "Explicit cleanup checks required")
    for field in ("evidence", "release"):
        ref = verify(root, data[field], {"evidence"})
        require(ref["path"].startswith("evidence/" + job["attempt"] + "/"),
                "Use the current attempt's evidence directory")
    require(data["release"]["sha256"] != data["evidence"]["sha256"],
            "Separate execution evidence from release proof")
    # Bind the independent restoration record to the same attempt and exact allocation.
    record = read_json(root / data["release"]["path"])
    exact(record, ("id", "attempt", "tester", "bindings", "build", "cleanup", "observations"),
          "restoration record")
    require(all(fingerprint(record[k]) == fingerprint(data[k]) for k in record if k != "observations"),
            "Release record is for another assignment")
    message(record["observations"])
    # Legacy reports remain byte-for-byte intact, including unknown saves.
    return all(data["cleanup"][k] for k in RELEASE if k != "saved_or_unchanged")


def delivered(root, job):
    """Repeatable projection of the committed result. Never overwrite a legacy return."""
    report = job["report"]
    result = dict(id=job["id"], requester=job["requester"], revision=job["source"],
                  report=report, review=job["review"], report_sha256=job["report_sha256"])
    path = root / "returns" / f'{job["requester"]}-{job["id"]}-{job["attempt"]}.json'
    require(path.parent.resolve() == path.parent, "Unsafe return directory")
    path.parent.mkdir(exist_ok=True)
    from .store import write_json
    if not path.exists():
        try:
            write_json(path, result)
        except FileExistsError:
            pass
    require(pinned(root, path.relative_to(root).as_posix()) and read_json(path) == result,
            "Return file does not match committed review")
    return {"return": path.relative_to(root).as_posix(), "requester": job["requester"],
            "receipt": fingerprint(result)}


def process(root, con, state, actor, action, key, data, expected, attempt, reason):
    jobs = state["jobs"]
    now = state["now"]
    if action in MANAGEMENT:
        require(actor == MANAGER, "W1 management only")
    if action in WORK:
        worker = member_ok(root, state, actor)
    if action in {"extend", "roster", "slot-proof"}:
        from . import pull_slots
        if action == "roster":
            return pull_slots.roster(state)
        if action == "extend":
            return pull_slots.extend(root, state, data)
        return pull_slots.attest(root, state, worker, **data)
    if action == "idle":
        held = {j["tester"]: {"id": j["id"], "status": j["status"], "attempt": j["attempt"],
                              "deadline": j["deadline"]} for j in occupied(state)}
        return {"idle": [who for who,m in state["members"].items() if m["capabilities"] and who not in held],
                "occupied": held, "retained": [j["id"] for j in active(state) if j.get("tester_detached")]}
    if action == "why":
        answer = {}
        for who, member in state["members"].items():
            if member["capabilities"] and actor in (MANAGER, who):
                try:
                    member_ok(root, state, who)
                    answer[who] = {j["id"]: why for j, _, why in choices(root, state, member)}
                except (ValueError, OSError) as err:
                    answer[who] = {"error": str(err)}
        return answer
    if action == "status":
        return {"realm": state.get("realm"), "healthy": service.healthy(state),
                "change_blockers": {j["id"]: pull_window.blockers(state,j)
                                    for j in active(state) if "window" in j["plan"]
                                    or j["plan"]["kind"] == "maintenance"},
                "parked": {j["id"]:dict(tester=j["tester"],attempt=j["attempt"],
                                        last=j["checkpoints"][-1]["last"],next=j["checkpoints"][-1]["next"])
                           for j in active(state) if j["status"]=="parked"},
                "fault": state.get("fault"), "paused": state["paused"], "epoch": state["epoch"], "holds": state["holds"],
                "manifest": state["manifest"], "jobs": [
                    {k: j[k] for k in ("id", "version", "status", "requester", "reason", "tester",
                                       "deadline", "bindings", "report_sha256", "tester_detached") if k in j}
                    for j in jobs.values()]}
    if action == "audit":
        return list(con.execute("SELECT seq,stamp,actor,action,job,data FROM audit ORDER BY seq DESC LIMIT 100"))
    if action == "authorize":
        return authorize(root, state, data)
    if action == "pause":
        state["paused"] = message(reason)
        return {"paused": reason}
    if action == "configure":
        require(state["paused"] and not any(not offline(j) for j in active(state)) and not state["holds"],
                "Pause and reconcile all resources before changing setup")
        if state["setup"]:
            require(service.baseline(state["setup"]) == service.baseline(data),
                    "Only maintenance may change the registered target")
        state["setup"] = configure(data)
        state["epoch"] += 1
        return {"epoch": state["epoch"]}
    if action == "resume":
        require(state["paused"] and state["setup"], "Missing paused setup")
        exact(data, ("manifest", "no_untracked_operations", "record"), "cutover")
        require(data["manifest"] == state["manifest"] and data["no_untracked_operations"] is True,
                "Review every legacy operation first")
        verify(root, data["record"], {"approvals"})
        require(not any(h.get("imported") for h in state["holds"].values()),
                "Unreconciled imported operation")
        state.update(paused=False, reviewed=True)
        return {"resumed": True, "epoch": state["epoch"]}
    if action == "request":
        name(key)
        requester = identity(key.split("-")[0])
        require(actor in (MANAGER, requester) and requester != MANAGER, "Submit the requester's own ID")
        source = pinned(root, "inbox/" + key + ".md")
        case = case_name(key)
        require(expected == source["sha256"] and case and case != key.lower()
                and all(j["case"] != case and j["source"]["sha256"] != expected for j in jobs.values()),
                "Stale or duplicate request")
        jobs[key] = dict(id=key, requester=requester, case=case, source=source, priority=1,
                         status="blocked", reason="Needs readiness review", version=1, history=[])
        return jobs[key]
    if action == "assign":
        offers = assign(root, state, data)
        pull_window.protect_overlap(con, state)
        for who, offer in offers.items():
            audit(con,actor,"offer",offer["id"],dict(offer,tester=who))
        return offers
    if action == "hold":
        name(key)
        exact(data, ("world", "locks", "reason"), "legacy hold")
        require(key not in state["holds"] and type(data["world"]) is bool
                and (namespaced(data["locks"], state) or data["world"]), "Invalid or duplicate hold")
        state["holds"][key] = dict(data, nonce=secrets.token_hex(16), reason=message(data["reason"]))
        for other in active(state):
            if ((not offline(other) and (data["world"] or (other["world"] and not pull_window.shared(other))))
                    or set(other["locks"]) & set(data["locks"])
                    or (other["plan"]["kind"] in ("node", "protocol") and "driver:local-node" in data["locks"])):
                change(other, "quarantined", reason="Overlapping legacy hold")
        return state["holds"][key]
    if action in ("hold-proof", "unhold"):
        hold = state["holds"][key]
        require(not hold.get("ordinary_account") and not hold.get("ordinary_participant"), "Reserved ordinary assignment")
        require(attempt == hold["nonce"], "Wrong legacy hold")
        if action == "hold-proof":
            require("recovery" in worker["capabilities"], "Need authorized recovery reviewer")
            verify(root, data, {"evidence"})
            receipt = read_json(root / data["path"])
            exact(receipt, ("id", "nonce", "tester", "released", "observations"), "legacy release")
            require(receipt["id"] == key and receipt["nonce"] == attempt and receipt["tester"] == actor
                    and receipt["released"] is True, "Wrong legacy release")
            message(receipt["observations"])
            hold.update(proof=data, reviewer=actor)
            return hold
        verify(root, hold["proof"], {"evidence"})
        require(expected == hold["proof"]["sha256"], "Review legacy proof first")
        del state["holds"][key]
        return {"released": key}
    job = jobs[key]
    if action == "show":
        return job
    if action == "arm-636":
        from .banner636 import arm
        return arm(root,state,actor,job,attempt,data["directory"])
    if action == "prepare-636":
        from .banner636 import prepare
        return prepare(root,state,worker,job,attempt,**data)
    if action == "checkpoint":
        require(job["status"] == "running" and job["tester"] == actor and job["attempt"] == attempt
                and job["plan"]["kind"] in service.PLAY and not job["world"]
                and not job["driver_active"] and not job.get("pending"),
                "Only the named worker at a safe point with no active driver can checkpoint")
        exact(data, ("last", "next", "generation", "disconnected", "changes_pending"), "restart checkpoint")
        require(data["generation"] == job["realm"]["generation"] == state["realm"]["generation"]
                and data["disconnected"] is True and data["changes_pending"] is False,
                "Finish outstanding changes and disconnect the assigned clients first")
        job.setdefault("checkpoints", []).append(dict(last=message(data["last"]), next=message(data["next"]),
            at=now, realm=job["realm"], checked=job.get("checked"), bindings=job["bindings"]))
        # Preserve the tester, attempt, slots, locks, one-shot state and previous evidence.
        pull_window.protect_checkpoint(con)
        change(job, "parked", checked=None, deadline=None)
        return job
    if job["status"] == "parked":
        require(actor == job["tester"] and job["attempt"] == attempt, "Stale or foreign checkpoint")
        if action == "heartbeat":
            return job
        if action == "refresh":
            require(not state["paused"] and not state.get("fault")
                    and not any(j.get("pending") for j in active(state)), "Wait for the active shared service")
            point = job["checkpoints"][-1]
            realm = state["realm"]
            require(realm["instance"] == point["realm"]["instance"]
                    and set(job["plan"]["scenes"]) <= set(realm["scenes"]), "Incompatible returned service")
            # Resume inside the ordinary refresh transaction. Any validation
            # failure leaves the job parked, including stale generation proof.
            point.update(resumed=now, generation=realm["generation"], refresh=data)
            current = service.baseline(realm)
            change(job, "running", realm=realm, baseline=current, active_build=current,
                   epoch=state["epoch"], deadline=now+TTL,
                   plan=dict(job["plan"],generation=realm["generation"],setup=realm["setup"]))
        elif action == "finish" and data["outcome"] != "pass":
            # A case can report a genuine limit while disconnected.
            change(job, "running")
        else:
            raise ValueError("Parked assignment needs its ordinary refresh before continuing")
    if action in ("prepare-738","fixture-738"):
        from . import fixture738
        require(job["status"]=="running" and job["attempt"]==attempt and actor==job["tester"]
                and not state["paused"],"Use the current named assignment")
        check_current(root,state,job)
        if action=="prepare-738":
            return fixture738.prepare(state,worker,job,**data)
        return fixture738.step(root,state,job,**data)
    if action == "bind-738":
        from .fixture738 import bind
        require(job["status"] == "running" and not state["paused"] and job["attempt"] == attempt
                and job["tester"] == actor, "Only the active assigned tester may attest the profile")
        check_current(root,state,job)
        return bind(state,worker,job,**data)
    if action == "rollback-proof":
        require("window" in job["plan"] and job["attempt"] == attempt and actor == job["tester"],
                "Only the named tester may attest this restoration")
        return pull_window.rollback_record(root,state,job,data)
    if action in ("begin-change", "end-change", "review-change"):
        require(job["status"] == "running" and job["attempt"] == attempt and
                "window" in job["plan"], "Require one current held window")
        check_current(root, state, job)
        if action == "review-change":
            return pull_window.review(root,state,job,expected,message(reason))
        require(actor == job["tester"] and not state["paused"], "Only the assigned tester may transition")
        if action == "begin-change":
            return pull_window.before(root,state,job,data)
        return pull_window.after(root,state,job,data)
    if action in ("protocol-spec","protocol-launch","protocol-check"):
        from .protocol_read import operate as protocol_operation
        return protocol_operation(root, state, job, actor, attempt, data, action)
    if action == "close-ticket":
        from .pull_exit import close_ticket
        return close_ticket(root, state, job, attempt, expected, reason)
    if action in ("attest-exit", "detach"):
        from . import pull_exit
        return pull_exit.process(root, state, job, actor, action, attempt, data, expected, reason)
    if action == "node-proof":
        require(job["status"] in ("running", "quarantined") and job["tester"] == actor
                and job["attempt"] == attempt and job["driver_active"] and not job.get("exit_proof")
                and job["driver_owner"]["operation"] == data, "Wrong worker receipt or operation")
        return {"verified": True}
    if action == "node-ended":
        require(job["status"] in ("running", "quarantined") and job["tester"] == actor
                and job["attempt"] == attempt and job["driver_active"] and not job.get("exit_proof")
                and job["driver_owner"] == data["owner"] and os.getpid() == data["owner"]["pid"],
                "Not the current Node supervisor")
        if data["clean"] is True:
            job["driver_active"] = False
            if job.get("arm636"):
                job["banner_result"]=data["banner"]
            if job.get("admitting"):
                job["admitted"] = data["owner"]["operation"] if data["passed"] is True else None
                job["checked"] = None
            else:
                job["node_passed"] = data["passed"] is True
        else:
            change(job, "quarantined", reason="Node supervisor could not verify cleanup")
        return {"status": job["status"]}
    if action in ("claim", "withdraw"):
        require(job["status"] == "assigned" and job["attempt"] == attempt, "Stale or accepted offer")
        if action == "withdraw":
            require(attempt not in state.get("ordinary_groups", {}), "Attached participants")
            change(job, "ready", reason=message(reason))
        else:
            require(actor == job["tester"] and not state["paused"], "Only the named tester may accept")
            check_current(root, state, job)
            change(job, "claimed", deadline=now + TTL)
        return job
    if action in ("block", "ready", "recover", "advance"):
        require(str(job["version"]) == expected, "Stale version, inspect current job")
    if action == "block":
        require(job["status"] in {"blocked", "ready", "claimed", "running"}, "Cannot block completed work")
        change(job, "quarantined" if job["status"] in HELD else "blocked", reason=message(reason))
    elif action == "advance":
        require(job["status"] in COLLECTED, "W1 must collect the previous result first")
        require(not job.get("temporary738"), "Do not repeat an armed single-item operation")
        require(not ("window" in job["plan"] and (job.get("transitions") or job.get("pending"))),
                "Never repeat a spent or uncertain activation")
        require(job["plan"]["kind"] in service.OFFLINE | {"health"}
                or job["report"]["outcome"] in ("blocked", "aborted", "partial"),
                "Only collected prerequisites or unresolved work can advance")
        verify(root, data, {"approvals"})
        amendment = read_json(root / data["path"])
        exact(amendment, ("id", "requester", "prior_attempt", "report_sha256", "scope", "authority"),
              "approved scope change")
        require(all(amendment[k] == job[k] for k in ("id", "requester", "report_sha256"))
                and amendment["prior_attempt"] == job["attempt"], "Wrong collected phase")
        message(amendment["scope"])
        message(amendment["authority"])
        require(data["sha256"] not in [h.get("change") for h in job["history"]],
                "This scope change has already been applied")
        job["history"].append(dict(attempt=job["attempt"], plan=job["plan"], change=data["sha256"],
                                   status=job["status"], report_sha256=job["report_sha256"],
                                   report=job["report"], review=job["review"], amendment=data,
                                   switches=job.get("switches", []), checked=job.get("checked"),
                                   checkpoints=job.get("checkpoints", []), ticket_close=job.get("ticket_close"), exit_proof=job.get("exit_proof"),
                                   tester_detached=job.get("tester_detached")))
        for field in ("attempt", "report", "tester", "started", "deadline", "bindings",
                      "report_sha256", "plan", "review", "recovery", "service_check", "inspection", "checked",
                      "protocol_driver", "exit_proof", "tester_detached", "ticket_close", "driver_owner", "node_passed", "node_digest", "admitting", "admitted", "phase", "pending", "initial_generation",
                      "checkpoints", "transitions", "interrupted", "rollback_proof", "recovered_realm", "switches", "locks", "world"):
            job.pop(field, None)
        change(job, "blocked", reason=message(reason), amendment=data)
    elif action == "ready":
        require(job["status"] == "blocked", "Duplicate or non-runnable job")
        if job.get("history") and job["history"][-1].get("plan",{}).get("kind") == "health":
            require(data["kind"] == "health", "Renewals cannot change a health case into another operation")
        node_digest = validate_plan(root, state, job, data)
        if "window" not in data and data["kind"] in service.PLAY | {"health"}:
            job["active_build"] = service.baseline(state["realm"])
        else:
            job.pop("active_build", None)
        change(job, "ready", reason="", epoch=state["epoch"], plan=data, node_digest=node_digest)
    elif action in ("start", "heartbeat", "finish", "abandon", "node-launch", "node-check", "node-738", "fault", "inspect-service",
                    "switch", "refresh"):
        require(job["status"] in {"claimed", "running"} and actor == job["tester"]
                and job["attempt"] == attempt, "Stale or foreign claim")
        if action == "start":
            require(job["status"] == "claimed" and not state["paused"], "Not a startable claim")
            check_current(root, state, job)
            if job["plan"]["kind"] in service.PLAY:
                require(service.healthy(state), "Shared service needs fresh health proof")
            change(job, "running", started=now, deadline=now + TTL)
        elif action in ("inspect-service", "switch", "refresh"):
            require(job["status"] == "running" and not state["paused"], "Need running claim")
            check_current(root, state, job)
            if action == "inspect-service":
                if job["plan"]["kind"] == "maintenance":
                    busy = pull_window.blockers(state, job)
                    require(not busy, "Coordinate before service change: " + ", ".join(busy))
                return service.inspect_service(root, state, job, data)
            if "window" in job["plan"]:
                require(not job["pending"] and job["phase"] in ("reload","restore"),
                        "No login before staging, during a transition or after restoration")
            if action == "refresh":
                require(job["realm"] and not state.get("fault"), "Refresh only a known live generation")
                fresh = service.proof(root, state, job, data, refresh=True)
                require(fresh["observed"] >= job.get("last_switch", 0)
                        and (not job.get("checkpoints") or fresh["observed"] >= job["checkpoints"][-1]["at"])
                        and data["sha256"] not in job.setdefault("health_checks", []),
                        "Use fresh service evidence after a role change")
                job["health_checks"].append(data["sha256"])
                if fresh["observed"] >= state["realm"]["observed"]:
                    state["realm"] = fresh
                job.update(checked=data, checked_at=fresh["observed"])
            else:
                require(job.get("checked"), "Verify current generation for each sequential role")
                seq = job["plan"]["sequence"]
                verify(root, data, {"evidence"})
                proof = read_json(root / data["path"])
                require(data["path"].startswith("evidence/" + attempt + "/") and
                        proof == dict(id=key, attempt=attempt, tester=actor, bindings=job["bindings"],
                                      step=len(job["switches"]), verified_logout=True, restored=True)
                        and proof["verified_logout"] is True and proof["restored"] is True
                        and service.healthy(state), "Verify logout and restoration before switching")
                job["switches"].append(data)
                job.update(checked=None, last_switch=now)
                job["bindings"] = {next(iter(job["bindings"])): seq[len(job["switches"]) % 2]}
        elif action == "fault":
            require(not offline(job), "No live access in offline work")
            state["fault"] = message(reason)
            change(job, "quarantined", reason=message(reason))
        elif action == "heartbeat":
            require(job["status"] == "running", "Job has not started")
            check_current(root, state, job)
            if job["plan"]["kind"] in service.PLAY and "window" not in job["plan"]:
                require(service.healthy(state), "Shared readiness lost, stop and verify release")
            job["deadline"] = now + TTL
        elif action in ("node-launch", "node-check", "node-738"):
            check_current(root, state, job)
            require(job["status"] == "running" and not state["paused"] and job["plan"]["kind"] == "node"
                    and service.healthy(state) and job.get("checked")
                    and 0 <= now - job["checked_at"] < service.HEALTH_AGE,
                    "Need current observed Node assignment")
            verify(root, job["checked"], {"evidence"})
            if action in ("node-check", "node-738"):
                owner = data if action == "node-check" else data["owner"]
                require(job["driver_active"] and job["driver_owner"] == owner
                        and os.getpid() == owner["pid"], "Stale Node supervisor")
                if action == "node-738":
                    from .view738 import update
                    return update(job, data, now)
                if "fixture738" in job["plan"]:
                    return {"current": True, "observer": job["temporary738"]}
                return {"current": True}
            owner = data["owner"]
            if "fixture738" in job["plan"]:
                context = job.get("temporary738", {})
                require(state.get("armed738") == attempt and context.get("next") == "issue"
                        and data.get("spool") == context.get("spool") and data.get("spool")
                        and context["expiry"] > now*1000 and not data["admissions"],
                        "Require this attempt’s unused arm in the same private directory")
            conf = state["setup"]
            pre = job["plan"].get("admission")
            admitting = bool(pre and data["plan"] != job["node_digest"])
            if admitting:
                from .parity import prepare_node, preview
                require("admitted" not in job and data["plan"] ==
                        preview(prepare_node(root / pre["path"]))["queue_sha256"],
                        "No matching one-time admission step")
            elif pre:
                require(job.get("admitted") and set(data["admissions"].values()) == {job["admitted"]},
                        "Need this attempt’s exact completed admission")
            require(not job["node_started"] and not job["driver_active"]
                    and (admitting or data["plan"] == job["node_digest"])
                    and owner["server_sha256"] == job["realm"]["build"] and owner["pid"] == os.getpid()
                    and sorted(owner["pool"]) == sorted(job["bindings"].values())
                    and data["profiles"] == {s:conf["slots"][s]["profile"] for s in owner["pool"]}
                    and (admitting or data["fixtures"] == job["plan"].get("fixtures"))
                    and all(g == job["realm"]["generation"] for g in data["generations"])
                    and set(data["scenes"]) == set(job["plan"]["scenes"]),
                    "Mismatched or repeated Node invocation")
            job.update(node_started=not admitting, admitting=admitting, driver_active=True,
                       driver_owner=owner, node_passed=False)
            group = fingerprint([state["root"], state["inode"], state["epoch"], service.baseline(job["realm"]),
                                 job["realm"]["generation"], hex_digest(data["engine"])])
            return dict(group=group, attempt=attempt, world=job["world"] and not pull_window.shared(job), locks=job["locks"],
                        generation=job["realm"]["generation"])
        elif action == "abandon":
            change(job, "quarantined", reason=message(reason))
        else:
            require(job["status"] == "running", "Worker must start first")
            require(not job["driver_active"], "Driver still holds this assignment")
            group = state.get("ordinary_groups", {}).get(attempt)
            if group:
                require(set(group["exits"]) == set(group["scope"]["participants"]) and
                        not any(h.get("ordinary_participant") == attempt for h in state["holds"].values()),
                        "Participants still hold this operation")
                for ref in group["exits"].values():
                    verify(root, ref, {"results","evidence"})
            clean = validate_result(root, state, job, data, actor)
            if data["outcome"] == "partial" and job["plan"]["kind"] == "maintenance":
                verify(root, job["inspection"], {"evidence"})
                service.proof(root, state, job, data["evidence"], rolled_back=True)
            if data["outcome"] == "pass":
                check_current(root, state, job)
                if job["plan"]["kind"] in service.SERVICE:
                    if job["plan"]["kind"] == "health":
                        service.proof(root, state, job, data["evidence"], refresh=True)
                    else:
                        verify(root, job["inspection"], {"evidence"})
                        service.proof(root, state, job, data["evidence"])
                if job["plan"]["kind"] in service.PLAY:
                    require(service.healthy(state), "Cannot pass with lost service readiness")
            change(job, "submitted" if clean else "quarantined", report=data,
                   report_sha256=fingerprint(data), reason="" if clean else "Uncertain release")
    elif action == "reconcile":
        require(not any(h.get("ordinary_participant") == attempt for h in state["holds"].values()
                        if h.get("ordinary_participant")), "Attached participants")
        require(job["status"] == "quarantined" and job["attempt"] == attempt
                and actor != job["requester"] and (actor == job["tester"] or "recovery" in worker["capabilities"])
                and not any(j["tester"] == actor and j["id"] != key for j in occupied(state)),
                "Recovery needs the original tester or independent authorized verification")
        require(validate_result(root, state, job, data, actor, recovery=True), "Incomplete recovery")
        if "window" in job["plan"] and (job["transitions"] or job.get("pending")):
            if job.get("rollback_proof"):
                verify(root,job["rollback_proof"],{"evidence"})
            else:
                pull_window.complete(root, job, "aborted")
        if job.get("driver_active"):
            from . import driver_claim, parity
            driver_claim.reconcile(parity.LEASE, job)
            job["driver_active"] = False
        change(job, "reconciled", recovery=data)
    elif action == "recover":
        require(job["status"] == "reconciled" and job["attempt"] == attempt,
                "A worker must verify restoration before recovery")
        if job.get("rollback_proof"):
            verify(root,job["rollback_proof"],{"evidence"})
            state.update(realm=job["recovered_realm"], fault=None, epoch=state["epoch"]+1)
        recovery = job["recovery"]
        validate_result(root, state, job, recovery, recovery["tester"], recovery=True)
        job["history"].append({k: job.get(k) for k in ("attempt", "tester", "report", "recovery", "exit_proof", "tester_detached")})
        change(job, "submitted", report=recovery, report_sha256=fingerprint(recovery), reason=message(reason))
    elif action == "collect":
        require(job["status"] == "submitted" and expected == job["report_sha256"],
                "Inspect the current worker submission")
        report = job["report"]
        require(validate_result(root, state, job, report, report["tester"],
                                recovery=report["outcome"] == "aborted"), "Release incomplete")
        if job["plan"]["kind"] == "maintenance" and report["outcome"] == "partial":
            service.accept(root, state, job)
        if job["plan"]["kind"] in service.SERVICE and report["outcome"] == "pass":
            if job["plan"]["kind"] == "health":
                require(not any(j.get("pending") for j in active(state))
                        and job["epoch"] == state["epoch"]
                        and job["baseline"] == service.baseline(state["realm"]), "Service transition or changed build")
                sample = service.proof(root, state, job, report["evidence"], refresh=True, review=True)
                if sample["observed"] >= state["realm"]["observed"]:
                    state["realm"] = sample
                    state["fault"] = None
            else:
                service.accept(root, state, job)
        change(job, "collected", review=message(reason))
    elif action == "ack":
        require(actor == job["requester"] and job["status"] == "collected"
                and delivered(root, job)["receipt"] == expected, "Only intended requester can acknowledge")
        change(job, "acknowledged")
    elif action == "deliver":
        require(job["status"] in COLLECTED and actor in (MANAGER, job["requester"]),
                "No reviewed return for this actor")
        return delivered(root, job)
    else:
        raise ValueError("Unknown queue operation")
    return job


def namespaced(items, state):
    require(isinstance(items, list), "Expected a lock list")
    for value in items:
        prefix, _, tag = value.partition(":")
        require(prefix in {"slot", "account", "actor", "resource", "input", "surface", "driver"}
                and name(tag).casefold() == tag, "Use canonical lock names")
    return items


def operate(board, actor, key_file, action, *, key=None, data=None, expected=None, attempt=None, reason=None):
    root = Path(board).resolve(strict=True)
    identity(actor)
    with transaction(root, actor, key_file) as (con, state):
        result = process(root, con, state, actor, action, key, data, expected, attempt, reason)
        if action not in {"show", "status", "audit", "deliver", "why", "idle", "node-proof", "node-check", "protocol-spec", "protocol-check"}:
            row = result if isinstance(result, dict) else {}
            audit(con, actor, action, key or row.get("id", ""),
                  {"attempt": row.get("attempt"), "status": row.get("status"), "digest": fingerprint(result)})
    if action == "collect":
        return delivered(root, result)
    return result
