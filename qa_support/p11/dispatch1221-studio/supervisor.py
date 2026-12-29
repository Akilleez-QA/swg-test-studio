"""E1221 adapter for an existing signed supervisor; no connection or disk access.
The host owns verification/transactions, trusted timestamps and locked directories.
"""
from copy import deepcopy
from dispatch import need,fingerprint,SPECS,SOLO,PAIR,Dispatch
from channel import channel1221

def authorization(state,j):
    # Exact schedule1210-studio/fresh_queue._authorize projection.
    return fingerprint([state["instance"],state["inode"],j["epoch"],j["id"],j["parent"],
              j["request_sha"],j["tester"],j["member"],j["attempt"],j["bindings"],
              j["plan"],j["deployment"],j["revision"],j["serial"]])

def check_projection(a,ctx):
    state,j,member=ctx['state'],ctx['job'],ctx['member']
    case,tester,roles,sources=SPECS[a['recipe']]
    need(ctx['who']==tester==j['tester']==a['tester'] and ctx['assigned_by']=='W1' and
         'protocol' in member['capabilities'] and j['member']==fingerprint(member) and
         ctx['current'] is True and ctx['inputs']==sources and
         j['id']==case==a['id'] and not ctx['competing_tester'] and
         ctx['ordinary'] is True and ctx['fresh'] is True and j['recipe']==a['recipe'],'membership')
    need(ctx['deployment']==j['deployment'] and ctx['revision']==j['revision'] and
         state['realm']['generation']==j['generation']==a['generation'] and
         j['attempt']==a['attempt'] and j['epoch']==state['epoch'] and
         j['issued']<=state['now']<min(j['deadline'],j['plan']['expires'],a['expires']) and
         a['expires']<=min(j['deadline'],j['plan']['expires']) and
         j['authorization_sha']==a['authorization_sha']==authorization(state,j),'signed-assignment')
    need(set(j['bindings'])==set(roles) and j['bindings']==a['bindings'] and
         len(set(a['bindings'].values()))==len(roles) and
         set('slot:'+v for v in a['bindings'].values())<=set(j['locks']) and
         not set(j['locks']).intersection(ctx['other_locks']) and
         not {'input:swg-console','surface:wine-swg','driver:local-node'}.intersection(j['locks']) and
         'driver:local-node' not in ctx['other_locks'] and j['id'] not in state['holds'] and
         type(ctx['other_count']) is int and 0<=ctx['other_count']<=10-len(roles),'capacity')
    need(ctx['measured']=={k:a[k] for k in ('generation','build','setup','chat','auto766','player_utility',
                                            'manifest','input_sha','player_source','client')},'release')
    return True

class Supervisor:
    def __init__(self,a,host):
        self.host=host
        self.a=deepcopy(a)
        self.pin=fingerprint(a)
        self.channels={}
    def now_ms(self):return self.host.now_ms()
    def authorized(self,a):
        need(fingerprint(a)==self.pin)
        return check_projection(a,self.host.verified(a['id'],a['attempt']))
    def _check(self,p):
        need(p==self.pin and self.authorized(self.a))
    def reserve_once(self,a):
        self._check(fingerprint(a))
        return self.host.reserve_once(a)
    def site_current(self,p):
        self._check(p)
        return self.a['recipe']==SOLO and self.host.site_current(p) is True
    def ledger(self,p):
        self._check(p)
        return self.host.ledger_excluding_current(p)
    def birth_verified(self,p,r,b,c):
        self._check(p)
        return self.host.birth_verified(p,r,b,c)
    def sent_once(self,p,actor,command,event):
        self._check(p)
        need(self.a['recipe']==SOLO and command=='pvp' and actor==self.channels['actor'][0])
        return self.host.sent_once(p,actor,command,event)
    def retain(self,p,r,phase,pins):
        self._check(p)
        return self.host.retain(p,r,phase,pins)
    def publish_once(self,p,r,actor,proof,permit):
        self._check(p)
        need(r in self.a['bindings'] and r not in self.channels)
        self.channels[r]=None
        with self.host.open_exclusive(p,r,actor) as f:
            stamp=f.identity()
            need(channel1221('begin',actor,stamp,permit,proof,'setup',f.identity,f.names,f.read,f.publish))
            self.channels[r]=(actor,stamp,permit,proof)
        return True
    def snapshot(self,p,r,actor,phase):
        self._check(p)
        who,stamp,permit,proof=self.channels[r]
        need(who==actor)
        with self.host.open_bound(p,r,actor,stamp) as f:
            return channel1221('poll',actor,stamp,permit,proof,phase,f.identity,f.names,f.read,None)

def dispatch1221(approval,host):
    return Dispatch(approval,Supervisor(approval,host))
