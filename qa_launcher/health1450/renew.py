"""Manager-side stale health gate. Only the separately authenticated observer measures."""
import time

from swg_test_studio import pull, pull_realm as realm
from swg_test_studio.pull_board import audit, fingerprint, require, transaction, verify, sha
from swg_test_studio.store import read_json
from fresh_queue import _held, _resources

CASE = "Controller-realm-health"
OBSERVER = "W2"
AUTHORITY = "C1450 standing same-service health renewal only"
WAIT = {"assigned", "claimed", "running"}
STOP = "Preserve the original case and health assignment"


def _record(root, relative, raw, create):
    path = root / relative
    require(path.parent.resolve(strict=True) == path.parent, STOP)
    if create:
        try:
            with path.open("xb") as f:
                f.write(raw)
        except FileExistsError:
            pass
    return verify(root, dict(path=relative, sha256=sha(raw)), {relative.split("/")[0]})


def _scope(state):
    live = state["realm"]
    realm.validate_setup(live)
    require(not state["paused"] and not state.get("fault") and live["instance"] == state["instance"]
            and type(live["observed"]) is int and live["observed"] <= state["now"]
            and len(live["scenes"]) == 6 and "talus" in live["scenes"]
            and not any(j.get("pending") for j in pull.active(state)), STOP)
    return fingerprint([state["epoch"], live["instance"], live["generation"], realm.baseline(live)])


def _receipt(root, state):
    live = state["realm"]
    ref = verify(root, live["receipt"], {"evidence"})
    d = read_json(root / ref["path"])
    verify(root, ref, {"evidence"})
    require(fingerprint([state["instance"], d["started_utc"]]) == live["generation"]
            and all(d[k] == live[k] for k in (*realm.BASE, "instance", "generation", "observed"))
            and all(d[k] is True for k in realm.HEALTH), STOP)


def _process(root, con, s, op, data=None, expected=None, reason=None):
    result = pull.process(root, con, s, "W1", op, CASE, data, expected, None, reason)
    audit(con, "W1", op, CASE, dict(attempt=result.get("attempt"), status=result.get("status"),
                                    digest=fingerprint(result)))
    return result


def _files(root, state, previous, *, create=False):
    import json
    live = state["realm"]
    tag = fingerprint([CASE, previous["attempt"], previous["report_sha256"], _scope(state)])
    scope = ("W2 only. Claim, start, observe once, finish. Verify original instance and start, "
             "native, setup, six scene pairs, local endpoint and dependencies. "
             "No clients, login, lifecycle, settings or service changes. Generation " + live["generation"])
    note = dict(id=CASE, requester="Controller", prior_attempt=previous["attempt"],
                report_sha256=previous["report_sha256"], authority=AUTHORITY, scope=scope)
    procedure = (scope + "\n" + json.dumps(dict(instance=live["instance"], **realm.baseline(live)),
                                              sort_keys=True) + "\n").encode()
    return (_record(root, "approvals/health-" + tag + ".json", json.dumps(note, sort_keys=True).encode(), create),
            _record(root, "procedures/health-" + tag + ".md", procedure, create))


def _schedule(root, con, s):
    job = s["jobs"][CASE]
    require(job["id"] == CASE and job["requester"] == "Controller" and job["tester"] == OBSERVER
            and not job.get("driver_active") and not job.get("pending"), STOP)
    previous = job["plan"]
    require(previous["kind"] == "health" and previous.get("designated", OBSERVER) == OBSERVER
            and not previous["roles"] and not previous["world"] and previous["node"] is None
            and previous["surface"] is None and "window" not in previous, STOP)
    worker = pull.member_ok(root, s, OBSERVER)
    require("health" in worker["capabilities"]
            and not any(j is not job and j.get("tester") == OBSERVER for j in _held(s, testers=True)), STOP)
    if job["status"] in pull.COLLECTED:
        require(job["report"]["outcome"] == "pass" and job["report"]["tester"] == OBSERVER
                and job["report"]["attempt"] == job["attempt"]
                and fingerprint(job["report"]) == job["report_sha256"], STOP)
        verify(root, job["report"]["evidence"], {"evidence"})
        verify(root, previous["procedure"], {"procedures"})
        require(not {"resource:" + r.casefold() for r in previous["resources"]} & _resources(s)[1], STOP)
        amendment, procedure = _files(root, s, job, create=True)
        plan = dict(previous, setup=s["realm"]["setup"], generation=s["realm"]["generation"],
                    designated=OBSERVER, procedure=procedure, expires=s["now"] + pull.TTL)
        if "scenes" in plan:
            plan["scenes"] = s["realm"]["scenes"]
        _process(root, con, s, "advance", amendment, str(job["version"]), AUTHORITY)
        _process(root, con, s, "ready", plan, str(job["version"]))
        _process(root, con, s, "assign", {OBSERVER: dict(id=CASE, version=job["version"])})
        new = True
    else:
        require(job["status"] in WAIT | {"submitted"} and job["history"], STOP)
        amendment, procedure = _files(root, s, job["history"][-1])
        require(job["amendment"] == amendment and previous["procedure"] == procedure, STOP)
        new = False
    pull.check_current(root, s, job)
    require(job["baseline"] == realm.baseline(s["realm"]) and not job["bindings"]
            and job["plan"]["designated"] == OBSERVER and job["plan"]["expires"] > s["now"]
            and job["amendment"] == amendment and job["plan"]["procedure"] == procedure, STOP)
    return job["attempt"], fingerprint([job["plan"], job["amendment"], worker]), new


