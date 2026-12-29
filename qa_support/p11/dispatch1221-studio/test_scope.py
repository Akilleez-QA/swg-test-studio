import unittest
from contextlib import nullcontext
from dispatch import *
from supervisor import dispatch1221,authorization
from test_dispatch import Memory

class Local(Memory):
    def __init__(self,recipe):
        super().__init__(recipe)
        a=self.a
        member={'capabilities':['protocol']}
        state=dict(instance='synthetic',inode=10,epoch=1,now=self.now_ms()//1000,realm=dict(generation=a['generation']),holds={})
        job={k:a[k] for k in ['attempt','id','tester','recipe','bindings','generation']}
        job.update(parent=sha('parent'),request_sha=sha('request'),epoch=1,member=fingerprint(member),
                   serial=1,revision=sha('code'),deployment=sha('release'),issued=state['now'],deadline=a['expires'],
                   plan={'expires':a['expires']},locks=['slot:'+v for v in a['bindings'].values()])
        a['authorization_sha']=job['authorization_sha']=authorization(state,job)
        self.ctx=dict(who=a['tester'],assigned_by='W1',member=member,state=state,job=job,current=True,
                      inputs=a['sources'],ordinary=True,fresh=True,other_count=2,competing_tester=False,
                      other_locks=['input:swg-console','surface:wine-swg'],deployment=job['deployment'],
                      revision=job['revision'],measured={k:a[k] for k in
                      ('generation','build','setup','chat','auto766','player_utility','manifest','input_sha','player_source','client')})
    def verified(self,case,attempt):return self.ctx
    def ledger_excluding_current(self,p):return [],[]
    def open_exclusive(self,p,r,actor):
        need(r not in self.files)
        self.files[r]={}
        return self.open_bound(p,r,actor,None)
    def open_bound(self,p,r,actor,stamp):
        f=self.files[r]
        class Slot:
            def names(self):return f.keys()
            def identity(self):return (r,actor)
            def read(self,k):return f[k]
            def publish(self,k,v):
                need(k not in f)
                f[k]=v
        return nullcontext(Slot())

class Check(unittest.TestCase):
    def test_paths(self):
        for recipe in (SOLO,PAIR):
            m=Local(recipe);d=dispatch1221(m.a,m);d.starters();d.publish(m.births,m.profiles);d.host_task()
            for r in m.births:
                m.receipt(r)
                d.receive(r,'setup')
            if recipe==SOLO:
                d.pvp_sent('sent')
                for k in ('declared','landing'):
                    m.receipt(phase=k);d.receive('actor',k)
            self.assertEqual(set(d.handoff()),set(m.births))
    def test_conflicts(self):
        for k,v in [('who','W7'),('current',False),('other_locks',['slot:qa02']),('other_count',9),
                    ('competing_tester',True),('member',{'capabilities':[]}),('revision',sha('different'))]:
            m=Local(PAIR);m.ctx[k]=v
            with self.assertRaises(ValueError):dispatch1221(m.a,m)
            self.assertFalse(m.reserved)
    def test_hold_after_first(self):
        m=Local(PAIR);d=dispatch1221(m.a,m);d.starters();d.publish(m.births,m.profiles)
        m.receipt();d.receive('actor','setup')
        m.ctx['state']['holds'][m.a['id']]=True
        with self.assertRaises(ValueError):d.receive('partner','setup')
        self.assertTrue(d.held)
