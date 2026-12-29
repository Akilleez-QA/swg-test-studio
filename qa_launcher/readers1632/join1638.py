"""Pure W5 boundary projection. Studio verifies the original envelopes and their custody."""
from copy import deepcopy
from hashlib import sha256
import json

if __package__:
    from .preview1632 import counts1632
else:
    from preview1632 import counts1632

IDENTITY = ('attempt','generation','actor','session','build')
WINDOW = IDENTITY + ('opened_ms','expires_ms','tester','recipe','beforePhase','beforeReceipt')
PHASE = {'before':'m915-settle','after':'bait70-settle'}


def need(ok, field):
    if not ok:
        raise ValueError(field)


def unique(items):
    record = dict(items)
    need(len(record)==len(items),'duplicate-server-key')
    return record


def checked(envelope, authenticate):
    data = authenticate(envelope)
    need(type(data) is dict and type(data.get('job')) is dict,'unverified-boundary')
    job = data['job']
    need(job.get('tester')=='W5' and job.get('recipe')=='bait607','scope')
    for k in IDENTITY:
        need(type(job.get(k)) is str and 0<len(job[k])<=256,'job.'+k)
    need(all(type(job.get(k)) is int for k in ('opened_ms','expires_ms'))
         and 0<job['opened_ms']<job['expires_ms'],'window')
    return data


def sample(data, label):
    job = data['job']
    prior = label=='before'
    level,rank,bank,total,working = (
        (69,18,967900,7278700,'class_domestics_phase4_novice') if prior else
        (70,19,0,7626600,'class_domestics_phase4_02'))
    row = data.get(label)
    need(type(row) is dict,'peer')
    for k in IDENTITY:
        need(row.get(k)==job[k], 'peer.'+k)
    need(job.get(label+'Phase')==row.get('phase')==PHASE[label],'phase')
    server = data.get('server')
    need(type(server) is dict and type(server.get(label)) is str,'server')
    raw = server[label]
    need(0<len(raw)<=4096 and raw.isascii(),'server-size')
    receipt = sha256(raw.encode('utf-8')).hexdigest()
    need(job.get(label+'Receipt')==row.get('receipt')==receipt,'receipt')
    try:
        s = json.loads(raw,object_pairs_hook=unique)
    except (json.JSONDecodeError,RecursionError) as exc:
        raise ValueError('server-json') from exc
    expected = dict(template='trader_0a',level=level,skills='1'*rank+'0'*(24-rank),
                    working=working,total=total,crafting=bank,bait=not prior,
                    jedi=not prior,sith=not prior)
    need(type(s) is dict and set(s)==set(expected)|{'cap','ledger','observed_ms'},'server-fields')
    for k,v in expected.items():
        need(type(s[k]) is type(v) and s[k]==v,'server.'+k)
    need(type(s['cap']) is int and (1315800 if prior else 0)<=s['cap']<=2147483647,'server.cap')
    need((type(s['ledger']) is int and s['ledger']==bank) or
         (not prior and s['ledger'] is None),'server.ledger')
    t = row.get('observed_ms')
    need(type(t) is int and type(s['observed_ms']) is int and
         job['opened_ms']<=s['observed_ms']<=t<job['expires_ms'],'time')
    need(row.get('template')==s['template'] and type(row.get('level')) is int
         and row['level']==level,'peer.progression')
    need(row.get('complete') is True,'peer.incomplete')
    counts = counts1632(row.get('draftMap'))
    need(counts==([0,0,0] if prior else [1,1,1]),'server-peer-counts:'+str(counts))
    return s, counts


def intermediate(record, *, authenticate):
    """Check the retained 69 evidence only. No acknowledgment or progression."""
    data = checked(record,authenticate)
    need('after' not in data and type(data.get('server')) is dict
         and 'after' not in data['server'] and 'afterReceipt' not in data['job'],'premature-after')
    facts,counts = sample(data,'before')
    return dict(job={k:data['job'][k] for k in WINDOW},
                before=deepcopy(data['before']),beforeFacts=facts,beforeCounts=counts)


def paired(original, final, *, authenticate):
    """Join original 69 to one 70 without trusting a replacement 69 from final."""
    first = intermediate(original,authenticate=authenticate)
    data = checked(final,authenticate)
    job = data['job']
    for k in WINDOW:
        need(first['job'][k]==job.get(k),'changed.'+k)
    need('before' not in data and type(data.get('server')) is dict and
         'before' not in data['server'],'duplicate-before')
    facts,counts = sample(data,'after')
    need(first['before']['observed_ms']<facts['observed_ms'] and
         job['beforeReceipt']!=job['afterReceipt'],'boundary-order')
    first['job'].update(afterReceipt=job['afterReceipt'],afterPhase=job['afterPhase'])
    first.update(after=deepcopy(data['after']),afterFacts=facts,afterCounts=counts)
    return first
