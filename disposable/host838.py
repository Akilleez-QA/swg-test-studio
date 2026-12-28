"""One signed W7 Cache branch or W2's inseparable pair, private JSON lines.

Only the fixed World worker can ask for a step. No targets or private
receipts are accepted from the foreground or copied into the public result.
"""
import json
import os
import selectors
import subprocess
from types import FunctionType

import enter616
import fresh_input
import fresh_operator as operator
import fresh_queue as queue
import phase825
from control_cache838 import Cache838
from controller838 import Pair838
from exchange838 import Lane
from swg_test_studio import parity
from swg_test_studio.model import loads
from swg_test_studio.pull_board import require

ERROR = "Unverified C838 operator exchange"
OPS = {"setup", "self", "arrival", "leg", "abandon", "arm", "issue", "effects", "complete"}
STAGES = {"actor", "state", "clock", "clock-timeout", "startup", "disconnected",
          "world", "setup", "cache-owner", "controls", "leave", "cache", "burst"}
MAX = 160 * 1024


def _confirm(guard):
    def abandon(quest, revision):
        # The branch controller has already matched the actor, current task
        # mask, revision and measured interval. Require actual operator input.
        prompt = b"W7 | Abandon this assigned Cache quest once. Return within 20 seconds, other keys cancel.\n"
        enter = FunctionType(enter616.enter.__code__, dict(vars(enter616), _PROMPT=prompt))
        enter("tester", guard)
        return guard() is True
    return abandon


def _send(peer, message):
    raw = json.dumps(message, allow_nan=False, separators=(",", ":"))
    require(len(raw) <= MAX, ERROR)
    peer.send(raw)


def _receive(peer):
    # Read the two permitted kinds of private frame. The ordinary public
    # event reader has a smaller limit and no two-role terminal frame.
    with selectors.DefaultSelector() as selector:
        selector.register(peer.process.stdout, selectors.EVENT_READ)
        while b"\n" not in peer.buffer:
            peer.window.guard()
            if selector.select(.2):
                block = os.read(peer.process.stdout.fileno(), 4096)
                require(block and len(peer.buffer) + len(block) <= MAX, ERROR)
                peer.buffer += block
        line, peer.buffer = peer.buffer.split(b"\n", 1)
        require(not peer.buffer, ERROR)
        return loads(line.decode("utf8"))


def _talk(peer, config, controller, progress):
    _send(peer, config)
    while True:
        frame = _receive(peer)
        if frame.get("event") == "ends":
            return frame
        require(set(frame) == {"event", "op", "args"} and frame["event"] == "interaction"
                and frame["op"] in OPS and type(frame["args"]) is dict, ERROR)
        progress["stage"] = frame["op"]
        if frame["op"] == "setup":
            progress["world"] = True  # sent only after startup clocks for all roles
        peer.window.guard()
        answer = controller.handle(frame["op"], frame["args"])
        peer.window.guard()
        _send(peer, dict(ok=True, value=answer))


def _end(peer, frame, bindings, entered):
    """Separate process termination, each actual logout and ticket evidence."""
    ends = {}
    if peer is None:
        return {k:dict(process_ended=True, world_entered=False, ordinary_logout=None,
                       frame="notStarted") for k in bindings}
    try:
        if frame is None:
            try:
                peer.send("leave")
            except OSError:
                pass
        # A live guard or request may have failed. Only read an end frame
        # here. Never answer another RPC or turn late progress into a pass.
        out, _ = peer.process.communicate(timeout=165)
        raw = peer.buffer + out
        if frame is None and len(raw) <= MAX:
            pending=[loads(line.decode("utf8")) for line in raw.splitlines()]
            require(1 <= len(pending) <= 2 and all(type(f) is dict for f in pending)
                    and all(f.get("event")=="interaction" for f in pending[:-1]),ERROR)
            frame = pending[-1]
        else:
            require(not raw, ERROR)
        require(type(frame) is dict and set(frame)=={"event","exits","result"}
                and frame["event"]=="ends" and type(frame["exits"]) is dict
                and set(frame["exits"])==set(bindings)
                and all(v in ("loggedOut", "disconnected", "notStarted") for v in frame["exits"].values()), ERROR)
        ends = frame["exits"]
    except (OSError, ValueError, TypeError, subprocess.TimeoutExpired):
        pass
    code = peer.process.poll()
    return {k:dict(process_ended=code is not None, code=code, frame=ends.get(k),
                   world_entered=True if entered or ends.get(k)=="loggedOut" else
                                 False if ends.get(k)=="notStarted" else None,
                   ordinary_logout=(ends[k]=="loggedOut" if ends.get(k) in
                                    ("loggedOut","disconnected") else None))
            for k in bindings}


