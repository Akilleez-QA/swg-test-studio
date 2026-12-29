import unittest,json,hashlib
import stage1381 as r
def sha(s):return hashlib.sha256(s.encode()).hexdigest()
class Transfer(unittest.TestCase):
 def test_stages(self):
    r.driver.engine()
    import fresh_volume
    ns={}
    exec(r.program({}, {},fresh_volume).decode().rsplit('print(_snapshot',1)[0],ns)
    p="A766|W8|chronicles219|42|T|G|B|"+"1"*32+"|1|50|180050"
    proof=p+"|K|A"
    permit=p+"|"+sha(proof)
    f={'creation.proof':proof,'request.permit':permit}
    h=dict(request=sha(permit),actor="42",attempt="T",generation="G",native="B",birth="K",created=1,expires=900000,authority="A")
    run=lambda:ns['_reduce'](h,f)
    self.assertEqual(run(),'no-transfer-marker no-use-marker')
    f['setup.used']=permit
    self.assertEqual(run(),'no-transfer-marker used-no-receipt')
    out="A766|chronicles219|"+sha(permit)+"|42|T|G|"+"1"*32+"|180050|3"
    f['chronicles.out']=out
    self.assertEqual(run(),'outbound used-no-receipt')
    f['chronicles.in']='other'
    self.assertRaises(ValueError,run)
    f['chronicles.in']=out
    self.assertEqual(run(),'inbound used-no-receipt')
    row=dict(status='hold',actor='42',recipe='chronicles219',generation='G',attempt='T',nonce='1'*32,request_sha=sha(permit),observed_ms=101)
    for reason,expected in [('chronicles-site-occupancy','chronicles-site-occupancy'),('arbitrary','unknown')]:
        f['setup.json']=json.dumps(dict(row,reason=reason))
        self.assertEqual(run(),'inbound setup-hold-'+expected)
    f['setup.json']=json.dumps(dict.fromkeys(ns['_READY'])|dict(row,status='ready'))
    self.assertEqual(run(),'inbound ready-envelope')
    for k in ('setup.used','request.permit','creation.proof','chronicles.in','chronicles.out','setup.json'):
        self.assertRaises(ValueError,ns['_reduce'],h,f|{k:'other'})
