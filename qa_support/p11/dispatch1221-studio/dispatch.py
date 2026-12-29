"""Offline C766 typed dispatcher. No storage, launch, login or network authority.
The ordinary signed supervisor supplies the atomic reserve and ledger callbacks.
"""
import hashlib,json,re,secrets,math
from copy import deepcopy
from functools import wraps
from threading import RLock

GAME='4fa0a8b6e3445632406015ca916496fb729b6ad8601315c8bf7542b59ce7ed88'
CHAT='4ff92d87e9f0cfa12fa480c0ab0e633b336aae8dafa516d183cb71ed7f7bc962'
PARENT='4ff222d1d73e764d12056e0b6fb5462a36fe70e3545760a9267f2d9dd86bce7e'
SETUP='3a89e0ffdc99c52b545698163b4df440231eb717cccfdf248f4d777feb16385f'
PAIR='guild292'
SOLO='gcw247pad248'
COMBINED=('bb126c390e70880789ca0cb6ee6adcf5cbc1e3180b3b17b80eafa20e7df02a2c',
 '5849ff2720d9f87f27a33eda3a413d719d87ab3fe067306fb9824a18dd56d32d',
 'f62353ffa79e5ff3d3c52986c18eda51d6446e0b679ffed38cf13d5b928dc1f1')
GUILD_ONLY=('a86da23818806be6d8321dadf3f09003da1b7a6ca24b3ab31a7629715c2cfb6c',
 '480971824caac1d2d6eac68ebe5ea2f55332c9b2c634e495fb4748a9e3fbf344',
 '699ae08527303cd766545d12b31b01555f0c2baaf54ce05aeceedebed6e218c9')
SPECS={
 PAIR:('Controller-P11-292','W2',('actor','partner'),{
 'P11-292':'c88407c0a45c2cfe566925a9c6d97531d7236cee98cb4374cc9c73bd68ad1ba3',
 'P14-295':'ea9a92a062a6e3afcb3198d60efb6bff5cc0f5bab24456f96b13147feacaa558'}),
 SOLO:('Controller-P11-247','W7',('actor',),{
 'P11-247':'adf8c9911b981267f00cef27c19c037504d40f8356b1e031121f4af7959ee3c7',
 'P11-248':'91a2a2b5e9b7346e4dfc310e2fb6dd808c1d33c362c1a368787fc54d5a309c2e'})}
def need(v,why='scope'):
    if not v: raise ValueError(why)
def sha(data):return hashlib.sha256(data.encode('ascii')).hexdigest()
def fingerprint(x):return sha(json.dumps(x,sort_keys=True,separators=(',',':'),allow_nan=False))
def _hex(s,width=64):return type(s) is str and len(s)==width and re.fullmatch('[0-9a-f]+',s) and int(s,16)
def oid(s):return type(s) is str and re.fullmatch('[1-9][0-9]{0,18}',s) and 1<int(s)<2**63
def unique(pairs):
    need(len(dict(pairs))==len(pairs),'duplicate-key')
    return dict(pairs)
def scoped(fn):
    @wraps(fn)
    def invoke(self,*a,**kw):
        with self.lock:
            try:
                need(not self.busy and not self.held,'spent')
                self.busy=True
                self.check()
                out=fn(self,*a,**kw)
                self.check()
                return deepcopy(out)
            except Exception:
                self.held=True
                raise
            finally:self.busy=False
    return invoke

