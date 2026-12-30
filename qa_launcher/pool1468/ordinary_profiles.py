"""Additive ordinary protocol profiles. The host owns assignment and input leases."""
from copy import deepcopy
import os
from pathlib import Path
import re

import managed
import pool1468 as pool
import fresh_queue as queue
from swg_test_studio import parity, pull, pull_board as board, pull_realm, pull_window
from swg_test_studio.authority import effective

FIELD = 'ordinary_profiles'
pin = board.fingerprint


def _check(value):
    board.require(value, 'Unavailable or changed ordinary profile')


def _profile(directory, slot):
    _check(type(slot) is str and re.fullmatch('[a-z][a-z0-9_-]{0,63}', slot))
    path = Path(directory).absolute()
    _check(path.resolve(strict=True) == path)
    return parity.profile_set(path, (slot,))[slot]


def _identity(profile):
    return dict(profile=pin(profile), actor='actor_'+pin(['object', profile['characterId']]),
                account='account_'+pin(['user', profile['username'].casefold()]))


def describe(directory, slot):
    return _identity(_profile(directory, slot))


def _scope(root, state, tester):
    _check(tester in board.TESTING_ROLES and not state['paused'] and not state.get('fault'))
    pool.check_state(root, state)
    member = pool.member(root, state, tester)
    _check(member['actor'] == tester and 'protocol' in member['capabilities'])
    keys = effective(state)
    principal = member['fingerprint'] if tester in pool.EXTRA else keys[tester]
    return dict(instance=state['instance'], epoch=state['epoch'], generation=state['realm']['generation'],
                manager=keys[board.MANAGER], tester=tester, principal=principal, member=pin(member))


def select(root, state, tester):
    """Use the original operator selection, never a requester fallback."""
    scope = _scope(root, state, tester)
    who, key = (pool.resolve(root, state, tester) if tester in pool.EXTRA else managed.select(root))
    _check(who == tester and board.key_hash(root, key) == scope['principal'])
    return who, key


def _distinct(identity, other):
    _check(all(other.get(k, '').casefold() != v for k, v in identity.items()))


def _legacy(state, alias, other, identity):
    _check(other.get('profile') == identity['profile'])
    original = state.get('original738', {})
    if original.get('slot') == alias:
        _check(original['profile'] == identity['profile'] and
               other['actor'] == other['account'] == 'original_'+original['profile'])
    else:
        _check(all(other[k] == identity[k] for k in identity))


def _exclusive(state, tester, slot):
    for who, member in state['members'].items():
        if who != tester:
            _check(all(name.casefold() != slot for name in member['slots']))


