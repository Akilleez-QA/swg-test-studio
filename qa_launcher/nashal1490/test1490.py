from bench import *
from contextlib import ExitStack
from types import SimpleNamespace
from unittest import TestCase,main
from unittest.mock import Mock
import fresh_operator as op, dearic1335 as d, fresh_exchange as x
case='Controller-P16-1194'
class Poll(TestCase):
    def setUp(self):
        self.stack=ExitStack();self.addCleanup(self.stack.close)
        self.j=dict(id=case,tester='W3',phase1441=True,attempt='a'*32,recipe='dearic1194')
        self.m=q._NashalHistory()
        self.state={'jobs':{s.c.MAINTENANCE:{'inspection':{}}},'now':1,'fresh766':{case:self.j}}
        def stub(mod,name,val):
            return self.stack.enter_context(patch.object(mod,name,return_value=val))
        self.a=stub(s,'accepted',{'marker':'ok'})
        self.live=stub(qa194,'accepted','ok')
        self.inspection=stub(q,'verify',True)
        self.scope=stub(review,'scope',True)
    def read(self):
        return self.m.deployment(Path('.'),self.state,self.j,pin(self.state))
    def test_scope(self):
        self.read()['marker']='bad'
        self.assertEqual(self.read()['marker'],'ok')
        self.assertEqual((self.a.call_count,self.live.call_count,self.scope.call_count,self.inspection.call_count),(1,1,1,1))
        self.state['holds']={'case':True}
        self.read()
        self.assertEqual(self.a.call_count,2)
        self.j['tester']='W8'
        with self.assertRaises(ValueError):self.read()
    def test_live(self):
        self.read()
        self.live.return_value='changed'
        with self.assertRaises(ValueError):self.read()
    def test_guard(self):
        import beta264
        ctx=(Path('.'),'W3',None)
        self.state['jobs']={'other':{'status':'running','deadline':1}}
        with patch.object(beta264,'snapshot',return_value=self.state),patch.object(q,'_current') as current:
            with self.assertRaises(ValueError):op.poll1302(ctx,case,'a'*32,history=self.m)
            current.assert_not_called()
            self.state['jobs']={}
            op.poll1302(ctx,case,'a'*32,history=self.m)
            self.assertEqual(current.call_args.kwargs['survey'],(self.m,pin(self.state)))
            op.poll1302(ctx,case,'a'*32)
            self.assertFalse(current.call_args.kwargs)
class Frames(TestCase):
    def setUp(self):
        self.stack=ExitStack();self.addCleanup(self.stack.close)
        def stub(mod,name,**kw):return self.stack.enter_context(patch.object(mod,name,**kw))
        self.stack.enter_context(patch.dict(os.environ,{},clear=True))
        self.clock=stub(x,'_ms',return_value=100)
        self.guard=Mock(return_value=True)
        stub(d.Exchange,'validate',return_value=None)
        self.desc=stub(x.volume220,'_descriptor',return_value={'generation':'g'})
        self.j=dict(id=case,tester='W3',attempt='a'*32,generation='g',recipe='dearic1194',board='.',expires=1)
        self.e=e=d.Exchange(self.j,{'characterId':'42'},dict(created_ms=1,creation_receipt_sha='fake'),SimpleNamespace(poll1302=self.guard))
        e._target={'generation':'g'}
        e._start=10;e._phase='setup';e._nonce='nonce';e._permit=e._proof='test'
        e._bind=[1,2,3,4];e.request_sha='permit'
        self.bad=None;self.stop=None
        stub(x,'_program',side_effect=lambda data:data)
        self.run_channel=stub(x.volume220.subprocess,'run',side_effect=self.fake)
    def fake(self,cmd,input,**kwargs):
        op=input[2];n=input[9]
        if n==self.stop:self.clock.return_value=1000
        raw=None
        if op=='poll':
            raw=json.dumps(dict(request_sha='permit',actor='42',nonce='nonce',attempt='a'*32,recipe='dearic1194',
                generation='g',status='ready',index=n if self.bad!=n else -1,observed_ms=90))
        return SimpleNamespace(returncode=0,stdout=json.dumps([[1,2,3,4],raw,op=='poll']).encode())
    def through(self,last):
        arm=None
        for n in range(last+1):
            raw=self.e.frame(n,arm)
            arm='|'.join(['A766','permit','nonce',d.digest(raw),str(n+1)])
    def test_route(self):
        self.through(107)
        self.assertEqual((len(self.e.ready),self.guard.call_count,self.desc.call_count),(108,430,430))
        self.assertEqual(self.e.partial()['peer_through'],106)
        self.assertIsNone(self.e.hold)
    def test_expired_after_arm(self):
        self.stop=32
        with self.assertRaises(TimeoutError):self.through(32)
        r=self.e.partial()
        self.assertEqual((r['last_ready'],len(r['ready_sha']),r['peer_through'],r['pending'],r['boundary'],r['reason']),
                         (31,32,31,32,'arm-after','nashal-permit-expired'))
        with self.assertRaises(ValueError):self.e.frame(32,None)
        self.assertEqual(self.run_channel.call_count,64)
        self.assertFalse(d.complete(r))
    def test_expired_before(self):
        self.clock.return_value=1000
        with self.assertRaises(TimeoutError):self.through(0)
        self.run_channel.assert_not_called()
        self.assertEqual(self.e.partial()['boundary'],'poll-before')
    def test_input(self):
        self.j['attempt']='b'*32
        with self.assertRaises(ValueError):self.through(0)
        self.assertEqual(self.e.hold,'nashal-input-changed')
        self.run_channel.assert_not_called()
    def test_lost(self):
        self.guard.return_value=False
        with self.assertRaises(ValueError):self.through(0)
        self.assertEqual(self.e.hold,'nashal-guard-failed')
        self.run_channel.assert_not_called()
    def test_bad(self):
        self.bad=32
        with self.assertRaises(ValueError):self.through(32)
        self.assertEqual(self.e.partial()['last_ready'],31)
    def test_generation(self):
        self.desc.return_value={'generation':'other'}
        with self.assertRaises(ValueError):self.through(0)
        self.run_channel.assert_not_called()
if __name__=='__main__': main()
