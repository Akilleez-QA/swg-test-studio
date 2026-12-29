"""Offline C766 supervisor adapter. The trusted host supplies signed grants, snapshots and peer operations."""
import base64,hashlib,json,re,math
from pair718 import compare
FISH=('W7','fishing617','corellia')
BEAST=('W8','beast718','tatooine')
BASE={'request.permit','creation.proof','setup.used','setup.json'}
ARM={'cast.arm','cast.used','cast.json'}
TABLE='datatables/fishing/fish/corellia.iff'
JUNK='datatables/fishing/loot/generic.iff'
def need(x):
    if not x:raise ValueError('Hold original attempt and custody')
def sha(b):return hashlib.sha256(b).hexdigest()
def pairs(items):
    need(len(dict(items))==len(items))
    return dict(items)
def obj(x):
    return type(x) is str and re.fullmatch('[1-9][0-9]{0,18}',x) and 1<int(x)<2**63
def integer(x):
    need(type(x) is str and re.fullmatch('0|[1-9][0-9]{0,9}',x))
    return int(x)
def lines(s):
    rows=s.split('\n')
    need(all(re.fullmatch('[a-zA-Z0-9_]+=[ -~]*',v) for v in rows))
    result=pairs([x.split('=',1) for x in rows])
    need(list(result)==sorted(result))
    return result

BANK={'fish.out','fish.in','fish.gear','fish.bank'}
CUSTODY={'bm718.'+name for name in ('site','gun718','egg718','cd718','beast718','target718')}
REASONS=frozenset('''
617-area 617-arrival 617-attach 617-bank 617-bank-dry 617-cast
617-changed 617-column 617-edge 617-equipped 617-existing 617-face
617-files 617-foot 617-gear 617-gear-pin 617-hand 617-idle
617-incomplete 617-interference 617-landing 617-lane 617-link 617-move
617-new-bait 617-new-pole 617-obstacle 617-origin 617-owner 617-phase
617-residency 617-role 617-room 617-scope 617-solid 617-stale
617-station 617-transfer 617-unbound 617-unresolved 617-water 617-wire
617-yaw 718-abort 718-arrival 718-authority 718-base 718-blocked
718-clean-beast 718-clean-cd 718-clean-device 718-clean-egg 718-combat-target 718-contested
718-custody 718-device 718-distance 718-drift 718-eligible 718-equip
718-equipped 718-existing 718-factory 718-free 718-gear 718-grant
718-ground 718-host 718-immunity 718-ledger 718-level 718-link
718-local 718-npc 718-order 718-other 718-pending-store 718-phase
718-prior 718-profile 718-quarantine 718-query 718-rate 718-readback
718-repeat 718-repeat-gear 718-residue 718-role 718-scope 718-setup
718-site-drift 718-space 718-starter 718-still-active 718-stored 718-uncredited
718-wild 718-write
'''.split())

def numbers(values):
    need(all(re.fullmatch(r'-?[0-9]+(?:\.[0-9]+)?(?:E[+-]?[0-9]+)?',v) for v in values))
    result=list(map(float,values))
    need(all(map(math.isfinite,result)))
    return result

def bank(files,g,nonce,end):
    transfer=files['fish.out']
    need(transfer==files['fish.in']==files['fish.gear'])
    data=transfer.decode('ascii').split('|')
    need(data[:-1]==['A766','fishing617',g['request'],g['actor'],g['attempt'],g['generation'],nonce,str(end)])
    need(integer(data[-1])<=2147483647)
    row=files['fish.bank']
    need(row.startswith(transfer+b'|') and len(row)<512)
    pole,bait,count,xyz,yaw,water=row[len(transfer)+1:].decode('ascii').split('|')
    need(obj(pole) and obj(bait) and len({pole,bait,g['actor']})==3 and 0<integer(count)<=2147483647)
    need(xyz.startswith('[') and xyz.endswith(']'))
    x,y,z,angle,height=numbers([*xyz[1:-1].split(','),yaw,water])
    need(math.hypot(x+5434,z+2632.25)<=.18 and abs(math.remainder(angle,360))<.01)
    return dict(pole=pole,bait=bait,count=int(count),position=[x,y,z],yaw=angle,water=height)

def custody(files,g,ids,egg):
    def detail(key):
        prefix=(g['request']+'|'+g['actor']+'|'+key+'|').encode()
        raw=files['bm718.'+key]
        need(raw.startswith(prefix) and len(raw)<=len(prefix)+200)
        return raw[len(prefix):].decode('ascii')
    site=detail('site').split(',')
    need(site[:3]==['0','-4883','-5028'])
    a,b,d,c=numbers(site[3:])
    need(abs(a-c)<.4 and abs(abs(a-b)-d)<.001 and d>=0)
    need(detail('gun718') in (ids[4],'existing|'+ids[4]))
    for key,value in zip(('egg718','cd718','beast718','target718'),(egg,*ids[1:4])):
        need(detail(key)==value)

