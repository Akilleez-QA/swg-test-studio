from contextlib import nullcontext
from types import SimpleNamespace as NS
import unittest
from observer import *
class Host(unittest.TestCase):
 def test_one(self):
    m={'W2':dict(actor='W2',capabilities=['gui'],surfaces=['alias','qa'])}
    s=dict(instance='i',realm=dict(instance='i',generation='1'*64,build='2'*64,scenes=['tatooine']),
        setup=dict(surfaces={'alias':'SWG-CONSOLE','qa':'other'}),members=m,holds={})
    q=NS(pull=NS(configure=lambda x:x,member_ok=lambda a,b,c:m[c]),_held=lambda *a,**k:[],
         realm=NS(healthy=lambda s:True))
    self.assertRaises(ValueError,prepare,None,s,q,'W2','alias','i')
    p=prepare(None,s,q,'W2','qa','i')
    calls=[]
    def birth(lease):
        calls.append('birth')
        return dict(birth='3'*64,ordinary=True,created='7'*64,selected='7'*64,roster=('7'*64,),reservation='6'*64)
    keys=('desktop_id','input_channel_id','prefix_id','installation_id','recovery_root_id')
    seat=dict(surface='qa',input='other',owner='W2',registered=True,client_source=CLIENT,
              image='4'*64,exclusive=True,**{k:str(i)*64 for i,k in enumerate(keys,1)})
    protected=[{k:'a'*64 for k in keys}]
    for k in keys:
        self.assertRaises(ValueError,isolate,p,seat|{k:'a'*64},protected)
    pair=dict(p,birth='3'*64,client=seat['image'],session='5'*64)
    view=dict(pair,resources=isolate(p,seat,protected),focused=True,unlocked=True,owner='W2',running_client=seat['image'])
    self.assertRaises(ValueError,foreground,p,seat,protected,view|dict(focused=False),pair['birth'])
    window=NS(identity=lambda:view,measure=lambda:pair,settled_wayfar_view=lambda phase:None)
    host=NS(desktop_inventory=lambda lease:(seat,protected),admit_gui_once=lambda p:nullcontext(1),verify=lambda *a:True,
        reservation=lambda lease:dict(p,case='W1-1163',role='actor',recipe='wayfar1197',
            commitment='6'*64,empty_before=True,exclusive=True),
        create_ordinary_once=birth,ordinary_foreground=lambda *a:nullcontext(window),retain=lambda *a:a[-1])
    op=Observer(p,host)
    self.assertEqual(op.observe(),('unknown',)*3)
    self.assertRaises(ValueError,op.observe)
    host.verify=lambda *a:False
    self.assertRaises(ValueError,Observer(p,host).observe)
    self.assertEqual(calls,['birth'])
    host.verify=lambda *a:True
    for change in (dict(selected='8'*64),dict(reservation='9'*64),dict(roster=()),dict(ordinary=False)):
        host.create_ordinary_once=lambda lease:birth(lease)|change
        self.assertRaises(ValueError,Observer(p,host).observe)
