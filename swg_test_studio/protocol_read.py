"""One connection for one named ordinary protocol inspection, never a second dispatch."""
from pathlib import Path
import hashlib
import json
import os
import re
import secrets
import time

from . import parity, driver_claim, banner636, pull_realm
from .pull_board import fingerprint, require, verify
from .store import read_json, write_json

# Old approved procedures cannot be repurposed by adding a new field.
from .legacy import OBSERVATIONS

CASES = {key: value["mode"] for key, value in OBSERVATIONS.items()}


SHIP_DIRECTORIES = {"device": "intangible/ship", "hull": "ship/player",
                    "packed": "tangible/ship/crafted/chassis", "reward": "tangible/ship/crafted/chassis"}


def validate_inspection(key, plan):
    require(key not in OBSERVATIONS and plan["inspection"] in ("city", "ship")
            and plan["kind"] == "protocol" and plan["node"] is None
            and not plan["world"] and not plan["surface"] and len(plan["roles"]) == 1
            and not {"window", "sequence", "fixture738"} & plan.keys()
            and isinstance(plan.get("scenes"), list) and len(plan["scenes"]) == 1, "Need a single approved ordinary inspection")
    if "ship_templates" in plan:
        paths = plan["ship_templates"]
        require(plan["inspection"] == "ship" and "ship_terminal" not in plan["resources"]
                and isinstance(paths, dict) and paths and paths.keys() <= SHIP_DIRECTORIES.keys()
                and all(isinstance(v, str) and re.fullmatch(
                    "object/" + SHIP_DIRECTORIES[k] + r"/shared_[a-z0-9_-]{1,128}\.iff", v)
                        for k, v in paths.items()) and len(set(paths.values())) == len(paths),
                "Expected distinct ship templates for a passive observation")


def inspection(job):
    plan = job["plan"]
    if "inspection" in plan:
        validate_inspection(job["id"], plan)
        return plan["inspection"]
    require(job["id"] in CASES, "No approved inspection")
    return CASES[job["id"]]


def bound_slot(job):
    inspection(job)
    plan = job["plan"]
    require(len(job["bindings"]) == 1, "One ordinary profile required")
    role, slot = next(iter(job["bindings"].items()))
    if job["id"] in OBSERVATIONS:
        original = OBSERVATIONS[job["id"]]
        require(slot == original["slot"] and plan["scenes"] == [original["scene"]],
                "Changed historical profile or scene")
    else:
        require(slot in plan["roles"].get(role, []), "Not an approved slot")
    require(slot in parity.POOL, "Unknown profile")
    return slot


def eligible(state, job, actor, attempt):
    plan = job["plan"]
    if "window" in plan:
        banner636.scope(state,job,plan)
        require(job.get("phase")=="restore" and not job.get("pending") and job.get("arm636")
                and actor=="W3" and job["arm636"]["expires"]>state["now"], "Unarmed banner assignment")
    require(plan["kind"] == "protocol" and plan["node"] is None
            and not plan.get("sequence") and not plan["surface"] and (not plan["world"] or "window" in plan)
            and job["status"] == "running" and job["tester"] == actor and job["attempt"] == attempt
            and len(job["bindings"]) == 1 and not state["paused"] and job.get("checked")
            and pull_realm.healthy(state)
            and 0 <= state["now"]-job["checked_at"] < pull_realm.HEALTH_AGE,
            "Need the named, refreshed single protocol reservation")
    slot = bound_slot(job)
    require("profile" in state["setup"]["slots"][slot],
            "Not the exact registered ordinary slot and scene")
    return slot


def operate(root, state, job, actor, attempt, data, action):
    from .pull import check_current
    check_current(root, state, job)
    slot = eligible(state, job, actor, attempt)
    verify(root, job["checked"], {"evidence"})
    if action == "protocol-check":
        require(job.get("protocol_driver") and job["driver_active"] and data == job["driver_owner"]
                and data["pid"] == os.getpid(), "Lost the running protocol observer")
        return {"current": True}
    require(not job.get("node_started") and not job.get("driver_active"), "Single connection already spent")
    spec = dict(slot=slot, banner=job.get("arm636"), build=job["realm"]["build"], profile=state["setup"]["slots"][slot]["profile"],
                terminal=inspection(job) == "ship" and ("ship_terminal" if "inspection" in job["plan"]
                         else "shipTerminal185") in job["plan"]["resources"],
                scene=job["plan"]["scenes"][0], mode=inspection(job), generation=job["realm"]["generation"], expires=job["plan"]["expires"])
    if "ship_templates" in job["plan"]:
        spec["ship_templates"] = job["plan"]["ship_templates"]
    if action == "protocol-spec":
        return spec
    owner = data["owner"]
    require(spec == data["spec"] and owner["server_sha256"] == spec["build"]
            and owner["pool"] == [slot] and owner["pid"] == os.getpid(), "Stale protocol identity")
    job.update(node_started=True, driver_active=True, driver_owner=owner, protocol_driver=True,
               node_passed=False, admitting=False)
    group = fingerprint([state["root"], state["inode"], state["epoch"], pull_realm.baseline(job["realm"]),
                         spec["generation"], parity.generation({},spec["build"])])
    return dict(group=group,attempt=attempt,world=False,locks=job["locks"],generation=spec["generation"])


