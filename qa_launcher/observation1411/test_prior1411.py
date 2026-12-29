import unittest
from receipts1398 import *

def make(op):
    c,w,r=op
    h=dict(case=c,tester=w,recipe=r,actor='22',attempt='1'*32,generation='2'*64,native='3'*64,
           created=1000,expires=200000,birth='4'*64,authorization_sha='5'*64,
           lifeday='false',year_absent=True,exclusive_site=SITE)
    prefix='|'.join(('A766',w,r,'22',h['attempt'],h['generation'],h['native'],'6'*32,'1000','1500','181500'))
    proof='|'.join((prefix,h['birth'],h['authorization_sha']))
    permit=prefix+'|'+sha(proof)
    h['request_sha']=sha(permit)
    row=dict(status='ready',actor='22',recipe=r,attempt=h['attempt'],generation=h['generation'],
             nonce='6'*32,request_sha=h['request_sha'],observed_ms=3000)
    files={'request.permit':permit,'creation.proof':proof,'setup.used':permit}
    return h,files,row

class Checks(unittest.TestCase):
 def test_prior(self):
    h,f,row=make(WAY)
    r=dict(row,case_id=WAY[0],scene='tatooine',controller='33',sample_ms=2500,
        member=False,selector=None,active=False,pending_seconds=-1)
    for v in [-1,0,1,730]:
        f['setup.json']=json.dumps(dict(r,pending_seconds=v))
        self.assertEqual(prior(h,f)['pending_seconds'],v)
    for change in [dict(active=True),dict(selector='all'),dict(controller='22'),dict(sample_ms=3100),
                   dict(pending_seconds=False),dict(pending_seconds=-2),dict(pending_seconds=731),dict(scene='talus')]:
        self.assertRaises(ValueError,prior,h,f|{'setup.json':json.dumps(r|change)})
    for change in [dict(tester='W7'),dict(lifeday='true'),dict(native='9'*64),dict(year_absent=False)]:
        self.assertRaises(ValueError,prior,h|change,f)
    for k in f:
        self.assertRaises(ValueError,prior,h,f|{k:'0'})
 def test_fixture(self):
    h,f,row=make(ENT)
    a=[3528,5,-4804]
    b=[3528,5,-4801]
    r=dict(row,fixture='birth1391',scene='tatooine',parent='0',target='44',actor_xyz=a,world_xyz=a,
        target_xyz=b,target_world_xyz=b,posture=0,level=90,solo=True,specialty='intEntertainer',
        template='object/tangible/terminal/terminal_mission_entertainer.iff',profession='entertainer_1a',
        until_ms=32000,range=3)
    f['setup.json']=json.dumps(r)
    for change in [dict(target='22'),dict(fixture='old'),dict(until_ms=33001),dict(target_xyz=a),
                   dict(solo=False),dict(range=0),dict(level=True),dict(until_ms=3000)]:
        self.assertRaises(ValueError,terminal,h,f|{'setup.json':json.dumps(r|change)})
    for mark in ('abort','done'):
        t=finish_bytes(h,f,mark=='done')
        self.assertEqual(t,('T1391|'+h['request_sha']+'|'+sha(f['setup.json'])+'|44|'+mark).encode())
        res=dict(row,observed_ms=6000,fixture='birth1391',target='44',child='45',end=mark,absent=True,map_visible=False)
        rows=f|{'terminal.done':t.decode(),'result.json':json.dumps(res)}
        self.assertEqual(cleanup(h,rows),mark)
        self.assertRaises(ValueError,finish_bytes,h,rows,True)
        for change in [dict(child='44'),dict(absent=False),dict(map_visible=True),dict(target='49')]:
            self.assertRaises(ValueError,cleanup,h,rows|{'result.json':json.dumps(res|change)})

class ManagedPrior(unittest.TestCase):
 def test_read_once(self):
    import wayfar1403 as w
    from types import SimpleNamespace as NS
    from unittest.mock import patch
    h,f,row=make(WAY)
    f['setup.json']=json.dumps(dict(row,case_id=WAY[0],scene='tatooine',controller='33',sample_ms=2500,
        member=True,selector=None,active=False,pending_seconds=0))
    x=NS(_ticket=dict(h,id=h['case'],expires=200),_created=h['created'],_actor=h['actor'],_creation_sha=h['birth'],
       request_sha=h['request_sha'],_permit=f['request.permit'],_proof=f['creation.proof'],_start=1500,_end=181500,
       _call=lambda op,phase:(json.dumps(f),True),_phase='setup')
    args=(dict(id=WAY[0],scope=h['authorization_sha'],attempt=h['attempt']),NS(quiet=lambda:True,matched_clocks=2),x,None)
    with patch.object(w,'NATIVE',h['native']),patch.object(w,'_ms',lambda:3100):
        self.assertEqual(w.run(*args)['prior']['pending_seconds'],0)
        self.assertRaises(ValueError,w.run,*args)
        x._phase='setup'
        f['setup.used']='other'
        self.assertRaises(ValueError,w.run,*args)
