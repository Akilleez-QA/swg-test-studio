"""Passive comparison. The caller authenticates each original winner and display."""
from hashlib import sha256
from re import fullmatch
from copy import deepcopy

REVISION='db2e35e3d4a43cbf47880498ccec6e5fc240c2ad'
VARIANTS=('bat','spider')
def paths(v):
    return (f'object/draft_schematic/item/theme_park/shared_item_{v}_pheromone.iff',
            f'object/tangible/event_perk/shared_gmf_crafted_{v}_pheromone.iff')
PINS=dict(zip(paths('bat')+paths('spider'),(
    '56f8fb6b141a61fc0acfa1b26ef015666b330b919eeb5d5e833622146454e1ca',
    'ba8c380a0400972b81d78f7c92759cee43f1a315c575e3adb6a5b71b9227ee2e',
    '42e9ad97d30ca3c4289166cfbe67c8c5988decfbc54d7e762c2beb75114bc252',
    '5696a34a199a480de301674bd63b003b4db80fc8250b1ff43602f84027effbe7')))
META=dict(complexity=15,xp=140,attribute='crafting/charges',
          experiment='crafting/expEffectiveness',minimum=50,maximum=100)
def text(x):
    return type(x) is str and bool(x.strip())

def match1700(job,winners,displays,verified):
    if type(job)!=dict or not all(text(job.get(k)) for k in ('attempt','build','generation','session')):
        return dict(issue='binding',matched=None)
    winners,displays=list(winners or ()),list(displays or ())
    def pick(rows,key,value):
        items=[x for x in rows if type(x)==dict and x.get(key)==value]
        if len(items)!=1:return None,'missing' if not items else 'ambiguous'
        row=items[0]
        if row.get('job')!=job or verified(key,row) is not True:return None,'unbound'
        return row,None
    result=dict(job=deepcopy(job),revision=REVISION,winners={},variants={})
    for p,pin in PINS.items():
        row,issue=pick(winners,'path',p)
        digest=source=None
        if row:
            source=row.get('source')
            if row.get('effective') is not True or row.get('loaded') is not True or not text(source):
                issue='unproven-winner'
            else:
                data=row.get('bytes')
                digest=row.get('sha256')
                if type(data) is bytes:
                    actual=sha256(data).hexdigest()
                    if digest is not None and digest!=actual:issue='conflicting-digests'
                    digest=actual
                if not text(digest) or not fullmatch('[0-9a-f]{64}',digest):issue='missing-digest'
        result['winners'][p]=dict(expected=pin,actual=digest,source=source,issue=issue,
                                  matched=None if issue else digest==pin)
    for v in VARIANTS:
        draft,product=paths(v)
        obs,issue=pick(displays,'variant',v)
        expected=dict(META,draft=draft,product=product)
        unknown=[]
        differences={}
        if obs:
            if not text(obs.get('craft')) or obs.get('displayed') is not True:issue='display-binding'
            for k,val in expected.items():
                got=obs.get(k)
                if got is None:unknown.append(k)
                elif type(got)!=type(val) or got!=val:differences[k]=[val,got]
            count=obs.get('charges')
            if count is None:unknown.append('charges')
            elif type(count)!=int or not 50<=count<=100:differences['charges']=['50..100',count]
        both=[result['winners'][p]['matched'] for p in (draft,product)]
        result['variants'][v]=dict(issue=issue,unknown=unknown,differences=differences,
            observed=deepcopy(obs),matched=None if issue or unknown or None in both else all(both) and not differences)
    a,b=result['variants'].values()
    if a['observed'] and b['observed'] and text(a['observed'].get('craft')) and a['observed']['craft']==b['observed'].get('craft'):
        for x in (a,b):x.update(issue='reused-craft',matched=None)
    result['matched']=None if any(x['matched'] is None for x in (a,b)) else all(x['matched'] for x in (a,b))
    return result
