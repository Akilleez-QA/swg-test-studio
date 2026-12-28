"""Separate the human tester from a retained read-only protocol reservation.

No authenticated server persistence is inferred here. The manager reviews
the original tester's timeline digest and partial report, never their profile.
The legacy attestation and review do not edit membership. Closing an already
finished ticket can retire only its own exited observation.
"""
import os
from pathlib import Path
import re
import stat

from . import driver_claim, parity
from .model import loads
from .protocol_read import CASES
from .pull_board import fingerprint, require, verify

EVENTS = ("started connecting authorizing selecting loading ready objects round_start "
          "matched_clock_reply round_start matched_clock_reply leave_requested exit loggedOut_and_exited").split()


def gone(pid):
    require(type(pid) is int and 1 < pid < 2**31, "Invalid process identity")
    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        return
    raise ValueError("An original process ID is present. Keep the hold.")


def read_file(path, timeline=False):
    with os.fdopen(os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK), "rb") as stream:
        st = os.fstat(stream.fileno())
        require(stat.S_ISREG(st.st_mode) and st.st_uid == os.getuid() and st.st_nlink == 1
                and not st.st_mode & (0o022 if timeline else 0o077) and 0 < st.st_size <= 65536,
                "Unsafe exit evidence")
        text = stream.read(65537)
        after = path.lstat()
        require(len(text) == st.st_size and os.path.samestat(after, st) and st.st_mtime_ns == after.st_mtime_ns,
                "Changed exit evidence")
    return text.decode("utf-8")


