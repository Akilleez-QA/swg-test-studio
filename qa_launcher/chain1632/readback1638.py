"""Bind only measured pre-consumption and post-commit fields to chain1632."""
if __package__:
    from .chain1632 import project1632,integer
else:
    from chain1632 import project1632,integer


def project1638(record, *, authenticate):
    d=authenticate(record)
    if type(d) is not dict:
        raise ValueError('unverified-chain')
    def project(data):
        return project1632(record,authenticate=lambda source:data if source is record else None)
    rows=d.get('sessions')
    if type(rows) is not list or len(rows)>3:
        return project(d)
    ready=dict(d,sessions=[])
    ready.pop('final',None)
    def issue(t,key,expected):
        v=t.get(key)
        return dict(session=i,field=key,expected=expected,
                    observed=v if integer(v) else None,
                    state='absent' if key not in t else 'unknown' if v is None else 'observed',
                    owner='Studio/W4',correction='Reconcile this original same-station object variable and capture time. Do not repeat a commit.')
    for i,row in enumerate(rows,1):
        t=row.get('trace') if type(row) is dict else None
        if type(t) is not dict:
            ready['sessions'].append(row)
            break
        # No fallback to caller-supplied summary, write argument or prior output.
        item={k:v for k,v in row.items() if k not in ('commitTime','lastBefore','nextBefore')}
        for key in ('commitTime','lastBefore','nextBefore'):
            if key in t:item[key]=t[key]
        checks=[]
        if i>1:
            checks=[('activeBefore',i),('storedBefore',t.get('inputHash')),
                    ('sessionBefore',t.get('inputHash'))]
        elif t.get('lastBefore') is not None:
            checks=[('lastBefore',0)]
        for key,want in checks:
            if not integer(t.get(key)) or t[key]!=want:
                prefix=project(ready)
                if (prefix.get('first') or {}).get('field') in ('session','action') and d.get('action') is True:
                    prefix['first']=issue(t,key,want if integer(want) else 'station hash')
                return prefix
        ready['sessions'].append(item)
    if len(rows)!=3 or type(t) is not dict:
        return project(ready)
    # Session 3 can independently retain ordinary Acklay on a normal miss.
    for key,want in [('activeAfter',4),('storedAfter',t.get('writtenHash')),
                     ('sessionAfter',t.get('writtenHash')),
                     ('finalRow',63),('nextAfter',t.get('nextTime'))]:
        if not integer(t.get(key)) or t[key]!=want:
            result=project(ready)
            if (result.get('first') or {}).get('field')=='final':
                result['first']=issue(t,key,want if integer(want) else 'same committed value')
            return result
    if not integer(t.get('readTime')) or not integer(t.get('commitTime')) or t['readTime']<t['commitTime']:
        result=project(ready)
        if (result.get('first') or {}).get('field')=='final':
            result['first']=issue(t,'readTime','at or after commitTime')
        return result
    ready['final']={k:t[src] for k,src in [('template','storedTemplate'),('hash','storedAfter'),
                                           ('last','lastAfter')] if src in t}
    return project(ready)