def _binding(root, state, tester, slot, directory, approval, roles, legacy, disjoint, original, *, candidate=None):
    scope = _scope(root, state, tester)
    directory = Path(directory).absolute()
    _check(directory != root and root not in directory.parents)
    profile = _profile(directory, slot) if candidate is None else candidate
    identity = _identity(profile)
    verified = {}
    slots = state['setup']['slots']
    _check(slot not in queue.SLOTS and pull.names(roles))
    _exclusive(state, tester, slot)
    if slot not in slots:
        _check(slot != state.get('original738', {}).get('slot'))
    for alias, other in slots.items():
        if alias == slot:
            _legacy(state, alias, other, identity)
            _check(set(roles) <= set(other['roles']))
        else:
            _check(alias.casefold() != slot)
            _distinct(identity, other)
            if 'profile' not in other:
                if disjoint is not None:
                    _check(legacy is None and callable(disjoint))
                    claim = dict(kind='registration' if slot in slots else 'first-use',
                                 instance=scope['instance'], epoch=scope['epoch'],
                                 generation=scope['generation'], tester=tester, slot=slot,
                                 identity=identity, registration=slots.get(slot), alias=alias, row=other)
                    ref = deepcopy(disjoint(deepcopy(claim)))
                    _check(type(ref) is dict)
                    board.verify(root, ref, {'results', 'approvals', 'evidence'})
                    verified[alias] = dict(scope=pin(claim), source=ref)
                    continue
                _check(callable(legacy))
                proof = legacy(alias, deepcopy(other))
                _check(type(proof) is dict and proof.keys() == identity.keys())
                board.hex_digest(proof['profile'])
                for k in ('actor','account'):
                    _check(re.fullmatch(k+'_[a-f0-9]{64}', proof[k]))
                _distinct(identity, proof)
                verified[alias] = pin([other, proof])
            elif alias == state.get('original738', {}).get('slot'):
                if original is None:
                    prior = describe(directory, alias)
                else:
                    _check(callable(original))
                    prior = deepcopy(original(alias, deepcopy(other)))
                    _check(type(prior) is dict and prior.keys() == identity.keys())
                    for k in ('actor','account'):
                        _check(type(prior[k]) is str and re.fullmatch(k+'_[a-f0-9]{64}', prior[k]))
                    verified[alias] = pin([other, prior])
                _legacy(state, alias, other, prior)
                _distinct(identity, prior)
            else:
                _check(all(re.fullmatch(k+'_[a-f0-9]{64}', other[k]) for k in ('account','actor')))
    for old in state.get('fresh_actors', {}).values():
        _check(identity.keys() <= old.keys())
        _distinct(identity, old)
    for alias, other in state.get(FIELD, {}).items():
        if alias != slot:
            _check(alias.casefold() != slot)
            _distinct(identity, other['identity'])
    source = board.verify(root, approval, {'approvals'})
    row = dict(scope, verified=verified, manual=pin({a:r for a,r in slots.items() if 'profile' not in r}), roles=list(roles), slot=slot, identity=identity, legacy=pin(slots.get(slot)), approval=source)
    return row, profile


def _available(state, row):
    charges, busy = queue._resources(state)
    _check(type(charges) is int and 0 <= charges <= 10)
    required = {'slot:'+row['slot'], *(k+':'+v for k,v in row['identity'].items())}
    legacy = state['setup']['slots'].get(row['slot'])
    if legacy:
        required.update(k+':'+legacy[k].casefold() for k in ('actor','account'))
    _check(not required.intersection(x.casefold() for x in busy)
           and 'driver:local-node' not in busy and row['slot'] not in busy)
    _check(not any(j.get('tester') == row['tester'] for j in queue._held(state, testers=True)))
    for j in queue._held(state)+list(state['holds'].values()):
        _check(not j.get('world') or pull_window.shared(j))
        _check(row['slot'] not in j.get('bindings', {}).values())
    return charges


def charged(state, live):
    """Under the host gate. live includes all outstanding and uncertain client counts."""
    total, _ = queue._resources(state)
    counted = {}
    for job in queue._held(state)+list(state['holds'].values()):
        attempt = job.get('attempt')
        if not attempt:
            continue
        _check(attempt not in counted)
        counted[attempt] = 0 if (job.get('status') == 'parked' or
            job.get('tester_detached') and not job.get('peer_uncertain')) else max(
            len(job.get('bindings', {})), sum(k.startswith('slot:') for k in job.get('locks', ())))
    seen = set()
    for attempt, clients in live:
        _check(type(attempt) is str and attempt and attempt not in seen and
               type(clients) is int and 1 <= clients <= 10)
        seen.add(attempt)
        total += max(0, clients-counted.get(attempt, 0))
    _check(0 <= total <= 10)
    return total


def _manager(root, state):
    who, key = managed.select(root)
    _check(who == board.MANAGER and board.key_hash(root, key) == effective(state)[who])


def bind(root, state, tester, slot, directory, *, approval, expected, roles, legacy=None, disjoint=None, original=None):
    """Manager transaction body. Never replace an owner or edit the legacy roster."""
    _manager(root, state)
    row, _ = _binding(root, state, tester, slot, directory, deepcopy(approval), roles, legacy, disjoint, original)
    _check(row['identity'] == expected and slot not in state.get(FIELD, {}))
    _available(state, row)
    state.setdefault(FIELD, {})[slot] = row
    return pin(row)


