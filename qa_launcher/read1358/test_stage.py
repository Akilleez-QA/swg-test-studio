import unittest,hashlib,json
import stage1365 as r
def sha(x):return hashlib.sha256(x.encode()).hexdigest()
class Stages(unittest.TestCase):
 def test_stage(self):
    r.driver.engine()
    import fresh_volume
    child=r.program({}, {},fresh_volume).decode().rsplit('print(_snapshot',1)[0]
    ns={}
    exec(child,ns)
    t=r.PREFIX+'0'*22
    p="A766|W3|dearic1194|42|"+t+"|G|B|"+"1"*32+"|1|50|600050"
    proof=p+"|K|A"
    permit=p+"|"+sha(proof)
    data=json.dumps(dict(status="hold",actor="42",recipe="dearic1194",generation="G",attempt=t,
        nonce="1"*32,request_sha=sha(permit),observed_ms=100,reason="dearic-footing"))
    files={'creation.proof':proof,'request.permit':permit,'setup.used':permit,'setup.json':data}
    h=dict(request=sha(permit),actor="42",attempt=t,generation="G",native="B",birth="K",
           created=1,expires=900000,authority="A",observed=2,setup=sha(data))
    out="11|12|13|14|"+sha(permit)
    reply=sha(out)+"|44.0|2|-3002.0|90"
    def check(expected,*values):
        self.assertEqual(ns['_stage'](h,files|dict(zip(['dearic.out','dearic.in','dearic.land','dearic.end'],values))),expected)
    check('origin-before-send')
    check('talus-a-probe',out,sha(out)+'|dearic-footing')
    check('origin-recheck',out,reply)
    check('talus-arrival-or-first-preview',out,reply,sha(reply))
    for a in ((out,), (out,reply+'1'),(out,reply,'x'),(out,reply,sha(reply),'x'),(out+'x',reply),(out,'x|dearic-footing')):
        check('unknown',*a)
    self.assertRaises(ValueError,ns['_stage'],h|dict(setup='x'),files)
