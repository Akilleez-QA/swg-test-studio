import reason1358 as r
import json, unittest
def sha(s):return r.hashlib.sha256(s.encode()).hexdigest()
class Test(unittest.TestCase):
 def test_history(self):
    r.driver.engine()
    import fresh_volume
    compile(r.program({}, {},fresh_volume),'child','exec')
    for n in (0,1,26,107):
        p="A766|W3|dearic1194|42|T|G|B|"+"1"*32+"|1|50|600050"
        proof=p+"|K|A"
        permit=p+"|"+sha(proof)
        f={'creation.proof':proof,'request.permit':permit,'setup.used':permit}
        for i in range(n+1):
            base="read.%d."%i if i else "setup."
            if i:f[base+"arm"]=f[base+"used"]="|".join(["A766",sha(permit),"1"*32,sha(data),str(i)])
            data=json.dumps(dict(status="hold" if n==i else "ready",actor="42",recipe="dearic1194",
                  generation="G",attempt="T",nonce="1"*32,request_sha=sha(permit),observed_ms=100+i,
                  **(dict(reason="dearic-slope") if i==n else dict(index=i))))
            f[base+"json"]=data
        h=dict(request=sha(permit),actor="42",attempt="T",generation="G",native="B",birth="K",
               created=1,expires=900000,authority="A",observed=2,setup=sha(f['setup.json']))
        self.assertEqual(r._reduce(h,f),str(n)+" dearic-slope")
        self.assertRaises(ValueError,r._reduce,h,dict(f,extra=""))
        self.assertRaises(ValueError,r._reduce,{**h,'setup':'other'},f)
        if n:self.assertRaises(ValueError,r._reduce,h,{**f,'read.1.arm':'other'})
