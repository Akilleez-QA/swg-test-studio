"""Public, bounded observations derived only from an authenticated fresh result."""
import re

def text(x, allowed):
    return x if isinstance(x,str) and x in allowed else None

def flag(x):
    return x if type(x) is bool else None

def number(x):
    return x if type(x) is int and -(1<<53)<x<(1<<53) else None

def cut(x):
    return x[:12] if isinstance(x,str) and re.fullmatch('[a-f0-9]{32}|[a-f0-9]{64}',x) else None

def summary(j,doc,known=()):
    r=doc['result']
    o=r.get('observation')
    if type(o) is not dict:o={}
    issue=r.get('issue')
    start,end=number(j.get('started')),number(doc.get('observed'))
    seconds=end-start if None not in (start,end) and end>=start else None
    eventset='ready objects disconnected failed reply loggedOut started step placement population unknown'.split()
    a,b=[text(r.get(k),eventset) for k in ('expected_event','received_event')]
    stop=text(r.get('world_stop'),('phase population actor placement control fish-life 617-index 617-unrelated-page 617-interference 617-scene fish-frame fish-owner fish-bind medic-bind').split())
    if re.fullmatch('617-index-(self|other)-(negative|duplicate|reordered|capacity|unknown)',str(r.get('world_stop'))):
        stop=r['world_stop']
    site=r.get('site')
    if not re.fullmatch(r'(fresh_operator|fresh_exchange|fresh_create|enter616|parity|wire1192|medic404|fish1518|endor1438|dearic1335)\.py:[1-9][0-9]{0,5}',str(site)):site=None
    stage='evidence'
    cause=text(issue,'617-partial 617-binding equipment bank follow marker terminal-arm cast strike-unverified capture-unverified setup-unverified ordinary-read-unverified strike-gate-unverified label-unmeasured burst-unmeasured proc-unmeasured continuity-unmeasured endor-partial endor-incomplete creation-refused-other enter-world-final-deadline enter-world-final-guard'.split())
    match=re.fullmatch('(creation|created-roster|reserve-actor|enter-world|arm-setup|world|observation)-(ValueError|TypeError|KeyError|RuntimeError|TimeoutError|BrokenPipeError|PermissionError|OperationalError|FileNotFoundError|OSError)',str(issue))
    if match:stage,cause=match.groups()
    hold=None
    for value in (r.get('hold'),issue):
        if isinstance(value,str) and '-hold-' in value:
            phase,code=value.split('-hold-',1)
            if phase in ('setup','read','cast','bonus','endor','dearic','wayfar','train','approach'):
                stage=phase
                hold=text(code,known) or 'unknown'
                break
    expected='complete bound observation'
    correction='Retain the first missing receipt and correlate the original signed observation before any scheduling.'
    if a:
        expected=a
        correction='Check the original receiver event order and first fault before dispatch.'
    if stop and stop.startswith('617-index'):
        correction='Isolate origin ambient updates from destination inventory. Keep actor and destination checks and retain the rejected sequence category.'
    if cause=='BrokenPipeError':
        correction='Verify worker module pins and startup handshake before sending frames.'
    if hold:
        expected='authenticated '+stage+' readiness'
        correction='Check the named setup predicate against its measured receipt and correct the fixture.'
    if hold=='m404-points':
        expected='CL40 request, earned points minus allocations must cover 17 ranks'
        correction='Verify stable observed CL40–43, XP, earned points and free balance before training.'
    if hold in ('m404-command','m404-proc-mod'):
        expected='verified learned ranks and measured ability and modifier values'
        correction='Compare the recorded ability and modifier with validated training before routing a gameplay finding.'
    if cause in ('proc-unmeasured','burst-unmeasured','label-unmeasured','continuity-unmeasured'):
        correction='Correlate the original Burst sequence, label and fire attribution. No reroll.'
    sent=flag(o.get('sent'))
    if sent is None and j.get('action') is False and not j.get('events') and j.get('recipe') in ('medic404','fishing617','entertainer367'):
        sent=False
    actual=dict(error=cause,site=site,hold=hold,progress=text(r.get('last_progress'),eventset),
                received=b,receiver=stop,replies=number(r.get('matched_replies')))
    if j.get('recipe')=='fishing617' and type(o.get('condition1572')) is dict:
        d=o['condition1572']
        actual['bait']={'bank_count':number(d.get('bank_count')),
            **{k:text(d.get(k),('None','Good','Worn','Shredded')) for k in ('bank_condition','bound_condition','selection_condition')},
            **{k:flag(d.get(k)) for k in ('bank_event2011','bound_event2011','selection_event2011','event_converted')}}
    if j.get('recipe')=='medic404':
        actual['response']=text(o.get('burst_response'),('accepted','rejected','unknown'))
        for k in ('burst_code','burst_detail','burst_ack_ms','burst_sequence'):
            actual[k]=number(o.get(k))
        m=o.get('m404')
        if type(m) is dict:
            import medic1563
            n=number(m.get('trained'))
            if n is not None and 0<=n<=17:
                data=dict(m,trained=medic1563.RANKS[:n])
                actual['training']=medic1563.read(data,known)
                from accuracy404 import reference404
                actual['nameEvidence']=reference404({'m404':data})
        if hold=='m404-points' or m is not None:
            actual['expectedTraining']=dict(requestedLevel=40,required=17,bonusAtRank4=10,procModifier=5)
        if issue in ('m404-command','m404-command-unknown'):
            stage='post-training'
            expected='Burst available after 17 verified ranks'
            actual['error']=issue
            correction='Compare verified ranks and command readback. Never send an unavailable ability.'
    if not any(v is not None for v in actual.values()):actual['error']='unclassified'
    return dict(ticket=j['id'],attempt=cut(j.get('attempt')),build=cut(j.get('baseline',{}).get('build')),
        generation=cut(j.get('generation')),step=stage,expected=expected,actual=actual,
        authorization=flag(j.get('action')),sent=sent,confirmed=flag(o.get('matched')),
        setup_to_observation_seconds=seconds,owner='Studio / W1',correction=correction,
        uncertainty='Unrecorded values remain unknown. No gameplay defect inferred.')

def authenticated(j,doc,pin):
    if not (pin(doc)==j['expected'] and doc['authorization']==j['authorization_sha']
            and doc['creation']==j.get('birth',{}).get('creation_receipt_sha')
            and all(doc[f]==j[f] for f in ('attempt','events','tester','generation','recipe','id'))
            and doc['result'].get('issue')==j.get('issue')):
        raise ValueError('Unmatched signed observation')
    known=reasons()
    row=summary(j,doc,known)
    row['evidence']=j['expected']
    row['measured']=flag(doc['result'].get('measured'))
    row['exit']={k:flag((j.get('exit') or {}).get(k)) for k in ('ordinary_logout','world_entered','process_ended')}
    return row

def reasons():
    import fresh_exchange as x, host, endor1438
    known=set(x._M404_HOLDS)|set(x._M403_HOLDS)|set(x._REASONS)|set(host.REASONS)|set(endor1438.PUBLIC)
    known.update(('terminal-traffic','terminal-select-target','terminal-select-terrain','cache-residency','wayfar-expired','wayfar-planet'))
    return known