def _result(controller, report):
    if type(report) is dict and set(report)=={"issue","stage","measured"} and report["measured"] is False:
        require(report["issue"]=="scope" and report["stage"] in STAGES, ERROR)
        return report
    return controller.result(report)


def run(ctx, job, base, lib, worker, node):
    args = ctx, job["id"], job["attempt"]
    folder = base / ("fresh-" + job["attempt"])
    bindings = job["bindings"]
    progress = dict(stage="creation", world=False)
    result = dict(measured=False, issue="incomplete")
    peer = owner = frame = None
    lanes = {}
    try:
        folder.mkdir(mode=0o700)
        creation = phase825.provision(*args, folder, lib)
        if creation["status"] != "created":
            result.update(issue="creation-"+creation["reason"], creation_state=creation["status"],
                          role=creation["role"])
            if "record_stage" in creation:
                result["record_stage"] = creation["record_stage"]
        else:
            progress["stage"] = "roster"
            j = queue.check(*args)
            profiles = parity.profile_set(folder, list(bindings.values()))
            task = {k:j[k] for k in ("id","attempt","generation","tester","recipe","bindings",
                                      "births","authorization_sha")}
            task.update(scene=j["spec"]["scene"], profiles={k:profiles[s] for k,s in bindings.items()})
            tasks = {k:operator._task(j,k) for k in bindings}
            progress["stage"] = "admission"
            owner, guard = operator.admit_profiles(ctx,j,profiles)
            progress["stage"] = "enter"
            events = {k:fresh_input.select(t,guard) for k,t in tasks.items()}
            for k in bindings:
                progress["stage"] = "setup-"+k
                lanes[k] = Lane(phase825.ticket(ctx,j,k), task["profiles"][k],j["births"][k],guard)
                lanes[k].arm()
            def record(step, observation):
                guard()
                return queue.record(*args,step,observation)
            controller = (Pair838(task,lanes,guard,record) if j["interaction"] else
                          Cache838(task,lanes,guard,record,_confirm(guard)))
            directory = folder / owner["operation"]
            directory.mkdir(mode=0o700)
            with parity.cancellation() as cancel:
                window = parity.Window(directory, False, lambda:cancel.is_set() or (folder/"cancel").exists(),
                                       j["plan"]["expires"], list(bindings.values()))
                window.check = guard
                window.guard()
                progress["stage"] = "world"
                peer = operator._peer(node,worker,directory,bindings["actor"],window)
                frame = _talk(peer,dict(root=str(lib),hashes=parity.HASHES,task=task,tasks=tasks,
                                        events=events),controller,progress)
                progress["stage"] = "result"
                require(set(frame)=={"event","exits","result"}, ERROR)
                result = _result(controller,frame["result"])
    except Exception as exc:
        # No raw exception, control frame, actor ID or user-supplied string.
        result = dict(measured=False, issue=progress["stage"], failure=type(exc).__name__)
    finally:
        exits = _end(peer,frame,bindings,progress["world"])
        result["receipts"] = {k:dict(request=getattr(v,"request_sha",None),
                                     setup=getattr(v,"setup_sha",None), hold=getattr(v,"hold",None))
                              for k,v in lanes.items()}
        queue.observed(*args,result)
    return queue.retired(*args, exits, owner)
