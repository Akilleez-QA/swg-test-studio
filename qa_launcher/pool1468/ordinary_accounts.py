"""One-use empty-account enrollment within the host's existing driver gate."""
from copy import deepcopy
import json
import os
from pathlib import Path
import re
import secrets

import ordinary_profiles as profiles
from ordinary_profiles import _check, pin, board, parity, pull, queue

FIELD = 'ordinary_accounts'


def account(username):
    _check(type(username) is str and re.fullmatch('qa[0-9a-z]{13}', username))
    return 'account_'+pin(['user', username])


def _hold(row):
    return dict(id=row['key'], attempt=row['attempt'], tester=row['tester'], status=row['status'],
                deadline=row['expires'], world=False, ordinary_account=True,
                locks=['slot:'+row['slot'], 'account:'+row['account']])


def _validate(root, state, row, username, live, verify):
    tester, slot = row['tester'], row['slot']
    scope = profiles._scope(root, state, tester)
    _check(all(row[k] == v for k,v in scope.items()) and row['account'] == account(username))
    _check(row['issued'] <= state['now'] < row['expires'] and profiles.pull_realm.healthy(state))
    board.verify(root, state['realm']['receipt'], {'evidence'})
    board.verify(root, row['approval'], {'approvals'})
    _check(row['roster'] == pin(state['setup']['slots']))
    profiles._exclusive(state, tester, slot)
    _check(slot not in queue.SLOTS and slot != state.get('original738', {}).get('slot'))
    for alias, old in state['setup']['slots'].items():
        _check(slot != alias.casefold() and row['account'] != old['account'].casefold())
    for alias, old in state.get(profiles.FIELD, {}).items():
        _check(slot != alias.casefold() and row['account'] != old['identity']['account'])
    for old in state.get('fresh_actors', {}).values():
        _check(row['account'] != old['account'])
    for other in state.get(FIELD, {}).values():
        if other is row:
            continue
        _check(other['account'] != row['account'] and
               (other['status'] == 'bound' or other['key'] != row['key']))
    attempt = row['attempt']
    holds = state['holds']
    if row['status'] != 'reserved' or attempt in state.get(FIELD, {}):
        _check(holds.get(attempt) == _hold(row))
    else:
        _check(attempt not in holds)
    others = dict(state, holds={k:v for k,v in holds.items() if k != attempt})
    profiles._available(others, dict(tester=tester, slot=slot, identity={'account':row['account']}))
    _check(not any(j.get('id') == row['key'] for j in queue._held(others)+list(others['holds'].values())))
    _check(not any(j.get('pending') for j in queue._held(others)))
    profiles.charged(dict(others, holds=dict(others['holds'], **{attempt:_hold(row)})), live)
    claim = {k:v for k,v in row.items() if k not in ('status','source')}
    ref = deepcopy(verify(deepcopy(claim)))
    _check(type(ref) is dict and ref == row.get('source', ref))
    return board.verify(root, ref, {'results','approvals','evidence'})


def reserve(root, state, tester, slot, *, key, username, approval, expires, live, verify, role='actor'):
    profiles._manager(root, state)
    _check(type(slot) is str and re.fullmatch('[a-z][a-z0-9_-]{0,63}', slot))
    _check(type(expires) is int and state['now'] < expires <= state['now']+pull.TTL)
    row = dict(profiles._scope(root, state, tester), key=board.name(key), slot=slot,
               attempt=secrets.token_hex(16), issued=state['now'], expires=expires,
               approval=deepcopy(approval), account=account(username), role=board.name(role),
               roster=pin(state['setup']['slots']), status='reserved')
    attempt = row['attempt']
    _check(attempt not in state.get(FIELD, {}))
    row['source'] = _validate(root, state, row, username, live, verify)
    state.setdefault(FIELD, {})[attempt] = row
    state['holds'][attempt] = _hold(row)
    return deepcopy(row)


def _tester(root, state, attempt, status, username, live, verify):
    row = state[FIELD][attempt]
    _check(row['attempt'] == attempt and row['status'] == status)
    profiles.select(root, state, row['tester'])
    _validate(root, state, row, username, live, verify)
    return row


def claim(root, state, attempt, *, username, live, verify):
    row = _tester(root, state, attempt, 'reserved', username, live, verify)
    row['status'] = 'consumed'
    state['holds'][attempt] = _hold(row)
    return deepcopy(row)


def current(root, state, attempt, *, username, live, verify):
    return deepcopy(_tester(root, state, attempt, 'consumed', username, live, verify))


def _save(directory, slot, profile):
    path = parity.private(Path(directory).absolute(), directory=True)
    _check(path.resolve(strict=True) == path)
    fd = os.open(path/(slot+'.json'), os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    with os.fdopen(fd, 'w') as out:
        json.dump(profile, out)
        out.flush()
        os.fsync(fd)
    fd = os.open(path, os.O_RDONLY)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)
    _check(profiles._profile(path, slot) == profile)


def complete(root, state, attempt, directory, *, binding, scene, live, verify, disjoint=None, legacy=None):
    """Accept only the private createReserved handoff from the exact host operation."""
    profiles._manager(root, state)
    row = state[FIELD][attempt]
    _check(row['status'] == 'consumed' and row['attempt'] == attempt)
    _check(type(binding) is dict and set(binding) == {
        'username','name','characterId','role','expires','body','roadmap','station',
        'galaxy','created_ms','attempt','reservation'})
    _check(all(type(binding[k]) is int and 0 < binding[k] < 0xffffffff for k in ('station','galaxy')))
    _check(re.fullmatch('[A-Z][a-z]{9}', binding['name']) and
           re.fullmatch(r'object/creature/player/[a-z0-9_]+_(male|female)\.iff', binding['body']) and
           re.fullmatch('[a-z][a-z0-9_]{0,47}', binding['roadmap']))
    _check(binding['attempt'] == attempt and binding['reservation'] == pin(row))
    _check(binding['role'] == row['role'] and binding['expires'] == row['expires'])
    _check(type(binding['created_ms']) is int and row['issued']*1000 <= binding['created_ms'] < row['expires']*1000)
    live = tuple(live)
    _validate(root, state, row, binding['username'], live, verify)
    actor = binding['characterId']
    _check(isinstance(actor,str) and re.fullmatch('[1-9][0-9]{0,18}', actor) and 1 < int(actor) < 2**63)
    _check(isinstance(scene,str) and re.fullmatch('[a-z][a-z0-9_]{0,63}',scene))
    profile = dict(username=binding['username'], characterId=actor, scene=scene)
    slot = row['slot']
    folder = Path(directory).absolute()
    _check(root != folder and root not in folder.parents)
    _check(folder.resolve(strict=True) == folder)
    _check(not any(a == attempt for a,_ in live))
    _save(folder, slot, profile)
    # Prepare conversion on an isolated map. Even a failed save or late
    # disjointness veto leaves the original consumed hold in place.
    next_state = dict(state, holds=dict(state['holds']), ordinary_profiles=dict(state.get(profiles.FIELD, {})))
    del next_state['holds'][attempt]
    result = profiles.bind(root,next_state,row['tester'],slot,folder,approval=row['approval'],
                           roles=[row['role']],expected=profiles._identity(profile),legacy=legacy,disjoint=disjoint)
    state[profiles.FIELD] = next_state[profiles.FIELD]
    del state['holds'][attempt]
    row.update(status='bound', binding=result)
    return result
