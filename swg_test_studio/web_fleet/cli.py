"""CLI entry for opt-in web fleets. The normal batch command is unchanged."""
from pathlib import Path


def register(commands):
    fleet = commands.add_parser("web-fleet", help="Plan, run and review isolated web client sessions")
    verbs = fleet.add_subparsers(dest="fleet_action", required=True)
    verbs.add_parser("template", help="Print a standalone rehearsal plan")
    for name in ("plan", "rehearse", "run"):
        task = verbs.add_parser(name)
        task.add_argument("--file", required=True, type=Path)
        if name != "plan":
            task.add_argument("--output", required=True, type=Path, help="New report directory")
        if name == "run":
            task.add_argument("--target", action="append", required=True, help="One explicit HOST_ID=local or HOST_ID=SSH_ALIAS per worker")
            task.add_argument("--plan-sha256", help="Only run if the previewed file still has this digest")
    task = verbs.add_parser("import", help="Validate recorded browser receipts from one build")
    task.add_argument("folders", nargs="+", type=Path)
    task.add_argument("--output", required=True, type=Path)
    task.add_argument("--expected-sha", help="Expected full WASM digest")
    task = verbs.add_parser("world", help="Verify an anonymous in-game cohort recorded by a trusted adapter")
    task.add_argument("observations", type=Path, help="One swg-world-v1 JSON record")
    task.add_argument("--output", required=True, type=Path, help="New report directory")
    task.add_argument("--expected-sha", help="Expected full WASM digest")
    task = verbs.add_parser("import-coverage", help="Check recorded server presence and foreground view progress offline")
    task.add_argument("recording", type=Path, help="One swg-coverage-v1 JSON recording")
    task.add_argument("--output", required=True, type=Path, help="New report directory")
    task.add_argument("--expected-sha", help="Expected full WASM digest")
    for verb, help_text, schema in (
        ("activity", "Measure verified in-game actions, overlap and queue delays offline", "swg-activity-v1"),
        ("drafts", "Review command drafts and input ownership offline", "swg-drafts-v1"),
        ("queue", "Preview the next runnable case on each free input surface offline", "swg-queue-v1 or swg-queue-v2"),
    ):
        task = verbs.add_parser(verb, help=help_text)
        task.add_argument("recording", type=Path, help=f"One {schema} JSON record")
        task.add_argument("--expected-sha", required=True, help="Full WASM SHA-256 pinned before dispatch")
        task.add_argument("--expected-run", required=True, help="Fresh 32-digit lowercase hex nonce pinned before dispatch")
        if verb == "activity":
            task.add_argument("--readiness", type=Path, help="Compare actor and group timing from swg-readiness-v1")
            task.add_argument("--drain", type=Path, help="Measure logout and unload timing from swg-drain-v1")
        if verb == "drafts":
            task.add_argument("--plan", required=True, type=Path, help="Independent swg-draft-plan-v1 case list")
    task = verbs.add_parser("compare", help="Compare repeated real single-host runs")
    task.add_argument("reports", type=Path, nargs="+")
    task.add_argument("--p95-ms", type=float, required=True)
    task.add_argument("--minimum-repeats", type=int, default=2)
    verbs.add_parser("claims", help="Show outstanding and quarantined reservations")
    task = verbs.add_parser("recover", help="Release one quarantine after checking the worker")
    task.add_argument("--owner", required=True)
    task.add_argument("--reason", required=True, help="Record what you verified")
    task = verbs.add_parser("fixtures", help="Inspect fixture staging recipes, rig preflight state, and QA config")
    task.add_argument("--list-recipes", action="store_true")
    task.add_argument("--check-rigs", nargs="+", type=Path)
    task.add_argument("--validate-cfg", type=Path)
    task = verbs.add_parser("velocity", help="Check recycle policies, partition Tier-1/Tier-2 queues, and profile passes")
    task.add_argument("--policy", action="store_true")
    task.add_argument("--check-recycle", type=Path)
    task.add_argument("--role", choices=("operator", "coordinator"), default="coordinator")
    task.add_argument("--partition", type=Path)
    task.add_argument("--rigs", help="Comma-separated rig identifiers for --partition")
    task.add_argument("--tier2-rigs", default="", help="Comma-separated specialist Tier-2 rig identifiers")
    task.add_argument("--deferred", type=Path, help="Optional deferred JSONL file containing {'key': ...} rows")
    task.add_argument("--cluster-size", type=int, default=4)
    task.add_argument("--profile", type=Path)