class Window:
    def __init__(self,g,host):
        self.g=dict(g)
        self.host=host
        self.mode=g['tester'],g['recipe'],g['scene']
        need(self.mode in (FISH,BEAST) and obj(g['actor']) and g['ordinary'] is True and g['fresh'] is True)
        need(all(re.fullmatch('[a-f0-9]{64}',g[k]) and int(g[k],16) for k in
            ('generation','native','birth','authority','request')))
        need(re.fullmatch('[a-f0-9]{32}',g['attempt']) and int(g['attempt'],16))
        need(g['birth']!=g['authority'] and type(g['created']) is int and type(g['expires']) is int
             and 10**12<=g['created']<g['expires']<10**13)
        self.spent=False
        self.now=0
        self.check()
    def check(self):
        at=self.host.current(dict(self.g))
        need(type(at) is int and max(self.now,self.g['created'])<=at<self.g['expires'])
        self.now=at
    def permit(self,files):
        g=self.g

        raw=files['request.permit']
        p=raw.decode('ascii').split('|')
        proof=files['creation.proof']
        need(len(p)==12 and p[:7]==['A766',*self.mode[:2],g['actor'],g['attempt'],g['generation'],g['native']])
        need(files['setup.used']==raw and sha(raw)==g['request'] and sha(proof)==p[11]
             and proof.decode('ascii').split('|')==p[:11]+[g['birth'],g['authority']])
        need(re.fullmatch('[a-f0-9]{32}',p[7]) and int(p[7],16) and p[7]!=g['attempt'])
        born,start,end=map(int,p[8:11])
        need(all(str(n)==s for n,s in zip((born,start,end),p[8:11])) and born==g['created']
            and 0<=start-born<=120000 and start<=self.now<end==min(g['expires'],start+180000))
        self.nonce,self.start,self.end,self.last=p[7],start,end,start
    def hold(self,files):
        # Only a matched, trusted original exchange may supply a public reason.
        need(not self.spent)
        self.spent=True
        self.check()
        self.permit(files)
        raw=files['setup.json']
        need(0<len(raw)<=2048)
        d=json.loads(raw.decode('ascii'),object_pairs_hook=pairs)
        need(type(d) is dict)
        at=d.pop('observed_ms')
        reason=d.pop('reason')
        g=self.g
        need(type(at) is int and self.start<=at<=self.now and at<self.end and d==dict(
            status='hold',recipe=g['recipe'],actor=g['actor'],attempt=g['attempt'],
            generation=g['generation'],nonce=self.nonce,request_sha=g['request']))
        prefix='617-' if self.mode==FISH else '718-'
        return reason if type(reason) is str and reason in REASONS and reason.startswith(prefix) else 'unknown'

    def open(self,files):
        self.permit(files)
        need(set(files)==BASE|(BANK if self.mode==FISH else CUSTODY|{'read.1.json'}))
        p=files['request.permit'].decode('ascii').split('|')
        g=self.g
        self.initial=dict(files)
        self.arm='|'.join(('A766',g['request'],p[7],sha(files['setup.json']))).encode('ascii')
    def read(self,raw,phase):
        need(type(raw) is bytes and 0<len(raw)<=2048)
        d=json.loads(raw.decode('ascii'),object_pairs_hook=pairs)
        g=self.g
        need(type(d) is dict)
        at=d.pop('observed_ms')
        payload=d.pop('payload')
        need(type(at) is int and self.last<=at<=self.now<self.end and d==dict(status='ready',actor=g['actor'],
            recipe=g['recipe'],attempt=g['attempt'],generation=g['generation'],request_sha=g['request'],
            nonce=self.nonce,phase=phase))
        self.last=at
        b=base64.b64decode(payload,validate=True)
        need(base64.b64encode(b).decode()==payload and b and not b.endswith(b'\n'))
        return b.decode('utf8')
    def run(self):
        need(not self.spent)
        self.spent=True
        g,h=self.g,self.host
        fish=self.mode==FISH
        self.check()
        if fish:
            # First ordinary cast is needed before the observer can bind.
            pre=dict(h.bank_snapshot())
            self.check()
            need(set(pre)==(BASE-{'setup.json'})|BANK)
            self.permit(pre)
            gear=bank(pre,g,self.nonce,self.end)
            self.check()
            need(self.now<self.end)
            cast=h.first_cast(dict(g),dict(gear))
            need(all(cast[k]==gear[k] for k in ('pole','bait')))
            need(cast['actor']==g['actor'] and cast['cast']=='1' and cast['sent'] is True)
        files=h.setup_snapshot()
        self.check()
        self.open(files)
        if fish:
            need(all(files[k]==v for k,v in pre.items()))
            bound=lines(self.read(files['setup.json'],'bound'))
            need(bound==dict(subject=g['actor'],sha=g['request'],expires=str(self.end),
                cast='1',pole=cast['pole'],bait=cast['bait']))
            need(all(obj(bound[k]) for k in ('pole','bait')) and len({g['actor'],bound['pole'],bound['bait']})==3)
            self.check()
            need(self.now<self.end)
            peer=h.follow_first_cast(dict(bound))
            need(peer['cast']=='1' and peer['actor']==g['actor'] and peer['end'] in ('retrieved','stopped'))
        else:
            created=self.read(files['read.1.json'],'created')
            prior=self.read(files['setup.json'],'prior')
            ids=before(g,created,prior,self.start,self.last)
            custody(files,g,ids,created.split("|")[1])
            self.check()
            need(self.now<self.end and h.retain_prior(dict(files)) is True)
            self.check()
            need(self.now<self.end)
            peer=h.ordinary_combat(dict(g),ids)
            need(peer['actor']==g['actor'] and peer['target']==ids[3] and peer['weapon']==ids[4]
                 and peer['settled_death'] is True and peer['sent'] is True)
        self.check()
        need(self.now<self.end)
        # The host durably spends the operation before no-replace publication.
        need(h.publish_once(dict(self.initial),self.arm) is True)
        final=h.terminal_snapshot()
        self.check()
        need(set(final)==set(self.initial)|ARM|(set() if fish else {'read.2.json','bm718.clear'})
            and all(final[k]==v for k,v in self.initial.items()) and final['cast.arm']==final['cast.used']==self.arm)
        if fish:
            return fishing(bound,lines(self.read(final['cast.json'],'taken')),peer)
        after=self.read(final['read.2.json'],'after')
        need(int(after.split('|')[4])<=self.last)
        need(final['bm718.clear']==(g['request']+'|'+g['actor']+'|clear|'+sha(after.encode())).encode())
        released=self.read(final['cast.json'],'released')
        result=compare(g['request'],g['actor'],self.start,self.end,created,prior,after,released)
        need(peer['credit'] is True and type(peer['owner_damage']) is int and peer['owner_damage']==result['owner_damage'])
        return dict(status='active-side-only',delta=result['delta'],owner_damage=result['owner_damage'],fixture_absent=True)

