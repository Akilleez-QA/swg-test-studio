"""No transaction, admission or release. Retain both completed identities."""
def protect(previous, used, locks, roster):
    slots=previous['bindings']
    if len(set(slots.values()))!=2:
        raise ValueError('aliased slots')
    if (type(used) is not int or used<0 or used+4>10 or set(slots)!={'actor','partner'}
        or set(previous['births'])!=set(slots)
        or set(previous['exit'])!=set(slots)):
        raise ValueError('pair isolation capacity')
    blocked=set(locks)|set(roster)
    for k,s in slots.items():
        end=previous['exit'][k]
        if (s not in tuple('qa%02d'%i for i in range(1,11)) or s in blocked or 'slot:'+s in blocked
            or previous['births'][k]['slot']!=s or end['process_ended'] is not True
            or end['world_entered'] is not True or end['ordinary_logout'] is not False):
            raise ValueError('pair isolation conflict')
        blocked.add('slot:'+s)
        for field in ('actor','account','profile'):
            key=field+':'+previous['births'][k][field]
            if key in blocked:raise ValueError('spent identity occupied')
            blocked.add(key)
    if len([s for s in ('qa%02d'%i for i in range(1,11))
            if s not in blocked and 'slot:'+s not in blocked])<2:
        raise ValueError('pair isolation slots')
    return used+2,blocked

def distinct(previous, current):
    if (set(previous['bindings'].values())&set(current['bindings'].values()) or
        current['attempt']==previous['attempt'] or current['authorization_sha']==previous['authorization_sha']):
        raise ValueError('pair identity reused')
    for row in current.get('births',{}).values():
        for old in previous['births'].values():
            if any(row[key]==old[key] for key in ('actor','account','profile','creation_receipt_sha')):
                raise ValueError('spent creation reused')
