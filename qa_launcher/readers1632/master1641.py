"""Pure master evidence only. Inputs remain private. No reward or inventory conclusion."""
from math import isfinite
import re

def _count(v):
    return type(v) is int and 0 <= v < 2**31

def _number(v):
    return _count(v) or (type(v) is float and isfinite(v))

def _id(v):
    return type(v) is str and re.fullmatch('[1-9][0-9]{0,18}',v) and 1 < int(v) < 2**63

def observe1641(record, *, authenticate):
    """Studio verifies original ordered master records and matching live catch,
    actor, pair, generation and fish lifetimes. No name- or time-based join."""
    d=authenticate(record)
    if type(d) is not dict:raise ValueError('unverified-original')
    for key,n in [('attempt',32),('build',64),('evidence',64)]:
        value=d.get(key)
        if type(value) is not str or len(value)!=n or not re.fullmatch('[0-9a-f]+',value) or not int(value,16):
            raise ValueError(key)
    if d.get('action') is not None and type(d['action']) is not bool:raise ValueError('action')
    if d.get('elapsed_ms') is not None and not _count(d['elapsed_ms']):raise ValueError('elapsed_ms')
    out={k:d.get(k) for k in ('attempt','build','evidence','action','elapsed_ms')}
    out.update(tickets=['SWG-618','SWG-660','SWG-619'],masterRows=[],reservations=[],bothAnglers=False,first=None)
    ordinal=0
    def gap(field,expected,actual=None,fix='recover the same master observation at this ordinal and reconcile the original real-catch binding'):
        out['first']=dict(ordinal=ordinal,field=field,expected=expected,observed=actual,
                          owner='Studio/W4',correction=fix)
        return out
    actors=d.get('actors')
    if not (type(actors) is list and len(actors)==2 and all(map(_id,actors)) and actors[0]!=actors[1]
            and _id(d.get('master')) and type(d.get('galaxy')) is str and d['galaxy']):
        return gap('scope','two bound anglers and one master')
    if d.get('normalLimits') is not True or d.get('action') is not True:
        return gap('ordinary','actual ordinary catch and normal limits')
    rows=d.get('rows')
    if not isinstance(rows,list) or not rows:return gap('rows','ordered original master evidence')
    previous=None
    seen=set()
    participants=set()
    for ordinal,event in enumerate(rows,1):
        if type(event) is not dict:return gap('event','original catch')
        t=event.get('trace')
        if type(t) is not dict:return gap('trace','Master1641')
        if event.get('real') is not True or event.get('continuous') is not True:
            return gap('continuity','real pair and uninterrupted master interval')
        if not (event.get('actor') in actors and _id(event.get('fish')) and event['fish'] not in seen
                and type(event.get('pair')) is str and event['pair'] and _count(event.get('caughtAt'))):
            return gap('catch','unique authenticated actual fish')
        for k,v in [('master',d['master']),('registeredMaster',d['master']),('galaxy',d['galaxy']),
                    ('requestGalaxy',d['galaxy']),*((k,event[k]) for k in ('actor','fish','pair','caughtAt'))]:
            if type(t.get(k)) is not type(v) or t[k]!=v:return gap(k+'Match',True,False if t.get(k) is not None else None)
        seen.add(event['fish'])
        for k,want in [('legacy',False),('enabled',True)]:
            if t.get(k) is not want:return gap(k,want,t.get(k) if type(t.get(k)) is bool else None)
        prior=t.get('prior')
        if not _count(prior) or type(t.get('priorStored')) is not bool:
            return gap('prior','actual master read and presence')
        if not t['priorStored'] and (prior!=0 or previous is not None):
            return gap('priorStored','stored counter or initial zero',False)
        if previous is not None and previous!=prior:return gap('prior',previous,prior)
        for k in ('base','chance','draw'):
            if not _number(t.get(k)):return gap(k,'finite measured number')
        if type(t.get('configured')) is not bool:return gap('configured','measured setting presence')
        if not t['configured'] and t['base']!=0.005:return gap('base',0.005,t['base'])
        chance=min(1.0,t['base']*(1+min(prior,500)/500)*1.25)
        if t['chance']!=chance:return gap('chance',chance,t['chance'])
        if not 0<=t['draw']<1:return gap('draw','[0,1)',t['draw'])
        rolled=t['draw']<chance
        if t.get('rolled') is not rolled:return gap('rolled',rolled,t.get('rolled') if type(t.get('rolled')) is bool else None)
        fact={k:t[k] for k in ('prior','priorStored','configured','base','chance','draw','rolled')}
        fact.update(ordinal=ordinal,settled=None,reserved=None)
        out['masterRows'].append(fact)
        allowed=False
        if rolled:
            if t.get('overrideLimit') is not False:return gap('overrideLimit',False)
            for k in ('pairBefore','totalBefore'):
                if not _count(t.get(k)):return gap(k,'measured prior reservation counter')
            if t['pairBefore']==0:
                if not _count(t.get('limit')) or t['limit']==0:return gap('limit','measured positive limit')
                allowed=t['totalBefore']<t['limit']
        if t.get('claimed') is not allowed:
            return gap('claimed',allowed,t.get('claimed') if type(t.get('claimed')) is bool else None)
        want=0 if allowed else prior+int(prior<500)
        if not _count(t.get('settled')) or t['settled']!=want:
            return gap('settled',want,t.get('settled') if _count(t.get('settled')) else None)
        previous=fact['settled']=t['settled']
        if allowed:
            for k,want in [('pairAfter',1),('totalAfter',t['totalBefore']+1)]:
                if not _count(t.get(k)) or t[k]!=want:return gap(k,want,t.get(k) if _count(t.get(k)) else None)
            if not _count(t.get('index')):return gap('index','actual leaderboard index')
            for k,want in [('reservedActor',event['actor']),('reservedFish',event['fish']),('storedHolder',event['actor'])]:
                if t.get(k)!=want:return gap(k+'Match',True,False if t.get(k) is not None else None)
            out['reservations'].append(ordinal)
        fact['reserved']=allowed
        participants.add(event['actor'])
        out['bothAnglers']=len(participants)==2
    if not out['bothAnglers']:return gap('bothAnglers',True,False,'retain the measured prefix and identify the other original angler observation')
    if not out['reservations']:
        return gap('reservation','observed ordinary claim',False,'keep ordinary misses or limit refusals as observed and leave the reset unresolved without a reroll')
    return out
