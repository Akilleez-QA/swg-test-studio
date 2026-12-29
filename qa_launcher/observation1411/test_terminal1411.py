from unittest import TestCase
from test_prior1411 import make,ENT,json,sha
from types import SimpleNamespace as NS
from exchange1176 import Exchange,wire
from batch_host1176 import complete
class Terminal(TestCase):
 def test_flow(self):
    h,f,row=make(ENT)
    a=[3528,5,-4804]
    b=[3528,5,-4801]
    r=dict(row,fixture='birth1391',scene='tatooine',parent='0',target='44',actor_xyz=a,world_xyz=a,
        target_xyz=b,target_world_xyz=b,posture=0,level=90,solo=True,specialty='intEntertainer',
        template='object/tangible/terminal/terminal_mission_entertainer.iff',profession='entertainer_1a',
        until_ms=32000,range=3)
    raw=json.dumps(r)
    setup=dict(raw=raw.encode(),row=r,sha=sha(raw),status='ready')
    for end in ['done','abort']:
        for changed in [{},dict(child='44'),dict(map_visible=True),dict(target='45'),dict(attempt='2'*32)]:
            calls=[]
            reply=dict(row,fixture='birth1391',target='44',child='45',end=end,absent=True,map_visible=False,observed_ms=3500)|changed
            def call(op,phase):
                calls.append((op,phase))
                if op=='end':return None,False
                return json.dumps(reply),True
            x=NS(_call=call,unchanged=lambda:True,_state='ready',_phase='setup',task={'id':ENT[0]},_end=37000,setup_sha=sha(raw))
            args=(x,setup,lambda:4000,end)
            if changed:self.assertRaises(ValueError,Exchange.finish1391,*args)
            else:self.assertEqual(Exchange.finish1391(*args),sha(json.dumps(reply)))
            self.assertRaises(ValueError,Exchange.finish1391,*args)
            self.assertEqual(calls,[('end','result'),('poll','result')])
 def test_complete(self):
    out=dict(measurement=dict(attempted=True,sent=True,measured=True,issue=None,level=90,solo=True,sequence=2,
       dancer=5550,musician=5750,matched=True),mode=ENT[2],issue=None,records={'list':'3'*64},measured=True,
       cleanup_sha='a'*64,removed=True,setup_sha='b'*64)
    self.assertTrue(complete(out))
    self.assertFalse(complete(dict(out,removed=False)))
    self.assertFalse(complete(dict(out,cleanup_sha=None)))
