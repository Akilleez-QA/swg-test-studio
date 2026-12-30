"""Retire an expired unentered offer while retaining its entire allocation."""
from copy import deepcopy
from dataclasses import dataclass
import json
import re
import time

from . import pull_board as board
from .pull_board import fingerprint as pin

STATUS = 'retained-unentered'


def check(condition):
    board.require(condition, 'Unverified expired reservation')


@dataclass(frozen=True)
class Receipt:
    before: str
    after: str
    reservation: str


def allocation(row):
    return pin({k: row[k] for k in ('id', 'attempt', 'tester', 'bindings', 'locks',
                                    'member', 'request_sha', 'spec', 'authorization_sha')})


def retained(state, row):
    if row.get('status') != STATUS:
        return False
    check(state['fresh766'][row['id']] is row)
    record = row['retention']
    check(row['stage'] == STATUS and record['reservation'] == allocation(row))
    original = dict(row, status='assigned', stage='offered', version=row['version']-1)
    del original['retention']
    check(pin(original) == record['before'] and record['expired_at'] >= row['deadline'])
    return True


def client_demand(state, row):
    """Resource ownership is independent of current client demand."""
    if retained(state, row) or (row.get('status') == 'parked' and not row.get('peer_uncertain')):
        return 0
    count = max(len(row.get('bindings', {})),
                sum(k.startswith('slot:') for k in set(row.get('locks', ()))))
    review, proof, report = (row.get(k) for k in ('tester_detached', 'exit_proof', 'report'))
    # Only the original single-client pull_exit attestation and manager review
    # establish positive exit. A later driver continuation is additive in live.
    if (count == 1 and row.get('status') in ('quarantined', 'reconciled')
            and not row.get('peer_uncertain') and isinstance(review, dict)
            and isinstance(proof, dict) and isinstance(report, dict)
            and review.get('manager') == board.MANAGER and review.get('proof') == pin(proof)
            and proof.get('scope') == 'client_exit_only' and proof.get('attempt')
            and proof['attempt'] == row.get('attempt') and proof.get('tester') == row.get('tester')
            and type(proof.get('client_pid')) is int and proof['client_pid'] > 0
            and all(re.fullmatch('[0-9a-f]{64}', str(proof.get(k))) for k in ('summary','timeline','lease'))
            and type(proof.get('observed_at')) is int and type(review.get('reviewed_at')) is int
            and proof['observed_at'] <= review['reviewed_at']
            and proof.get('report_sha256') == row.get('report_sha256') == pin(report)
            and report.get('cleanup', {}).get('sessions_closed') is True):
        return 0
    return count


def maintenance_sessions(state):
    """Filter the active jobs only. Existing holds and separate drain checks still apply."""
    from .pull import active
    return [j for j in active(state) if not retained(state, j)]


def _guard(body, case, expected, parent):
    from .pull import active
    state = json.loads(body)
    row = state['fresh766'][case]
    check(pin(row) == expected and retained(state, row))
    check(pin(state['jobs'].get(case)) == parent and case not in state['holds'])
    check(row['attempt'] not in state.get('fresh_actors', {}))
    for slot in row['bindings'].values():
        check(slot not in state['setup']['slots'])
    for identity in state.get('fresh_actors', {}).values():
        check(identity.get('attempt') != row['attempt'])
    count = 0
    for other in active(state) + list(state['holds'].values()):
        locks = set(other.get('locks', []))
        bindings = other.get('bindings', {})
        if other is not row:
            check(not locks.intersection(row['locks']) and
                  not set(bindings.values()).intersection(row['bindings'].values()) and
                  other.get('attempt') != row['attempt'])
        count += client_demand(state, other)
    check(count <= 10)
    return 1


def check_guards(con, state):
    for row in state.get('fresh766', {}).values():
        if retained(state, row):
            for sql in _definitions(state, row):
                check(con.execute("SELECT sql FROM sqlite_master WHERE type='trigger' AND name=?",
                                  (sql.split()[2],)).fetchone() == (sql,))


def register(con):
    con.create_function('studio_retention', 4, _guard)


def _definitions(state, row):
    # Literals are a validated board name and locally computed hex digests.
    # An older writer without the function cannot commit an unchecked update.
    case = board.name(row['id'])
    digest = pin(row)
    parent = pin(state['jobs'].get(case))
    yield f"""CREATE TRIGGER retain_{digest} BEFORE UPDATE ON board
        WHEN studio_retention(NEW.body,'{case}','{digest}','{parent}') IS NOT 1
        BEGIN SELECT RAISE(ABORT,'Reserved'); END"""
    for operation in ('DELETE', 'INSERT'):
        yield f"""CREATE TRIGGER retain_{operation}_{digest} BEFORE {operation} ON board
            BEGIN SELECT RAISE(ABORT,'Reserved'); END"""


