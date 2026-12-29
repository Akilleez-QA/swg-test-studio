import unittest, json, time
from types import SimpleNamespace as NS
import direct as w
from receipts1398 import sha,WAY
NATIVE='8'*64
class Direct(unittest.TestCase):
 def test_direct(self):
    now=int(time.time()*1000)-10
    a,b,c=WAY
    t=dict(id=a,tester=b,recipe=c,attempt='a'*32,generation='b'*64,authorization_sha='c'*64,expires=now//1000+360)
    p=['A766',b,c,'22',t['attempt'],t['generation'],NATIVE,'d'*32,str(now),str(now),str(now+180000)]
    proof='|'.join(p+['e'*64,t['authorization_sha']])
    permit='|'.join(p+[sha(proof)])
    x=NS(_ticket=t,_nonce=p[7],_phase='setup',_created=now,_start=now,_end=now+180000,_actor='22',_proof=proof,_permit=permit,
        _creation_sha='e'*64,request_sha=sha(permit))
    common=dict(recipe=c,actor='22',attempt=t['attempt'],generation=t['generation'],nonce=p[7],request_sha=sha(permit),observed_ms=now+2)
    r=dict(status='ready',case_id=a,scene='tatooine',enabled=False,member=True,selector=None,active=False,sample_ms=now,elapsed_ms=2)
    def read(op,phase):
        self.assertEqual((op,phase),('poll','setup'))
        return json.dumps({'setup.json':json.dumps(common|r),'setup.used':permit,'request.permit':permit,'creation.proof':proof}),True
    x._call=read
    def run():
        return w.run(dict(id=a,scope=t['authorization_sha'],attempt=t['attempt']),NS(matched_clocks=2,quiet=lambda:True),x,native=NATIVE,clock=lambda:now+10)
    self.assertTrue(run()['prior']['member'])
    self.assertRaises(ValueError,run)
    x._phase='setup'
    r={'status':'hold','reason':'wayfar-planet-id'}
    self.assertEqual(run(),{'issue':'setup-hold-wayfar-planet-id'})
