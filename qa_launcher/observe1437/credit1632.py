"""Private successor-only extension for an authenticated A1508 Receipts instance."""
from hashlib import sha256


def proof(receipts, snapshot):
    # Call once after the trusted original directory read. No transport or arm.
    w = receipts.w
    w.check()
    if (receipts.closed or receipts.last != 'prior' or w.g['recipe'] != 'beast718'
        or w.g['tester'] != 'W8' or set(snapshot) != set(w.initial) | {'read.3.json'}
        or any(snapshot[k] != v for k, v in w.initial.items())):
        raise ValueError('718-credit-scope')
    if getattr(receipts, '_spent1632', False):
        raise ValueError('718-credit-spent')
    receipts._spent1632 = True
    raw = snapshot['read.3.json']
    prior = sha256(w.initial['setup.json']).hexdigest()
    before = w.last
    payload = w.read(raw, 'credit1632')
    row = payload.split('|')
    if row[:6] != [prior, *receipts.ids]:
        raise ValueError('718-credit-binding')
    if len(row)==8 and row[6]=='rejected' and row[7] in ('selection','credit','contested','attackers'):
        raise ValueError('718-credit-'+row[7])
    if len(row)!=11 or row[6]!='credited' or row[9] not in (receipts.ids[0],receipts.ids[2]):
        raise ValueError('718-credit-branch')
    for v in (row[7],row[8],row[10]):
        if not (v.isascii() and v.isdecimal() and 0<len(v)<=13 and v[0]!='0'):
            raise ValueError('718-credit-integer')
    if not (before <= int(row[7]) <= int(row[8]) <= w.last and int(row[10]) < 2**31):
        raise ValueError('718-credit-window')
    return dict(request=w.g['request'],generation=w.g['generation'],attempt=w.g['attempt'],
                ids=list(receipts.ids),prior_sha=prior,select_ms=int(row[7]),credit_ms=int(row[8]),
                winner=row[9],owner_damage=int(row[10]),evidence_sha=sha256(raw).hexdigest())


def terminal(snapshot, retained):
    """Pass the existing terminal reader its original exact set only after byte continuity."""
    raw = snapshot.get('read.3.json')
    if type(raw) is not bytes or raw != retained:
        raise ValueError('718-credit-drift')
    return {k:v for k,v in snapshot.items() if k!='read.3.json'}
