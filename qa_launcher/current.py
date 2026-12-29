"""Resolve only the measured M27 service. No discovery, actor creation or queue writes."""
import os
from pathlib import Path
import pwd
import time
from swg_test_studio.pull_board import require, fingerprint, verify, sha
from swg_test_studio import pull_realm as realm, parity
from swg_test_studio.store import read_json
import fresh_volume


def health(root, state, generation, report):
    now = int(time.time())
    live = state["realm"]
    appointment = state["jobs"]["Controller-iter27-maintenance"]
    require(appointment["report_sha256"] == report == fingerprint(appointment["report"])
            and appointment["report"]["outcome"] == "pass"
            and not state.get("paused") and state["now"] <= now
            and realm.healthy(dict(state, now=now))
            and live["generation"] == generation
            and live["instance"] == state["instance"], "current health")
    ref = verify(root, live["receipt"], {"evidence"})
    data = read_json(root / ref["path"])
    verify(root, ref, {"evidence"})
    require(fingerprint([state["instance"], data["started_utc"]]) == generation
            and all(data.get(k) == live[k] for k in (*realm.BASE, "instance", "generation", "observed"))
            and all(data.get(k) is True for k in realm.HEALTH), "health receipt")


def inputs(root, role, generation, mark=lambda _: None):
    from recovery import private_dir
    home = Path(pwd.getpwuid(os.getuid()).pw_dir).resolve(strict=True)
    base = home / ".swg-test-studio"
    private_dir(base)
    directory = base / "qa220"
    private_dir(directory)
    descriptor = directory / (generation + ".json")
    def fixed(name, path):
        require(os.environ.get(name, str(path)) == str(path), "different local input")
        os.environ[name] = str(path)
    fixed("SWG_QA220_VOLUME", descriptor)
    require(fresh_volume._descriptor(root)["generation"] == generation, "descriptor")
    if role == "W1":
        return
    mark("client library")
    lib = home / "SWGProjects" / "swg-web-client"
    require(lib.resolve(strict=True) == lib and all(
        sha((lib / name).read_bytes()) == expected for name, expected in parity.HASHES.items()), "library")
    fixed("SWG_C1212_LIBRARY", lib)
    mark("pinned Node runtime")
    parity.runtime()
    mark("private work directory")
    work = base
    for part in ("runs",fingerprint(str(root)),role,generation):
        work /= part
        private_dir(work, True)
    require(root not in work.parents and root != work, "work directory")
    fixed("SWG_C1212_WORK", work)


def prepare(ctx):
    import beta264, phase1210, intake1176
    root, role, _ = ctx
    stage = "current signed health"
    def mark(name):
        nonlocal stage
        stage = name
    try:
        state = beta264.snapshot(*ctx)
        health(root, state, phase1210.a.GEN, phase1210.a.REPORT)
        stage = "registered M27 plan"
        require(role in ("W1","W3","W8"), stage)
        for case in intake1176.CASES:
            phase1210.a.r.enabled(case)
            require(intake1176.core.SOURCES[case][0] == phase1210.a.OFFERS[case][0],stage)
        stage = "operator descriptor"
        inputs(root, role, phase1210.a.GEN, mark)
        stage = "current signed health"
        health(root,beta264.snapshot(*ctx),phase1210.a.GEN,phase1210.a.REPORT)
        print(role,"M27 service inputs verified. No claim or client.",flush=True)
    except Exception as e:
        if str(e) in ("current health","health receipt","different local input"):
            stage = str(e)
        hint = ""
        if isinstance(e, PermissionError):
            hint = " Access denied. Use the approved local application context."
        elif isinstance(e, FileNotFoundError):
            hint = " Required input missing."
        raise SystemExit("Readiness stopped at " + stage + "." + hint + " No claim or client.") from None
