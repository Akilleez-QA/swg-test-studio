import unittest,hashlib,json
import stage1433 as r
def sha(x):return hashlib.sha256(x.encode()).hexdigest()
class Stages(unittest.TestCase):
 def test_stage(self):
    t="a"*32
    p="A766|W3|dearic1194|42|"+t+"|G|B|"+"1"*32+"|1|50|600050"
    proof=p+"|K|A"
    permit=p+"|"+sha(proof)
    data=json.dumps(dict(status="hold",actor="42",recipe="dearic1194",generation="G",attempt=t,
        nonce="1"*32,request_sha=sha(permit),observed_ms=100,reason="dearic-blocked"))
    files={'creation.proof':proof,'request.permit':permit,'setup.used':permit,'setup.json':data}
    h=dict(request=sha(permit),actor="42",attempt=t,generation="G",native="B",birth="K",
           created=1,expires=900000,authority="A",observed=2,setup=sha(data))
    out="11|12|13|14|"+sha(permit)
    reply=sha(out)+"|4158.0|2|5454.0|90"
    def check(expected,*values):
        self.assertEqual(r._stage(h,files|dict(zip(['dearic.out','dearic.in','dearic.land','dearic.end'],values))),expected)
    check('origin-before-send')
    check('talus-a-probe',out,sha(out)+'|dearic-blocked')
    check('origin-recheck',out,reply)
    check('talus-arrival-or-first-preview',out,reply,sha(reply))
    for a in ((out,), (out,reply+'1'),(out,reply,'x'),(out,reply,sha(reply),'x'),(out+'x',reply),(out,'x|dearic-blocked')):
        check('unknown',*a)
    self.assertRaises(ValueError,r._stage,h|dict(setup='x'),files)
    check("unknown",out,sha(out)+"|44.0|2|-3002.0|90")
    check("unknown",out,sha(out)+"|4158.0|2|5454.0|30")
    self.assertRaises(ValueError,r._stage,h,files|{"read.1.arm":"extra"})
