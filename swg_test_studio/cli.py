"""CLI for the same suite, environment and recording services used by the GUI."""
import argparse
import json
import os
from os import getenv
from pathlib import Path
import subprocess
import sys
from threading import Lock

from .backend import environment, environment_template, plan, run_suite
from .batch import MAX_JOBS, batch_template, prepare_batch, run_batch, run_selected
from .coordinator import (DEFAULT_CLIENTS, MAX_CLIENTS, prepare_queue, prepare_selection,
                          queue_template, run_queue)
from .collection import Collection, export_regression, is_driver_suite
from .setup import automatic_environment, creation_roles, register_setup, select_source
from .model import loads, validate
from .store import DEFAULT_WORKSPACE, Library, read_json


_output_lock = Lock()


def emit(value):
    # print can write the newline separately. Concurrent release requests
    # must remain complete JSON lines on unbuffered console and GUI pipes.
    line = json.dumps(value, ensure_ascii=True, allow_nan=False)
    with _output_lock:
        print(line, flush=True)


def _inside_board(path, board):
    if ".." in path.parts:
        # mkdir(parents=True) can create an intermediate directory before '..'.
        raise ValueError("Use a direct path outside the shared board")
    destination = path.resolve()
    if destination.is_relative_to(board):
        return True
    # A case-insensitive volume can resolve different spellings to one inode.
    return board.exists() and any(
        entry.exists() and entry.samefile(board) for entry in (destination, *destination.parents))


def windows_relay(args, workspace):
    """Array-only WSL dispatch; the UI never supplies shell text or a plan."""
    distro = os.environ.get("SWG_WSL_DISTRO", "Ubuntu-24.04")
    def linux(path):
        value = str(path)
        if value.startswith("/"):
            return value
        return subprocess.check_output(["wsl.exe", "-d", distro, "--exec", "wslpath", "-a", str(Path(value).absolute())], text=True).strip()
    launcher = Path(__file__).with_name("entry.py")
    forwarded = list(args)
    if not any(value.split("=", 1)[0] == "--workspace" for value in forwarded):
        forwarded[0:0] = ["--workspace", linux(workspace)]
    for index, argument in enumerate(forwarded):
        option, separator, value = argument.partition("=")
        if option in ("--workspace", "--run-workspace", "--environment", "--collection", "--file", "--source"):
            if separator:
                forwarded[index] = option + "=" + linux(value)
            else:
                forwarded[index + 1] = linux(forwarded[index + 1])
    return subprocess.call(["wsl.exe", "-d", distro, "--exec", "python3", linux(launcher), *forwarded])


