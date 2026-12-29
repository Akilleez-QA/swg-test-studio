"""Internal W8 owner binding after both fresh Enter approvals. No public entry."""
from copy import deepcopy
from secrets import token_hex
import admission1628 as admission
from admission1628 import CASE,ERR,ROLES,wire,pin,q,phase825,require
from paired1617 import Lane
from supervisor1640 import Supervisor
from fresh_operator import _task
from fresh_input import FIELDS

class Protected:
    def __init__(self,ctx,bundle,store):
        self.ctx,self.bundle,self.store=ctx,bundle,store
        self.first=self.host=self.bound=None
        self.lanes={}
        self.closed=False
        self.peers={k:token_hex(16) for k in ROLES}
        require(ctx[1]=='W8' and len(set(self.peers.values()))==2,ERR)

    def _verify(self,state):
        b=self.bundle
        j=q._current(self.ctx,state,CASE,b['job']['attempt'])
        require(not self.closed and j['phase1628'] is True and j['driver_active'] is True and
                j['driver_owner']==b['owner'] and j['tester']=='W8' and phase825.ready(state,j)
                and b['guard'].checked(j) is True,ERR)
        for k in ROLES:
            require(b['tasks'][k]==_task(j,k) and b['tickets'][k]==phase825.ticket(self.ctx,j,k)
                    and j['births'][k]['profile']==pin(b['profiles'][k]),ERR)
        self.active_job=deepcopy(j)
        return j

    def begin(self):
        require(not self.closed and not self.lanes and self.first is None,ERR)
        b=self.bundle
        try:
            with q.transaction(*self.ctx) as (_,state):
                j=self._verify(state)
                require(not j.get('gift1595') and j['action'] is False,ERR)
                for k in ROLES:
                    t,e=b['tasks'][k],b['events'][k]
                    require(t['kind']=='ordinary' and t['plan_kind']=='protocol' and
                        t['scope766']=='C766AUTO' and type(e['processed']) is int and
                        0<=admission.qtime()-e['processed']<120000 and
                        e==dict({f:t[f] for f in FIELDS},control='enter-world',event='keypress',
                               source='tester',processed=e['processed']),ERR)
                    self.lanes[k]=Lane(b['tickets'][k],b['profiles'][k],j['births'][k],b['guard'])
            for lane in self.lanes.values():
                require(lane.arm()==lane.request_sha and wire.pin(lane.request_sha),ERR)
            a,p=self.lanes.values()
            require(a._nonce!=p._nonce and a.request_sha!=p.request_sha and
                    a._actor!=p._actor and a._creation_sha!=p._creation_sha,ERR)
            self.start=max(a._start,p._start)
            self.end=min(a._end,p._end,j['deadline']*1000)
            self.first={k:dict(actor=x._actor,peer=self.peers[k],session=x._nonce,
                    attempt=j['attempt'],generation=j['generation'],openedAt=self.start,
                    expiresAt=self.end) for k,x in self.lanes.items()}
            return deepcopy(dict(identities=self.first,tasks=b['tasks'],events=b['events'],
                        profiles=b['profiles'],decisions=self.decisions()))
        except BaseException:
            self.closed=True
            raise

    def decisions(self):
        require(self.first and self.start<=admission.qtime()<self.end,ERR)
        with q.transaction(*self.ctx) as (_,state):
            j=self._verify(state)
            out={}
            for k,x in self.lanes.items():
                require(x._phase=='setup' and x._ticket['role']==k and
                        x._ticket['recipe']==ROLES[k] and x._ticket['slot']==j['bindings'][k]
                        and x._actor==self.first[k]['actor'] and x._nonce==self.first[k]['session']
                        and x._creation_sha==j['births'][k]['creation_receipt_sha'],ERR)
                # These are supervisor decisions only. Server readiness is independently verified.
                out[k]=dict(self.first[k],current=True,clear=True,ordinary=True)
        require(admission.qtime()<self.end,ERR)
        return out

    def bind(self,bags,owner):
        require(self.host is None and self.bound is None and type(bags) is dict and
                set(bags)==set(ROLES) and all(wire.ident(v) for v in bags.values()),ERR)
        controls=self.decisions()
        require(len(set(bags.values())|{v['actor'] for v in controls.values()})==4,ERR)
        g=dict(ticket='SWG-1198',scene='tatooine',attempt=self.first['actor']['attempt'],
               generation=wire.GENERATION,build=wire.BUILD,openedAt=self.start,expiresAt=self.end)
        for k,r in zip(ROLES,'ab'):
            x=self.lanes[k]
            g[r]=dict(actor=x._actor,session=x._nonce,bag=bags[k],tester='W8',recipe=ROLES[k],
                    requestSha=x.request_sha,birthSha=x._creation_sha,ordinary=controls[k]['ordinary'],
                    fresh=True,approved=controls[k]['clear'])
        with q.transaction(*self.ctx) as (_,state):
            self._verify(state)
            self.bound=admission.snapshot(self.ctx,state,g)
        self.host=Supervisor(self.ctx,self.bound,self.store,*self.lanes.values(),owner)
        return deepcopy(self.bound)
