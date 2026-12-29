from recipe import *
import unittest
from copy import deepcopy

class TrialChecks(unittest.TestCase):
    def setUp(self):
        self.b=dict(case=CASE,actor='subject',generation='next',attempt='first',creation='birth',
            exclusive=True, fresh=True,ordinary=True,variant='regular',sources=SCRIPTS,
            participantTrace=True,scene='mustafar',caveAvailable=True)
        self.phases=[]
        prior='birth'
        for name in PHASES:
            self.phases.append(dict(self.b,prior=prior,phase=name,observed=True,digest=name,
                spent=name!='READ',bootstrapProcessed=True))
            prior=name
        self.row=dict(self.b,prior=prior,trials={k:dict(completed=True,rewardReceived=False,
            activeMask=0,completedMask=0) for k in TRIALS},G946=True,
            G946X='G946X regular main=12 visible=3 raw=Integer value=1 pending=false',
            template=STONE,active={MAIN:[12,1],VISIBLE:[3,1]},flag=1,origin='creation-fixture',
            tick=1,v6Tick=1,completedLair=False,retryMarker=False,grouped=False,god=False,
            mounted=False,pending=False,priorUse=False,inside=False,otherPlayers60m=False,
            priorInstance=False,ground=True,visible=True,stationary=True,exterior=True,
            traceBound=True,position=[-2694,42,6077],stone=[-2693.5,42.5,6075.6])

    def test_receipt(self):
        self.assertEqual(pre_use(self.b,self.phases,self.row),'READ')
        for k,v in self.row.items():
            if type(v) is bool:
                self.assertRaises(ValueError,pre_use,self.b,self.phases,dict(self.row,**{k:not v}))
        for delta in [dict(flag=True),dict(generation='old'),dict(tick=2),dict(stone=[-2688,42,6077]),
                      dict(active={}),dict(origin='legacy')]:
            self.assertRaises(ValueError,pre_use,self.b,self.phases,{**self.row,**delta})

    def test_chain(self):
        for p in range(len(PHASES)):
            bad=deepcopy(self.phases)
            bad[p]['actor']='another'
            self.assertRaises(ValueError,pre_use,self.b,bad,self.row)
            self.assertRaises(ValueError,pre_use,self.b,self.phases[:p],self.row)

    def test_trials(self):
        self.assertEqual(len(set(TRIALS)),9)
        src=Path(__file__).with_name('BirthTrials.h').read_text()
        for k in TRIALS:
            self.assertEqual(src.count('"'+k+'"'),1)
            r=deepcopy(self.row)
            r['trials'][k]['rewardReceived']=True
            self.assertRaises(ValueError,pre_use,self.b,self.phases,r)
            del r['trials'][k]
            self.assertRaises(ValueError,pre_use,self.b,self.phases,r)

class Intent(unittest.TestCase):
    def test_delivery(self):
        plan=dict(designated='tester',kind='protocol',generation='1'*64,
                  scenes=['tatooine','mustafar'],roles={'actor':['qa01']},expires=900)
        job=dict(id=CASE,recipe='vartonis946',spec=recipe(),tester='tester',status='running',
                 stage='creating',attempt='4'*32,generation='1'*64,member='2'*64,
                 authorization_sha='3'*64,plan=plan,action=False,events=[],
                 deployment=dict(sources=SCRIPTS,participantTrace=True),bindings=dict(actor='qa01'),
                 locks=['slot:qa01'],deadline=300)
        sent=set()
        def reserve(attempt,raw):
            need(attempt not in sent)
            sent.add(attempt)
            self.assertEqual(json.loads(raw)['expires'],300)
            return sha256(raw).hexdigest()
        def invoke(j):
            return creation_intent(lambda:deepcopy(j),reserve,'5'*64,'6'*64)
        for delta in [dict(birth={}),dict(tester='wrong'),dict(action=True),
                      dict(stage='retired'),dict(locks=[]),dict(bindings={'actor':'qa02'})]:
            self.assertRaises(ValueError,invoke,{**job,**delta})
        self.assertFalse(sent)
        self.assertEqual(len(invoke(job)),64)
        self.assertRaises(ValueError,invoke,job)

class Trace(unittest.TestCase):
    def test_window(self):
        from unittest.mock import patch
        row=dict(case=CASE,matchedSources={'fixture':'synthetic'},ordinary=True,fresh=True,
            exclusive=True,pedestalReached=False,pending=False,armed=False,actor='42',
            creationActor='42',tag='obitest',stage='outside',scene='mustafar',endMs=5000000)
        with patch('recipe.trace_inputs',return_value=row['matchedSources']):
            self.assertEqual(trace_window(lambda:row,b'',row['tag'],1000,3601000),
                (CASE+'.arm',b'obitest 42 1000 3601000','obitest.1356.tsv'))
            self.assertRaises(ValueError,trace_window,lambda:row,b'',row['tag'],1000,3601001)
            for k,v in [('actor','43'),('armed',True),('pending',True),('stage','inside')]:
                self.assertRaises(ValueError,trace_window,lambda:{**row,k:v},b'',row['tag'],1,2)
        self.assertRaises(ValueError,trace_inputs,b'{}')
