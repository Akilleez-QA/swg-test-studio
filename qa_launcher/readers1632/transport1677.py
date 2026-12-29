"""Resolve authenticated native nesting only. No badge or eligibility verdict."""
from copy import deepcopy
import re

def link1677(record, authenticate):
    out=dict(transport=None,deliveries=[],issue=None)
    def need(ok,field):
        if not ok: raise ValueError(field)
    def pos(x): return type(x) is int and x>0
    def ident(x):
        return type(x) is str and re.fullmatch('[1-9][0-9]{0,18}',x) and 1<int(x)<2**63
    try:
        w=deepcopy(authenticate(record))
    except Exception:
        out['issue']='authentication'
        return out
    stage='binding'
    try:
        g=w['job']
        actor=g['actor']
        c=w['completion']
        need(w['covered'] is True and c['complete'] is True and c['job']==g and
             ident(actor) and ident(g['controller']) and actor!=g['controller'],stage)
        events=c['events']
        def mine(phase):
            return [e for e in events if e['phase']==phase and e.get('player')==actor]
        stage='enqueue'
        a,b=mine('send'),mine('sent')
        need(len(a)==len(b)==1 and b[0]['accepted'] is True,stage)
        send,sent=a[0]['ordinal'],b[0]['ordinal']
        need(pos(send) and pos(sent) and send<sent,stage)
        stage='native-coverage'
        rows=w['native']
        need(type(rows) is list and [r['phase'] for r in rows]==['enqueue','enter','leave'],stage)
        q,start,end=rows
        mid=q['messageId']
        need(ident(mid),'message-id')
        for r in rows:
            need(r['messageId']==mid and r['player']==actor and r['job']==g and pos(r['ordinal']),
                 'message-identity')
        need(send<q['ordinal']<sent and q['sendOrdinal']==send and q['sentOrdinal']==sent
             and q['controller']==g['controller'] and q['nested'] is True,'sender-stack')
        stage='handler-coverage'
        handlers=w['handlers']
        need(type(handlers) is list and len(handlers)==1,stage)
        h=handlers[0]
        need(h['job']==g and h['actor']==actor and h['authoritative'] is True and
             h['handler']=='creditCompletedCityRaid' and h['badge']=='eow_neutral_1' and
             type(h['accepted']) is bool and pos(h['ordinal']),stage)
        stage='receiver-stack'
        need(h['nested'] is True and h['enterOrdinal']==start['ordinal'] and h['leaveOrdinal']==end['ordinal']
             and sent<start['ordinal']<h['ordinal']<end['ordinal'] and
             start['context']==end['context']==h['context'] and type(h['context']) is str and
             h['context'].strip() and not any(k in h for k in ('link','sendOrdinal')),stage)
        out['transport']=dict(job=g,player=actor,sendOrdinal=send,sentOrdinal=sent,link=mid)
        out['deliveries']=[dict(h,sendOrdinal=send,link=mid)]
    except (TypeError,KeyError,ValueError,AttributeError) as exc:
        out['issue']=str(exc) if isinstance(exc,ValueError) else stage
    return out
