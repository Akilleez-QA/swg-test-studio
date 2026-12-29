"""Ordered two-party trade preflight and commit reader. Only Studio-authenticated, ordered consumeOnce records.
No authentication, signing, writes, transport or authority. See W1-A1574-W11.md.
"""
from copy import deepcopy
from hashlib import sha256
import json
import re

def need(ok):
    if not ok:
        raise ValueError("gift-order")

def pin(s,n=64):
    return type(s) is str and len(s)==n and re.fullmatch("[0-9a-f]+",s) and int(s,16)>0

def ident(s):
    return type(s) is str and re.fullmatch("[1-9][0-9]{0,18}",s) and 1<int(s)<2**63

def unique(pairs):
    d=dict(pairs)
    need(len(d)==len(pairs))
    return d

def fingerprint(value):
    return sha256(json.dumps(value,sort_keys=True,separators=(",",":"),allow_nan=False).encode()).hexdigest()

class _Boundary(Exception):
    pass

def check_order(authority,grant,records,*,pending=None):
    """Check committed records and optionally one proposed next request before reservation.
    Caller must authenticate the ledger and both original lifetimes independently.
    """
    try:
        need(pin(authority) and len(records)<=37 and (len(records)<37 or pending is None))
        _walk(authority,grant,records,pending)
        need(len(records)==37)
    except _Boundary:
        pass
    except (KeyError,IndexError,AttributeError,TypeError,OverflowError,RecursionError) as exc:
        raise ValueError("gift-shape") from exc
    return True

KEYS = ('item_event_halloween_bat_pheromone_01_01',
        'item_event_halloween_spider_pheromone_01_01',
        'item_event_halloween_trick_device_02_01')
SAVE = {35:'checkpoint-transfer',37:'seal-outcome'}
OBSERVED = dict(stage='observed', transfer=True, duplicate=True)

def same(x,y):
    need(fingerprint(x)==fingerprint(y))

def tick(n,lo,hi):
    need(type(n) is int and lo<=n<=hi<2**53)
    return n

