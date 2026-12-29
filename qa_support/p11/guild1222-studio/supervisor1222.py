"""Same-process bridge for W2. No intake or runtime without the approved release."""
from copy import deepcopy
import intake1222 as i
from supervisor import dispatch1221
from dispatch import need, GUILD_ONLY

def project(j):
    d=j['deployment']
    need((d['input_sha'],d['auto766'],d['player_source'])==GUILD_ONLY and
         j['id']==i.CASE and j['recipe']==i.PAIR and j['tester']==i.WHO and
         j['status']=='running' and j['stage']=='creating' and j['started'] is not None and
         not j['driver_active'] and not j['action'] and not j['events'],'not a fresh pair')
    a={k:d[k] for k in ('generation','build','setup','chat','auto766','player_utility','manifest','input_sha','player_source','client')}
    need(a['generation']==j['generation'] and j['plan']['kind']=='protocol' and
         j['plan']['designated']==i.WHO and j['plan']['scenes']==['tatooine'] and
         j['bindings'].keys()==set(i.ROLES) and len(set(j['bindings'].values()))==2,'scope')
    a.update({k:j[k] for k in ('id','recipe','attempt','tester','authorization_sha','bindings')})
    a.update(sources=i.SOURCES,expires=min(j['deadline'],j['plan']['expires']),
        scope766='C766AUTO',scene='tatooine',kind='ordinary',plan_kind='protocol')
    return deepcopy(a)

class Exchange:
    def __init__(self,job,host):
        self.a=project(job)
        self.d=dispatch1221(self.a,host)
        self.waiting=set(i.ROLES)
        self.ready=False
    def prepare(self,create_pair):
        births,profiles=create_pair(self.d.starters())
        self.d.publish(births,profiles)
        tasks=self.d.host_task()
        task={k:self.a[k] for k in ('id','recipe','tester','attempt','generation','authorization_sha','bindings','scene')}
        task.update(births=births,profiles=profiles)
        self.ready=True
        return deepcopy((task,tasks,self.a))
    def poll(self):
        need(self.ready and self.waiting,'inactive or completed')
        for r in i.ROLES:
            if r in self.waiting and self.d.receive(r,'setup') is not None:
                self.waiting.remove(r)
        if self.waiting:return None
        return self.d.handoff()

def operate(ctx,attempt):
    need(i.RELEASE is not None and ctx[1]=='W2','inactive')
    host=i.RELEASE.foreground(ctx,i.CASE,attempt)
    host.require_bound_inputs()
    job=i.begin(ctx,attempt)
    try:
        exchange=Exchange(job,host)
        task,tasks,a=exchange.prepare(host.create_pair)
        return host.run_bound_pair(task,tasks,a,exchange.poll)
    finally:
        host.retain_actual_disposition()
