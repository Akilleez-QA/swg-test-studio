"""Independent ordinary participants attached to one existing lead attempt."""
from copy import deepcopy
import os
import re
import secrets

import ordinary_profiles as op
from ordinary_profiles import _check, pin, board, pull

FIELD = 'ordinary_groups'


def _lead(root, state, key, attempt):
    job = state['jobs'][key]
    _check(job['id'] == key and job['attempt'] == attempt and job['deadline'] > state['now']
           and job['status'] in ('assigned','claimed','running') and not job.get('tester_detached')
           and not job.get('pending') and job['plan']['kind'] == 'protocol'
           and len(job['bindings']) == 1 and op.pull_realm.healthy(state))
    slot, = job['bindings'].values()
    tester = job['tester']
    view = op.view(root, state, tester, slot)
    _check(job['ordinary_binding'] == pin(state[op.FIELD][slot])
           and job['realm']['generation'] == state['realm']['generation'])
    pull.check_current(root, view, job)
    others = dict(view, jobs={k:v for k,v in state['jobs'].items() if k != key})
    allocation, _ = pull.match(others, view['members'][tester], job)
    _check(allocation and all(job[k] == v for k,v in allocation.items()))
    return job


def _authority(root, job, group, verify):
    scope = group['scope']
    _check(all(job[k] == v for k,v in scope['lead'].items()))
    board.verify(root, scope['approval'], {'approvals'})
    ref = deepcopy(verify(deepcopy(scope)))
    _check(type(ref) is dict and ref == group.get('source',ref))
    return board.verify(root, ref, {'approvals','results','evidence'})


def _participant(root, state, job, tester, slot):
    view = op.view(root, state, tester, slot)
    row = state[op.FIELD][slot]
    role, = job['bindings']
    _check(tester not in (job['tester'],job['requester']) and role in row['roles']
           and set(job['plan']['requires']) <= set(view['members'][tester]['capabilities']))
    op._available(state,row)
    locks = {'slot:'+slot}
    for source in (row['identity'],view['setup']['slots'][slot]):
        locks.update(k+':'+source[k].casefold() for k in ('account','actor'))
    return dict(slot=slot, binding=pin(row), locks=sorted(locks), bindings={role:slot})


def attach(root, state, *, key, attempt, expected, participants, approval, live, verify):
    op._manager(root,state)
    job = _lead(root,state,key,attempt)
    _check(pin(job) == expected and attempt not in state.get(FIELD,{})
           and type(participants) is dict and 1 <= len(participants) <= 9)
    live = tuple(live)
    _check(op.charged(state,live)+len(participants) <= 10)
    lead = {k:deepcopy(job[k]) for k in ('id','attempt','tester','plan','bindings','locks',
                                         'epoch','ordinary_binding','source','requester')}
    scope = dict(lead=lead, expected=expected, approval=deepcopy(approval), participants={})
    group = dict(scope=scope, exits={})
    candidate = dict(state,holds=dict(state['holds']))
    result = {}
    for tester,slot in participants.items():
        spec = _participant(root,candidate,job,tester,slot)
        token = secrets.token_hex(16)
        _check(token not in candidate['holds'] and all(a != token for a,_ in live))
        result[tester] = token
        scope['participants'][tester] = dict(spec,attempt=token)
        candidate['holds'][token] = dict(deepcopy(spec),attempt=token,ordinary_participant=attempt,
            id=key,tester=tester,world=False,status='assigned',deadline=job['deadline'])
    group['source'] = _authority(root,job,group,verify)
    op.charged(candidate,live)
    state.setdefault(FIELD,{})[attempt] = group
    state['holds'] = candidate['holds']
    return result


def _check_member(root,state,tester,key,attempt,live,verify,*,ending=False):
    hold = state['holds'][attempt]
    aid = hold['ordinary_participant']
    group = state[FIELD][aid]
    job = state['jobs'][key] if ending else _lead(root,state,key,aid)
    _check(hold['tester'] == tester and hold['id'] == key and hold['attempt'] == attempt)
    op.select(root,state,tester)
    _authority(root,job,group,verify)
    for who,spec in group['scope']['participants'].items():
        if who in group['exits']:
            board.verify(root,group['exits'][who],{'evidence','results'})
            continue
        item = state['holds'][spec['attempt']]
        _check(item['ordinary_participant'] == aid and item['tester'] == who and item['id'] == key
               and all(item[k] == v for k,v in spec.items()))
    _check(tester not in group['exits'] and group['scope']['participants'][tester]['attempt'] == attempt)
    others = dict(state,holds={k:v for k,v in state['holds'].items() if k != attempt})
    spec = _participant(root,others,job,tester,hold['slot'])
    _check(all(hold[k] == v for k,v in spec.items()))
    op.charged(state,live)
    return hold,job


def claim(root,state,tester,*,key,attempt,live,verify):
    hold,_ = _check_member(root,state,tester,key,attempt,live,verify)
    _check(hold['status'] == 'assigned' and state['now'] < hold['deadline'])
    hold['status'] = 'claimed'
    return deepcopy(hold)


def _ready(root,state,job):
    _check(job['status']=='running' and job.get('checked')
           and 0 <= state['now']-job['checked_at'] < op.pull_realm.HEALTH_AGE)
    board.verify(root,job['checked'],{'evidence'})


def _owner(hold,owner):
    _check(type(owner) is dict and owner['pid']==os.getpid() and owner['pool']==[hold['slot']]
           and re.fullmatch('[0-9a-f]{32}',owner['operation']))


def start(root,state,tester,*,key,attempt,live,verify,owner):
    hold,job = _check_member(root,state,tester,key,attempt,live,verify)
    _ready(root,state,job)
    _owner(hold,owner)
    _check(hold['status']=='claimed' and state['now'] < hold['deadline'])
    for other in [*state['holds'].values(),*pull.active(state)]:
        driver = other.get('driver_owner')
        _check(not driver or driver.get('operation') != owner['operation'])
    hold.update(status='running',driver_owner=deepcopy(owner),driver_active=True)
    return deepcopy(hold)


def resolve(root,state,tester,slot,directory,*,key,attempt,live,verify,owner=None,
            original=None,legacy=None,disjoint=None):
    hold,job = _check_member(root,state,tester,key,attempt,live,verify)
    _ready(root,state,job)
    _check(hold['slot']==slot)
    if owner is None:
        _check(hold['status']=='claimed' and state['now'] < hold['deadline'])
    else:
        _owner(hold,owner)
        _check(hold['status']=='running' and hold['driver_active'] and hold['driver_owner']==owner)
    row = state[op.FIELD][slot]
    checked, profile = op._binding(root,state,tester,slot,directory,row['approval'],row['roles'],
                                   legacy,disjoint,original)
    _check(row==checked and profile['scene'] in job['plan']['scenes'])
    return profile


def finish(root,state,tester,*,key,attempt,live,verify,closed):
    live = tuple(live)
    hold,_ = _check_member(root,state,tester,key,attempt,live,verify,ending=True)
    _check(hold['status']=='running' and hold['driver_active'] and all(a != attempt for a,_ in live))
    receipt = deepcopy(closed(deepcopy(hold)))
    _check(type(receipt) is dict)
    board.verify(root,receipt,{'results','evidence'})
    state[FIELD][hold['ordinary_participant']]['exits'][tester] = receipt
    del state['holds'][attempt]
    return dict(attempt=attempt,ended=True)
