"""Pure SWG-749/720 host evidence. No station operations, clocks or draws."""
import re
from math import isfinite
if __package__:
    from .read1561 import K,A,M,assess
else:
    from read1561 import K,A,M,assess

COLORS='478a9d7419ab106283678749a36a8346e5d3e090cef79324645b9f530cbd7690'
MISSING=object()

def integer(x):
    return type(x) is int and -(2**31)<=x<2**31

def pin(x,n=64):
    return type(x) is str and len(x)==n and re.fullmatch('[0-9a-f]+',x) and int(x,16)>0

def project1632(record, *, authenticate):
    """Loader binds original ordered records, source pins, actual class deltas,
    same station, actor and DNA lives, trusted reads and ordinary timer checks.
    No output authorizes a commit, reroll or game verdict.
    """
    d=authenticate(record)
    if type(d) is not dict:
        raise ValueError('unverified-chain')
    for k,n in [('attempt',32),('build',64),('evidence',64)]:
        if not pin(d.get(k),n):
            raise ValueError(k)
    elapsed=d.get('elapsed_ms')
    if elapsed is not None and (type(elapsed) is not int or not 0<=elapsed<2**53):
        raise ValueError('elapsed_ms')
    if d.get('action') is not None and type(d['action']) is not bool:
        raise ValueError('action')
    result={k:d.get(k) for k in ('attempt','build','evidence','action','elapsed_ms')}
    result.update(tickets=['SWG-749','SWG-720'],sessions=[],firstGain=None,
                  firstSaved=None,acklaySaved=None,eligible=None,success=None,
                  finalSaved=None,first=None)
    idx=0
    def gap(field,want,seen,fix='recover this original field and its session binding',owner='Studio/W4'):
        state='absent' if seen is MISSING else 'unknown' if seen is None else 'observed'
        if not (type(seen) is bool or integer(seen) or (type(seen) is float and isfinite(seen)) or
                (type(seen) is str and seen in (K,A,M))):
            seen=None if state!='observed' else 'different'
        result['first']=dict(session=idx,field=field,expected=want,observed=seen,state=state,
                             owner=owner,correction=fix)
        return result
    if d.get('colors')!=COLORS:
        return gap('colors','A1468 effective table',d.get('colors',MISSING))
    for k in ('incubator','base_incubator','routes'):
        if not pin(d.get(k)):return gap(k,'effective build digest',d.get(k,MISSING))
    result['pins']={k:d[k] for k in ('incubator','base_incubator','routes','colors')}
    for k,v in [('ordinary',True),('converted',False),('forced',False),('bypass',False)]:
        if d.get(k) is not v:return gap(k,v,d.get(k,MISSING),'validate the original unmodified nonconverted chain','Studio/W1')
    rows=d.get('sessions')
    if type(rows) is not list or len(rows)>3:
        return gap('sessions','one ordered chain, maximum three',rows)
    if not rows or d.get('action') is not True:
        return gap('action','authenticated ordinary commit',d.get('action',MISSING),
                   'bind the existing approved actor and station to the original commit evidence','Studio/W1')
    previous=None
    traces=[]
    for idx in range(1,4):
        if len(rows)<idx:
            return gap('session','original session evidence',MISSING,
                       'retain the same checkpoint and obtain the missing original session only when eligible','Studio/W1')
        row=rows[idx-1]
        if type(row) is not dict:return gap('session','ordered observation',row)
        for key in ('attempt','build','actor','station','lifetime'):
            if not d.get(key) or row.get(key)!=d[key]:
                return gap(key+'Match',True,False,'reconcile original attempt, actor, station and DNA lifetime','Studio/W1')
        stamp=row.get('commitTime')
        if not integer(stamp) or stamp<0:return gap('commitTime','server game time',row.get('commitTime',MISSING))
        t=row.get('trace')
        if type(t) is not dict:return gap('trace','Trace1561 snapshot',row.get('trace',MISSING))
        if type(t.get('session')) is not int or t['session']!=idx:
            return gap('session',idx,t.get('session',MISSING))
        if previous is not None:
            if stamp<previous['nextTime'] or stamp<rows[idx-2]['commitTime']:
                return gap('commitTime','at or after actual NEXT_SESSION',stamp)
            # A1468 ordinary session > 1 reads the hash from the station, not DNA.
            for k,v in [('inputHash',previous['writtenHash']),('input',previous['output'])]:
                if type(t.get(k)) is not type(v) or t[k]!=v:return gap(k,v,t.get(k,MISSING))
            for k,v in [('lastBefore',idx-1),('nextBefore',previous['nextTime'])]:
                if not integer(row.get(k)) or row[k]!=v:return gap(k,v,row.get(k,MISSING))
            result['firstSaved' if idx==2 else 'acklaySaved']=True
        if not integer(t.get('inputHash')):return gap('inputHash','measured hash',t.get('inputHash',MISSING))
        for k,v in [('input',A if idx==3 else K),('converted',False),('colorRow',182 if idx==3 else 63),
                    ('one',5),('two',4),('three',5),('c1',5),('c2',4),('c3',5),('matched',3)]:
            if type(t.get(k)) is not type(v) or t[k]!=v:return gap(k,v,t.get(k,MISSING))
        s=dict(session=idx,commitTime=stamp,input=t['input'],colors=[t[k] for k in ('one','two','three')],
               matched=t['matched'],eligible=None,roll=None,threshold=None,success=None)
        result['sessions'].append(s)
        if type(t.get('eligible')) is bool:
            s['eligible']=t['eligible']
            if idx==3:result['eligible']=s['eligible']
        for k in ('eligible','applied'):
            if t.get(k) is not True:return gap(k,True,t.get(k,MISSING),'retain the measured predicate and compare its ordinary application')
        for k in ('roll','threshold'):
            v=t.get(k)
            if not integer(v) or (k=='roll' and not 1<=v<=100):
                return gap(k,'1..100' if k=='roll' else 'measured threshold',t.get(k,MISSING))
            s[k]=v
        # P20 normal cap and multiplier. A higher threshold is inconsistent
        # with the bound source even when a producer claims no override.
        if s['threshold']>90 or s['threshold']%5:
            return gap('threshold','ordinary capped value times five',s['threshold'])
        win=s['roll']<=s['threshold']
        s['success']=win
        if idx==3:result['success']=win
        if not win and idx<3:
            return gap('prerequisite roll','<= '+str(s['threshold']),s['roll'],
                       'preserve this ordinary miss and leave later checkpoints unresolved without another draw','W1')
        if win:
            for k,v in [('previous',idx-1),('routeRow',63)]:
                if not integer(t.get(k)) or t[k]!=v:return gap(k,v,t.get(k,MISSING))
        if idx==1:
            if not integer(t.get('statIndex')) or not 0<=t['statIndex']<12:
                return gap('statIndex','0..11',t.get('statIndex',MISSING))
            for k in ('before','after'):
                if type(t.get(k)) not in (int,float) or abs(t[k])>3.403e38 or not isfinite(t[k]):
                    return gap(k,'measured stat',t.get(k,MISSING))
            if t['after']<=t['before']:return gap('stat.after','greater than '+str(t['before']),t['after'])
            result['firstGain']=dict(index=t['statIndex'],before=t['before'],after=t['after'])
        if (idx==1 or not win) and t.get('outputHash')!=t['inputHash']:
            return gap('outputHash',t['inputHash'],t.get('outputHash',MISSING))
        if not integer(t.get('saveRow')) or t['saveRow']!=63:return gap('saveRow',63,t.get('saveRow',MISSING))
        traces.append(t)
        check=assess(traces,verify=lambda x:x is traces)
        if 'step' in check:
            if check.get('session')==idx:
                return gap(check['step'],check['expected'],t.get(check['step'],MISSING))
            if idx==3 or check.get('session')!=idx+1 or check['step']!='session':
                return gap('trace-order','verified prefix',None)
        if not integer(t.get('outputHash')):
            return gap('outputHash','signed template hash',t.get('outputHash',MISSING))
        if not integer(t.get('nextTime')) or t['nextTime']<=0:return gap('nextTime','positive game time',t.get('nextTime',MISSING))
        s.update(submitted=t['output'],last=t['last'],nextTime=t['nextTime'])
        previous=t
    final=d.get('final')
    if type(final) is not dict:
        return gap('final','independent saved readback',d.get('final',MISSING),
                   'retain eligibility and the draw separately, recover the same station final readback')
    for k,v in [('template',check['submitted']),('hash',check['submittedHash']),('last',previous['last'])]:
        if type(final.get(k)) is not type(v) or final[k]!=v:return gap('final.'+k,v,final.get(k,MISSING))
    result['finalSaved']=final['template']
    return result
