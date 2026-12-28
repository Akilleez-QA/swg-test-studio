"""W1 request intake for the two C721 originals confirmed in U830.

Only the original signed board transaction appends to fresh825. This module
cannot create jobs, reserve slots, select a deployment or dispatch a tester.
"""
import argparse
import json
import os
from pathlib import Path

import burst825
import cache825
import fresh_queue as q
from swg_test_studio.pull_board import case_name, fingerprint, require, verify

BURST = "Controller-P09-400"
CACHE = "Controller-P09-68"
SOURCES = {
    BURST: ("implementation/P09/TEST.md",
            "ad19cbde5eadab9b83d288317f7d072ff283f1e49d847c075d41b7e744e098e5"),
    CACHE: ("implementation/P09-68/TEST.md",
            "cfea65260d98047d4774933e45ce8d635d0b83f18be1669eadc7bca0c01e2656"),
}


def _original(root, state, case):
    path, digest = SOURCES[case]
    source = verify(root.parent, dict(path=path, sha256=digest), {"implementation"})
    # An existing job, including a held or ended alias, retains its own history.
    for index in ("jobs", "holds", "fresh766", "fresh825"):
        for key, old in state.get(index, {}).items():
            if key == case and (index == "fresh825" or (
                    index == "fresh766" and "phase825" in old
                    and old.get("parent") == fingerprint(state["fresh825"].get(case))
                    and old.get("source") == source)):
                continue
            ref = old.get("source")
            require(case_name(key) != case_name(case) and old.get("id") != case
                    and old.get("case") != case_name(case)
                    and not (isinstance(ref, dict) and ref.get("sha256") == digest),
                    "existing case or source must retain its original authority")
    return source


def _row(root, state, case):
    require(type(case) is str and case in SOURCES, "unknown E825 case")
    source = _original(root, state, case)
    if case == BURST:
        tester = "W2"
        plan = burst825.requirements(case, {"tester": tester})
        interaction = burst825.interaction(case, plan, source["sha256"])
        steps = [dict(after=None, spec=plan, interaction=interaction)]
    else:
        tester = "W7"
        steps = []
        for route in ("Imperial", "Rebel"):
            plan = cache825.requirements(case, {"tester": tester}, route=route)
            require(plan["proof"]["procedure"] == source["path"]
                    and plan["proof"]["sha256"] == source["sha256"], "changed Cache source")
            # One new actor per branch. No second slot or independent parallel run.
            previous = steps[-1]["spec"]["recipe"] if steps else None
            steps.append(dict(after=previous, spec=plan))
    body = dict(id=case, requester="Controller", requested_by="W1", source=source,
                scope="C766AUTO", tester=tester, sequence=steps)
    return dict(body, request_sha=fingerprint(body), status="queued", stage="awaiting-support")


def requested(root, state, row):
    """Revalidate the original signed request without authorizing a run."""
    require(type(row) is dict, "missing E825 request")
    expected = _row(root, state, row.get("id"))
    require(fingerprint(row) == fingerprint(expected)
            and fingerprint(state.get("fresh825", {}).get(expected["id"])) == fingerprint(expected),
            "changed E825 request")
    return expected


def _public(row):
    return dict(id=row["id"], tester=row["tester"], source=row["source"],
                request_sha=row["request_sha"], status=row["status"], stage=row["stage"],
                recipes=[step["spec"]["recipe"] for step in row["sequence"]])


def request(ctx, case, expected):
    """Bind the original TEST.md and exact recipe sequence once, under W1."""
    root, who, key = ctx
    require(who == "W1" and type(case) is str and case in SOURCES
            and type(expected) is str and expected == SOURCES[case][1],
            "W1 and the exact E825 source digest are required")
    root = Path(root).resolve(strict=True)
    with q.transaction(root, who, key) as (con, state):
        records = state.setdefault("fresh825", {})
        if case in records:
            return _public(requested(root, state, records[case]))
        row = _row(root, state, case)
        require("protocol" in q.pull.member_ok(root, state, row["tester"])["capabilities"],
                "expected enrolled tester with existing protocol support")
        records[case] = row
        receipt = _public(row)
        q.audit(con, who, "fresh825-request", case, receipt)
        return receipt


def main():
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("action", choices=["request"])
    parser.add_argument("--case", choices=tuple(SOURCES), required=True)
    parser.add_argument("--expected", required=True)
    args = parser.parse_args()
    ctx = (Path(os.environ["SWG_PULL_BOARD"]), os.environ["SWG_PULL_ACTOR"],
           Path(os.environ["SWG_PULL_KEY_FILE"]))
    return request(ctx, args.case, args.expected)


if __name__ == "__main__":
    try:
        print(json.dumps(main(), allow_nan=False))
    except (KeyError, OSError, ValueError, TypeError):
        raise SystemExit("Stopped. Verify W1 context, original E825 ticket and request digest.")