def _walk(authority,g,records,pending):
    a,b=g['a'],g['b']
    start,end=g['openedAt'],g['expiresAt']
    tick(start,0,2**53-1);tick(end,start+1,2**53-1)
    for lane in (a,b):
        need(all(lane[k] is True for k in ('ordinary','fresh','approved')))
        need(pin(lane['session'],32) and lane['session']!=g['attempt'])
        need(pin(lane['requestSha']) and pin(lane['birthSha']) and lane['birthSha']!=authority)
    need(a['session']!=b['session'] and a['requestSha']!=b['requestSha'])
    prior=[]
    def operation(kind,args):
        index=len(prior)+1
        key=f"{g['attempt']}/{index}/{kind}"
        request=dict(key=key,grant=g,kind=kind,args=args)
        if index>len(records):
            if pending is not None:
                same(pending,request)
            raise _Boundary
        rec=records[index-1]
        same(rec['request'],request)
        stamp=tick(rec['reservation']['at'],prior[-1]['at'] if prior else start,end-1)
        same(rec['reservation'],dict(key=key,request=fingerprint(request),prior=fingerprint(prior),
                                     at=stamp,authority=authority))
        prior.append(rec['reservation'])
        reply=rec['reply']
        need(type(reply) is dict and reply['key']==key)
        if index in SAVE:same(reply,dict(key=key,saved=True))
        return reply

    def next_record(idx):
        if idx<len(records):
            return records[idx]['request']
        if pending is None:
            raise _Boundary
        return pending

    setup=operation('setup-used',{})
    need(setup['bothCurrent'] is True and setup['give']==a['requestSha'] and setup['receive']==b['requestSha'])
    prefix='|'.join(['T1198',g['attempt'],g['generation'],setup['give'],setup['receive']])+'|'
    pair=operation('pair-arm',dict(roles=['a','b'],text=prefix+'supply'))
    need(pair['usedA']==pair['usedB']==prefix+'supply')
    ids=pair['give']['units']
    allids=[a['actor'],a['bag'],b['actor'],b['bag'],*ids]
    need(type(ids) is list and len(set(allids))==len(allids)==7 and all(map(ident,allids)))
    def row(x,who,phase,lo,**extra):
        at=tick(x['observed_ms'],lo,end-1)
        expected=dict(status='ready',actor=who['actor'],recipe=who['recipe'],attempt=g['attempt'],
                      generation=g['generation'],nonce=who['session'],request_sha=who['requestSha'],
                      observed_ms=at,phase=phase,to=b['bag'],**{'from':a['bag']},**extra)
        if phase!='baseline':expected.update(giver=a['actor'],receiver=b['actor'],units=ids)
        same(x,expected)
        return at
    def snapshot(x,lo):
        need(x['attempt']==g['attempt'] and x['complete'] is True and
             x['sender']==a['bag'] and x['recipient']==b['bag'])
        return tick(x['at'],lo,end-1)
    base=pair['base']; baseline=pair['baseline']; issued=pair['inventory']
    for k,n in [('freeA',3),('freeB',4)]:
        tick(base[k],n,2**53-1);same(baseline[k],base[k])
    need(baseline['a']==baseline['b']==[])
    at=row(base,a,'baseline',start,a=[],b=[],freeA=base['freeA'],freeB=base['freeB'])
    need(snapshot(baseline,start)==at)
    hashes=[]
    for k,who,name in [('rawA',a,'give'),('rawB',b,'receive')]:
        raw=pair[k]
        need(type(raw) is str and 0<len(raw)<=2048 and raw.isascii() and raw.isprintable())
        same(json.loads(raw,object_pairs_hook=unique),pair[name])
        hashes.append(sha256(raw.encode('ascii')).hexdigest())
        at=row(pair[name],who,'issued',at)
    at=snapshot(issued,at)
    need(issued['normalStatic'] is True and issued['b']==[] and len(issued['a'])==3)
    for i,item in enumerate(issued['a']):
        need(item['id']==ids[i] and item['key']==KEYS[i] and item['parent']==a['bag']
             and item['arrangement']==-1 and item['present'] is True and item['ready'] is True)
        if i<2:same(item['charges'],1)
        else:need(item['unique'] is True and item['temporary'] is True)
    moved=[dict(item,parent=b['bag']) for item in issued['a']]
    events=[]
    # W8 stock tradeFlow barriers permit either arrival order across roles.
    barriers=['a:!request','b:requested','b:!join','a:begin b:begin','a:custody b:custody',
              *(['a:!offer','b:offer']*3),'a:!accept','b:accept','b:!accept',
              'a:accept,verification b:verification','a:custody b:custody','a:!verify',
              'b:verify','a:custody b:custody','b:!verify','a:verify,complete b:complete']
    for barrier in barriers:
        pending_roles={p[0]:p[2:].split(',') for p in barrier.split()}
        while pending_roles:
            step=len(events)+1
            if step+1==len(records):
                dispatch=[(role,seq[0][1:]) for role,seq in pending_roles.items() if seq[0].startswith('!')]
                if dispatch:
                    need(len(pending_roles)==len(dispatch)==1)
                    role,action=dispatch[0]
                    args=dict(step=step,role=role,actor=g[role]['actor'],
                              target=g['b' if role=='a' else 'a']['actor'],action=action)
                    if action=='offer':
                        args['item']=ids[(step-8)//2]
                    operation('dispatch',args)
                else:
                    operation('observe',dict(step=step))
            e=records[step+1]['reply']['event']
            role=e['role']; other='b' if role=='a' else 'a'
            kind=pending_roles[role].pop(0)
            if not pending_roles[role]:del pending_roles[role]
            at=tick(e['at'],at,end-1)
            expected=dict(attempt=g['attempt'],step=step,at=at,role=role,kind=kind)
            who,target=g[role]['actor'],g[other]['actor']
            if kind.startswith('!'):
                args=dict(step=step,role=role,actor=who,target=target,action=kind[1:])
                expected.update(kind='sent',action=kind[1:])
                if kind=='!offer':args['item']=expected['item']=ids[(step-8)//2]
                reply=operation('dispatch',args)
                need(reply['money'] is False and reply['stockEnabled'] is True
                     and reply['sender']==who and reply['target']==target)
            else:
                operation('observe',dict(step=step))
                if kind=='offer':expected.update(item=ids[(step-9)//2])
                if kind in ('requested','begin','custody'):expected.update(partner=target)
                if kind in ('requested','custody'):expected.update(actor=who)
                if kind=='custody':expected.update(held=True,items=ids if role=='a' else [])
            same(e,expected)
            events.append(e)
    peer=operation('peer',{})['view']
    at=tick(peer['at'],at,end-1)
    need(peer['bothOut'] is True and peer['departed']==ids==peer['directB'])
    same(peer['rows'],moved)
    frozen={k:g[k] for k in ('ticket','attempt','generation','build','openedAt','expiresAt','a','b')}
    frozen.update(w4={k:pair[k] for k in ('base','give','receive')},baseline=baseline,issued=issued,
                  events=events,peer=peer,now=tick(next_record(32)['args']['transcript']['now'],at,end-1))
    blob=operation('seal',dict(transcript=frozen))['bytes']
    need(type(blob) is bytes and blob)
    same(json.loads(blob.decode('utf8'),object_pairs_hook=unique),frozen)
    proof=sha256(blob).hexdigest()
    text=prefix+'|'.join(hashes+[proof])
    cast=operation('cast-arm',dict(role='b',proof=proof,text=text))
    need(cast['onlyReceiver'] is True and cast['used']==text)
    got=cast['inventory']
    at=row(cast['row'],b,'received',at,proof=proof)
    need(snapshot(got,at)==at and got['a']==[] and got['departed']==ids==got['directB'])
    same(got['b'],moved)
    operation('checkpoint-transfer',dict(proof=proof,receipt=got,row=cast['row']))

    later=operation('read-refusal',dict(role='b',proof=proof))
    at=row(later['row'],b,'refused',at,proof=proof,denial='unique-denied-null-three-originals')
    c=later['challenge']
    need(snapshot(c,at)==at and c['a']==[] and c['targetBag']==b['bag'] and c['key']==KEYS[2]
         and c['heldThroughout']==ids[2] and all(c[k] is True for k in
             ('normalStatic','spaceAvailable','ordinary','explicitDuplicateRefusal')))
    same(c['attempts'],1);same(c['b'],moved)
    final=deepcopy(frozen)
    final['w4'].update(received=cast['row'],refused=later['row'])
    final.update(transcriptSha=proof,received=got,challenge=c,
                 now=tick(next_record(36)['args']['transcript']['now'],max(at,frozen['now']),end-1))
    operation('seal-outcome',dict(proof=proof,transcript=final))
    return proof
