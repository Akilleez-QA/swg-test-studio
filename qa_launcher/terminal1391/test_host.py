import unittest
from types import SimpleNamespace as NS
from host1398 import Close

class Host(unittest.TestCase):
 def test_exclusive(self):
    calls=[]
    wire=NS(terminal1391_end=lambda s,e:e.encode(),terminal1391_cleanup=lambda s,b,r,t:b.decode())
    h=NS(publish_terminal_once=lambda s,b:calls.append(b) is None,
        authenticated_result=lambda s:(b'',1),removal_status=lambda s:'pending')
    for yes,result in ((True,'retain'),(False,'partial')):
        op=Close(wire,{})
        self.assertEqual(op.finish(h,yes),result)
        self.assertRaises(ValueError,op.finish,h,yes)
    h.removal_status=lambda s:'removed'
    self.assertEqual(Close(wire,{}).finish(h,True),'correlated')
    h.publish_terminal_once=lambda s,b:None
    op=Close(wire,{})
    self.assertRaises(ValueError,op.finish,h,True)
    self.assertRaises(ValueError,op.finish,h,False)
    self.assertEqual(calls,[b'done',b'abort',b'done'])
