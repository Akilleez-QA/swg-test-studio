import unittest
from dispatch import *
from channel import channel1221

class Memory:
    def __init__(self,recipe):
        case,tester,roles,sources=SPECS[recipe]
        self.files={}; self.reserved=False;self.allowed=True
        self.a=dict(id=case,recipe=recipe,tester=tester,sources=sources,attempt='a'*32,
          kind='ordinary',scope766='C766AUTO',plan_kind='protocol',scene='tatooine',
          input_sha=COMBINED[0],auto766=COMBINED[1],player_source=COMBINED[2],
          generation=sha('generation'),authorization_sha=sha('approval'),build=GAME,setup=SETUP,chat=CHAT,
          player_utility=sha('compiled-fixture'),client=sha('client'),manifest=sha('synthetic'),
          expires=self.now_ms()//1000+200,bindings={r:'qa0'+str(i+1) for i,r in enumerate(roles)})
        self.profiles={};self.births={}
        for i,r in enumerate(roles):
            actor=str(100+i*100)
            p=self.profiles[r]=dict(username='qa'+str(i)*13,characterId=actor,scene='tatooine')
            self.births[r]=dict(status='created',slot=self.a['bindings'][r],attempt=self.a['attempt'],
              profile=fingerprint(p),actor='actor_'+fingerprint(['object',actor]),account='account_'+fingerprint(['user',p['username']]),
              roster_confirmed=True,created_ms=self.now_ms()-1,creation_receipt_sha=sha(r))
    def authorized(self,a):return self.allowed and a==self.a
    def now_ms(self):return 1800000000000
    def site_current(self,p):return True
    def reserve_once(self,a):
        if self.reserved:return False
        self.reserved=True;return True
    def ledger(self,p):return [],[]
    def birth_verified(self,p,r,b,c):return b==self.births[r]
    def sent_once(self,p,a,c,e):return e=='sent' and c=='pvp'
    def retain(self,*a):return True
    def publish_once(self,p,r,a,proof,permit):
        self.files[r]={}
        return self.use(r,a,'begin','setup',proof,permit)
    def use(self,r,a,op,phase,proof,permit):
        f=self.files[r]
        def put(k,v):
            need(k not in f)
            f[k]=v
        return channel1221(op,a,1,permit,proof,phase,lambda:1,f.keys,f.__getitem__,put)
    def snapshot(self,p,r,a,phase):
        f=self.files[r]
        return self.use(r,a,'poll',phase,f['creation.proof'],f['request.permit'])
    def run(self):
        d=Dispatch(self.a,self)
        d.starters()
        d.publish(self.births,self.profiles)
        d.host_task()
        return d
    def receipt(self,r='actor',phase='setup',**changes):
        f=self.files[r];permit=f['request.permit']
        p=permit.split('|');f['setup.used']=permit
        row=dict(status='ready',actor=p[3],recipe=p[2],attempt=p[4],generation=p[5],nonce=p[7],
             observed_ms=self.now_ms(),request_sha=sha(permit))
        if p[2]==PAIR:
            row.update(zip(('registry','inventory','remote','datapad'),[str(int(p[3])+i) for i in range(1,5)]))
            row.update(guild_id=0,screen_room=1)
        else:
            first=phase=='setup'
            row.update(phase='combatant' if first else phase,pad='101',inventory='102',level=90,rank=1,
              faction='imperial',duty='combatant' if first else 'declared',treePlusPadOnly=True,
              scriptVerified=True,siteVerified=True,presenceEligible=None if first else True)
            if phase=='landing':row.update(parent='0',placementCount=1,position=[1,2,3],serverObserved=True)
        row.update(changes)
        f[phase+'.json']=json.dumps(row)

class Tests(unittest.TestCase):
    def test_pair(self):
        m=Memory(PAIR);d=m.run()
        self.assertIsNone(d.receive('actor','setup'))
        for r in ['partner','actor']:
            m.receipt(r);d.receive(r,'setup')
        self.assertEqual(len(d.handoff()),2)
        with self.assertRaises(ValueError):d.handoff()
        with self.assertRaises(ValueError):Dispatch(m.a,m)
    def test_solo(self):
        m=Memory(SOLO);d=m.run()
        m.receipt();d.receive('actor','setup');d.pvp_sent('sent')
        m.receipt(phase='declared');m.receipt(phase='landing')
        for k in ['declared','landing']:d.receive('actor',k)
        self.assertEqual(len(d.handoff()['actor']),3)
    def test_no_advance(self):
        for key,v in [('tester','W3'),('input_sha',GUILD_ONLY[0]),('generation',PARENT),('setup',sha('wrong'))]:
            m=Memory(SOLO);m.a[key]=v
            with self.assertRaises(ValueError):m.run()
        m=Memory(PAIR);m.births['partner']['creation_receipt_sha']=sha('actor')
        with self.assertRaises(ValueError):m.run()
        self.assertFalse(m.files)
    def test_solo_failure(self):
        for err in ['authority','drift','presence','send','late','missing']:
            m=Memory(SOLO);d=m.run();m.receipt();d.receive('actor','setup')
            if err!='send':d.pvp_sent('sent')
            m.receipt(phase='declared',presenceEligible=err!='presence')
            if err=='authority':m.allowed=False
            if err=='drift':m.files['actor']['setup.json']+=' '
            if err=='late':m.now_ms=lambda:1800000180001
            if err=='missing':del m.files['actor']['setup.used']
            with self.assertRaises(ValueError):d.receive('actor','declared')
            self.assertTrue(d.held)
    def test_pair_failure(self):
        for extra in [dict(guild_id=3),dict(inventory='201'),dict(screen_room=0),dict(actor='200'),dict(status='hold')]:
            m=Memory(PAIR);d=m.run();m.receipt('partner');d.receive('partner','setup');m.receipt(**extra)
            with self.assertRaises(ValueError):d.receive('actor','setup')
            with self.assertRaises(ValueError):d.handoff()
if __name__=='__main__':unittest.main()
