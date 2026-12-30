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
RENEWALS = 'ordinary_account_renewals'


def account(username):
    _check(type(username) is str and re.fullmatch('qa[0-9a-z]{13}', username))
    return 'account_'+pin(['user', username])


def _hold(row):
    return dict(id=row['key'], attempt=row['attempt'], tester=row['tester'], status=row['status'],
                deadline=row['expires'], world=False, ordinary_account=True,
                locks=['slot:'+row['slot'], 'account:'+row['account']])


def _validate(root, state, row, username, live, verify, *, closure=None):
    tester, slot = row['tester'], row['slot']
    scope = profiles._scope(root, state, tester)
    _check(all(row[k] == v for k,v in scope.items()) and row['account'] == account(username))
    if closure is None:
        _check(row['issued'] <= state['now'] < row['expires'] and profiles.pull_realm.healthy(state))
    else:
        _check(row['status'] == 'consumed' and closure['exit_ms'] <= state['now']*1000+999
               and closure['exit_ms'] < row['expires']*1000)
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
               (other['status'] in ('bound','spent-empty') or other['key'] != row['key']))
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
    _check(attempt not in state.get(FIELD, {}) and attempt not in state.get(RENEWALS, {}))
    row['source'] = _validate(root, state, row, username, live, verify)
    state.setdefault(FIELD, {})[attempt] = row
    state['holds'][attempt] = _hold(row)
    return deepcopy(row)


def renew(root, state, attempt, *, expected, username, expires, live, verify, unused):
    """Replace an expired unused reservation atomically under the manager's driver gate."""
    profiles._manager(root, state)
    old = state[FIELD][attempt]
    now = state['now']
    _check(expected == pin(old) and old['attempt'] == attempt and old['status'] == 'reserved'
           and attempt not in state.get(RENEWALS, {}) and state['holds'].get(attempt) == _hold(old))
    _check(type(old['issued']) is int and type(old['expires']) is int
           and old['issued'] < old['expires'] <= old['issued'] + pull.TTL and old['expires'] <= now
           and type(expires) is int and now < expires <= now + pull.TTL)
    live = tuple(live)
    _check(not any(a == attempt for a,_ in live) and callable(unused))
    _check(not any(j.get('attempt') == attempt for table in ('jobs','fresh766','fresh_actors')
                   for j in state.get(table, {}).values()))
    scope = profiles._scope(root, state, old['tester'])
    scope.update(key=old['key'], slot=old['slot'], account=account(username), role=old['role'],
                 roster=pin(state['setup']['slots']), approval=deepcopy(old['approval']),
                 issued=old['issued'], expires=old['expires'], attempt=attempt)
    _check(old == dict(scope, status='reserved', source=old['source']))
    board.verify(root, scope['approval'], {'approvals'})
    board.verify(root, old['source'], {'results','approvals','evidence'})
    _check(verify(deepcopy(scope)) == old['source'])
    evidence = deepcopy(unused(deepcopy(old)))
    _check(type(evidence) is dict)
    board.verify(root, evidence, {'results','evidence'})

    # Only the private candidate view excludes the exact old hold. The
    # transaction never exposes a free slot, account, tester or client seat.
    candidate = dict(state, holds=dict(state['holds']), ordinary_accounts=dict(state[FIELD]),
                     ordinary_account_renewals=dict(state.get(RENEWALS, {})))
    del candidate[FIELD][attempt]
    del candidate['holds'][attempt]
    history = dict(original=deepcopy(old), digest=expected, evidence=evidence, renewed_at=now)
    candidate[RENEWALS][attempt] = history
    replacement = reserve(root, candidate, old['tester'], old['slot'], key=old['key'],
                          username=username, approval=scope['approval'], expires=expires,
                          live=live, verify=verify, role=old['role'])
    new = replacement['attempt']
    _check(all(a != new for a,_ in live) and pin(old) == expected
           and state['holds'].get(attempt) == _hold(old))
    history.update(successor=new, successor_digest=pin(replacement))
    state.update({k:candidate[k] for k in (FIELD, 'holds', RENEWALS)})
    return replacement