def timeline_proof(rows, owner):
    require([r["event"] for r in rows] == EVENTS, "Incomplete ordered client exit")
    previous = owner["monotonic_ns"]
    for row in rows:
        stamp = row["monotonic_ns"]
        require(type(stamp) is int and stamp > previous, "Stale client timeline")
        previous = stamp
    require(type(rows[6]["count"]) is int and rows[6]["count"] > 0
            and all(type(r["index"]) is int and r["index"] == i//2 for i,r in enumerate(rows[7:11]))
            and type(rows[-2]["code"]) is int and rows[-2]["code"] == 0
            and rows[0]["pid"] != owner["pid"], "Insufficient normal exit evidence")
    gone(rows[0]["pid"])


def private_proof(root, job, directory):
    owner = job["driver_owner"]
    path = Path(directory).absolute()
    require(path.resolve(strict=True) == path and path != root and root not in path.parents,
            "Use the original private protocol directory")
    parity.private(path, directory=True)
    for name in ("protocol-" + job["attempt"], owner["operation"], "ordinary"):
        path = parity.private(path / name, directory=True)
    require(not os.path.lexists(path / "session"), "Client session directory remains")
    summary = loads(read_file(path / "observation.json"))
    observed = loads(read_file(path / "observed.json"))
    events = [loads(line) for line in read_file(path / "events.jsonl", True).splitlines()]
    expected = dict(id=job["id"], attempt=job["attempt"], slot=owner["pool"][0],
                    operation=owner["operation"], generation=job["realm"]["generation"],
                    observations=observed, ordinary_logout_and_exit=True, measured=True)
    require(fingerprint(summary) == fingerprint(expected) and observed["actor_ready"] is True
            and observed["mode"] == CASES[job["id"]] and observed["event"] == "interaction",
            "Missing measured read-only observation or ordinary logout")
    timeline_proof(events, owner)
    return dict(summary=fingerprint(summary), timeline=fingerprint(events), client_pid=events[0]["pid"])


def retained(root, job, attempt):
    require(job["id"] in CASES and job["status"] == "quarantined" and job["attempt"] == attempt
            and job.get("protocol_driver") and job["driver_active"] and job["node_started"]
            and not job.get("tester_detached") and job["plan"]["kind"] == "protocol"
            and not job["world"] and not job["plan"].get("sequence") and not job["plan"]["surface"],
            "Need an undetached held ordinary observation")
    verify(root, job["checked"], {"evidence"})
    owner = job["driver_owner"]
    slot = {"city": "beta", "ship": "gamma"}[CASES[job["id"]]]
    op = owner["operation"]
    require(list(job["bindings"].values()) == owner["pool"] == [slot]
            and owner["server_sha256"] == job["baseline"]["build"] and re.fullmatch("[0-9a-f]{32}", op)
            and re.fullmatch("[0-9a-f]{32}", attempt), "Mismatched driver identity")
    gone(owner["pid"])
    book = driver_claim.manifest(parity.LEASE)
    member = book["members"].get(op)
    require(member and member["owner"] == owner and member["attempt"] == attempt
            and member["world"] is False and member["locks"] == job["locks"] and member["private"],
            "Missing matching protected driver membership")
    # Other members may legitimately join and leave between review steps.
    return fingerprint([book["shared_v1"], member])


def process(root, state, job, actor, action, attempt, data, expected, reason):
    from .pull import change, message, validate_result
    require(action == "detach" or job["tester"] == actor, "Only the original tester can attest")
    lease = retained(root, job, attempt)
    if action == "attest-exit":
        require(not job.get("report") and not job.get("exit_proof"), "Existing report must be retained")
        report = data["report"]
    else:
        report = job["report"]
        require(report and job.get("exit_proof"), "Original tester attestation required")
    require(report["outcome"] == "partial" and not validate_result(root, state, job, report, job["tester"])
            and report["cleanup"]["sessions_closed"] and not report["cleanup"]["saved_or_unchanged"]
            and not report["cleanup"]["leases_clear"], "Only partial evidence with unresolved persistence and lease")
    digest = fingerprint(report)
    if action == "attest-exit":
        proof = dict(private_proof(root, job, data["directory"]), tester=actor, attempt=attempt,
                     lease=lease, report_sha256=digest, observed_at=state["now"], scope="client_exit_only")
        change(job, "quarantined", report=report, report_sha256=digest, exit_proof=proof)
    else:
        proof = job["exit_proof"]
        require(expected == fingerprint(proof) and proof["tester"] == job["tester"]
                and proof["attempt"] == attempt and proof["lease"] == lease
                and proof["report_sha256"] == digest == job["report_sha256"], "Review the exact exit receipt")
        gone(proof["client_pid"])
        change(job, "quarantined", tester_detached=dict(manager=actor, reviewed_at=state["now"],
               proof=expected, reason=message(reason)))
    return dict(id=job["id"], attempt=attempt, tester=job["tester"], status=job["status"],
                report_sha256=digest, proof=fingerprint(proof), tester_detached=bool(job.get("tester_detached")),
                release_verified=False, persistence="unknown", unload="unknown")


def close_ticket(root, state, job, attempt, expected, reason):
    """W1 migration for the three completed observations under the former policy.

    Preserve the original partial report verbatim. No transfer of an active
    operation, generic quarantine override or approval of a save is possible.
    """
    from .pull import change, message, validate_result
    review = message(reason)
    plan = job["plan"]
    require(job["status"] == "quarantined" and job["attempt"] == attempt
            and str(job["version"]) == expected and job.get("report")
            and job["report"]["outcome"] == "partial" and len(job["bindings"]) == 1
            and not {"window", "sequence", "fixture738"}.intersection(plan)
            and not job.get("temporary738") and not job.get("pending")
            and not job.get("recovery") and not job.get("ticket_close"),
            "Expected the original completed partial observation at this version")
    report = job["report"]
    require(job["report_sha256"] == fingerprint(report), "Changed partial report")
    validate_result(root, state, job, report, job["tester"])
    if job["id"] in CASES:
        proof = job.get("exit_proof", {})
        detached = job.get("tester_detached", {})
        require(job.get("protocol_driver") and job["driver_active"] and plan["kind"] == "protocol"
                and not job["world"] and detached.get("manager") == "W1"
                and detached.get("proof") == fingerprint(proof) and proof["scope"] == "client_exit_only"
                and proof["attempt"] == attempt and proof["tester"] == job["tester"]
                and proof["report_sha256"] == job["report_sha256"] and report["cleanup"]["sessions_closed"],
                "Need an existing ordinary exit with the matching retained operation")
        owner = job["driver_owner"]
        require(owner["pool"] == list(job["bindings"].values()), "Wrong held client")
        driver_claim.finish_observation(parity.LEASE, owner, job, proof["lease"])
        job["driver_active"] = False
    else:
        require(job["id"] == "W4-1017-radar-pair" and job["tester"] == "W7"
                and plan["kind"] in ("gui", "manual") and plan["surface"]
                and not job.get("driver_active") and not job.get("node_started")
                and job["reason"] == "Uncertain release" and plan["procedure"]["path"] == "procedures/radar-pilot.md",
                "Only the already landed and repacked radar observation is eligible")
    change(job, "collected", ticket_close=dict(attempt=attempt, former_reason=job["reason"],
           time=state["now"], manager="W1", original_version=job["version"]), reason="", review=review)
    return dict(id=job["id"], attempt=attempt, status=job["status"], outcome=report["outcome"],
                report_sha256=job["report_sha256"], version=job["version"])