# Preserve the existing fresh_capacity.bind comparisons for retired identities and roster.
require=need
_ERROR='birth'
_IDENTITY=('actor','account','profile')
_BIRTH=set('status attempt slot roster_confirmed created_ms creation_receipt_sha'.split())|set(_IDENTITY)
def bind(spec,bindings,role,who,attempt,birth,seen,roster):
    _,tester,roles,_=SPECS[spec['recipe']]
    owners=dict.fromkeys(roles,tester)
    interaction=spec['sources']
    require(set(bindings) == set(owners) and role in owners and owners[role] == who
            and _hex(attempt, 32) and type(birth) is dict and set(birth) == _BIRTH
            and birth["attempt"] == attempt and birth["slot"] == bindings[role]
            and birth["status"] == "created" and birth["roster_confirmed"] is True
            and type(birth["created_ms"]) is int and 10**12 <= birth["created_ms"] < 10**13
            and _hex(birth["creation_receipt_sha"]) and _hex(birth["profile"])
            and all(type(birth[k]) is str and birth[k].startswith(k + "_")
                    and _hex(birth[k][len(k)+1:]) for k in ("actor", "account")), _ERROR)
    # pull.configure accepts older manual slots with only actor, account and
    # roles. Compare every published identifier, including any profile digest.
    # This does not allow a missing field on a signed creation receipt.
    for slot in roster:
        require(type(slot) is dict and set(slot) in ({"actor", "account", "roles"},
                                                    {"actor", "account", "roles", "profile"})
                and all(slot[k].casefold() != birth[k].casefold() for k in _IDENTITY if k in slot),
                "Existing roster actor, account or profile")
    for prior in seen:
        require(type(prior) is dict and all(k in prior and prior[k] != birth[k] for k in _IDENTITY)
                and prior.get("creation_receipt_sha") != birth["creation_receipt_sha"]
                and (prior.get("attempt"), prior.get("slot")) != (attempt, bindings[role]),
                "Existing actor, account, profile or spent role")
    return fingerprint([spec, interaction, bindings, role, who, attempt, birth])


BASE=set('status recipe actor attempt generation nonce request_sha observed_ms'.split())
GUILD=set('registry inventory remote datapad screen_room guild_id'.split())
GCW=set('phase pad inventory level rank faction duty treePlusPadOnly scriptVerified siteVerified presenceEligible'.split())
LAND=set('parent placementCount position serverObserved'.split())

