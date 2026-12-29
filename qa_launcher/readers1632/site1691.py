"""Pre-action only. Studio verifies the candidate lifetime and actual native spawn."""
from math import isfinite
from copy import deepcopy
import re
MOB='mand_bunker_blksun_assassin'
LAIR='yavin4_bounty_hunter_death_watch_quest'
BASE='object/tangible/lair/npc_lair.iff'
AREAS={'northwestern_hard':(-7998,2984,-1520,8000),
       'southeastern_hard':(3524.666667,-6875.333333,8000,-1250)}
def number(n):
    return type(n) in (int,float) and isfinite(n)
def oid(n):
    return type(n) is str and re.fullmatch('[1-9][0-9]{0,18}',n) and 1<int(n)<2**63
def resolve1691(record,verified):
    if verified(record) is not True:
        return dict(ready=False,issues=['original'])
    q=deepcopy(record)
    issues=[]
    for k,v in dict(authoritative=True,scene='yavin4',mob=MOB,dead=False,denied=False,
                    story=False,area='yavin4',outside=True,template=BASE,lair=LAIR,
                    baseArea='yavin4',baseOutside=True,active=True,configured=True).items():
        if type(q.get(k))!=type(v) or q[k]!=v:issues.append(k)
    for k in ('id','base'):
        if not oid(q.get(k)):issues.append(k)
    if q.get('id')==q.get('base'):issues.append('distinct')
    for k in ('x','z','baseX','baseZ'):
        if not number(q.get(k)):issues.append(k)
    if not number(q.get('chance')) or not 0<q['chance']<=100:issues.append('chance')
    hints=None
    if number(q.get('baseX')) and number(q.get('baseZ')):
        hints=[k for k,(x,z,X,Z) in AREAS.items() if x<=q['baseX']<=X and z<=q['baseZ']<=Z]
    return dict(ready=not issues,issues=issues,observed=q,regionHints=hints)
