"""Local worker-pull commands, including a no-client isolated rehearsal."""
import os
from pathlib import Path

from . import pull
from .pull_board import MANAGER, initialize, make_key, pinned, require, snapshot
from .store import read_json

OPERATIONS = {
    "key": "out", "pin": "path", "preview": "", "init": "expect", "rehearsal": "",
    "arm-636": "id attempt directory",
    "protocol-banner": "id attempt directory library exchange",
    "prepare-636": "id attempt directory base out",
    "prepare-738": "id attempt directory base out", "fixture-738": "id attempt directory step",
    "bind-738": "id attempt slot directory", "rollback-proof": "id attempt file", "begin-change": "id attempt file", "end-change": "id attempt file",
    "review-change": "id attempt expect reason",
    "authorize": "file", "why": "", "fault": "id attempt reason", "inspect-service": "id attempt file", "refresh": "id attempt file", "switch": "id attempt file", "status": "", "audit": "", "show": "id",
    "checkpoint": "id attempt file",
    "close-ticket": "id attempt expect reason",
    "attest-exit": "id attempt directory file", "detach": "id attempt expect reason",
    "protocol-observe": "id attempt directory library",
    "protocol-terminal": "id attempt directory library",
    "extend": "file", "roster": "", "slot-proof": "slot directory",
    "configure": "file", "pause": "reason", "resume": "file",
    "request": "id expect", "ready": "id expect file", "block": "id expect reason",
    "advance": "id expect file reason", "assign": "file", "idle": "", "withdraw": "id attempt reason", "claim": "id attempt", "start": "id attempt", "heartbeat": "id attempt",
    "finish": "id attempt file", "abandon": "id attempt reason",
    "reconcile": "id attempt file", "recover": "id attempt expect reason",
    "hold": "id file", "hold-proof": "id attempt file", "unhold": "id attempt expect",
    "collect": "id expect reason", "deliver": "id", "ack": "id expect",
}


def parser(commands):
    child = commands.add_parser("pull", help="Durable local board for worker-executed tests")
    child.add_argument("--board", type=Path, default=os.getenv("SWG_PULL_BOARD"))
    child.add_argument("--actor", default=os.getenv("SWG_PULL_ACTOR"))
    child.add_argument("--key-file", type=Path, default=os.getenv("SWG_PULL_KEY_FILE"))
    subs = child.add_subparsers(dest="operation", required=True)
    descriptions = {
        "collect": "W1 reviews and completes a result for delivery to its requester.",
        "advance": "W1 advances eligible collected or acknowledged work with the current version and approved scope.",
        "ack": "Optional requester receipt. Collection already permits eligible work to advance.",
    }
    for action, fields in OPERATIONS.items():
        description = descriptions.get(action)
        cmd = subs.add_parser(action, **({"help": description, "description": description} if description else {}))
        if action == "fixture-738":
            cmd.add_argument("--proof", type=Path)
        for field in fields.split():
            cmd.add_argument("--" + field, required=True, type=Path if field in ("file", "out") else str)


def execute(args):
    action = args.operation
    if action == "rehearsal":
        from .pull_rehearsal import rehearse
        return rehearse()
    if action == "key":
        return make_key(args.out)
    require(args.board, "Set --board or SWG_PULL_BOARD")
    board = args.board.resolve(strict=True)
    if action in ("attest-exit", "detach"):
        try:
            data = (dict(directory=args.directory, report=read_json(args.file))
                    if action == "attest-exit" else None)
            return pull.operate(board, args.actor, args.key_file, action, key=args.id,
                                attempt=args.attempt, data=data, expected=getattr(args,"expect",None),
                                reason=getattr(args,"reason",None))
        except (KeyError, OSError, UnicodeError, TypeError, IndexError):
            raise ValueError("Exit evidence or protected membership unavailable. Preserve the hold.") from None
    if action in ("protocol-observe","protocol-terminal","protocol-banner"):
        from .protocol_read import run
        try:
            return run(board,args.actor,args.key_file,args.id,args.attempt,args.directory,
                       args.library,terminal=action=="protocol-terminal",exchange=getattr(args,"exchange",None))
        except (KeyError, OSError, UnicodeError, TypeError):
            raise ValueError("Protocol prerequisites or cleanup unavailable. Preserve this attempt.") from None
    if action in ("arm-636", "prepare-636", "prepare-738", "fixture-738", "bind-738", "slot-proof"):
        try:
            if action == "slot-proof":
                return pull.operate(board, args.actor, args.key_file, action,
                                    data=dict(directory=args.directory, slot=args.slot))
            if action in ("prepare-636","prepare-738"):
                data = dict(directory=args.directory, base=args.base, out=args.out)
            elif action=="arm-636":
                data=dict(directory=args.directory)
            elif action == "fixture-738":
                data = dict(folder=args.directory, action=args.step,
                            approval=read_json(args.proof) if args.proof else None)
            else:
                data = dict(directory=args.directory, slot=args.slot)
            return pull.operate(board, args.actor, args.key_file, action,
                                key=args.id, attempt=args.attempt, data=data)
        except (OSError, UnicodeError):
            raise ValueError("Private fixture input or exchange unavailable. Preserve the reservation.") from None
    if action == "pin":
        return pinned(board, args.path)
    if action == "preview":
        data = snapshot(board)
        return dict(manifest=data["manifest"], files=len(data["files"]), count=len(data["jobs"]),
                    jobs=data["jobs"])
    if action == "init":
        require(args.actor == MANAGER, "W1 initializes the board")
        return initialize(board, args.key_file, args.expect)
    return pull.operate(board, args.actor, args.key_file, action,
                        key=getattr(args, "id", None), expected=getattr(args, "expect", None),
                        attempt=getattr(args, "attempt", None), reason=getattr(args, "reason", None),
                        data=read_json(args.file) if hasattr(args, "file") else None)