def before(g,created,prior,start,at):
    a=prior.split('|')
    need(len(a)==32 and a[:4]==['718','prior',g['request'],'-'] and start<=int(a[4])<=at)
    ids=tuple(a[5:10])
    tag,egg,device,beast,target=created.split('|')
    need(tag=='created' and ids[:4]==(g['actor'],device,beast,target)
         and len(set((*ids,egg)))==6 and all(obj(x) for x in (*ids,egg)))
    need(a[10:16]==['28','27','27','28','0','0'] and math.isfinite(float(a[16]))
        and a[17:21]==['0','false','0','0'] and re.fullmatch('[0-9]{1,9}',a[21]) and a[22]=='false'
        and all(0<=float(x)<190 for x in a[23:25]) and int(a[25])>1
        and a[26:]==['true','false','false','-1','null',''])
    return ids

def fishing(bound,d,peer):
    need(all(d.get(k)==v for k,v in bound.items()))
    fields=set('stage status marker inventory item template returned event percent eventConverted roll tableChance table baseIndex original raw weightedIndex pool selected fishTable'.split())
    need(set(d)<=set(bound)|fields)
    if d['stage'] in ('armed','unverified','selection','delivered'):
        return dict(status='partial',stage=d['stage'])
    need(d['stage']=='converted-delivered' and set(d)==set(bound)|fields and peer['end']=='retrieved')
    ids=[d[k] for k in ('subject','pole','bait','marker','inventory','item')]
    need(all(map(obj,ids)) and len(set(ids))==len(ids))
    need(d['event']==d['eventConverted']=='false' and d['status']=='1' and d['percent']=='30')
    chance,roll=integer(d['tableChance']),integer(d['roll'])
    need(1<=chance<=100 and 1<=roll<=30 and d['table']==(TABLE if chance<=94 else JUNK)
         and d['raw']==d['original'] and d['original'] and (chance>94 or d['original'].startswith('col_')))
    need(d['fishTable']==TABLE and integer(d['weightedIndex'])<integer(d['pool']) and integer(d['baseIndex'])<2**31)
    need(d['selected']==d['returned'] and not d['selected'].startswith('col_')
         and d['selected'].endswith('_corellia') and d['template'] and peer['item']==d['item']
         and peer['parent']==d['inventory'] and peer['template']==d['template'] and peer['new_direct_child'] is True)
    return dict(status='one-converted-delivery',original='junk' if chance>94 else 'collection',roll=roll,
                weighted_index=int(d['weightedIndex']),pool=int(d['pool']),base_index=int(d['baseIndex']))