def execute(args, workspace, emit):
    from .plan import template, read_plan
    action = args.fleet_action
    if action == "template":
        emit(template())
        return 0
    if action == "plan":
        summary = read_plan(args.file).summary()
        emit(summary)
        return int(bool(summary["blocked"]))
    if action == "compare":
        from .tuning import compare
        report = compare(args.reports, p95_ms=args.p95_ms, minimum_repeats=args.minimum_repeats)
        emit(report)
        return int(report["recommended_width"] is None)
    if action == "fixtures":
        from .fixtures import list_recipes, preflight_rig_state, validate_qa_local_options
        selected = sum((bool(args.list_recipes), bool(args.check_rigs), bool(args.validate_cfg)))
        if selected != 1:
            raise ValueError("Choose exactly one of --list-recipes, --check-rigs, or --validate-cfg")
        if args.list_recipes:
            emit(list_recipes())
            return 0
        if args.check_rigs:
            report = preflight_rig_state(args.check_rigs)
            emit(report)
            return int(not report["clean"])
        report = validate_qa_local_options(args.validate_cfg)
        emit(report)
        return int(not report["ready"])
    if action == "velocity":
        import json
        from .velocity import (
            evaluate_recycle_policy,
            get_recycle_policies,
            partition_fleet_queue,
            summarize_operator_profile,
        )
        selected = sum((bool(args.policy), bool(args.check_recycle), bool(args.partition), bool(args.profile)))
        if selected != 1:
            raise ValueError("Choose exactly one of --policy, --check-recycle, --partition, or --profile")
        if args.policy:
            emit(get_recycle_policies())
            return 0
        if args.check_recycle:
            sessions = json.loads(args.check_recycle.read_text(encoding="utf-8"))
            report = evaluate_recycle_policy(sessions, role=args.role)
            emit(report)
            return int(report["recycle_needed"])
        if args.partition:
            if not args.rigs:
                raise ValueError("--partition requires --rigs")
            items = json.loads(args.partition.read_text(encoding="utf-8"))
            rigs = [r.strip() for r in args.rigs.split(",") if r.strip()]
            t2_rigs = [r.strip() for r in args.tier2_rigs.split(",") if r.strip()]
            deferred_keys = set()
            if args.deferred is not None:
                for line in args.deferred.read_text(encoding="utf-8").splitlines():
                    line = line.strip()
                    if not line:
                        continue
                    row = json.loads(line)
                    if isinstance(row, dict) and row.get("key"):
                        deferred_keys.add(str(row["key"]))
            report = partition_fleet_queue(
                items,
                rigs=rigs,
                tier2_rigs=t2_rigs,
                deferred_keys=deferred_keys,
                cluster_size=args.cluster_size,
            )
            emit(report)
            return int(report["duplicates"] > 0)
        passes = json.loads(args.profile.read_text(encoding="utf-8"))
        emit(summarize_operator_profile(passes))
        return 0
    if action == "drafts":
        from .drafts import read_drafts
        summary = read_drafts(args.recording, plan=args.plan, expected_sha=args.expected_sha,
                              expected_run=args.expected_run)
        emit(summary)
        return int(bool(summary["held"]))
    if action == "queue":
        from .dispatch import read_queue
        emit(read_queue(args.recording, expected_sha=args.expected_sha, expected_run=args.expected_run))
        return 0
    if action == "activity":
        from .activity import read_activity
        summary = read_activity(args.recording, expected_sha=args.expected_sha, expected_run=args.expected_run,
                                readiness=args.readiness, drain=args.drain)
        emit(summary)
        return int(not summary["passed"])
    if action == "import":
        from .importer import import_runs
        result = import_runs(args.folders, args.output, expected_sha=args.expected_sha)
    elif action == "world":
        from .world import import_world
        result = import_world(args.observations, args.output, expected_sha=args.expected_sha)
    elif action == "import-coverage":
        from .coverage import import_coverage
        try:
            result = import_coverage(args.recording, args.output, expected_sha=args.expected_sha)
        except OSError:
            raise ValueError("Cannot publish coverage. Choose a fresh, writable report directory.") from None
    else:
        from .claims import ClaimStore
        claims = ClaimStore(Path(workspace) / "web-fleet" / "claims.sqlite3")
        if action == "claims":
            emit({"claims": claims.snapshot()})
            return 0
        if action == "recover":
            count = claims.recover(args.owner, reason=args.reason)
            emit({"recovered": count})
            return int(count != 1)
        from .runner import run
        plan = read_plan(args.file)
        if (action == "rehearse") != (plan.kind == "simulation"):
            raise ValueError("Use rehearse only with a simulation and run only with login or multi")
        if action == "run" and args.plan_sha256 is not None and plan.sha256 != args.plan_sha256:
            raise ValueError("Plan changed since preview")
        result = run(plan, args.output, claims, bindings=getattr(args, "target", []), emit=emit)
    emit({"event": "fleet_result", "report": str(args.output / "batch-result.json"), "summary": result})
    if result.get("interrupted"):
        return 130
    return 0 if result["passed"] else result.get("guard_exit") or 1