class Dispatch:
    def __init__(self,approval,supervisor):
        self.s=supervisor
        self.a=a=deepcopy(approval)
        self.recipe=a['recipe']
        case,tester,self.roles,sources=SPECS[self.recipe]
        self.attempt=a['attempt']
        proposed=(a['input_sha'],a['auto766'],a['player_source'])
        need(proposed==COMBINED or self.recipe==PAIR and proposed==GUILD_ONLY,'input')
        need(a['id']==case and a['tester']==tester and a['sources']==sources and
             a['build']==GAME and a['chat']==CHAT and a['setup']==SETUP and a['scene']=='tatooine' and
             a['scope766']=='C766AUTO' and a['kind']=='ordinary' and a['plan_kind']=='protocol' and
             _hex(self.attempt,32) and all(_hex(a[k]) for k in ('generation','authorization_sha','client','player_utility','auto766','manifest'))
             and a['generation']!=PARENT and a['auto766']!='ee1392abf832cd252694d2dfacb31a3336ed89cc03e06d6c2370642731659197'
             and type(a['expires']) is int)
        need(a['manifest']!='cde9a3aee672e0292a25d3895ba85d031e5407ecff3825b03a66cdcf18d4dd9a','unbuilt')
        self.slots=a['bindings']
        need(set(self.slots)==set(self.roles) and len(set(self.slots.values()))==len(self.roles)
             and all(re.fullmatch('qa(0[1-9]|10)',v) for v in self.slots.values()))
        self.held=self.busy=False
        self.lock=RLock()
        self.lanes={}
        self.pin=fingerprint(a)
        self.check()
        # Ordinary transaction must compare live holds, fresh/released slots, lease,
        # tester identity, generation and original case; never reuse this attempt.
        need(supervisor.reserve_once(deepcopy(a)) is True,'reserve')
    def check(self):
        a=self.a
        now=self.s.now_ms()
        need(not self.held and fingerprint(a)==self.pin and type(now) is int and 10**12<=now<a['expires']*1000
             and self.s.authorized(deepcopy(a)) is True,'authority')
        if self.recipe==SOLO:need(self.s.site_current(self.pin) is True,'site')
        return now
    @scoped
    def starters(self):
        need(not hasattr(self,'started'),'birth-spent')
        self.started=True
        return {r:dict(id=self.a['id'],tester=self.a['tester'],recipe=self.recipe,role=r,
                profession=None,expires=self.a['expires']) for r in self.roles}
    @scoped
    def publish(self,births,profiles):
        need(set(births)==set(self.roles) and getattr(self,'started',False) and not self.lanes and set(births)==set(profiles)==set(self.roles))
        seen,roster=self.s.ledger(self.pin)
        seen=list(seen)
        roster=list(roster)
        a=self.a
        # Validate every confirmed birth before publishing either request.
        for r in self.roles:
            b,p=births[r],profiles[r]
            need(set(p)=={'username','characterId','scene'} and oid(p['characterId']) and
                 re.fullmatch('qa[0-9a-z]{13}',p['username']) and p['scene']==a['scene'] and
                 b['profile']==fingerprint(p) and b['actor']=='actor_'+fingerprint(['object',p['characterId']]) and
                 b['account']=='account_'+fingerprint(['user',p['username']]) and
                 b['creation_receipt_sha']!=a['authorization_sha'])
            commit=bind(a,self.slots,r,a['tester'],self.attempt,b,seen,roster)
            need(self.s.birth_verified(self.pin,r,deepcopy(b),commit) is True,'unconfirmed')
            seen.append(b)
            self.lanes[r]={'actor':p['characterId'],'birth':deepcopy(b),'rows':{},'files':{}}
        now=self.check()
        self.end=min(now+180000,a['expires']*1000)
        for r,l in self.lanes.items():
            b=l['birth']
            need(0<=now-b['created_ms']<=120000,'birth-clock')
            nonce=secrets.token_hex(16)
            need(nonce!=self.attempt and _hex(nonce,32) and all(nonce!=x.get('nonce') for x in self.lanes.values()))
            prefix='|'.join(['A766',a['tester'],self.recipe,l['actor'],self.attempt,a['generation'],GAME,
                             nonce,str(b['created_ms']),str(now),str(self.end)])
            proof=prefix+'|'+b['creation_receipt_sha']+'|'+a['authorization_sha']
            permit=prefix+'|'+sha(proof)
            l.update(nonce=nonce,start=now,permit=permit,proof=proof,request_sha=sha(permit))
        for r,l in self.lanes.items():
            need(self.check()<self.end and self.s.publish_once(self.pin,r,l['actor'],l['proof'],l['permit']) is True,'publication-unknown')
        self.published=True
        return {r:l['request_sha'] for r,l in self.lanes.items()}
    @scoped
    def pvp_sent(self,event):
        lane=self.lanes['actor']
        need(self.recipe==SOLO and list(lane['rows'])==['setup'] and 'send' not in lane and
             self.s.sent_once(self.pin,lane['actor'],'pvp',event) is True,'duty-send')
        lane['send']=self.check()
        need(lane['send']<self.end,'clock')

    def validate(self,r,phase,row):
        l=self.lanes[r]
        need(row['actor']==l['actor'] and row['attempt']==self.attempt and row['recipe']==self.recipe
            and row['generation']==self.a['generation'] and row['nonce']==l['nonce']
            and row['request_sha']==l['request_sha'] and type(row['observed_ms']) is int
            and l['start']<=row['observed_ms']<=self.check()<self.end,'receipt-binding')
        if row['status']=='hold':
            need(set(row)==BASE|{'reason'},'hold-envelope')
            raise ValueError('matched-setup-hold')
        need(row['status']=='ready','status')
        if self.recipe==PAIR:
            need(set(row)==BASE|GUILD and type(row['screen_room']) is int and row['screen_room']>0
                and type(row['guild_id']) is int and row['guild_id']==0,'guild')
            ids=[v['actor'] for v in self.lanes.values()]
            for entry in [row]+[v['rows']['setup']['row'] for v in self.lanes.values() if v['rows']]:
                ids.extend(entry[k] for k in ('inventory','registry','remote','datapad'))
            need(all(map(oid,ids)) and len(set(ids))==len(ids),'object-alias')
            return
        first=phase=='setup'
        need(set(row)==BASE|GCW|(LAND if phase=='landing' else set()) and
             row['phase']==('combatant' if first else phase) and row['duty']==('combatant' if first else 'declared')
             and row['faction']=='imperial' and type(row['level']) is type(row['rank']) is int
             and row['level']==90 and row['rank']==1 and row['presenceEligible'] is (None if first else True)
             and all(row[k] is True for k in ('siteVerified','treePlusPadOnly','scriptVerified'))
             and oid(row['pad']) and oid(row['inventory']) and len({row['pad'],row['inventory'],row['actor']})==3,'gcw')
        if not first:
            need(l['send']<=row['observed_ms'] and all(v['row']['observed_ms']<=row['observed_ms']
                 and all(v['row'][k]==row[k] for k in ('pad','inventory')) for v in l['rows'].values()),'gcw-continuity')
        if phase=='landing':
            need(row['serverObserved'] is True and type(row['placementCount']) is int and row['placementCount']==1
              and row['parent']=='0' and type(row['position']) is list and len(row['position'])==3
              and all(type(n) in (int,float) and math.isfinite(n) for n in row['position']),'ground')

    @scoped
    def receive(self,r,phase):
        need(self.published and r in self.roles and self.check()<self.end,'unpublished')
        l=self.lanes[r]
        order=['setup'] if self.recipe==PAIR else ['setup','declared','landing']
        i=len(l['rows'])
        need(i<len(order) and phase==order[i] and (i==0 or 'send' in l),'phase')
        files=self.s.snapshot(self.pin,r,l['actor'],phase)
        if files is None:return None
        initial={'creation.proof':l['proof'],'request.permit':l['permit'],'setup.used':l['permit']}
        names=set(initial)|{k+'.json' for k in order[:i+1]}
        # Actual placement may finish before the declaration is consumed.
        need(set(files)==names or phase=='declared' and set(files)==names|{'landing.json'},'channel-set')
        need(all(type(v) is str and v.isascii() and 0<len(v)<=4096 for v in files.values()) and
             all(files[k]==v for k,v in initial.items()) and
             all(sha(files[k])==h for k,h in l['files'].items()),'channel-drift')
        l['files']={k:sha(v) for k,v in files.items()}
        raw=files[phase+'.json']
        rec=dict(row=json.loads(raw,object_pairs_hook=unique),receipt_sha=sha(raw))
        need(self.s.retain(self.pin,r,phase,deepcopy(l['files'])) is True,'retention')
        self.validate(r,phase,rec['row'])
        l['rows'][phase]=rec
        return rec

    @scoped
    def handoff(self):
        need(not hasattr(self,'delivered') and all(len(self.lanes[r]['rows'])==(1 if self.recipe==PAIR else 3)
             for r in self.roles),'incomplete')
        self.delivered=True
        return {r:l['rows'] for r,l in self.lanes.items()}

    @scoped
    def host_task(self):
        need(self.published and not getattr(self,'attached',False),'bound')
        a=self.a
        self.attached=True
        tasks={}
        for r,l in self.lanes.items():
            b=l['birth']
            t={k:a[k] for k in 'id attempt tester scene expires kind plan_kind generation build scope766 setup player_utility'.split()}
            t.update(role=r,slot=b['slot'],profile=b['profile'],actor_binding=b['actor'][6:],mode=self.recipe,
                     scope=a['authorization_sha'])
            tasks[r]=dict(t,digest=fingerprint([t,b['creation_receipt_sha'],l['request_sha'],self.pin]))
        return tasks
