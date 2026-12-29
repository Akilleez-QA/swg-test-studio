import unittest
from medic1563 import ready, read, RANKS, KEY
from diagnostic1561 import summary
def message():
    a=dict(level=43,xp=1429300,bank=190000,earned=21,allocated=0,free=21,
           burstAvailable=False,modKey=KEY,modBase=None,modTotal=None,procBase=None,proc=None,procActive=None)
    b=dict(a,allocated=17,free=4,burstAvailable=True,procBase=0,proc=0,procActive=False,modBase=7,modTotal=7)
    return dict(level=43,burst='me_burst_1',modKey=KEY,modBase=7,modTotal=7,proc=0,procActive=False,
                m404=dict(before=a,after=b,trained=RANKS.copy(),finding='m404-proc-mod',firstMissing=None))

class Evidence(unittest.TestCase):
    def test_missing_command(self):
        m=message()
        m['burst']=None
        m['m404']['after']['burstAvailable']=False
        ready(m)
        m['burst']='me_burst_1'
        with self.assertRaises(ValueError):ready(m)
    def test_discrepancy(self):
        m=message()
        ready(m)
        projection=read(m['m404'],())
        p=summary(dict(recipe='medic404',id='Medic',action=True),dict(result=dict(issue='proc-unmeasured',
            observation=dict(m404=projection,sent=True,burst_response='accepted',burst_code=0,burst_ack_ms=18))))
        self.assertEqual(p['actual']['training']['after']['proc'],0)
        self.assertIsNone(p['actual']['training']['before']['proc'])
        self.assertEqual(p['actual']['response'],'accepted')
        self.assertEqual(p['actual']['nameEvidence']['offlineLookup'],'Weapon Accuracy')
        self.assertIsNone(p['actual']['nameEvidence']['rendered'])
        self.assertIsNone(p['actual']['nameEvidence']['selection'])
        self.assertEqual(p['actual']['training']['after']['free'],4)
    def test_partial(self):
        p=message()['m404']
        p.update(after=None,trained=RANKS[:5],firstMissing='before.bank')
        self.assertEqual(read(p,())['trained'],5)
        p['firstMissing']='private'
        self.assertEqual(read(p,())['firstMissing'],'unknown')
    def test_unsafe(self):
        for k,v in [('allocated',16),('earned',20),('xp',0),('free',5),('level',42),('proc',False)]:
            m=message()
            m['m404']['after'][k]=v
            with self.assertRaises(ValueError):ready(m)
        m=message()
        m['m404']['trained'].reverse()
        with self.assertRaises(ValueError):ready(m)
