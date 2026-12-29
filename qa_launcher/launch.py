"""Private foreground launcher for registered C766 plans on one signed board."""
import argparse
import getpass
import os
from pathlib import Path
import re
import sys
import time
import warnings


def check(ok, message):
    if not ok:
        raise ValueError(message)


def select(name, label):
    value = os.environ.get(name)
    if not value:
        with warnings.catch_warnings():
            warnings.simplefilter("error", getpass.GetPassWarning)
            value = getpass.getpass(label + " (absolute path, hidden, blank cancels): ")
    if not value:
        raise SystemExit("Cancelled before entry.")
    path = Path(value)
    check(path.is_absolute() and path.resolve(strict=True) == path, "canonical path")
    return path


def pending(phase, ctx, case, state, prefix=None):
    root, who, _ = ctx
    archived, original = phase.project(root, state)
    old = original["fresh766"][case]
    prior = archived["fresh766"][case]
    row = state["fresh766"][case]
    check(who == old["tester"] == row["tester"] and
          phase.previous.accepted(root, original, job=old) == old["deployment"], "scope")
    if row == prior and prefix is None:
        return None
    check(row.get("phase1210") is True and row["status"] == "assigned" and
          row["stage"] == "offered" and row["started"] is None and not row["events"] and
          row["action"] is row["world"] is row["driver_active"] is False and
          "birth" not in row and row["attempt"] not in state["fresh_actors"] and
          row["history"][2]["commitment"] == phase.pin(prior) and
          row["version"] == prior["version"] + 2 and
          row["issued"] <= int(time.time()) < min(row["deadline"], row["plan"]["expires"]),
          "expired or entered")
    check(state["now"] <= int(time.time()), "clock")
    phase.q._check(root, dict(state, now=int(time.time())), row)
    if prefix is not None:
        check(re.fullmatch("[0-9a-f]{10}", prefix) and
              prefix != old["attempt"][:10] and row["attempt"].startswith(prefix), "dispatch")
    return row["attempt"]


def manage(phase, ctx, snapshot, cases):
    while True:
        state = snapshot(*ctx)
        for case in cases:
            row = state["fresh766"][case]
            print(case, row["tester"], row["version"], row["status"], row["stage"], flush=True)
        command = input("status, assign CASE after verified readiness, or Return to exit: ").strip()
        if not command:
            return
        if command == "status":
            continue
        check(command.startswith("assign ") and command[7:] in cases, "registered plan")
        case = command[7:]
        _, original = phase.project(ctx[0], state)
        prior = original["fresh766"][case]
        result = phase.corrected(ctx, case, prior["attempt"])
        print(case, result["tester"], "offer", result["attempt"][:10], flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("role")
    parser.add_argument("--board", required=True, type=Path)
    args = parser.parse_args()
    who = args.role
    root = args.board
    stage = "foreground"
    try:
        check(all(s.isatty() for s in (sys.stdin, sys.stdout, sys.stderr)) and
              os.tcgetpgrp(0) == os.getpgrp(), stage)
        check(root.is_absolute() and root.resolve(strict=True) == root and
              os.getenv("SWG_PULL_BOARD", str(root)) == str(root) and
              os.getenv("SWG_PULL_ACTOR", who) == who, "context")
        stage = "registered release"
        host = Path(__file__).resolve().parent.parent
        sys.path.insert(0, str(host))
        import intake1176
        import beta264
        import phase1210 as phase
        import fresh_operator
        import fresh_volume
        from swg_test_studio import parity
        from swg_test_studio.pull_board import sha
        cases = intake1176.CASES
        check(set(cases) == set(phase.a.OFFERS), stage)
        for case in cases:
            phase.a.r.enabled(case)
            check(intake1176.core.SOURCES[case][0] == phase.a.OFFERS[case][0], stage)
        eligible = [c for c in cases if phase.a.OFFERS[c][0] == who]
        check(who == "W1" or len(eligible) == 1, stage)
        stage = "original local workflow selection"
        ctx = root, who, select("SWG_PULL_KEY_FILE", who + " original Studio workflow file")
        stage = "board authentication"
        state = beta264.snapshot(*ctx)
        os.environ.update(SWG_PULL_ACTOR=who, SWG_PULL_BOARD=str(root), SWG_PULL_KEY_FILE=str(ctx[2]))
        print(who, "authenticated. No assignment accepted.", flush=True)
        if who == "W1":
            stage = "manager handoff"
            return manage(phase, ctx, beta264.snapshot, cases)
        case, = eligible
        stage = "archive or unentered offer"
        previous = pending(phase, ctx, case, state)
        stage = "current service descriptor"
        os.environ["SWG_QA220_VOLUME"] = str(select("SWG_QA220_VOLUME", "Current service descriptor"))
        check(fresh_volume._descriptor(root)["generation"] == phase.a.GEN, stage)
        stage = "private work directory"
        work = select("SWG_C1212_WORK", "Private work directory")
        check(work != root and root not in work.parents, stage)
        parity.private(work, True)
        stage = "approved library"
        lib = select("SWG_C1212_LIBRARY", "Approved client library")
        check(all(sha((lib / k).read_bytes()) == v for k, v in parity.HASHES.items()), stage)
        stage = "dispatch verification"
        print(who, case, "current selection verified", "unentered offer" if previous else "awaiting W1", flush=True)
        prefix = input("W1 offer prefix or Return to exit: ").strip()
        if not prefix:
            return
        attempt = pending(phase, ctx, case, beta264.snapshot(*ctx), prefix)
        check(previous is None or previous == attempt, stage)
        stage = "ordinary operator"
        fresh_operator.run(ctx, case, attempt, str(work), str(lib))
        print("Operator returned. Verify signed status with W1.")
    except (Exception, KeyboardInterrupt):
        raise SystemExit("Stopped at " + stage + ". Preserve state and inform W1.") from None


if __name__ == "__main__":
    main()
