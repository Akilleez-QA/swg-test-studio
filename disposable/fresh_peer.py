"""Single-world protocol steps and lease binding for fresh ordinary actors."""
import json
import select
import subprocess
import sys
import time

from swg_test_studio import parity, pull_realm
from swg_test_studio.pull_board import fingerprint, require

FLAGS = ('cleanModifiers', 'noSickness', 'cooldownReady', 'uncontended')
ERR = 'Current named ordinary assignment, local client and observed setup required.'


def _end(peer):
    """Keep custody on timeout. Neither terminate the process nor assume logout."""
    try:
        peer.record('leave_requested')
        try:
            peer.send('leave')
        except BrokenPipeError:
            # The child can close stdin after emitting its terminal frame.
            # Drain stdout, but never infer a logout from a closed pipe.
            pass
        output, _ = peer.process.communicate(timeout=165)
        peer.record('exit', code=peer.process.returncode)
        events = [json.loads(line)['event'] for line in (peer.buffer+output).splitlines()]
        if events and events[-1] in ('loggedOut', 'disconnected'):
            peer.exit_frame = events[-1]
        if (peer.process.returncode != 0 or events[-2:] != ['leaving', 'loggedOut'] or
                set(events[:-2])-{'connecting','authorizing','selecting','loading','ready',
                                 'objects','reply','step','medic_gate','setup_gate','scout_gate'}):
            return False
        peer.directory.rmdir()
        peer.record('loggedOut_and_exited')
        return True
    except (OSError, TypeError, ValueError, KeyError, subprocess.TimeoutExpired):
        return False


def _current_flags(task, status):
    # No cached file or pre-recorded response. Ask only on the current peer
    # after the real expertise, rank, pools, actor and combat checks.
    require(sys.stdin.isatty(), ERR)
    print('Current ordinary Medic meets the client checks. Confirm only observed '
          'clean modifiers, no cloning sickness, ready cooldown and no competing '
          'activity. Enter the words below in order for facts you verified. '
          'An empty or incomplete reply will stop before sending.', file=sys.stderr)
    print(' '.join(FLAGS), file=sys.stderr, flush=True)
    require(select.select([sys.stdin], [], [], 45)[0], ERR)
    observed = sys.stdin.readline(160).split()
    return {k: k in observed for k in FLAGS} if observed == list(FLAGS) else {}


class Steps:
    """Private typed control pipe. Never publish owner IDs or raw gate frames."""
    def __init__(self, peer, prepare, record=None):
        self.peer, self.prepare, self.record = peer, prepare, record
        self.issued = set()
        self.status = None
        self.used = False
        self.finished = False

    def setup(self, op):
        p = self.peer
        p.window.guard()
        require(p.matched_clocks==2 and not self.used and not self.finished and self.record
                and op in ("setup","stand","expertise") and op not in self.issued and p.quiet(),ERR)
        if op != "setup":
            require(self.status and not self.status["issue"] and "expertise" not in self.issued,ERR)
            self.issued.add(op)
        p.send("next "+json.dumps(dict(op=op)))
        row=p.receive("step" if op=="setup" else "setup_gate",5)
        p.window.guard()
        if op!="setup":
            require(row.pop("event")=="setup_gate" and row["action"]==op,ERR)
            self.record(row)
            p.window.guard()
            require(p.quiet(),ERR)
            p.send("setup-yes "+json.dumps(row,separators=(",",":"),allow_nan=False))
            row=p.receive("step",5)
            p.window.guard()
        require(row.pop("event")=="step",ERR)
        return row

    def step(self, op, approve=None):
        p = self.peer
        p.window.guard()
        require(p.matched_clocks == 2 and not self.finished and
                op in ('status','cast','finish') and (op == 'cast') == callable(approve), ERR)
        if op == 'cast':
            require(not self.used and self.status and self.status.get('eligible') is True, ERR)
            self.used = True
            self.prepare(dict(self.status))
        if op == 'finish':
            self.finished = True
        p.window.guard()
        require(p.quiet(),ERR)
        p.send('next '+json.dumps(dict(op=op)))
        result = p.receive(('medic_gate','step') if op=='cast' else 'step', 5)
        p.window.guard()
        event = result.pop('event')
        if event == 'medic_gate':
            require(op == 'cast',ERR)
            started = time.monotonic()
            reply = approve(result)
            p.window.guard()
            require(time.monotonic()-started < 8 and p.quiet(),ERR)
            p.send('medic-yes '+json.dumps(reply,separators=(',',':'),allow_nan=False))
            result = p.receive('step', 6)
            event = result.pop('event')
        require(event == 'step',ERR)
        if op == 'status':
            self.status = dict(result)
        if op == 'finish':
            require(set(result) == {'observation'},ERR)
            return result['observation']
        return result


def _grant(state,j):
    realm = j['realm']
    group = fingerprint([state['root'],state['inode'],state['epoch'],pull_realm.baseline(realm),
                         realm['generation'],parity.generation({},realm['build'])])
    return dict(group=group, attempt=j['attempt'], world=False, locks=j['locks'])