def main(argv=None):
    argv = list(sys.argv[1:] if argv is None else argv)
    parser = argparse.ArgumentParser(description="SWG Test Studio — desktop, saved driver suites and fixture recording")
    parser.add_argument("--workspace", type=Path, default=DEFAULT_WORKSPACE)
    parser.add_argument("--run-workspace", type=Path, help="Separate output folder for an independent run")
    parser.add_argument("--collection", type=Path, help="Use an editable Studio collection JSON")
    commands = parser.add_subparsers(dest="command")
    from . import pull_cli
    pull_cli.parser(commands)
    from . import ticket_workflow
    from .web_fleet import cli as fleet_cli
    fleet_cli.register(commands)
    ticket_workflow.register(commands)
    from . import decor_cli
    decor_cli.commands(commands)
    commands.add_parser("gui", help="Open the local graphical application")
    commands.add_parser("list", help="List bundled examples and your saved tests")
    for action in ("show", "validate"):
        child = commands.add_parser(action)
        child.add_argument("suite")
    child = commands.add_parser("save", help="Validate and save a user-defined JSON suite")
    child.add_argument("--file", type=Path, required=True)
    child.add_argument("--replace", action="store_true")
    child = commands.add_parser("export-regression", help="Collect Studio examples and all saved SWG driver suites")
    child.add_argument("--server-checkout", type=Path, required=True)
    child.add_argument("--output", type=Path, required=True)
    for action in ("plan", "run"):
        child = commands.add_parser(action)
        child.add_argument("suite")
        target = child.add_mutually_exclusive_group()
        target.add_argument("--environment", type=Path, help="Explicit CI or test-operator profile")
        target.add_argument("--test-server", help="Choose a verified Docker test server for the saved source folder")
        if action == "run":
            child.add_argument("--keep-running", action="store_true")
            child.add_argument("--studio-locks", nargs=2, type=int, help=argparse.SUPPRESS)
            child.add_argument("--source", type=Path, help="Use this source folder instead of the saved selection")
    child = commands.add_parser("select-source", help="Choose the SWG source folder")
    child.add_argument("--source", type=Path, required=True)
    child = commands.add_parser("test-servers", help="List verified Docker test servers for the selected source")
    child.add_argument("--start", action="store_true", help="Start a verified server if none are running")
    child = commands.add_parser("register-test-server", help="Connect an already prepared test server to its source")
    child.add_argument("--environment", type=Path, required=True)
    child.add_argument("--replace", action="store_true")
    commands.add_parser("docker-check", help="Build and run Studio's own checks in Docker")
    commands.add_parser("batch-template", help="Print an example batch with two fixture profiles")
    for action in ("plan-batch", "run-batch"):
        child = commands.add_parser(action, help="Preview or run a batch of Studio suites")
        child.add_argument("--file", type=Path, required=True)
        child.add_argument("--jobs", type=int, default=1, choices=range(1, MAX_JOBS + 1))
    child = commands.add_parser("action-pending", help="List current private tester challenge tags")
    child.add_argument("--operation", type=Path, required=True)
    child = commands.add_parser("action-evidence", help="Check independent observations or submit reviewed bytes")
    child.add_argument("--operation", type=Path, required=True)
    child.add_argument("--file", type=Path, required=True)
    child.add_argument("--submit-reviewed-sha256")
    child = commands.add_parser("review-frame", help="Review a private window-only capture offline")
    child.add_argument("--file", required=True, type=Path)
    child.add_argument("--approved-sha256", required=True, help="worker-approved digest of the exact receipt bytes")
    child = commands.add_parser("character-options", help="List creation options from a local game source tree")
    child.add_argument("--source", required=True, type=Path)
    child = commands.add_parser("create-characters", help="Create and verify dedicated Stage 5 characters")
    child.add_argument("--environment", type=Path, required=True)
    target = child.add_mutually_exclusive_group(required=True)
    target.add_argument("--role")
    target.add_argument("--file", type=Path)
    child.add_argument("--run")
    child.add_argument("--level", type=int)
    child.add_argument("--profession")
    child.add_argument("--species")
    child.add_argument("--sex", choices=("male", "female"))
    child.add_argument("--base-profession")
    child.add_argument("--skill-tree")
    child.add_argument("--through-skill")
    child.add_argument("--faction", choices=("imperial","rebel"))
    child.add_argument("--gcw-rank")
    child.add_argument("--item", dest="items", action="append", default=[])
    commands.add_parser("capabilities", help="List available operations and character roles offline")
    child = commands.add_parser("compose", help="Build a queue from tester-supplied JSON runs on stdin")
    pool = child.add_mutually_exclusive_group(required=True)
    pool.add_argument("--clients", type=int, choices=range(1, MAX_CLIENTS + 1))
    pool.add_argument("--slots", nargs="+", help="Select exact local client aliases")
    child = commands.add_parser("character-setup", help="Export role requirements for approved setup, offline only")
    child.add_argument("--file", type=Path, required=True)
    child = commands.add_parser("actions-template", help="Preview an opt-in queue of typed reversible operations")
    child.add_argument("--clients", type=int, choices=range(1, MAX_CLIENTS + 1), default=DEFAULT_CLIENTS)
    child = commands.add_parser("surface-once", help="Execute one approved local Win32 surface assignment")
    child.add_argument("--attempt", type=Path, required=True)
    child.add_argument("--approved-sha256", required=True)
    commands.add_parser("review-capture", help="Review one bounded tester capture on stdin, offline only")
    child = commands.add_parser("gameplay-template", help="Print a gameplay queue with editable run IDs")
    child.add_argument("--clients", type=int, choices=range(1, MAX_CLIENTS + 1), default=DEFAULT_CLIENTS)
    child = commands.add_parser("gameplay-fixtures", help="Print a blank private control manifest")
    child.add_argument("--file", type=Path, required=True)
    child = commands.add_parser("node-template", help="Print a local parity Node pool check")
    child.add_argument("--slot", action="append", help="One slot, twice only for reciprocal visibility")
    child.add_argument("--visibility", action="store_true", help="Check a required pair of named slots")
    for action in ("plan-node", "run-node"):
        child = commands.add_parser(action, help="Explicit local parity Node backend (claimed tester only)")
        child.add_argument("--file", type=Path, required=True)
        child.add_argument("--permit", type=Path, required=action == "run-node",
                           help="Private tester permit. Optional for offline planning.")
    commands.add_parser("queue-template", help="Print a single-galaxy protocol queue")
    for action in ("plan-queue", "run-queue"):
        child = commands.add_parser(action, help="Preview or run a single-galaxy protocol queue")
        child.add_argument("--file", type=Path, required=True)
    child = commands.add_parser("run-selected", help="Run an ordered selection of Studio tests")
    child.add_argument("--coordinate", type=int, nargs="?", const=DEFAULT_CLIENTS,
                       choices=range(1, MAX_CLIENTS + 1), help="Use a shared protocol queue (default 4 clients)")
    child.add_argument("--suite", action="append", required=True, help="Test ID. Repeat for each selected test.")
    target = child.add_mutually_exclusive_group()
    target.add_argument("--environment", type=Path, help="Explicit CI or test-operator profile")
    target.add_argument("--test-server", help="Choose a verified Docker test server for the saved source folder")
    child.add_argument("--keep-running", action="store_true")
    child.add_argument("--source", type=Path, help="Use this source folder instead of the saved selection")
    commands.add_parser("environment-template", help="Print an editable environment example (contains no credentials)")
    child = commands.add_parser("record-start")
    target = child.add_mutually_exclusive_group()
    target.add_argument("--environment", type=Path)
    target.add_argument("--test-server")
    child.add_argument("--source", type=Path, help="Use this source folder instead of the saved selection")
    child.add_argument("--role", action="append", required=True)
    child.add_argument("--seconds", type=int, default=600)
    for action in ("record-status", "record-stop", "record-draft"):
        child = commands.add_parser(action)
        child.add_argument("--recording", required=True)
        if action == "record-draft":
            child.add_argument("--id", required=True)
            child.add_argument("--title", required=True)
            child.add_argument("--range", dest="capture_ranges", action="append", help="Explicit FIRST:LAST clip; repeat for separate cases")
    args = parser.parse_args(argv)
    if args.command == "pull":
        try:
            emit(pull_cli.execute(args))
            return 0
        except (Exception, KeyboardInterrupt) as exc:
            emit({"event": "error", "error": type(exc).__name__ + ": " + str(exc)})
            return 130 if isinstance(exc, KeyboardInterrupt) else 1
    if getenv("SWG_PULL_BOARD"):
        # The board uses one already running service. The independent desktop
        # and Stage 5 lifecycle commands are outside that operational scope.
        restricted = {None, "create-characters", "gui", "run", "run-selected", "run-batch", "run-queue", "record-start",
                      "record-stop", "docker-check", "test-servers", "register-test-server", "select-source"}
        independent_fleet = (args.command == "web-fleet" and
                             args.fleet_action in {"run", "recover", "rehearse"})
        designer_gui = args.command == "decorate" and args.tool == "gui"
        if args.command in restricted or independent_fleet or designer_gui:
            emit({"event": "error", "error": "Shared board forbids independent runtime operations"})
            return 1
        if getenv("SWG_PULL_ACTOR") == "W1" and args.command in {
                "run-node", "surface-once", "action-evidence", "action-pending"}:
            emit({"event": "error", "error": "Manager cannot execute a test or supply worker evidence"})
            return 1
    if args.command is None or args.command == "gui":
        from .gui import launch
        launch(args.workspace, args.collection)
        return 0
    linux_commands = ("create-characters", "run", "run-selected", "run-queue", "plan-batch", "run-batch", "select-source", "test-servers",
                      "register-test-server", "docker-check")
    if os.name == "nt" and (args.command in linux_commands or args.command.startswith("record-") or
                            args.command == "plan" and not args.environment):
        try:
            return windows_relay(argv, args.workspace)
        except (OSError, subprocess.CalledProcessError):
            emit({"event": "error", "error": "Studio needs its WSL Linux environment and Docker Desktop integration on Windows."})
            return 1
    try:
        if getenv("SWG_PULL_BOARD") and args.command in {"web-fleet", "ticket-workflow", "decorate"}:
            # Reading claims and tickets also initializes a local database.
            board = Path(getenv("SWG_PULL_BOARD")).resolve()
            writes = []
            if getattr(args, "fleet_action", None) == "claims":
                writes.append(args.workspace / "web-fleet" / "claims.sqlite3")
            if args.command == "ticket-workflow" and args.ticket_action != "template":
                writes.append(args.workspace / "ticket-workflow" / "ledger.sqlite3")
            if args.command == "decorate":
                writes.extend(path for key in ("out", "kit", "save_layout")
                              if (path := getattr(args, key, None)) is not None)
            if getattr(args, "output", None) is not None:
                writes.append(args.output)
            if any(_inside_board(path, board) for path in writes):
                raise ValueError("Keep reports and local ledgers outside the shared board")
        if args.command == "decorate":
            return decor_cli.run(args, emit)
        if args.command == "web-fleet":
            return fleet_cli.execute(args, args.workspace, emit)
        if args.command == "ticket-workflow":
            return ticket_workflow.execute(args, args.workspace, emit)
        library = Collection(args.collection) if args.collection else Library(args.workspace)
        run_workspace = args.run_workspace or args.workspace
        if args.command == "list":
            emit({"suites": library.list()})
        elif args.command == "show":
            emit(library.get(args.suite))
        elif args.command == "validate":
            suite = library.get(args.suite)
            if is_driver_suite(suite):
                emit({"valid": True, "suite": args.suite, "validation": "driver manifest structure",
                      "studio_replay": False})
            else:
                validate(suite, runnable=True)
                emit({"valid": True, "suite": args.suite})
        elif args.command == "save":
            emit({"saved": str(library.save(read_json(args.file), replace=args.replace))})
        elif args.command == "export-regression":
            emit({"saved": str(export_regression(args.server_checkout, args.output))})
        elif args.command == "environment-template":
            emit(environment_template())
        elif args.command in ("select-source", "test-servers"):
            from .docker_runtime import list_servers
            source = select_source(args.workspace, args.source) if args.command == "select-source" else None
            try:
                servers = list_servers(args.workspace, start_if_needed=args.command == "test-servers" and args.start,
                                       emit=emit)
            except (ValueError, OSError) as exc:
                emit({"event": "test_servers", "source": source, "servers": [], "message": str(exc)})
                return int(source is None)
            else:
                emit({"event": "test_servers", "source": source, "servers": servers})
        elif args.command == "register-test-server":
            emit({"registered": str(register_setup(args.environment, replace=args.replace))})
        elif args.command == "docker-check":
            from .docker_check import build_and_test
            result = build_and_test(args.workspace, emit)
            emit(result)
            return int(not result["passed"])
        elif args.command == "batch-template":
            emit(batch_template())
        elif args.command == "action-pending":
            from .action_evidence import challenges
            emit(challenges(args.operation.absolute()))
        elif args.command == "action-evidence":
            from .action_evidence import submit
            result = submit(args.operation.absolute(),args.file.absolute(),args.submit_reviewed_sha256)
            emit(result)
            return int(not result["passed"])
        elif args.command == "review-frame":
            from .graphical import offline
            result = offline(args.file, args.approved_sha256)
            emit(result)
            return int(not result["passed"])
        elif args.command == "character-options":
            from . import characters
            emit(characters.catalog(args.source))
        elif args.command == "create-characters":
            from . import characters
            characters.provision(environment(args.environment), args.workspace, characters.requests(args), emit)
        elif args.command in ("capabilities", "compose"):
            from . import capabilities
            if args.command == "capabilities":
                emit(capabilities.catalog())
            else:
                emit(capabilities.compose(loads(sys.stdin.read(262145)), args.slots or args.clients))
        elif args.command == "character-setup":
            from . import capabilities, parity
            emit(capabilities.setup_requests(parity.prepare_node(args.file)))
        elif args.command == "actions-template":
            from . import actions, parity
            emit(parity.sized(actions.template(args.clients), args.clients))
        elif args.command == "surface-once":
            from .graphical import serve
            result = serve(args.attempt, args.approved_sha256)
            emit(result)
            return int(not result["passed"])
        elif args.command == "review-capture":
            from .capture import review_stream
            result = review_stream(sys.stdin.buffer)
            emit(result)
            return 0 if result["verdict"] in ("match", "crossed") else 1
        elif args.command in ("gameplay-template", "gameplay-fixtures"):
            from . import gameplay, parity
            if args.command == "gameplay-template":
                emit(parity.sized(gameplay.template(args.clients), args.clients))
            else:
                queue = parity.prepare_node(args.file)
                if queue.env["mode"] not in ("gameplay", "actions"):
                    raise ValueError("Expected gameplay queue")
                emit(gameplay.fixture_template(queue))
        elif args.command in ("node-template", "plan-node", "run-node"):
            from . import parity
            if args.command == "node-template":
                slots = args.slot or ["alpha"]
                if len(slots) != (2 if args.visibility else 1):
                    raise ValueError("Give one --slot, or two --slot names with --visibility")
                emit(parity.admission(slots))
            else:
                queue = parity.prepare_node(args.file)
                if args.command == "plan-node":
                    emit(parity.preflight(queue, args.permit))
                else:
                    result = parity.run_node(queue, args.permit, run_workspace, emit)
                    emit(result)
                    return 130 if result["interrupted"] else int(not result["passed"])
        elif args.command == "queue-template":
            emit(queue_template())
        elif args.command in ("run-queue", "plan-queue") or (
                args.command == "run-selected" and args.coordinate is not None):
            managed = False
            if args.command == "run-selected":
                managed = args.environment is None
                queue = prepare_selection(args.suite, args.coordinate, library, args.workspace,
                                          profile=environment(args.environment) if args.environment else None,
                                          project=args.test_server, source=args.source)
            else:
                queue = prepare_queue(args.file, library)
            if args.command == "plan-queue":
                emit(queue.preview())
            else:
                result = run_queue(queue, run_workspace, emit, managed=managed,
                                   keep_running=getattr(args, "keep_running", False))
                emit(result)
                return 130 if result["interrupted"] else int(not result["passed"])
        elif args.command == "run-selected":
            profile = environment(args.environment) if args.environment else None
            result = run_selected(args.suite, library, args.workspace, project=args.test_server,
                                  profile=profile, keep_running=args.keep_running, emit=emit,
                                  source=args.source, run_workspace=run_workspace)
            emit(result)
            return 130 if result["interrupted"] else int(not result["passed"])
        elif args.command in ("plan-batch", "run-batch"):
            prepared = prepare_batch(args.file, library)
            if args.command == "plan-batch":
                emit({"max_workers": args.jobs, "runs": [
                    {"id": job["id"], "suite": job["suite"]["id"], "environment": job["env"]["name"],
                     "exclusive_scopes": dict(job["scopes"])} for job in prepared
                ]})
            else:
                result = run_batch(prepared, run_workspace, args.jobs, emit)
                emit(result)
                return 130 if result["interrupted"] else int(not result["passed"])
        elif args.command in ("plan", "run"):
            suite = library.get(args.suite)
            if is_driver_suite(suite):
                raise ValueError("Driver manifests use the original server test harness. Select a Studio test for replay.")
            env = environment(args.environment) if args.environment else automatic_environment(
                args.workspace, suite["roles"], project=args.test_server, creation_roles=creation_roles(suite),
                source=getattr(args, "source", None))
            if args.command == "plan":
                emit(plan(suite, env))
            else:
                if args.studio_locks and not args.environment:
                    raise ValueError("Coordinated workers require an assigned environment")
                if args.environment or not suite["roles"]:
                    result = run_suite(suite, env, run_workspace, emit, locks=args.studio_locks)
                else:
                    from .docker_runtime import active_server, plain_login
                    with active_server(env, keep_running=args.keep_running, emit=emit, login_only=plain_login(suite)):
                        result = run_suite(suite, env, run_workspace, emit)
                emit(result)
                return 0 if result["passed"] else 1
        else:
            from . import recording
            if args.command == "record-start":
                if args.environment:
                    result = recording.start(environment(args.environment), args.workspace, args.role, args.seconds)
                else:
                    from .docker_runtime import active_server
                    env = automatic_environment(args.workspace, args.role, project=args.test_server,
                                                recording=True, source=args.source)
                    with active_server(env, keep_running=True, emit=emit):
                        result = recording.start(env, args.workspace, args.role, args.seconds)
            elif args.command == "record-status":
                result = recording.status(args.workspace, args.recording)
            elif args.command == "record-stop":
                result = recording.stop(args.workspace, args.recording)
            else:
                from .clips import parse_ranges
                result = recording.draft(args.workspace, args.recording, args.id, args.title, parse_ranges(args.capture_ranges))
            emit(result)
        return 0
    except (Exception, KeyboardInterrupt) as exc:
        emit({"event": "error", "error": type(exc).__name__ + ": " + str(exc)})
        return 130 if isinstance(exc, KeyboardInterrupt) else 1


if __name__ == "__main__":
    raise SystemExit(main())