def permission_file(folder, attempt, key, spec):
    path = folder / ("unplaced-" + attempt + ".json")
    if not path.exists():
        return {}
    require(spec["mode"] == "city", "Banner scope only")
    record = read_json(parity.private(path), max_bytes=2048)
    require(record["id"] == key and record["attempt"] == attempt and record["slot"] == spec["slot"]
            and record["generation"] == spec["generation"] and record["profile"] == spec["profile"]
            and record["unplaced"] is True and record["buildable"] is True
            and type(record["city_id"]) is int and record["city_id"] == 0
            and re.fullmatch("[0-9a-f]{64}",record["independent_proof"]),
            "Need independent unplaced item, buildable ground and city checks")
    items = record["items"]
    require(isinstance(items, dict) and 1 <= len(items) <= 2 and set(items) <= {"jedi","sith"}
            and all(isinstance(i,str) and re.fullmatch("[1-9][0-9]{0,18}",i) and int(i)<2**63
                    for i in items.values()) and len(set(items.values())) == len(items), "Wrong banner items")
    return items


def run(board, actor, key_file, key, attempt, directory, library, *, terminal=False, exchange=None):
    from .pull import operate as call

    def board_call(action, data=None):
        return call(board,actor,key_file,action,key=key,attempt=attempt,data=data)

    spec = board_call("protocol-spec")
    require(not terminal or spec["terminal"], "Need an approved ship terminal reservation")
    require(bool(spec["banner"])==(exchange is not None),"Use the exact approved banner procedure")
    slot = spec["slot"]
    p = Path(directory).absolute()
    require(p.resolve() == p and board not in p.parents and p != board, "Private profile directory needed")
    profiles = parity.profile_set(p,(slot,))
    require(fingerprint(profiles[slot]) == spec["profile"] and profiles[slot]["scene"] == spec["scene"],
            "Wrong registered profile")
    allowed = permission_file(p,attempt,key,spec)
    banner=None
    if exchange is not None:
        require(not allowed,"No preexisting banner input")
        banner=banner636.Exchange(board,exchange,spec,attempt,profiles[slot]["characterId"])
    client = Path(library).resolve(strict=True)
    require(all(hashlib.sha256((client/k).read_bytes()).hexdigest()==v for k,v in parity.HASHES.items()),
            "Client modules differ from the pinned build")
    node = parity.runtime()
    operation = secrets.token_hex(16)
    owner = dict(operation=operation,pid=os.getpid(),server_sha256=spec["build"],pool=[slot],**parity.stamp())
    root = p/("protocol-"+attempt)
    root.mkdir(mode=0o700)
    folder = root/operation/"ordinary"
    folder.mkdir(parents=True,mode=0o700)
    (root/operation).chmod(0o700)
    grant = board_call("protocol-launch",dict(owner=owner,spec=spec))
    clean = measured = exited = False
    peer = None
    settled = banner is None
    observed = {}
    try:
        driver_claim.enter(parity.LEASE,owner,grant,profiles,[dict(item=i) for i in allowed.values()])
        with parity.cancellation() as cancel:
            window = parity.Window(root/operation,False,lambda:cancel.is_set() or (root/"cancel").exists(),
                                   min(spec["expires"],int(time.time())+240),[slot])
            window.check = lambda:board_call("protocol-check",owner)
            window.guard()
            require(parity.profile_set(p,(slot,)) == profiles, "Changed profile")
            peer = parity.Peer(node,folder,slot,window)
            task = dict(kind="ordinary",mode=spec["mode"],attempt=attempt,banners=allowed,terminal=terminal,fixture636=bool(banner),
                        expires=window.expires)
            if "ship_templates" in spec:
                task["shipTemplates"] = spec["ship_templates"]
            peer.observe(dict(root=str(client),hashes=parity.HASHES,profile=profiles[slot],task=task))
            window.guard()
            board_call("protocol-check",owner)
            require(permission_file(p,attempt,key,spec)==allowed,"Banner authority changed")
            if banner:
                banner.perform(peer,window,parity.LEASE,owner,lambda:board_call("protocol-check",owner))
            else:
                peer.send("interact")
                observed = peer.receive("interaction",32 if terminal else 20)
                require(observed.get("mode")==spec["mode"] and observed.get("actor_ready") is True,
                        "No current actor baseline")
                window.guard()
                measured=True
                write_json(folder/"observed.json",observed)
    except Exception as exc:
        observed=dict(incomplete=type(exc).__name__)
    finally:
        if banner:
            try:
                observed.update(banner.restore())
                settled=True
                measured=banner.menu in ("absent","disabled","enabled")
            except Exception as exc:
                observed.update(unresolved=type(exc).__name__)
        if peer:
            exited=peer.close()
        summary=dict(id=key,attempt=attempt,slot=slot,operation=operation,generation=spec["generation"],
                     observations=observed,ordinary_logout_and_exit=exited,measured=measured)
        write_json(folder/"observation.json",summary)
        clean = exited and settled
        print(json.dumps(dict(summary,event="observation")),flush=True)
        if clean:
            driver_claim.leave(parity.LEASE,owner,attempt)
        board_call("node-ended",dict(owner=owner,clean=clean,passed=False,banner=observed if banner else None))
    return dict(summary,release_verified=clean,held=not clean)