def view(root, state, tester, slot):
    """Temporary plan view only. Never write back its members or setup."""
    row = state[FIELD][slot]
    scope = _scope(root, state, tester)
    _check(all(row[k] == v for k,v in scope.items()) and row['slot'] == slot)
    _exclusive(state, tester, slot)
    board.verify(root, row['approval'], {'approvals'})
    for proof in row['verified'].values():
        if isinstance(proof, dict):
            board.verify(root, proof['source'], {'results', 'approvals', 'evidence'})
    slots = dict(state['setup']['slots'])
    _check(row['manual'] == pin({a:r for a,r in slots.items() if 'profile' not in r}))
    _check(row['legacy'] == pin(slots.get(slot)))
    if slot in slots:
        _legacy(state, slot, slots[slot], row['identity'])
    else:
        slots[slot] = dict(row['identity'], roles=row['roles'])
    member = dict(pool.member(root, state, tester), slots=[slot], surfaces=[], capabilities=['protocol'])
    return dict(state, members=dict(state['members'], **{tester:member}),
                setup=dict(state['setup'], slots=slots), ordinary_selection=pin(row))


def assign(root, state, tester, slot, selection, *, live):
    """Only the original assignment is committed. Reserve through pull.match."""
    _manager(root, state)
    transient = view(root, state, tester, slot)
    row = state[FIELD][slot]
    _available(state, row)
    _check(charged(state, live) < 10)
    plan = state['jobs'][selection['id']]['plan']
    _check(len(plan['roles']) == 1 and any(plan['roles'].get(r) == [slot] for r in row['roles'])
           and not {'sequence','fixture738','window'} & plan.keys())
    result = pull.assign(root, transient, {tester:selection})
    job = state['jobs'][selection['id']]
    job['ordinary_binding'] = pin(row)
    return result[tester]


def _admitted(root, state, tester, slot, key, attempt, live):
    select(root, state, tester)
    transient = view(root, state, tester, slot)
    job = state['jobs'][key]
    row = state[FIELD][slot]
    _check(job['id'] == key and job['tester'] == tester and job['attempt'] == attempt
           and job['status'] in ('assigned','claimed','running') and job['deadline'] > state['now']
           and job['ordinary_binding'] == pin(row) and not job.get('tester_detached')
           and not job.get('pending') and job['realm']['generation'] == row['generation'])
    charged(state, live)
    pull.check_current(root, transient, job)
    # Exclude only this exact current board member, never a matching neighbour.
    others = dict(transient, jobs={k:v for k,v in state['jobs'].items() if k != key})
    _available(others, row)
    allocation, _ = pull.match(others, transient['members'][tester], job)
    _check(allocation and all(job[k] == v for k,v in allocation.items()))
    return transient


def transition(root, con, state, tester, slot, *, key, attempt, action, live, data=None):
    _check(action in ('claim','start','refresh') and (action == 'refresh' or data is None))
    current = _admitted(root, state, tester, slot, key, attempt, live)
    result = pull.process(root, con, current, tester, action, key, data, None, attempt, None)
    if action == 'refresh':
        state['realm'] = current['realm']
    return result


def resolve(root, state, tester, slot, directory, *, key, attempt, live, legacy=None, disjoint=None, owner=None, original=None):
    """Recheck the actual assignment at launch and on every subsequent use."""
    _admitted(root, state, tester, slot, key, attempt, live)
    job = state['jobs'][key]
    row = state[FIELD][slot]
    checked, profile = _binding(root, state, tester, slot, directory, row['approval'], row['roles'], legacy, disjoint, original)
    _check(checked == row and job['status'] == 'running' and profile['scene'] in job['plan']['scenes']
           and job.get('checked') and 0 <= state['now']-job['checked_at'] < pull_realm.HEALTH_AGE)
    board.verify(root, job['checked'], {'evidence'})
    if owner is None:
        _check(not job.get('node_started') and not job.get('driver_active'))
    else:
        _check(job.get('driver_active') is True and job['driver_owner'] == owner
               and owner['pid'] == os.getpid() and owner['pool'] == [slot])
    return profile
