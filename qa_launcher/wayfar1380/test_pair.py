import unittest
from types import SimpleNamespace
from paired import *
def h(n):return '%064x'%n
class Offline(unittest.TestCase):
 def test_transition(self):
    a={k:h(i) for i,k in enumerate([*CHANGE.values(),'auto766','setup',*range(18)],1)}
    b=a|{k:h(i) for i,k in enumerate([*CHANGE.values(),'auto766'],60)}
    rows={k:dict(prior_absent=False,inverse=a[v],forward=b[v]) for k,v in CHANGE.items()}
    old=dict(scenes=SCENES,build=a['build'],setup=a['setup'])
    index=lambda s:{k:s[v] for k,v in CHANGE.items()}|{'build/bin/ChatServer':h(90)}
    args=[a,b,rows,old,old|dict(build=b['build']),index(a),index(b)]
    self.assertTrue(transition(*args))
    for key in index(b):
        self.assertRaises(ValueError,transition,*args[:-1],args[-1]|{key:h(95)})
 def test_snow(self):
    p=dict(client=h(1),server=h(2),generation=h(3),birth=h(4),session=h(5),
       running_client=h(1),running_server=h(2),isolated=True,ordinary=True,fresh=True,
       client_source=CLIENT,server_source=SERVER)
    views=[dict(**p,phase=phase,enabled='true',year=None,effective_year='2011',active=i==1,endgame=False,events=['lifeday'] if i==1 else [],
        scene='tatooine',camera_outside=True,actor_outside=True,actor_xyz=[-4974,42,-6566],
        camera_xyz=[-4973,44,-6566],state_ms=t,last_load_or_move_ms=0,clip_start_ms=t+5001,
        clip_end_ms=t+8000,clip=h(20+i),life_day_flakes=i==1,ground_preserved=True,
        light_preserved=True,settled_view=True,appearance=PARTICLE)
        for i,phase in enumerate(('off','active','stopped')) for t in [10000*i]]
    self.assertEqual(assess(p,views),('observed',)*3)
    for edit in [dict(clip_start_ms=15000),dict(events=['lifeday2']),dict(session=h(66)),
                 dict(camera_outside=False),dict(clip=h(20)),dict(actor_xyz=[-4954,50,-6566])]:
        self.assertRaises(ValueError,assess,p,[views[0],views[1]|edit,views[2]])
    views[1]['life_day_flakes']=False
    views[2]['life_day_flakes']=True
    self.assertEqual(assess(p,views),('observed','unknown','contradiction'))
