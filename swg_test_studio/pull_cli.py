"""Local worker-pull commands, including a no-client isolated rehearsal."""
import os
from pathlib import Path

from . import pull
from .pull_board import MANAGER, initialize, make_key, pinned, require, snapshot
from .store import read_json

OPERATIONS = {
    "key": "out", "pin": "path", "preview": "", "init": "expect", "rehearsal": "",
    "rollback-proof": "id attempt file", "begin-change": "id attempt file", "end-change": "id attempt file",
    "review-change": "id attempt expect reason",
    "authorize": "file", "why": "", "fault": "id attempt reason", "inspect-service": "id attempt file", "refresh": "id attempt file", "switch": "id attempt file", "status": "", "audit": "", "show": "id",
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
    for action, fields in OPERATIONS.items():
        cmd = subs.add_parser(action)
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
