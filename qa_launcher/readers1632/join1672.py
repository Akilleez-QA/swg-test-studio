"""Private single-subject join. Studio authenticates cuts and links, W10 validates completion."""
from copy import deepcopy
import re

REVISION = '820c2ed861ed053c97fb24ce6698f00d38070c16'
SLOTS = (22667, 22677, 22686)
KEYS = ('eow_rebel_2', 'eow_imperial_2', 'eow_neutral_1')
SIDES = {'@faction/faction_names:imperial': 0, '@faction/faction_names:rebel': 1}

def pos(n):
    return type(n) is int and n > 0

def text(x):
    return type(x) is str and bool(x.strip())

def oid(x):
    return text(x) and re.fullmatch('[1-9][0-9]{0,18}',x) and 1 < int(x) < 2**63

def join1672(record, authenticate):
    result = dict(slots={}, participation=None, defender=None, delivery=None,
                  issues=[], differences=[], issue=None)
    def hold(field):
        if not result['issue']:
            result['issue']=field
        result['issues'].append(field)
    def require(condition, field):
        if not condition:
            raise ValueError(field)
    def word(phase, bits):
        for slot,bit in zip(SLOTS,bits):
            result['slots'].setdefault(slot, {})[phase]=None if bit=='?' else int(bit)
            if bit=='?':
                hold(phase+'-'+str(slot))
    def expected(index,eligible):
        row=result['slots'][SLOTS[index]]
        row['eligible']=eligible
        if eligible is None or row.get('before') is None:
            return
        value=int(eligible or row['before'])
        row['expected']=value
        if row.get('after') is not None and value!=row['after']:
            result['differences'].append(dict(slot=SLOTS[index],expected=value,actual=row['after']))
    try:
        data=deepcopy(authenticate(record))
    except Exception:
        hold('authentication')
        return result
    stage='binding'
    try:
        job=data['job']
        actor=job['actor']
        require(job['revision']==REVISION and oid(actor) and oid(job['controller']) and
                actor!=job['controller'] and all(text(job[k]) for k in
                ('attempt','generation','build','raid','session','actorLife','controllerLife')),stage)
        stage='before'
        a=data['before']
        require(a['job']==job and pos(a['ordinal']) and re.fullmatch('[01?]{3}',a['bits']),stage)
        word('before',a['bits'])
        z=data.get('after')
        if not (z and z.get('job')==job and pos(z.get('ordinal')) and z['ordinal']>a['ordinal']
                and isinstance(z.get('bits'),str) and re.fullmatch(a['bits'].replace('?','\\?')+'>[01?]{3}',z['bits'])):
            hold('after')
            z=None
        else:
            word('after',z['bits'][4:])
        stage='completion'
        # Only the authenticated W10 final slice. Do not pick a convenient final in a log.
        c=data['completion']
        require(c['job']==job,'completion-binding')
        require(c['complete'] is True,'completion-'+(c.get('issue') or 'unknown'))
        events=c['events']
        # W10 completion1672 owns authority, removal, final identity, wave,
        # roster cleanup, ordered dispatch and end boundaries.
        require(events and events[0]['ordinal']>a['ordinal'] and
                (z is None or events[-1]['ordinal']<z['ordinal']),'receipt-order')
        def rows(phase):
            return [e for e in events if e['phase']==phase]
        def one(phase):
            found=rows(phase)
            require(len(found)==1,phase)
            return found[0]
        kind=one('removal')['kind']
        require(kind in ('gcw','generic') and one('end')['kind']==kind and one('ended')['kind']==kind,stage)
        final=one('final')
        result['finalOrdinal']=final['ordinal']
        players=one('roster')['players']
        member=actor in players if isinstance(players,list) and all(oid(p) for p in players) else None
        result['participation']=member
        if member is None:
            hold('roster-unknown')
        generic=kind=='generic'
        if member is not None:
            require(one('faction')['gcw'] is (not generic),'faction')
        if generic:
            if rows('send') or rows('sent') or data.get('deliveries'):
                hold('generic-send')
            if any(x.get('badge') in KEYS for x in rows('grant')+rows('granted')):
                hold('generic-grant')
            for idx in range(3):
                expected(idx,False)
            return result

        stage='side'
        src=one('source')
        attacker=one('attacker') if member is not None else src
        idx=SIDES.get(src['attacker'])
        require(idx is not None and src['attacker']==attacker['attacker'] and text(src['table'])
                and src['table']==attacker['table'],'attacker')
        def mine(phase):
            return [e for e in rows(phase) if e['player']==actor]
        try:
            require(one('end')['active'] is True,'inactive')
            defense=one('defense')
            require(defense['table']==src['table'] and defense['attacker']==src['attacker'] and
                    defense['badge']==KEYS[idx] and one('end')['ordinal']<defense['ordinal']<
                    one('range')['ordinal']<one('ended')['ordinal'],'defense')
            near=one('range')['players']
            require(type(near) is list and all(oid(p) for p in near),'range')
            tests=mine('defender')
            if actor in near:
                require(len(tests)==1 and tests[0]['ordinal']>one('range')['ordinal'] and tests[0]['badge']==KEYS[idx] and
                        type(tests[0]['eligible']) is bool,'defender')
                eligible=tests[0]['eligible']
            else:
                require(not tests,'range-conflict')
                eligible=False
            result['defender']=eligible
            grants=[x for x in mine('grant') if x['badge'] in KEYS]
            returns=[x for x in mine('granted') if x['badge'] in KEYS]
            require(len(grants)==len(returns)==int(eligible) and all(
                x['path']=='defender' and x['badge']==KEYS[idx] for x in grants+returns),'side-grant')
            if eligible:
                require(tests[0]['ordinal']<grants[0]['ordinal']<returns[0]['ordinal']<
                        one('ended')['ordinal'] and type(returns[0]['accepted']) is bool,'side-return')
                result['sideAccepted']=returns[0]['accepted']
            expected(idx,eligible)
            expected(1-idx,False)
        except (KeyError,TypeError,ValueError) as exc:
            hold(str(exc) if isinstance(exc,ValueError) else 'side-coverage')
        stage='delivery'
        sends,sent=mine('send'),mine('sent')
        if member is None:
            return result
        require(len(sends)==len(sent)==int(member),'send-count')
        if member:
            result['sendAccepted']=sent[0].get('accepted')
        if not member:
            require(not data.get('deliveries'),'unexpected-delivery')
            expected(2,False)
            return result
        require(one('cleared')['ordinal']<sends[0]['ordinal']<sent[0]['ordinal']<
                one('completed')['ordinal'] and sent[0]['accepted'] is True,'send-not-accepted')
        receipts=data.get('deliveries')
        require(type(receipts) is list and len(receipts)==1,'delivery-coverage')
        d=receipts[0]
        link=data.get('transport')
        require(link and link['job']==job and link['sendOrdinal']==sends[0]['ordinal'] and
                link['sentOrdinal']==sent[0]['ordinal'] and link['player']==actor,'transport')
        require(d['job']==job and d['actor']==actor and d['authoritative'] is True and
                d['handler']=='creditCompletedCityRaid' and d['badge']==KEYS[2] and
                pos(d['ordinal']) and d['ordinal']>sends[0]['ordinal'] and
                (z is None or d['ordinal']<z['ordinal']) and d['sendOrdinal']==sends[0]['ordinal']
                and text(d['link']) and d['link']==link['link'] and
                type(d['accepted']) is bool,'delivery-identity')
        result['delivery']=d
        expected(2,True)
    except (KeyError,TypeError,ValueError,AttributeError) as exc:
        hold(str(exc) if isinstance(exc,ValueError) else stage)
    return result