def ensure(ctx, case, expected, validate, resume, notify, *, first=None, timeout=600, interval=5):
    """Resume through the original guarded operation. No client launch or lifecycle commands."""
    import beta264
    root, who, _ = ctx
    require(who == "W1" and 0 < interval <= timeout <= pull.TTL, STOP)
    deadline = time.monotonic() + timeout

    def remaining():
        left = deadline - time.monotonic()
        if left <= 0:
            raise TimeoutError(STOP)
        return left

    def target(s):
        if first is not None:
            require(case not in s["fresh766"] and type(expected) is str
                    and len(expected) == 64 and first(root, s, case) == expected, STOP)
            return fingerprint(["initial", case, expected])
        row = s["fresh766"][case]
        require(row["id"] == case and row["expected"] == expected and row["stage"] == "retired"
                and row["status"] == "submitted" and row["review"]["expected"] == expected
                and row["review"]["reviewer"] == "W1" and not row.get("pending")
                and not row["driver_active"] and not row["action"] and not row["events"], STOP)
        return fingerprint(row)

    def identity(s):
        stamp = target(s)
        if first is None:
            validate(root, s, s["fresh766"][case])
        _receipt(root, s)
        return _scope(s), stamp

    def read():
        s = beta264.snapshot(*ctx)
        now = int(time.time())
        require(now >= s["now"], STOP)
        s["now"] = now
        return s

    start = read()
    original = identity(start)
    if realm.healthy(start):
        remaining()
        return resume()
    with transaction(*ctx) as (con, s):
        require(identity(s) == original, STOP)
        remaining()
        if realm.healthy(s):
            pending = None
        else:
            pending = _schedule(root, con, s)
            remaining()
    if pending is None:
        remaining()
        return resume()
    attempt, scope, new = pending
    if new:
        notify(CASE, OBSERVER, attempt[:10])

    def inspect(s):
        job = s["jobs"][CASE]
        require(_scope(s) == original[0] and target(s) == original[1]
                and job["attempt"] == attempt and job["tester"] == OBSERVER
                and fingerprint([job["plan"], job["amendment"], s["members"][OBSERVER]]) == scope
                and job["plan"]["expires"] > s["now"]
                and job["epoch"] == s["epoch"] and not job.get("driver_active"), STOP)
        if job["status"] in WAIT:
            require(s["now"] < job["deadline"], STOP)
        else:
            require(job["status"] in pull.COLLECTED | {"submitted"}
                    and job["report"]["outcome"] == "pass" and job["report"]["tester"] == OBSERVER
                    and job["report"]["attempt"] == attempt
                    and job["report_sha256"] == fingerprint(job["report"]), STOP)
        return job

    while True:
        remaining()
        snapshot = read()
        job = inspect(snapshot)
        if job["status"] not in WAIT:
            break
        time.sleep(min(interval, remaining()))

    with transaction(*ctx) as (con, s):
        job = inspect(s)
        require(identity(s) == original, STOP)
        pull.check_current(root, s, job)
        remaining()
        if job["status"] == "submitted":
            _process(root, con, s, "collect", expected=job["report_sha256"],
                     reason="W1 verified W2 zero-client pass for the same instance and generation")
        require(realm.healthy(s) and s["realm"]["receipt"] == job["report"]["evidence"], STOP)
        _receipt(root, s)
        remaining()
    pull.delivered(root, job)
    final = read()
    require(inspect(final)["status"] in pull.COLLECTED and identity(final) == original
            and realm.healthy(final), STOP)
    remaining()
    return resume()
