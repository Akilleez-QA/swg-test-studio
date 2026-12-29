"""One passive Swift Heal join across Studio's authenticated original pair."""
from decimal import Decimal
from swift1711 import timing

def _num(x):
    if type(x) not in (float,int) or not Decimal(str(x)).is_finite():
        raise ValueError('missing numeric observation')
    return Decimal(str(x))

def _us(seconds):
    return _num(seconds)*1000000

def _bounds(clock,seconds):
    # Envelope supplied by the host, including drift and timestamp quantization.
    t=_us(seconds)
    lo,hi=map(_num,(clock['minOffsetUs'],clock['maxOffsetUs']))
    if clock['verified'] is not True or lo>hi or not _us(clock['fromSeconds'])<=t<=_us(clock['throughSeconds']):
        raise ValueError('clock coverage')
    return t+lo,t+hi

def _leg(kind,b,toolbar,leg):
    out=dict(command=None,proc=None,server=None,readyAfterEndUs=None,
             reuseAfterReadyUs=None,lastBlockedAfterEndUs=None,otherAtReady=None,
             observedFrames=None,issues=[])
    def need(ok,why):
        if not ok: raise ValueError(why)
    def issue(field,expected,actual):
        out['issues'].append(dict(field=field,expected=expected,actual=actual))
    stage='cast'
    try:
        s=b[kind]
        out['command']=s['command']
        need(leg['binding']==b,'different pair')
        # W9 read()/finish() retains the original W2 rows and failure evidence.
        out['receipts']={k:leg.get(k+'Receipt') for k in ('initial','reuse')}
        for phase,receipt in out['receipts'].items():
            if not receipt or receipt.get('issue') is not None:
                issue(phase,'complete W9 receipt',receipt and receipt.get('issue'))
        first=leg['initialReceipt']['server']
        out['initialFacts']={k:first[k] for k in ('bonus','roll','reset','sequence','execute','commitFrame') if k in first}
        reuse=leg['reuseReceipt']['server']
        for row,phase in ((first,'initial'),(reuse,'reuse')):
            receipt=leg[phase+'Receipt']
            gate=receipt['gate']
            need(receipt['attempted'] is True and receipt['state']=='settled' and receipt['issue'] is None and receipt['sent'] is True
                 and receipt['applied'] is True and row['action'] is True,'unapplied '+phase)
            ack=receipt['ack']
            need(ack['kind']=='command' and ack['actor']==b['medic'] and ack['result']==0 and
                 ack['sequence']==gate['sequence'],'ack binding '+phase)
            need(all(gate[k]==b[k] for k in ('medic','ally','session','attempt','build','generation'))
                 and all(str(gate[k])==b[k] for k in ('medicLife','allyLife'))
                 and gate['phase']==phase and gate['command']==s['command'] and
                 gate['sequence']==row['sequence']==receipt['server']['sequence'] and
                 row['command']==s['command'] and row['actor']==b['medic'] and row['target']==b['ally']
                 and row['attempt']==b['attempt'],'cast identity '+phase)
        g,h=leg['initialReceipt']['gate'],leg['reuseReceipt']['gate']
        need(all(g[k]==h[k] for k in ('medicLife','allyLife','allySession')) and
             g['cast']!=h['cast'],'cast lifetime')
        stage='W2'
        t=out['server']=timing(first,reuse)
        out['proc']=t['proc'] if t['rollQualified']==t['proc'] else None
        if t['bonus']!=b['swiftBonus']: issue('Swift Heal bonus',b['swiftBonus'],t['bonus'])
        if t['rollQualified']!=t['proc']: issue('reset observation',t['rollQualified'],t['proc'])
        if not t['proc']: issue('proc coverage',True,False)
        if t['proc'] and t['committedWait']!=0: issue('committedWait',0,t['committedWait'])
        if t['committedWait2'] not in (0,None): issue('committedWait2',0,t['committedWait2'])
        out['groups']=[first.get('group'),first.get('secondaryGroup')]
        expected=s['server']['cooldownGroup']
        if not (type(first.get('group')) is int and leg.get('groupIds',{}).get(expected)==first['group']
                and first['group']==reuse.get('group')):
            issue('actual primary group',expected,out['groups'][0])
        if first.get('secondaryGroup')!=0xffffffff: issue('secondary group',0xffffffff,first.get('secondaryGroup'))
        out['executionUs']=str(_us(first['end'])-_us(first['frame']))
        out['executionResidualUs']=str(Decimal(out['executionUs'])-250000)
        out['commitLagUs']=str(_us(first['commitFrame'])-_us(first['end']))
        out['dispatchAfterCommitUs']=str(_us(reuse['execute'])-_us(first['commitFrame']))
        stage='W7'
        obs=toolbar['observations'][kind]
        out['observedFrames']=len(obs['frames'])
        out['prior']=obs.get('prior')
        out['otherAtReady']=obs['otherAtFirstReady']
        for gap in toolbar['issues']:
            if gap['stage']=='binding' or gap['stage'].split()[0]==kind: out['issues'].append(gap)
        e,r=obs['execution'],obs['reuse']
        need(e['id']==g['cast'] and e['swiftProc'] is t['proc'] and e['injuredEligible'] is True,
             'initial cast or proc mismatch')
        need(r is not None and r['id']==h['cast'],'missing matching actual reuse')
        stage='clocks'
        clock=leg['clock']
        need(clock['domain']==b['clock'] and clock['authority']==first['authority']
             and clock['lifetime']==first['lifetime'],'clock binding')
        for row,event in ((first,e),(reuse,r)):
            for src,dst in [('frame','startUs'),('commitFrame','endUs')]:
                lo,hi=_bounds(clock,row[src])
                need(lo<=_num(event[dst])<=hi,'execution outside measured clock bounds')
        endLo,endHi=_bounds(clock,first['commitFrame'])
        nextLo,nextHi=_bounds(clock,reuse['execute'])
        def relative(field):
            if obs[field] is None: return None
            stamp=_num(e['endUs'])+_num(obs[field])
            return [str(stamp-endHi),str(stamp-endLo)]
        out['lastBlockedAfterEndUs']=relative('lastBlockedUs')
        out['readyAfterEndUs']=relative('firstReadyUs')
        if out['readyAfterEndUs'] is not None:
            stamp=_num(e['endUs'])+_num(obs['firstReadyUs'])
            out['reuseAfterReadyUs']=[str(nextLo-stamp),str(nextHi-stamp)]
            if stamp<endHi or stamp>nextLo: issue('frame ordering','after execution and before reuse within bounds',str(stamp))
        else: issue('available frame','visible ready before reuse',None)
    except (KeyError,TypeError,ValueError,IndexError,AttributeError) as ex:
        issue(stage,'original verified evidence',str(ex))
    return out

def correlate1711(record,authenticate):
    try:
        data=authenticate(record)
        toolbar=data['toolbar']
        b=toolbar.get('binding')
    except Exception:
        return dict(issue='authentication or toolbar unavailable',ampule=None,grenade=None)
    if not b: return dict(issue='toolbar binding',issues=toolbar.get('issues'),ampule=None,grenade=None)
    result={k:_leg(k,b,toolbar,data.get(k)) for k in ('ampule','grenade')}
    result['issue']=None
    if all(result[k]['server'] is not None for k in ('ampule','grenade')):
        gates=[data[k][p+'Receipt']['gate'] for k in result if k!='issue' for p in ('initial','reuse')]
        if result['ampule'].get('groups',[None])[0]==result['grenade'].get('groups',[None])[0]:
            result['issue']='distinct native groups unconfirmed'
        if len({g['cast'] for g in gates})!=4 or len({g['sequence'] for g in gates})!=4 or any(
            any(g[k]!=gates[0][k] for k in ('medicLife','allyLife','allySession')) for g in gates):
            result['issue']='pair continuity or repeated sequence'
    return result
