"""Bind one original pre-action observation. No authorization or command."""
from copy import deepcopy
import math,re
TRUE='ordinaryMedic ordinaryAlly sameScene learned help validMedic validAlly validPair friend los reverseLos inRange commandRange guardRange ready'.split()
FALSE='vehicle attack reverseAttack duel'.split()
def oid(v):
    return type(v) is str and re.fullmatch('[1-9][0-9]{0,18}',v) and 1<int(v)<2**63
def ally1711(job,record,verified):
    if verified(job,record) is not True:
        return dict(ready=False,first='original')
    r=deepcopy(record)
    def result(field):
        return dict(ready=field is None,first=field,observed=r)
    if not isinstance(r,dict) or r.get('job')!=job or not isinstance(job,dict):return result('job')
    for key in ('attempt','generation','build','medicLife','allyLife','session','allySession','cast'):
        if not job.get(key):return result(key)
    if job['session']==job['allySession'] or job.get('phase') not in ('initial','reuse'):return result('phase')
    q=r.get('data')
    if type(q)!=dict:return result('data')
    for key in ('medic','ally','command','phase'):
        if not job.get(key) or q.get(key)!=job[key]:return result(key)
    if not oid(q['medic']) or not oid(q['ally']) or q['medic']==q['ally']:return result('pair')
    if type(q['command'])!=str or not re.fullmatch('me_bacta_(ampule_[1-6]|grenade_[1-5])',q['command']):return result('command')
    if 'first' not in q or q['first'] is not None:return result(q.get('first') or 'first')
    guard='me_bacta_bomb_5' if q['command']=='me_bacta_grenade_5' else q['command']
    if q.get('rangeKey')!=guard:return result('rangeKey')
    for k in FALSE+TRUE:
        if q.get(k) is not (k in TRUE):return result(k)
    if not oid(q.get('weapon')):return result('weapon')
    d=q.get('distance')
    if type(d) not in (int,float) or not math.isfinite(d) or d<=0:return result('distance')
    for k in ('health','maxHealth','healableMax'):
        if type(q.get(k))!=int:return result(k)
    hp,limit=q['health'],min(q['maxHealth'],q['healableMax'])
    if not 0<hp<=limit:return result('health')
    if q.get('injured') is not (hp<limit) or type(q.get('damaged'))!=bool:return result('injury')
    if job['phase']=='initial' and not (q['injured'] and q['damaged']):return result('injury')
    return result(None)
