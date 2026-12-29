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
    def open(self,files):
        g=self.g
        need(set(files)==(BASE if self.mode==FISH else BASE|{'read.1.json'}))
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
            cast=h.first_cast(dict(g))
            need(cast['actor']==g['actor'] and cast['cast']=='1' and cast['sent'] is True)
        files=h.setup_snapshot()
        self.check()
        self.open(files)
        if fish:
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
        need(set(final)==set(self.initial)|ARM|(set() if fish else {'read.2.json'})
            and all(final[k]==v for k,v in self.initial.items()) and final['cast.arm']==final['cast.used']==self.arm)
        if fish:
            return fishing(bound,lines(self.read(final['cast.json'],'taken')),peer)
        after=self.read(final['read.2.json'],'after')
        need(int(after.split('|')[4])<=self.last)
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
