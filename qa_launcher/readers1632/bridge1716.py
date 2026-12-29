"""Read-only join to the existing Studio QA sink. Never creates admission or sends."""
from math import isfinite
from swift1711 import NAMES, timing
def require(ok, field, expected, actual):
    if not ok:
        raise ValueError(dict(field=field,expected=expected,actual=actual))

def number(x):
    return type(x) in (float,int) and isfinite(x) and x>=0

def execution(gate, trace):
    """Both inputs already authenticated independently. Native rows carry original dispatch identity."""
    require(trace['gate']==gate and trace['complete'] is True and trace['exclusive'] is True
            and trace['authorityVerified'] is True,'original slice','authenticated complete exact gate',False)
    seq=gate['sequence']
    require(type(seq) is int and 0x40000000<seq<0x80000000 and gate['command'] in NAMES
            and gate['medic']!=gate['ally'] and gate['phase'] in ('initial','reuse'),
            'W9 sequence','normal-priority selected command',seq)
    require(all(type(gate[k]) is str and gate[k].strip() for k in
            ('attempt','build','generation','session','allySession','medic','ally','cast'))
            and all(type(gate[k]) is int and gate[k]>0 for k in ('medicLife','allyLife'))
            and all(type(trace[k]) is str and trace[k].strip() for k in ('authority','lifetime','frameId')),
            'binding','complete lifetimes',False)
    rows=trace['events']
    phases=[r['phase'] for r in rows]
    if 'failed' in phases:
        require(False,'combatStandardAction',True,False)
    if 'rolled' not in phases:
        require(False,'Swift Heal roll','observed once',phases)
    order=['enqueue','execute','action','chance','rolled']+(['reset'] if 'reset' in phases else [])+['success','commit']
    require(phases==order,'ordered callback phases',order,phases)
    x={r['phase']:r for r in rows}
    en,ex,ok,cm=[x[k] for k in ('enqueue','execute','success','commit')]
    for r in rows:
        require(r['actor']==gate['medic'] and type(r['sequence']) is int and r['sequence']==seq
                and r['authority']==trace['authority'] and r['lifetime']==trace['lifetime']
                and r['frameId']==trace['frameId'],'same admitted sequence/frame',True,False)
    for r in (en,ex,ok,cm):
        require(r['target']==gate['ally'] and r['command']==gate['command'] and number(r['clock'])
                and all(type(r[k]) is int and 0<=r[k]<=0xffffffff and r[k]==en[k] for k in ('group','secondaryGroup')),
                'native identity and groups','same command, target, groups and clock',r['phase'])
    require(all(number(v) for v in [ex['frame'],ex['end'],cm['frame']])
            and en['clock']<=ex['clock']<=ok['clock']<=cm['clock']
            and ex['frame']<=ex['clock'] and ex['frame']<=ex['end']<=cm['frame']<=cm['clock'],
            'timing','ordered dispatch through actual exit',False)
    for k in ('action','reset'):
        if k in x:
            require(x[k]['command']==gate['command'] and x[k]['actual']==gate['ally'],
                    'actual recipient',gate['ally'],x[k]['actual'])
    bonus,roll=x['chance']['bonus'],x['rolled']['roll']
    require(type(bonus) is int and bonus>0 and type(x['rolled']['bonus']) is int and x['rolled']['bonus']==bonus
            and type(roll) is int and 1<=roll<=99,'proc inputs','positive bonus and roll 1..99',[bonus,roll])
    def ready(k):
        v=cm[k]
        if k=='secondary' and en['secondaryGroup']==0xffffffff and v is None:
            return None
        require(type(v) is list and len(v)==2 and all(map(number,v)) and v[0]==cm['frame'] and v[1]>=v[0],
                k,'actual committed interval',v)
        return v[1]
    return dict(actor=gate['medic'],target=gate['ally'],actual=x['action']['actual'],action=True,
        command=gate['command'],sequence=seq,attempt=gate['attempt'],authorityVerified=True,complete=True,
        authority=trace['authority'],lifetime=trace['lifetime'],frameId=trace['frameId'],
        enqueue=en['clock'],execute=ex['clock'],success=ok['clock'],commit=cm['clock'],
        frame=ex['frame'],end=ex['end'],commitFrame=cm['frame'],ready=ready('primary'),ready2=ready('secondary'),
        group=en['group'],secondaryGroup=en['secondaryGroup'],bonus=bonus,roll=roll,reset='reset' in x)

def outcome(row):
    qualified=row['bonus']+row['roll']>99
    proc=row['reset'] if qualified==row['reset'] else None
    return dict(proc=proc,expectedProc=True,actualReset=row['reset'],rollQualified=qualified,
                bonus=row['bonus'],roll=row['roll'],expectedExecution=.25,
                scheduled=row['end']-row['frame'],observed=row['commitFrame']-row['frame'],
                expectedWait=None if proc is None else 0 if proc else 2 if 'ampule' in row['command'] else 8,
                actualWait=row['ready']-row['commitFrame'],
                issue=None if proc else 'roll/reset disagree' if proc is None else 'ordinary cast, Swift Heal did not proc')
