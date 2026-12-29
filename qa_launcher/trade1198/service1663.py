"""Confined, in-order private worker requests. No public API or queue admission."""
from copy import deepcopy
from admission1628 import ERR,require,pin,qtime,ROLES
from exit1619 import project1619
from close1717 import project1717

class Connection:
    def __init__(self,protected,process,send,receive):
        self.parent,self.process,self.send,self.receive=protected,process,send,receive
        self.id=0
        self.closes={}
        self.traces={}
        self.baseline=None
        self.baseline_at=None
        self.result=self.request=self.exit=None
        self.failed=False
        self.projection=None

    def diagnostics(self):
        return dict(closes=project1717(self.closes),traces=deepcopy(self.traces),baseline=deepcopy(self.baseline),
                    returncode=self.process.poll(),baseline_at=self.baseline_at)

    def live(self):
        return (not self.failed and not self.closes and self.process.poll() is None and
                self.parent.start<=qtime()<self.parent.end)

    def current(self,original):
        # Called within the authenticated board transaction. Reuse its current
        # job and verify the original OS driver lease without a second writer.
        return (self.live() and pin(original)==pin(self.parent.bound)
                and self.parent.bundle['guard'].checked(self.parent.active_job) is True)

    def stock_enabled(self,args):
        req=self.request
        return (self.live() and req['op']=='arm' and req['payload']['request']['kind']=='dispatch'
                and req['payload']['request']['args']==args and
                self.parent.host.active==(req['payload']['reservation'],req['payload']['request'])
                and self.parent.host.draft is None and self.parent.host.armed is False)

    def converged(self,res,ids):
        require(self.live() and self.request['op']=='issue' and
                res==self.request['payload']['reservation'] and len(ids)==len(set(ids))==3,ERR)
        self.send(dict(id=self.id,op='converge',decisions=self.parent.decisions(),reservation=res,units=ids))
        answer=self.receive(self.parent.end)
        if answer.get('op')=='close':
            self.closed(answer)
            return False
        return self.live() and pin(answer)==pin(dict(id=self.id,op='measured',units=ids))

    def closed(self,msg):
        k=msg['role']
        require(k in ROLES and k not in self.closes and set(msg)=={'op','role','row','trace'} and
                msg['op']=='close' and msg['row']['peer']==self.parent.peers[k] and
                set(msg['row'])=={'peer','frame','previous_frame','leave_requested','world_entered'},ERR)
        trace=msg['trace']
        require(type(trace) is dict and set(trace)=={'sit','logout','reply'} and
                type(trace['sit']) is bool and type(trace['logout']) is bool and
                trace['reply'] in (None,'connecting','authorizing','selecting','loading','ready','leaving'),ERR)
        self.traces[k]=deepcopy(trace)
        self.closes[k]=deepcopy(msg['row'])

    def handle(self,msg):
        if msg['op']=='baseline':
            row=msg['row']
            require(self.baseline is None and self.result is None and self.id==1 and self.parent.bound and
                    set(msg)=={'op','row'} and type(row) is dict and
                    set(row)=={'samples','lane','field','current','terminal','expected','actual','actor','partner'} and
                    row['lane'] in ('actor','partner','pair') and
                    row['field'] in "current closed decision stopped window observer owner-veto preexisting-trade partner-hostile interference logout scene event-scope root-change index-bound supervisor-clear current-owner clock scene-ready revision peer-binding root-life bag ground range direct-link direct-count missing-child bag-alias state-unavailable root-baselines child-baselines index index-declined phase owner peer-change roots lifetimes inventory child-missing inventory-alias ready bind view-provider worker-raw worker-receive worker-applied1613 worker-ready1613 worker-bind ordinary-frame combat notice blocked-page receive-provider owner-provider role-elevated combat-active piloting posture-unsafe ground-unsafe self-frame self-ended self-scene combat-frame posture-frame frame page clear ordinary provider".split() and
                    all(type(row[k]) is bool for k in ('current','terminal')) and
                    (row['terminal'] or not row['current']) and
                    all(v is None or type(v) is bool or type(v) in (int,float) and abs(v)<=10000000
                        for v in (row['expected'],row['actual'])) and
                    all(v is None or type(v) is int and 0<=v<=10000000
                        for v in (row['actor'],row['partner'])),ERR)
            require(type(row['samples']) is dict and set(row['samples'])=={'actor','partner'},ERR)
            for v in row['samples'].values():
                if v is None:continue
                require(type(v) is dict and set(v)=={'self','other','bag','children','incomplete','distance'}
                        and all(type(v[k]) is bool for k in ('self','other','bag'))
                        and all(type(v[k]) is int for k in ('children','incomplete'))
                        and 0<=v['incomplete']<=v['children']<=50000
                        and (v['distance'] is None or type(v['distance']) in (int,float) and 0<=v['distance']<=1e7),ERR)
            self.baseline=deepcopy(row)
            self.baseline_at=qtime()
            self.failed=True
            return
        if msg['op']=='close':
            return self.closed(msg)
        if msg['op']=='result':
            require(not self.failed and self.result is None and self.parent.host is not None and
                    set(msg)=={'op','answer'} and type(msg['answer']['host']) is dict,ERR)
            self.result=deepcopy(msg['answer'])
            return
        require(self.live() and self.result is None and self.request is None and
                set(msg)=={'id','op','payload'} and type(msg['id']) is int and msg['id']==self.id+1,ERR)
        self.id+=1
        self.request=deepcopy(msg)
        op,payload=msg['op'],msg['payload']
        try:
            if op=='bind':
                require(self.id==1,ERR)
                value=self.parent.bind(payload,self)
            else:
                require(op in ('reserve','issue','commit','arm') and self.parent.host and
                        type(payload) is dict and set(payload)=={
                         'reserve':{'request'},'issue':{'request','reservation'},
                         'arm':{'request','reservation'},'commit':{'request','reservation','evidence'}
                        }[op],ERR)
                value=self.parent.host.exchange(op,payload)
            controls=self.parent.decisions()
            require(self.live(),ERR)
            self.send(dict(id=self.id,op='response',value=value,decisions=controls))
        except BaseException:
            self.failed=True
            raise
        finally:
            self.request=None

    def finish(self):
        require(self.projection is None and self.parent.bound is not None,ERR)
        g=self.parent.bound['grant']
        slots=self.parent.bound['bindings']
        for k,row in self.closes.items():
            who=g['a' if k=='actor' else 'b']
            row.update(slot=slots[k],generation=g['generation'],attempt=g['attempt'],
                actor=who['actor'],nonce=who['session'],request_sha=who['requestSha'],
                creation_receipt_sha=who['birthSha'])
        self.exit=dict(returncode=self.process.poll(),**{k:g[k] for k in ('attempt','generation','build')})
        self.parent.closed=True
        def verify(kind,grant,bindings,peers,data):
            if grant!=g or bindings!=slots or peers!=self.parent.peers:return False
            if kind=='binding':return data is None
            if kind=='process':return data==self.exit and data['returncode']==self.process.poll()
            if kind not in self.closes or data!=self.closes[kind]:return False
            return data['frame']!='loggedOut' or self.traces.get(kind)==dict(sit=True,logout=True,reply='leaving')
        self.projection=project1619(g,slots,self.parent.peers,self.closes,self.exit,verify=verify)
        return deepcopy(self.projection)
