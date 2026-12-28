"""One existing local service. Worker observations, never shell commands."""
from .model import exact
from .pull_board import fingerprint, hex_digest, name, require, verify
from .store import read_json

OFFLINE = {"offline", "preflight"}
SERVICE = {"startup", "maintenance", "health"}
PLAY = {"manual", "gui", "protocol", "node"}
ENDPOINT = "127.0.0.1:44453"
HEALTH_AGE = 900
BASE = ("realm", "endpoint", "build", "setup", "scenes")
CHECKS = ("original_instance", "local_only", "baseline_verified", "no_conflicts", "dependencies_ready")
HEALTH = ("login_healthy", "game_healthy", "endpoint_healthy", "left_running")


def baseline(conf):
    return {k: conf[k] for k in BASE}


def validate_setup(conf):
    name(conf["realm"])
    require(conf["endpoint"] == ENDPOINT, "Only the existing local SWG login endpoint")
    scenes = conf["scenes"]
    require(isinstance(scenes, list) and scenes and
            len({name(x) for x in scenes}) == len(scenes), "Specify actual supported scenes")
    hex_digest(conf["build"])
    hex_digest(conf["setup"])


def check_plan(state, job, plan):
    kind = plan["kind"]
    if kind in OFFLINE:
        require(not plan["roles"] and not plan["surface"] and not plan["world"],
                "Read-only preparations use no live resources")
    elif kind == "health":
        require(state.get("realm") and plan.get("generation") == state["realm"]["generation"]
                and not plan["roles"] and not plan["surface"] and not plan["world"],
                "Check only the current generation, without a client or lifecycle access")
    elif kind in SERVICE:
        require(not plan["roles"] and not plan["surface"] and plan["world"],
                "Service work requires a drained, zero-client exclusive reservation")
        require(kind != "startup" or (job["id"] == "Controller-shared-realm"
                and (not state.get("startup_used") or job.get("service_check"))), "Only one original service bring-up")
        if kind == "maintenance":
            require(plan.get("designated") and state.get("instance") and state.get("realm")
                    and plan.get("generation") == state["realm"]["generation"],
                    "Name the maintenance worker and exact prior generation")
            target = plan["target"]
            exact(target, BASE, "approved maintenance target")
            validate_setup(target)
            require(target["realm"] == state["setup"]["realm"], "Cannot replace the realm")
    else:
        realm = state.get("realm")
        require(realm and realm["generation"] == plan.get("generation"),
                "Require accepted generation of the shared service")
        scenes = plan.get("scenes")
        require(isinstance(scenes, list) and scenes and set(scenes) <= set(realm["scenes"]),
                "Unsupported or missing required scene")
        require(1 <= len(plan["roles"]) <= 2, "Use one client or one necessary interactive pair")


def healthy(state):
    realm = state.get("realm")
    return bool(realm and not state.get("fault") and
                0 <= state["now"] - realm["observed"] < HEALTH_AGE)


def proof(root, state, job, ref, *, before=False, refresh=False, review=False, rolled_back=False):
    verify(root, ref, {"evidence"})
    require(ref["path"].startswith("evidence/" + job["attempt"] + "/"), "Wrong evidence directory")
    doc = read_json(root / ref["path"])
    kind = job["plan"]["kind"]
    expected = (job["plan"]["target"] if kind == "maintenance" and not before and not rolled_back
                else job["baseline"])
    if refresh and "window" in job["plan"]:
        expected = baseline(job["realm"])
    if rolled_back:
        require(kind == "maintenance" and doc.get("rollback_verified") is True
                and doc.get("original_configuration_restored") is True,
                "Need verified original service restoration")
    require(all(doc.get(k) == v for k, v in expected.items()), "Wrong realm, endpoint, build, setup or scenes")
    require(all(doc.get(k) == job[k] for k in ("id", "attempt", "tester")), "Wrong observer or attempt")
    require(type(doc["observed"]) is int and job["started"] <= doc["observed"] <= state["now"]
            and (review or state["now"] - doc["observed"] < HEALTH_AGE), "Need a recent observation")
    instance = hex_digest(doc["instance"])
    require(instance == state.get("instance", instance), "A different service instance is forbidden")
    checks = CHECKS if before else HEALTH
    require(all(doc.get(k) is True for k in checks), "Missing verified service checks")
    if before:
        require(doc["state"] in ("healthy", "stopped"), "Unknown or transitional service state")
        if kind == "maintenance":
            require(doc["state"] == "healthy" and doc.get("generation") == state["realm"]["generation"]
                    and doc.get("rollback_verified") is True and doc.get("drained") is True,
                    "Check generation, rollback and drain before maintenance")
        return doc
    require(isinstance(doc["started_utc"], str) and doc["started_utc"].strip(), "Need actual service start")
    generation = fingerprint([instance, doc["started_utc"]])
    require(doc["generation"] == generation, "Wrong instance/start generation")
    if refresh:
        require(generation == state["realm"]["generation"], "Unexpected service restart")
    else:
        decision = job["service_check"]
        require(doc["observed"] >= decision["observed"], "Readiness predates inspection")
        if kind == "maintenance" and not rolled_back:
            require(doc.get("verified_target") is True and doc.get("rollback_available") is True,
                    "Verify maintenance result and continued rollback coverage")
        if kind == "startup":
            require(type(doc["starts"]) is int and doc["starts"] == int(decision["state"] == "stopped"),
                    "Adopt healthy service or start the existing stopped one once")
            if decision["state"] == "healthy":
                require(decision["generation"] == generation, "Healthy service was replaced or restarted")
    return dict(expected, generation=generation, instance=instance, observed=doc["observed"], receipt=ref)


def inspect_service(root, state, job, ref):
    kind = job["plan"]["kind"]
    require(kind in {"startup", "maintenance"} and not job.get("service_check"), "One service inspection per service claim")
    doc = proof(root, state, job, ref, before=True)
    if kind == "startup":
        require(not state.get("startup_used"), "Already inspected for bring-up")
        if doc["state"] == "healthy":
            hex_digest(doc["generation"])
        state["startup_used"] = True
    state.update(instance=doc["instance"], fault="Service admission closed pending reviewed readiness")
    job.update(service_check=doc, inspection=ref)
    action = ("approved-maintenance" if kind == "maintenance" else
              "adopt" if doc["state"] == "healthy" else "start-existing-once")
    return dict(action=action, tester=job["tester"], attempt=job["attempt"], instance=doc["instance"])


def accept(root, state, job):
    verify(root, job["inspection"], {"evidence"})
    realm = proof(root, state, job, job["report"]["evidence"], review=True,
                  rolled_back=job["report"]["outcome"] == "partial")
    state.update(realm=realm, fault=None)
    if job["plan"]["kind"] == "maintenance":
        state["setup"].update(baseline(realm))
        state["epoch"] += 1
    return realm