def close_empty(root, state, attempt, *, expected, username, live, verify, empty):
    """End only a proven failed, never-entered creation. Never rearm its account."""
    profiles._manager(root,state)
    row = state[FIELD][attempt]
    _check(pin(row)==expected and row['attempt']==attempt and row['status']=='consumed'
           and state['holds'].get(attempt)==_hold(row))
    scope = profiles._scope(root,state,row['tester'])
    scope.update(key=row['key'], slot=row['slot'], account=account(username), role=row['role'],
                 roster=pin(state['setup']['slots']), approval=deepcopy(row['approval']),
                 issued=row['issued'], expires=row['expires'], attempt=attempt)
    _check(row==dict(scope,status='consumed',source=row['source']))
    board.verify(root,row['approval'],{'approvals'})
    board.verify(root,row['source'],{'results','approvals','evidence'})
    _check(verify(deepcopy(scope))==row['source'])
    live = tuple(live)
    _check(all(a!=attempt for a,_ in live) and callable(empty))
    profiles.charged(state,live)
    others = dict(state,holds={k:v for k,v in state['holds'].items() if k!=attempt})
    profiles._available(others,dict(tester=row['tester'],slot=row['slot'],identity={'account':row['account']}))
    for other in [*queue._held(others),*others['holds'].values(),*state.get('fresh_actors',{}).values()]:
        _check(other.get('attempt')!=attempt and other.get('account')!=row['account'])
    for slot, other in state.get(profiles.FIELD,{}).items():
        _check(slot!=row['slot'] and other['identity']['account']!=row['account'])
    proof = deepcopy(empty(deepcopy(row)))
    _check(type(proof) is dict and set(proof)=={'exit_ms','observed_ms','source'}
           and type(proof['exit_ms']) is int and type(proof['observed_ms']) is int
           and row['issued']*1000 <= proof['exit_ms'] < proof['observed_ms'] < (state['now']+1)*1000)
    board.verify(root,proof['source'],{'results','evidence'})
    _check(pin(row)==expected and state['holds'][attempt]==_hold(row))
    state[FIELD][attempt] = dict(row,status='spent-empty',consumed_digest=expected,empty=proof)
    del state['holds'][attempt]
    return dict(attempt=attempt,status='spent-empty',digest=pin(state[FIELD][attempt]))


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


def complete(root, state, attempt, directory, *, binding, scene, live, verify,
             disjoint=None, legacy=None, original=None, closed=None):
    return _convert(root, state, attempt, directory, binding, scene, live, verify,
                    disjoint, legacy, original, None, closed)


def recover_saved(root, state, attempt, directory, *, binding, scene, live, verify,
                  rejected, disjoint=None, legacy=None, original=None, closed=None):
    """Convert only the exact already saved profile after a verified post-save stop."""
    _check(callable(rejected))
    return _convert(root, state, attempt, directory, binding, scene, live, verify,
                    disjoint, legacy, original, rejected, closed)


def _convert(root, state, attempt, directory, binding, scene, live, verify,
             disjoint, legacy, original, rejected, closed):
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
    actor = binding['characterId']
    _check(isinstance(actor,str) and re.fullmatch('[1-9][0-9]{0,18}', actor) and 1 < int(actor) < 2**63)
    _check(isinstance(scene,str) and re.fullmatch('[a-z][a-z0-9_]{0,63}',scene))
    profile = dict(username=binding['username'], characterId=actor, scene=scene)
    slot = row['slot']
    folder = Path(directory).absolute()
    _check(root != folder and root not in folder.parents)
    _check(folder.resolve(strict=True) == folder)
    _check(not any(a == attempt for a,_ in live))
    closure = None
    if closed is not None:
        _check(callable(closed))
        scope = dict(attempt=attempt, reservation=pin(row), key=row['key'], tester=row['tester'],
                     slot=slot, identity=profiles._identity(profile), handoff=pin(binding),
                     issued=row['issued'], expires=row['expires'], created_ms=binding['created_ms'])
        closure = deepcopy(closed(scope))
        times = ('observed_ms', 'logout_ms', 'exit_ms')
        _check(type(closure) is dict and set(closure) == {*times, 'source'}
               and all(type(closure[k]) is int for k in times)
               and binding['created_ms'] <= closure['observed_ms'] <= closure['logout_ms']
               <= closure['exit_ms'] < row['expires']*1000)
        board.verify(root, closure['source'], {'results','evidence'})
    _validate(root, state, row, binding['username'], live, verify, closure=closure)
    # Exclude exactly the consumed hold while checking the proposed binding.
    others = dict(state, holds=dict(state['holds']))
    del others['holds'][attempt]
    _check(slot not in state.get(profiles.FIELD, {}))
    proposed, _ = profiles._binding(root, others, row['tester'], slot, folder,
                                    deepcopy(row['approval']), [row['role']], legacy,
                                    disjoint, original, candidate=profile)
    profiles._available(others, proposed)
    if rejected is None:
        _save(folder, slot, profile)
    else:
        _check(profiles._profile(folder, slot) == profile)
        scope = dict(attempt=attempt, reservation=pin(row), slot=slot,
                     identity=proposed['identity'], key=row['key'], tester=row['tester'],
                     handoff=pin(binding), stage='post-save-rejection')
        ref = deepcopy(rejected(deepcopy(scope)))
        _check(type(ref) is dict)
        board.verify(root, ref, {'results', 'evidence'})
        _check(profiles._profile(folder, slot) == profile)
        row['rejection'] = ref
    result = pin(proposed)
    state.setdefault(profiles.FIELD, {})[slot] = proposed
    del state['holds'][attempt]
    if closure is not None:
        row['closure'] = closure
    row.update(status='bound', binding=result)
    return result
