"""Single approved W9 dispatch on the existing private setup channel."""
import time
from hashlib import sha256

def digest(value):
    return sha256(value.encode('ascii')).hexdigest()

def check(ok):
    if not ok:raise ValueError('Unmatched W9 observation')

def packet(setup,setup_sha,decision,seq):
    check(type(seq) is int and 0x40000000<seq<0x80000000 and setup['status']=='ready'
          and setup['recipe']=='medic404' and setup['burst']=='me_burst_1')
    for value,n in [(setup['request_sha'],64),(setup_sha,64),(decision,64),(setup['nonce'],32)]:
        check(type(value) is str and len(value)==n and set(value)<=set('0123456789abcdef') and int(value,16))
    return '|'.join(('A766',setup['request_sha'],setup_sha,setup['nonce'],str(seq),decision))

def channel1577(inner,identity,stamp,op,permit,proof,prior,arm,read,incoming,publish):
    def h(s):return hashlib.sha256(s.encode('ascii')).hexdigest()
    row=json.loads(prior)
    p=permit.split('|')
    base={'request.permit':permit,'creation.proof':proof,'setup.used':permit,'setup.json':prior,
          'pistol404.id':h(permit)+'|'+row['weapon'],'target404.id':h(permit)+'|'+row['npc']}
    f=arm.split('|')
    _need(identity()==stamp and row['status']=='ready' and row['burst']=='me_burst_1'
          and row['actor']==p[3] and row['attempt']==p[4] and row['generation']==p[5]
          and row['nonce']==p[7] and row['request_sha']==h(permit)
          and len(f)==6 and f[:4]==['A766',h(permit),h(prior),p[7]]
          and re.fullmatch('[0-9]{10}',f[4]) and 0x40000000<int(f[4])<0x80000000
          and re.fullmatch('[a-f0-9]{64}',f[5]) and int(f[5],16))
    names=set(os.listdir(inner))
    _need(set(base)<=names and all(read(k)==v for k,v in base.items()))
    if op=='arm':
        _need(names==set(base))
        publish('burst404.arm',arm)
        return [stamp,None,False]
    base['burst404.arm']=arm
    _need(read('burst404.arm')==arm)
    key=h(arm)
    if op=='poll':
        _need(names<=set(base)|{'burst404.used','burst404.ready'})
        if incoming('burst404.ready',key) is None:return [stamp,None,False]
    base.update({'burst404.used':arm,'burst404.ready':key})
    _need(incoming('burst404.used',arm)==arm and incoming('burst404.ready',key)==key and identity()==stamp)
    if op=='poll':return [stamp,key,True]
    if op=='end':
        _need(names==set(base))
        publish('burst404.end',key)
        return [stamp,None,False]
    _need(False)

def result1577(inner,identity,stamp,permit,proof,prior,arm,read,incoming):
    key=hashlib.sha256(arm.encode('ascii')).hexdigest()
    r=json.loads(prior)
    expected={'creation.proof':proof,'request.permit':permit,'setup.used':permit,'setup.json':prior,
      'pistol404.id':r['request_sha']+'|'+r['weapon'],'target404.id':r['request_sha']+'|'+r['npc'],
      'burst404.arm':arm,'burst404.used':arm,'burst404.ready':key,'burst404.end':key}
    names=set(os.listdir(inner))
    _need(set(expected)<=names<=set(expected)|{'burst404.json'} and all(read(k)==v for k,v in expected.items()))
    raw=incoming('burst404.json')
    _need(identity()==stamp and (raw is None or read('burst404.json')==raw))
    return [stamp,raw,raw is not None]

class Window:
    def __init__(self,ex,gate,decision):
        self.ex=ex
        self.setup=ex._setup
        self.sequence=gate['sequence']
        self.decision=decision
        check(ex._ticket['tester']=='W9' and gate['setup_sha']==ex.setup_sha==digest(ex._prior)
              and gate['attempt']==self.setup['attempt'] and gate['generation']==self.setup['generation']
              and ex._arm is None and gate['command']=='me_burst_1')
        self.arm=packet(self.setup,ex.setup_sha,decision,self.sequence)
        self.stage='new'
    def start(self):
        check(self.stage=='new')
        self.stage='arm'
        self.ex._arm=self.arm
        check(self.ex._call('arm','burst404')==(None,False))
        self.stage='await-ready'
        while time.time()*1000+12000<self.ex._end:
            raw,used=self.ex._call('poll','burst404')
            if used:
                check(raw==digest(self.arm))
                self.stage='ready'
                return
            time.sleep(.1)
        raise ValueError('W9 observer not ready')
    def end(self):
        check(self.stage=='ready')
        self.stage='closing'
        check(self.ex._call('end','burst404')==(None,False))
        self.stage='closed'
    def receive(self, *, u1611=False):
        from fresh_exchange import loads
        check(self.stage=='closed')
        self.stage='await-result'
        while time.time()*1000<self.ex._end:
            raw,used=self.ex._call('poll','burst404result')
            if used:
                self.stage='consumed'
                msg=loads(raw,max_bytes=4096)
                trace=self.verify(msg,u1611=u1611)
                return (trace,msg) if u1611 else trace
            time.sleep(.1)
        raise ValueError('No W9 observation')
    def verify(self,m, *, u1611=False):
        r=self.setup
        keys={'actor','recipe','attempt','generation','nonce','request_sha'}
        check(all(m[k]==r[k] for k in keys) and type(m['observed_ms']) is int
            and r['observed_ms']<=m['observed_ms']<=int(time.time()*1000)<self.ex._end)
        keys.update(('observed_ms','status'))
        if m['status']=='hold':
            check(set(m)==keys|{'reason'})
            return {'trace':'hold'}
        if u1611:
            keys.add('selection1611')
            selected=m['selection1611']
            check(selected is None or (type(selected) is dict and set(selected)=={
                'actor','weapon','command','tangible','overloadApplied','effectiveType','abilityKey','ability'}))
        check(m['status']=='ready' and set(m)==keys|{'weapon','npc','setup_sha','arm_sha','decision','sequence','step','amount','trace'}
            and m['weapon']==r['weapon'] and m['npc']==r['npc'] and m['setup_sha']==self.ex.setup_sha
            and m['arm_sha']==digest(self.arm) and m['decision']==self.decision
            and type(m['sequence']) is int and m['sequence']==self.sequence
            and type(m['step']) is int and type(m['amount']) is int and type(m['trace']) is str)
        return dict(step=m['step'],amount=m['amount'],trace=m['trace'] if m['trace'] in ('observed','incomplete','unknown') else 'unknown')