def _validate(q, root, state, row, now):
    from . import pull, pull_realm
    check(type(row['spec']['actors']) is int and row['spec']['actors'] in (1, 2))
    check(row['status'] == 'assigned' and row['stage'] == 'offered' and
          row['started'] is None and row['events'] == [] and
          all(row[k] is False for k in ('driver_active', 'world', 'action')))
    check(not set(row).intersection('retention claim claimed consumed actor birth commitment receipt supervisor '
                                    'report exit driver writer tester_detached pending'.split()))
    check(all(type(row[k]) is int for k in ('issued', 'deadline', 'version', 'serial')) and
          0 < row['issued'] < row['deadline'] == row['issued'] + pull.TTL <= now and
          row['issued'] <= state['now'] <= now and row['serial'] == len(row['history'])+1)
    plan = row['plan']
    slots = list(row['bindings'].values())
    check(len(set(slots)) == len(slots) == row['spec']['actors'] > 0 and
          plan['roles'] == {k: [v] for k,v in row['bindings'].items()} and
          plan['kind'] == 'protocol' and plan['designated'] == row['tester'] and
          plan['world'] is False and plan['expires'] > row['issued'] and
          row['locks'] == sorted(['slot:'+s for s in slots]+['resource:'+r for r in plan['resources']]))
    check(row['epoch'] == state['epoch'] and row['generation'] == state['realm']['generation'] and
          row['baseline'] == pull_realm.baseline(state['realm']) and
          row['authorization_sha'] == q._authorize(state, row))
    check(pin(q.requested(root, state, row)) == pin(row["spec"]))
    member, busy = q._available(root, state, row)
    check(row['member'] == member and not busy.intersection(row['locks']))
    pull_realm.check_plan(state, row, plan)


class Manager:
    """Construct inside the trusted host with its original evidence verifiers."""
    def __init__(self, ctx, queue, verify_issue, verify_absence):
        self.ctx, self.q = ctx, queue
        self.verify_issue, self.verify_absence = verify_issue, verify_absence

    def archive_unentered(self, case, expected_version, attempt, expected_commitment, evidence_ref):
        root, who, key = self.ctx
        check(who == board.MANAGER and type(expected_version) is int and
              re.fullmatch('[a-f0-9]{32}', attempt))
        board.name(case)
        with board.authenticated(root, who, key) as (con, state):
            row = state['fresh766'][case]
            before = pin(row)
            check(row['id'] == case and row['version'] == expected_version and
                  attempt == row['attempt'] and before == expected_commitment)
            now = int(time.time())
            ref = board.verify(root, deepcopy(evidence_ref), {'evidence', 'results'})
            _validate(self.q, root, state, row, now)
            original, prior = self.verify_issue(root, deepcopy(state), deepcopy(row), deepcopy(ref))
            check(type(prior) is dict and type(prior.get('version')) is int and row['history'])
            check(pin(original) == before and prior['id'] == case and prior['attempt'] != attempt and
                  prior['version']+2 == expected_version and
                  pin(row['history'][-1]['prior']) == pin(prior) == row['history'][-1]['commitment'])
            records = con.execute('SELECT seq,actor,action,data FROM audit WHERE job=? ORDER BY seq DESC LIMIT 2',
                                  (case,)).fetchall()
            check(len(records) == 2)
            last, first = records
            check(last[0] == first[0]+1 and first[1:3] == (who,'fresh-assign') and
                  last[1:3] == (who,'fresh-separated') and
                  pin(json.loads(first[3])) == pin(self.q.public(row)) and
                  json.loads(last[3]) == dict(prior=pin(prior), attempt=attempt))
            check(con.execute("SELECT 1 FROM sqlite_master WHERE type='trigger' AND tbl_name='board' "
                              "AND name='fresh_766_protection'").fetchone() == (1,))
            check(self.verify_absence(root, deepcopy(state), deepcopy(row), deepcopy(ref)) is True)
            board.verify(root, ref, {'evidence', 'results'})
            check(int(time.time()) >= now and before == pin(row))
            check(pin(json.loads(con.execute('SELECT body FROM board WHERE id=1').fetchone()[0])) == pin(state))
            charge = allocation(row)
            row.update(status=STATUS, stage=STATUS, version=expected_version+1,
                       retention=dict(before=before, reservation=charge, expired_at=now, evidence=ref))
            for sql in _definitions(state, row):
                con.execute(sql)
            check_guards(con, state)
            receipt = Receipt(before, pin(row), charge)
            board.audit(con, who, 'archive-unentered', case, vars(receipt))
            body = json.dumps(state, allow_nan=False)
            check(con.execute('UPDATE board SET body=? WHERE id=1', (body,)).rowcount == 1)
            check(con.execute('SELECT body FROM board WHERE id=1').fetchone() == (body,))
            con.commit()
            return receipt
